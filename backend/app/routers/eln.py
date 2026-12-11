from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.eln import (
    ExperimentTemplateCreate, ExperimentTemplateResponse,
    ExperimentRecordCreate, ExperimentRecordUpdate, ExperimentRecordResponse, ExperimentRecordListResponse,
    ExperimentSectionCreate, ExperimentSectionResponse,
    ExperimentMaterialCreate, ExperimentMaterialResponse,
    ExperimentInstrumentDataCreate, ExperimentInstrumentDataResponse,
    CompoundCreate, CompoundResponse,
    SampleCreate, SampleResponse, SampleLineageCreate,
)
from app.services.eln_service import eln_service
from app.models.user import User
from app.routers.auth import _get_current_user

router = APIRouter(prefix="/api/eln", tags=["ELN"])


# ── 实验模板 ──────────────────────────────────────────

@router.get("/templates", response_model=list[ExperimentTemplateResponse], summary="实验模板列表")
def list_templates(
    template_type: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    results, _total = eln_service.list_templates(db, template_type=template_type, page=page, page_size=page_size)
    return [ExperimentTemplateResponse(**r) for r in results]


@router.get("/templates/{template_id}", response_model=ExperimentTemplateResponse, summary="模板详情")
def get_template(template_id: int, db: Session = Depends(get_db)):
    result = eln_service.get_template(db, template_id)
    if not result:
        raise HTTPException(status_code=404, detail="Template not found")
    return ExperimentTemplateResponse(**result)


@router.post("/templates", response_model=ExperimentTemplateResponse, status_code=201, summary="创建模板")
def create_template(data: ExperimentTemplateCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    result = eln_service.create_template(db, data.model_dump(), user_id=user.id)
    return ExperimentTemplateResponse(**result)


# ── 实验记录 ──────────────────────────────────────────

@router.get("/records", response_model=list[ExperimentRecordListResponse], summary="实验记录列表")
def list_records(
    notebook_id: Optional[int] = None,
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    results, _total = eln_service.list_records(db, notebook_id=notebook_id, status=status, page=page, page_size=page_size)
    return [ExperimentRecordListResponse(**r) for r in results]


@router.get("/records/{record_id}", response_model=ExperimentRecordResponse, summary="实验记录详情")
def get_record(record_id: int, db: Session = Depends(get_db)):
    result = eln_service.get_record(db, record_id)
    if not result:
        raise HTTPException(status_code=404, detail="Record not found")
    return ExperimentRecordResponse(**result)


@router.post("/records", response_model=ExperimentRecordResponse, status_code=201, summary="创建实验记录")
def create_record(data: ExperimentRecordCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    result = eln_service.create_record(db, data.model_dump(), user_id=user.id)
    return ExperimentRecordResponse(**result)


@router.put("/records/{record_id}", response_model=ExperimentRecordResponse, summary="更新实验记录")
def update_record(record_id: int, data: ExperimentRecordUpdate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    result = eln_service.update_record(db, record_id, data.model_dump(exclude_unset=True), user_id=user.id)
    if not result:
        raise HTTPException(status_code=404, detail="Record not found")
    return ExperimentRecordResponse(**result)


@router.delete("/records/{record_id}", summary="作废实验记录")
def void_record(record_id: int, db: Session = Depends(get_db)):
    result = eln_service.delete_record(db, record_id)
    if not result:
        raise HTTPException(status_code=404, detail="Record not found")
    return {"message": "Record voided"}


# ── 实验章节 ──────────────────────────────────────────

@router.post("/records/{record_id}/sections", response_model=ExperimentSectionResponse, status_code=201, summary="添加章节")
def add_section(record_id: int, data: ExperimentSectionCreate, db: Session = Depends(get_db)):
    result = eln_service.add_section(db, record_id, data.model_dump())
    if not result:
        raise HTTPException(status_code=404, detail="Record not found")
    return ExperimentSectionResponse(**result)


@router.put("/sections/{section_id}", response_model=ExperimentSectionResponse, summary="更新章节")
def update_section(section_id: int, data: ExperimentSectionCreate, db: Session = Depends(get_db)):
    result = eln_service.update_section(db, section_id, data.model_dump())
    if not result:
        raise HTTPException(status_code=404, detail="Section not found")
    return ExperimentSectionResponse(**result)


@router.delete("/sections/{section_id}", summary="删除章节")
def delete_section(section_id: int, db: Session = Depends(get_db)):
    eln_service.delete_section(db, section_id)
    return {"message": "Section deleted"}


# ── 实验材料 ──────────────────────────────────────────

@router.post("/records/{record_id}/materials", response_model=ExperimentMaterialResponse, status_code=201, summary="添加材料")
def add_material(record_id: int, data: ExperimentMaterialCreate, db: Session = Depends(get_db)):
    result = eln_service.add_material(db, record_id, data.model_dump())
    if not result:
        raise HTTPException(status_code=404, detail="Record not found")
    return ExperimentMaterialResponse(**result)


@router.delete("/materials/{material_id}", summary="删除材料")
def delete_material(material_id: int, db: Session = Depends(get_db)):
    eln_service.delete_material(db, material_id)
    return {"message": "Material deleted"}


# ── 仪器数据 ──────────────────────────────────────────

@router.post("/records/{record_id}/instruments", response_model=ExperimentInstrumentDataResponse, status_code=201, summary="添加仪器数据")
def add_instrument_data(record_id: int, data: ExperimentInstrumentDataCreate, db: Session = Depends(get_db)):
    result = eln_service.add_instrument_data(db, record_id, data.model_dump())
    if not result:
        raise HTTPException(status_code=404, detail="Record not found")
    return ExperimentInstrumentDataResponse(**result)


@router.delete("/instruments/{data_id}", summary="删除仪器数据")
def delete_instrument_data(data_id: int, db: Session = Depends(get_db)):
    eln_service.delete_instrument_data(db, data_id)
    return {"message": "Instrument data deleted"}


# ── 化合物 ──────────────────────────────────────────

@router.get("/compounds", response_model=list[CompoundResponse], summary="化合物列表")
def list_compounds(
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    results, _total = eln_service.list_compounds(db, page=page, page_size=page_size, search=search)
    return [CompoundResponse(**r) for r in results]


@router.get("/compounds/{compound_id}", response_model=CompoundResponse, summary="化合物详情")
def get_compound(compound_id: int, db: Session = Depends(get_db)):
    result = eln_service.get_compound(db, compound_id)
    if not result:
        raise HTTPException(status_code=404, detail="Compound not found")
    return CompoundResponse(**result)


@router.post("/compounds", response_model=CompoundResponse, status_code=201, summary="创建化合物")
def create_compound(data: CompoundCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    result = eln_service.create_compound(db, data.model_dump(), user_id=user.id)
    return CompoundResponse(**result)


# ── 样品 ──────────────────────────────────────────

@router.get("/samples", response_model=list[SampleResponse], summary="样品列表")
def list_samples(
    compound_id: Optional[int] = None,
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    results, _total = eln_service.list_samples(db, compound_id=compound_id, status=status, page=page, page_size=page_size)
    return [SampleResponse(**r) for r in results]


@router.get("/samples/{sample_id}", response_model=SampleResponse, summary="样品详情")
def get_sample(sample_id: int, db: Session = Depends(get_db)):
    result = eln_service.get_sample(db, sample_id)
    if not result:
        raise HTTPException(status_code=404, detail="Sample not found")
    return SampleResponse(**result)


@router.post("/samples", response_model=SampleResponse, status_code=201, summary="创建样品")
def create_sample(data: SampleCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    result = eln_service.create_sample(db, data.model_dump(), user_id=user.id)
    return SampleResponse(**result)


@router.post("/samples/lineage", status_code=201, summary="创建样品谱系")
def add_lineage(data: SampleLineageCreate, db: Session = Depends(get_db)):
    result = eln_service.add_lineage(db, data.model_dump())
    if not result:
        raise HTTPException(status_code=400, detail="Failed to create lineage")
    return result
