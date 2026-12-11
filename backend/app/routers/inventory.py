from typing import Optional
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.models.inventory import (
    Material, MaterialLot, MaterialUsage, PurchaseRequest,
    MaterialStatus, PurchaseStatus,
)
from app.schemas.inventory import (
    MaterialCreate, MaterialUpdate, MaterialResponse,
    MaterialLotCreate, MaterialLotResponse,
    MaterialUsageCreate, MaterialUsageResponse,
    PurchaseRequestCreate, PurchaseRequestUpdate, PurchaseRequestResponse,
    InventoryDashboardResponse,
)
from app.models.user import User
from app.routers.auth import _get_current_user

router = APIRouter(prefix="/api/inventory", tags=["Inventory"])


# ── 物料 ──────────────────────────────────────────

@router.get("/materials", response_model=list[MaterialResponse], summary="物料列表")
def list_materials(
    material_type: Optional[str] = None,
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(Material)
    if material_type:
        query = query.filter(Material.material_type == material_type)
    if status:
        query = query.filter(Material.status == status)
    query = query.order_by(Material.created_at.desc())
    offset = (page - 1) * page_size
    return query.offset(offset).limit(page_size).all()


@router.get("/materials/{material_id}", response_model=MaterialResponse, summary="物料详情")
def get_material(material_id: int, db: Session = Depends(get_db)):
    material = db.query(Material).filter(Material.id == material_id).first()
    if not material:
        raise HTTPException(status_code=404, detail="Material not found")
    return material


@router.post("/materials", response_model=MaterialResponse, status_code=201, summary="创建物料")
def create_material(data: MaterialCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    material = Material(created_by=user.id, **data.model_dump())
    db.add(material)
    db.commit()
    db.refresh(material)
    return material


@router.put("/materials/{material_id}", response_model=MaterialResponse, summary="更新物料")
def update_material(material_id: int, data: MaterialUpdate, db: Session = Depends(get_db)):
    material = db.query(Material).filter(Material.id == material_id).first()
    if not material:
        raise HTTPException(status_code=404, detail="Material not found")
    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(material, key, value)
    db.commit()
    db.refresh(material)
    return material


# ── 批次 ──────────────────────────────────────────

@router.get("/materials/{material_id}/lots", response_model=list[MaterialLotResponse], summary="批次列表")
def list_lots(
    material_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    material = db.query(Material).filter(Material.id == material_id).first()
    if not material:
        raise HTTPException(status_code=404, detail="Material not found")
    query = db.query(MaterialLot).filter(MaterialLot.material_id == material_id)
    query = query.order_by(MaterialLot.created_at.desc())
    offset = (page - 1) * page_size
    return query.offset(offset).limit(page_size).all()


@router.post("/materials/{material_id}/lots", response_model=MaterialLotResponse, status_code=201, summary="创建批次")
def create_lot(material_id: int, data: MaterialLotCreate, db: Session = Depends(get_db)):
    material = db.query(Material).filter(Material.id == material_id).first()
    if not material:
        raise HTTPException(status_code=404, detail="Material not found")
    lot = MaterialLot(material_id=material_id, **data.model_dump())
    db.add(lot)
    # Update material current quantity
    if lot.quantity:
        material.current_quantity = (material.current_quantity or 0) + lot.quantity
    db.commit()
    db.refresh(lot)
    return lot


# ── 领用 ──────────────────────────────────────────

@router.post("/lots/{lot_id}/usage", response_model=MaterialUsageResponse, status_code=201, summary="记录领用")
def create_usage(lot_id: int, data: MaterialUsageCreate, db: Session = Depends(get_db)):
    lot = db.query(MaterialLot).filter(MaterialLot.id == lot_id).first()
    if not lot:
        raise HTTPException(status_code=404, detail="Lot not found")
    usage = MaterialUsage(lot_id=lot_id, **data.model_dump())
    db.add(usage)
    # Update lot remaining quantity
    if lot.remaining_quantity is not None and data.quantity:
        lot.remaining_quantity = max(0, lot.remaining_quantity - data.quantity)
    # Update material current quantity
    material = db.query(Material).filter(Material.id == lot.material_id).first()
    if material and data.quantity:
        material.current_quantity = max(0, (material.current_quantity or 0) - data.quantity)
        # Check if low stock
        if material.minimum_quantity and material.current_quantity <= material.minimum_quantity:
            material.status = MaterialStatus.low_stock
    db.commit()
    db.refresh(usage)
    return usage


# ── 采购申请 ──────────────────────────────────────────

@router.get("/purchase-requests", response_model=list[PurchaseRequestResponse], summary="采购申请列表")
def list_purchase_requests(
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(PurchaseRequest)
    if status:
        query = query.filter(PurchaseRequest.status == status)
    query = query.order_by(PurchaseRequest.created_at.desc())
    offset = (page - 1) * page_size
    return query.offset(offset).limit(page_size).all()


@router.post("/purchase-requests", response_model=PurchaseRequestResponse, status_code=201, summary="创建采购申请")
def create_purchase_request(data: PurchaseRequestCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    request = PurchaseRequest(created_by=user.id, **data.model_dump())
    db.add(request)
    db.commit()
    db.refresh(request)
    return request


@router.put("/purchase-requests/{request_id}", response_model=PurchaseRequestResponse, summary="更新采购申请")
def update_purchase_request(request_id: int, data: PurchaseRequestUpdate, db: Session = Depends(get_db)):
    request = db.query(PurchaseRequest).filter(PurchaseRequest.id == request_id).first()
    if not request:
        raise HTTPException(status_code=404, detail="Purchase request not found")
    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(request, key, value)
    db.commit()
    db.refresh(request)
    return request


# ── Inventory 仪表盘 ──────────────────────────────────────────

@router.get("/dashboard", response_model=InventoryDashboardResponse, summary="Inventory仪表盘")
def get_inventory_dashboard(db: Session = Depends(get_db)):
    total_materials = db.query(func.count(Material.id)).scalar() or 0

    low_stock_count = (
        db.query(func.count(Material.id))
        .filter(Material.status == MaterialStatus.low_stock)
        .scalar() or 0
    )

    # Expiring soon (next 90 days)
    ninety_days_later = datetime.now() + timedelta(days=90)
    expiring_soon_count = (
        db.query(func.count(MaterialLot.id))
        .filter(
            MaterialLot.expiry_date is not None,
            MaterialLot.expiry_date <= ninety_days_later,
            MaterialLot.expiry_date >= datetime.now(),
        )
        .scalar() or 0
    )

    pending_purchases = (
        db.query(func.count(PurchaseRequest.id))
        .filter(PurchaseRequest.status.in_([PurchaseStatus.requested, PurchaseStatus.approved, PurchaseStatus.ordered]))
        .scalar() or 0
    )

    total_value = (
        db.query(func.sum(Material.current_quantity * Material.unit_price))
        .scalar() or 0
    )

    return InventoryDashboardResponse(
        total_materials=total_materials,
        low_stock_count=low_stock_count,
        expiring_soon_count=expiring_soon_count,
        pending_purchases=pending_purchases,
        total_value=float(total_value or 0),
    )
