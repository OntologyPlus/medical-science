from typing import Optional
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.models.plm import (
    Product, Formulation, TechTransfer,
    ProductStage,
)
from app.schemas.plm import (
    ProductCreate, ProductUpdate, ProductResponse,
    FormulationCreate, FormulationResponse,
    TechTransferCreate, TechTransferResponse,
    PLMDashboardResponse,
)
from app.models.user import User
from app.routers.auth import _get_current_user

router = APIRouter(prefix="/api/plm", tags=["PLM"])


# ── 产品 ──────────────────────────────────────────

@router.get("/products", response_model=list[ProductResponse], summary="产品列表")
def list_products(
    stage: Optional[str] = None,
    therapeutic_area: Optional[str] = None,
    is_active: Optional[bool] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(Product)
    if stage:
        query = query.filter(Product.stage == stage)
    if therapeutic_area:
        query = query.filter(Product.therapeutic_area == therapeutic_area)
    if is_active is not None:
        query = query.filter(Product.is_active == is_active)
    query = query.order_by(Product.created_at.desc())
    offset = (page - 1) * page_size
    return query.offset(offset).limit(page_size).all()


@router.get("/products/{product_id}", response_model=ProductResponse, summary="产品详情")
def get_product(product_id: int, db: Session = Depends(get_db)):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@router.post("/products", response_model=ProductResponse, status_code=201, summary="创建产品")
def create_product(data: ProductCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    product = Product(created_by=user.id, **data.model_dump())
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


@router.put("/products/{product_id}", response_model=ProductResponse, summary="更新产品")
def update_product(product_id: int, data: ProductUpdate, db: Session = Depends(get_db)):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(product, key, value)
    db.commit()
    db.refresh(product)
    return product


# ── 配方/工艺 ──────────────────────────────────────────

@router.get("/products/{product_id}/formulations", response_model=list[FormulationResponse], summary="配方列表")
def list_formulations(
    product_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    query = db.query(Formulation).filter(Formulation.product_id == product_id)
    query = query.order_by(Formulation.created_at.desc())
    offset = (page - 1) * page_size
    return query.offset(offset).limit(page_size).all()


@router.post("/products/{product_id}/formulations", response_model=FormulationResponse, status_code=201, summary="创建配方")
def create_formulation(product_id: int, data: FormulationCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    formulation = Formulation(product_id=product_id, created_by=user.id, **data.model_dump())
    db.add(formulation)
    db.commit()
    db.refresh(formulation)
    return formulation


# ── 技术转移 ──────────────────────────────────────────

@router.get("/products/{product_id}/tech-transfers", response_model=list[TechTransferResponse], summary="技术转移列表")
def list_tech_transfers(
    product_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    query = db.query(TechTransfer).filter(TechTransfer.product_id == product_id)
    query = query.order_by(TechTransfer.created_at.desc())
    offset = (page - 1) * page_size
    return query.offset(offset).limit(page_size).all()


@router.post("/products/{product_id}/tech-transfers", response_model=TechTransferResponse, status_code=201, summary="创建技术转移")
def create_tech_transfer(product_id: int, data: TechTransferCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    transfer = TechTransfer(product_id=product_id, created_by=user.id, **data.model_dump())
    db.add(transfer)
    db.commit()
    db.refresh(transfer)
    return transfer


# ── PLM 仪表盘 ──────────────────────────────────────────

@router.get("/dashboard", response_model=PLMDashboardResponse, summary="PLM仪表盘")
def get_plm_dashboard(db: Session = Depends(get_db)):
    total_products = db.query(func.count(Product.id)).scalar() or 0

    # By stage
    stage_rows = (
        db.query(Product.stage, func.count(Product.id))
        .group_by(Product.stage)
        .all()
    )
    by_stage = {str(row[0]): row[1] for row in stage_rows if row[0] is not None}

    # By therapeutic area
    area_rows = (
        db.query(Product.therapeutic_area, func.count(Product.id))
        .group_by(Product.therapeutic_area)
        .all()
    )
    by_therapeutic_area = {str(row[0]): row[1] for row in area_rows if row[0] is not None}

    return PLMDashboardResponse(
        total_products=total_products,
        by_stage=by_stage,
        by_therapeutic_area=by_therapeutic_area,
    )
