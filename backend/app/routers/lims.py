from typing import Optional
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.models.lims import (
    LIMSSample, LIMSTestRequest, LIMSMethod, LIMSSpecification,
    LIMSResult, LIMSStabilityStudy, LIMSStabilityTimepoint,
    LIMSSampleStatus, TestTaskStatus,
)
from app.schemas.lims import (
    LIMSSampleCreate, LIMSSampleResponse,
    LIMSTestRequestCreate, LIMSTestRequestResponse,
    LIMSMethodCreate, LIMSMethodResponse,
    LIMSSpecificationCreate, LIMSSpecificationResponse,
    LIMSResultCreate, LIMSResultResponse,
    LIMSStabilityStudyCreate, LIMSStabilityStudyResponse,
    LIMSDashboardResponse,
)
from app.models.user import User
from app.routers.auth import _get_current_user

router = APIRouter(prefix="/api/lims", tags=["LIMS"])


# ── 样品 ──────────────────────────────────────────

@router.get("/samples", response_model=list[LIMSSampleResponse], summary="样品列表")
def list_samples(
    status: Optional[str] = None,
    product_name: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(LIMSSample)
    if status:
        query = query.filter(LIMSSample.status == status)
    if product_name:
        query = query.filter(LIMSSample.product_name.ilike(f"%{product_name}%"))
    query = query.order_by(LIMSSample.created_at.desc())
    offset = (page - 1) * page_size
    return query.offset(offset).limit(page_size).all()


@router.get("/samples/{sample_id}", response_model=LIMSSampleResponse, summary="样品详情")
def get_sample(sample_id: int, db: Session = Depends(get_db)):
    sample = db.query(LIMSSample).filter(LIMSSample.id == sample_id).first()
    if not sample:
        raise HTTPException(status_code=404, detail="Sample not found")
    return sample


@router.post("/samples", response_model=LIMSSampleResponse, status_code=201, summary="创建样品")
def create_sample(data: LIMSSampleCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    sample = LIMSSample(created_by=user.id, **data.model_dump())
    db.add(sample)
    db.commit()
    db.refresh(sample)
    return sample


# ── 检测委托 ──────────────────────────────────────────

@router.get("/test-requests", response_model=list[LIMSTestRequestResponse], summary="检测委托列表")
def list_test_requests(
    sample_id: Optional[int] = None,
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(LIMSTestRequest)
    if sample_id:
        query = query.filter(LIMSTestRequest.sample_id == sample_id)
    if status:
        query = query.filter(LIMSTestRequest.status == status)
    query = query.order_by(LIMSTestRequest.created_at.desc())
    offset = (page - 1) * page_size
    return query.offset(offset).limit(page_size).all()


@router.post("/test-requests", response_model=LIMSTestRequestResponse, status_code=201, summary="创建检测委托")
def create_test_request(data: LIMSTestRequestCreate, db: Session = Depends(get_db)):
    test_req = LIMSTestRequest(**data.model_dump())
    db.add(test_req)
    # Update sample status to in_testing
    sample = db.query(LIMSSample).filter(LIMSSample.id == data.sample_id).first()
    if sample and sample.status == LIMSSampleStatus.registered:
        sample.status = LIMSSampleStatus.in_testing
    db.commit()
    db.refresh(test_req)
    return test_req


@router.put("/test-requests/{request_id}", response_model=LIMSTestRequestResponse, summary="更新检测委托")
def update_test_request(request_id: int, status: Optional[str] = None, assigned_to: Optional[int] = None, db: Session = Depends(get_db)):
    test_req = db.query(LIMSTestRequest).filter(LIMSTestRequest.id == request_id).first()
    if not test_req:
        raise HTTPException(status_code=404, detail="Test request not found")
    if status is not None:
        test_req.status = status
    if assigned_to is not None:
        test_req.assigned_to = assigned_to
    if status == TestTaskStatus.completed.value:
        test_req.completed_date = datetime.now()
    db.commit()
    db.refresh(test_req)
    return test_req


# ── 检测方法 ──────────────────────────────────────────

@router.get("/methods", response_model=list[LIMSMethodResponse], summary="检测方法列表")
def list_methods(
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(LIMSMethod)
    if status:
        query = query.filter(LIMSMethod.status == status)
    query = query.order_by(LIMSMethod.created_at.desc())
    offset = (page - 1) * page_size
    return query.offset(offset).limit(page_size).all()


@router.post("/methods", response_model=LIMSMethodResponse, status_code=201, summary="创建检测方法")
def create_method(data: LIMSMethodCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    method = LIMSMethod(created_by=user.id, **data.model_dump())
    db.add(method)
    db.commit()
    db.refresh(method)
    return method


# ── 质量标准 ──────────────────────────────────────────

@router.get("/specifications", response_model=list[LIMSSpecificationResponse], summary="质量标准列表")
def list_specifications(
    is_active: Optional[bool] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(LIMSSpecification)
    if is_active is not None:
        query = query.filter(LIMSSpecification.is_active == is_active)
    query = query.order_by(LIMSSpecification.created_at.desc())
    offset = (page - 1) * page_size
    return query.offset(offset).limit(page_size).all()


@router.post("/specifications", response_model=LIMSSpecificationResponse, status_code=201, summary="创建质量标准")
def create_specification(data: LIMSSpecificationCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    spec = LIMSSpecification(created_by=user.id, **data.model_dump())
    db.add(spec)
    db.commit()
    db.refresh(spec)
    return spec


# ── 检测结果 ──────────────────────────────────────────

@router.get("/test-requests/{request_id}/results", response_model=list[LIMSResultResponse], summary="检测结果列表")
def list_results(request_id: int, db: Session = Depends(get_db)):
    test_req = db.query(LIMSTestRequest).filter(LIMSTestRequest.id == request_id).first()
    if not test_req:
        raise HTTPException(status_code=404, detail="Test request not found")
    return db.query(LIMSResult).filter(LIMSResult.test_request_id == request_id).order_by(LIMSResult.created_at).all()


@router.post("/test-requests/{request_id}/results", response_model=LIMSResultResponse, status_code=201, summary="录入检测结果")
def create_result(request_id: int, data: LIMSResultCreate, db: Session = Depends(get_db)):
    test_req = db.query(LIMSTestRequest).filter(LIMSTestRequest.id == request_id).first()
    if not test_req:
        raise HTTPException(status_code=404, detail="Test request not found")
    result = LIMSResult(test_request_id=request_id, **data.model_dump())
    db.add(result)
    db.commit()
    db.refresh(result)
    return result


# ── 稳定性研究 ──────────────────────────────────────────

@router.get("/stability", response_model=list[LIMSStabilityStudyResponse], summary="稳定性研究列表")
def list_stability_studies(
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(LIMSStabilityStudy)
    if status:
        query = query.filter(LIMSStabilityStudy.status == status)
    query = query.order_by(LIMSStabilityStudy.created_at.desc())
    offset = (page - 1) * page_size
    return query.offset(offset).limit(page_size).all()


@router.post("/stability", response_model=LIMSStabilityStudyResponse, status_code=201, summary="创建稳定性研究")
def create_stability_study(data: LIMSStabilityStudyCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    study = LIMSStabilityStudy(created_by=user.id, **data.model_dump())
    db.add(study)
    db.commit()
    db.refresh(study)
    return study


@router.get("/stability/{study_id}", response_model=LIMSStabilityStudyResponse, summary="稳定性研究详情")
def get_stability_study(study_id: int, db: Session = Depends(get_db)):
    study = db.query(LIMSStabilityStudy).filter(LIMSStabilityStudy.id == study_id).first()
    if not study:
        raise HTTPException(status_code=404, detail="Stability study not found")
    return study


# ── LIMS 仪表盘 ──────────────────────────────────────────

@router.get("/dashboard", response_model=LIMSDashboardResponse, summary="LIMS仪表盘")
def get_lims_dashboard(db: Session = Depends(get_db)):
    total_samples = db.query(func.count(LIMSSample.id)).scalar() or 0
    pending_tests = (
        db.query(func.count(LIMSTestRequest.id))
        .filter(LIMSTestRequest.status.in_([TestTaskStatus.pending.value, TestTaskStatus.in_progress.value]))
        .scalar() or 0
    )
    oos_count = db.query(func.count(LIMSResult.id)).filter(LIMSResult.is_oos == True).scalar() or 0
    today = date.today()
    completed_today = (
        db.query(func.count(LIMSTestRequest.id))
        .filter(
            LIMSTestRequest.status == TestTaskStatus.completed.value,
            func.date(LIMSTestRequest.completed_date) == today,
        )
        .scalar() or 0
    )
    return LIMSDashboardResponse(
        total_samples=total_samples,
        pending_tests=pending_tests,
        oos_count=oos_count,
        completed_today=completed_today,
    )
