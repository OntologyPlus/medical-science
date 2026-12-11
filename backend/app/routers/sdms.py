from typing import Optional
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.models.sdms import (
    Instrument, SDMSDataFile, SDMSDataTrend,
    DataFileStatus,
)
from app.schemas.sdms import (
    InstrumentCreate, InstrumentResponse,
    SDMSDataFileCreate, SDMSDataFileUpdate, SDMSDataFileResponse,
    SDMSDataTrendResponse,
    SDMSDashboardResponse,
)
from app.models.user import User
from app.routers.auth import _get_current_user

router = APIRouter(prefix="/api/sdms", tags=["SDMS"])


# ── 仪器 ──────────────────────────────────────────

@router.get("/instruments", response_model=list[InstrumentResponse], summary="仪器列表")
def list_instruments(
    instrument_type: Optional[str] = None,
    is_active: Optional[bool] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(Instrument)
    if instrument_type:
        query = query.filter(Instrument.instrument_type == instrument_type)
    if is_active is not None:
        query = query.filter(Instrument.is_active == is_active)
    query = query.order_by(Instrument.created_at.desc())
    offset = (page - 1) * page_size
    return query.offset(offset).limit(page_size).all()


@router.post("/instruments", response_model=InstrumentResponse, status_code=201, summary="创建仪器")
def create_instrument(data: InstrumentCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    instrument = Instrument(created_by=user.id, **data.model_dump())
    db.add(instrument)
    db.commit()
    db.refresh(instrument)
    return instrument


# ── 数据文件 ──────────────────────────────────────────

@router.get("/data-files", response_model=list[SDMSDataFileResponse], summary="数据文件列表")
def list_data_files(
    instrument_id: Optional[int] = None,
    status: Optional[str] = None,
    data_type: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(SDMSDataFile)
    if instrument_id:
        query = query.filter(SDMSDataFile.instrument_id == instrument_id)
    if status:
        query = query.filter(SDMSDataFile.status == status)
    if data_type:
        query = query.filter(SDMSDataFile.data_type == data_type)
    query = query.order_by(SDMSDataFile.created_at.desc())
    offset = (page - 1) * page_size
    return query.offset(offset).limit(page_size).all()


@router.post("/data-files", response_model=SDMSDataFileResponse, status_code=201, summary="上传数据文件")
def create_data_file(data: SDMSDataFileCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    data_file = SDMSDataFile(uploaded_by=user.id, **data.model_dump())
    db.add(data_file)
    db.commit()
    db.refresh(data_file)
    return data_file


@router.put("/data-files/{file_id}", response_model=SDMSDataFileResponse, summary="更新数据文件(状态/解析结果)")
def update_data_file(file_id: int, data: SDMSDataFileUpdate, db: Session = Depends(get_db)):
    data_file = db.query(SDMSDataFile).filter(SDMSDataFile.id == file_id).first()
    if not data_file:
        raise HTTPException(status_code=404, detail="Data file not found")
    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(data_file, key, value)
    db.commit()
    db.refresh(data_file)
    return data_file


# ── 仪器数据文件 ──────────────────────────────────────────

@router.get("/instruments/{instrument_id}/data-files", response_model=list[SDMSDataFileResponse], summary="仪器数据文件列表")
def list_instrument_data_files(
    instrument_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    instrument = db.query(Instrument).filter(Instrument.id == instrument_id).first()
    if not instrument:
        raise HTTPException(status_code=404, detail="Instrument not found")
    query = db.query(SDMSDataFile).filter(SDMSDataFile.instrument_id == instrument_id)
    query = query.order_by(SDMSDataFile.created_at.desc())
    offset = (page - 1) * page_size
    return query.offset(offset).limit(page_size).all()


# ── 数据趋势 ──────────────────────────────────────────

@router.get("/data-trends", response_model=list[SDMSDataTrendResponse], summary="数据趋势列表")
def list_data_trends(
    instrument_id: Optional[int] = None,
    is_oot: Optional[bool] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(SDMSDataTrend)
    if instrument_id:
        query = query.filter(SDMSDataTrend.instrument_id == instrument_id)
    if is_oot is not None:
        query = query.filter(SDMSDataTrend.is_oot == is_oot)
    query = query.order_by(SDMSDataTrend.created_at.desc())
    offset = (page - 1) * page_size
    return query.offset(offset).limit(page_size).all()


# ── SDMS 仪表盘 ──────────────────────────────────────────

@router.get("/dashboard", response_model=SDMSDashboardResponse, summary="SDMS仪表盘")
def get_sdms_dashboard(db: Session = Depends(get_db)):
    total_files = db.query(func.count(SDMSDataFile.id)).scalar() or 0

    # Files by type
    type_rows = (
        db.query(SDMSDataFile.data_type, func.count(SDMSDataFile.id))
        .group_by(SDMSDataFile.data_type)
        .all()
    )
    files_by_type = {str(row[0]): row[1] for row in type_rows if row[0] is not None}

    # Recent uploads (last 7 days)
    seven_days_ago = datetime.now() - timedelta(days=7)
    recent_uploads = (
        db.query(func.count(SDMSDataFile.id))
        .filter(SDMSDataFile.created_at >= seven_days_ago)
        .scalar() or 0
    )

    # OOT count
    oot_count = db.query(func.count(SDMSDataTrend.id)).filter(SDMSDataTrend.is_oot == True).scalar() or 0

    return SDMSDashboardResponse(
        total_files=total_files,
        files_by_type=files_by_type,
        recent_uploads=recent_uploads,
        oot_count=oot_count,
    )
