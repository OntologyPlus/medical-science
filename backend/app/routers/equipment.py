from typing import Optional
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.models.equipment import (
    Equipment, EquipmentReservation, MaintenanceRecord, EquipmentUsageLog,
    EquipmentStatus, CalibrationStatus,
)
from app.schemas.equipment import (
    EquipmentCreate, EquipmentUpdate, EquipmentResponse,
    EquipmentReservationCreate, EquipmentReservationResponse,
    MaintenanceRecordCreate, MaintenanceRecordResponse,
    EquipmentUsageLogCreate, EquipmentUsageLogResponse,
    EquipmentDashboardResponse,
)
from app.models.user import User
from app.routers.auth import _get_current_user

router = APIRouter(prefix="/api/equipment", tags=["Equipment"])


# ── 设备 ──────────────────────────────────────────

@router.get("/equipment", response_model=list[EquipmentResponse], summary="设备列表")
def list_equipment(
    category: Optional[str] = None,
    status: Optional[str] = None,
    calibration_status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(Equipment)
    if category:
        query = query.filter(Equipment.category == category)
    if status:
        query = query.filter(Equipment.status == status)
    if calibration_status:
        query = query.filter(Equipment.calibration_status == calibration_status)
    query = query.order_by(Equipment.created_at.desc())
    offset = (page - 1) * page_size
    return query.offset(offset).limit(page_size).all()


@router.get("/equipment/{equipment_id}", response_model=EquipmentResponse, summary="设备详情")
def get_equipment(equipment_id: int, db: Session = Depends(get_db)):
    equipment = db.query(Equipment).filter(Equipment.id == equipment_id).first()
    if not equipment:
        raise HTTPException(status_code=404, detail="Equipment not found")
    return equipment


@router.post("/equipment", response_model=EquipmentResponse, status_code=201, summary="创建设备")
def create_equipment(data: EquipmentCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    equipment = Equipment(created_by=user.id, **data.model_dump())
    db.add(equipment)
    db.commit()
    db.refresh(equipment)
    return equipment


@router.put("/equipment/{equipment_id}", response_model=EquipmentResponse, summary="更新设备")
def update_equipment(equipment_id: int, data: EquipmentUpdate, db: Session = Depends(get_db)):
    equipment = db.query(Equipment).filter(Equipment.id == equipment_id).first()
    if not equipment:
        raise HTTPException(status_code=404, detail="Equipment not found")
    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(equipment, key, value)
    db.commit()
    db.refresh(equipment)
    return equipment


# ── 预约 ──────────────────────────────────────────

@router.get("/equipment/{equipment_id}/reservations", response_model=list[EquipmentReservationResponse], summary="预约列表")
def list_reservations(
    equipment_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    equipment = db.query(Equipment).filter(Equipment.id == equipment_id).first()
    if not equipment:
        raise HTTPException(status_code=404, detail="Equipment not found")
    query = db.query(EquipmentReservation).filter(EquipmentReservation.equipment_id == equipment_id)
    query = query.order_by(EquipmentReservation.start_time.desc())
    offset = (page - 1) * page_size
    return query.offset(offset).limit(page_size).all()


@router.post("/equipment/{equipment_id}/reservations", response_model=EquipmentReservationResponse, status_code=201, summary="创建预约")
def create_reservation(equipment_id: int, data: EquipmentReservationCreate, db: Session = Depends(get_db)):
    equipment = db.query(Equipment).filter(Equipment.id == equipment_id).first()
    if not equipment:
        raise HTTPException(status_code=404, detail="Equipment not found")
    reservation = EquipmentReservation(equipment_id=equipment_id, **data.model_dump())
    db.add(reservation)
    db.commit()
    db.refresh(reservation)
    return reservation


# ── 维保记录 ──────────────────────────────────────────

@router.get("/equipment/{equipment_id}/maintenance", response_model=list[MaintenanceRecordResponse], summary="维保记录列表")
def list_maintenance(
    equipment_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    equipment = db.query(Equipment).filter(Equipment.id == equipment_id).first()
    if not equipment:
        raise HTTPException(status_code=404, detail="Equipment not found")
    query = db.query(MaintenanceRecord).filter(MaintenanceRecord.equipment_id == equipment_id)
    query = query.order_by(MaintenanceRecord.maintenance_date.desc())
    offset = (page - 1) * page_size
    return query.offset(offset).limit(page_size).all()


@router.post("/equipment/{equipment_id}/maintenance", response_model=MaintenanceRecordResponse, status_code=201, summary="创建维保记录")
def create_maintenance(equipment_id: int, data: MaintenanceRecordCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    equipment = db.query(Equipment).filter(Equipment.id == equipment_id).first()
    if not equipment:
        raise HTTPException(status_code=404, detail="Equipment not found")
    record = MaintenanceRecord(equipment_id=equipment_id, created_by=user.id, **data.model_dump())
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


# ── 使用日志 ──────────────────────────────────────────

@router.get("/equipment/{equipment_id}/usage-logs", response_model=list[EquipmentUsageLogResponse], summary="使用日志列表")
def list_usage_logs(
    equipment_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    equipment = db.query(Equipment).filter(Equipment.id == equipment_id).first()
    if not equipment:
        raise HTTPException(status_code=404, detail="Equipment not found")
    query = db.query(EquipmentUsageLog).filter(EquipmentUsageLog.equipment_id == equipment_id)
    query = query.order_by(EquipmentUsageLog.usage_date.desc())
    offset = (page - 1) * page_size
    return query.offset(offset).limit(page_size).all()


@router.post("/equipment/{equipment_id}/usage-logs", response_model=EquipmentUsageLogResponse, status_code=201, summary="创建使用日志")
def create_usage_log(equipment_id: int, data: EquipmentUsageLogCreate, db: Session = Depends(get_db)):
    equipment = db.query(Equipment).filter(Equipment.id == equipment_id).first()
    if not equipment:
        raise HTTPException(status_code=404, detail="Equipment not found")
    log = EquipmentUsageLog(equipment_id=equipment_id, **data.model_dump())
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


# ── Equipment 仪表盘 ──────────────────────────────────────────

@router.get("/dashboard", response_model=EquipmentDashboardResponse, summary="Equipment仪表盘")
def get_equipment_dashboard(db: Session = Depends(get_db)):
    total_equipment = db.query(func.count(Equipment.id)).scalar() or 0

    active_count = (
        db.query(func.count(Equipment.id))
        .filter(Equipment.status == EquipmentStatus.active)
        .scalar() or 0
    )

    due_calibration_count = (
        db.query(func.count(Equipment.id))
        .filter(Equipment.calibration_status.in_([CalibrationStatus.due_soon, CalibrationStatus.overdue]))
        .scalar() or 0
    )

    # Upcoming reservations (next 7 days)
    seven_days_later = datetime.now() + timedelta(days=7)
    upcoming_reservations = (
        db.query(func.count(EquipmentReservation.id))
        .filter(
            EquipmentReservation.start_time >= datetime.now(),
            EquipmentReservation.start_time <= seven_days_later,
            EquipmentReservation.status == "confirmed",
        )
        .scalar() or 0
    )

    # Maintenance pending (under_maintenance status)
    maintenance_pending = (
        db.query(func.count(Equipment.id))
        .filter(Equipment.status == EquipmentStatus.under_maintenance)
        .scalar() or 0
    )

    return EquipmentDashboardResponse(
        total_equipment=total_equipment,
        active_count=active_count,
        due_calibration_count=due_calibration_count,
        upcoming_reservations=upcoming_reservations,
        maintenance_pending=maintenance_pending,
    )
