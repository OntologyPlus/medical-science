from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.pharmacovigilance import (
    ICSRCaseCreate, ICSRCaseUpdate, ICSRCaseResponse, ICSRCaseListResponse,
    ICSREventCreate, ICSREventResponse,
    MedDRASearchResult,
    SafetySignalCreate, SafetySignalResponse,
    SignalAssessmentCreate, SignalAssessmentResponse,
    PeriodicSafetyReportCreate, PeriodicSafetyReportResponse,
    SafetySubmissionCreate, SafetySubmissionResponse,
    PVDashboardResponse,
)
from app.services.pharmacovigilance_service import pv_service
from app.models.user import User
from app.models.pharmacovigilance import PeriodicSafetyReport
from app.dependencies.rbac import (
    require_permission,
    require_icsr_write,
    require_study_exists,
    assert_owner_or_privileged,
)

router = APIRouter(
    prefix="/api/pv",
    tags=["Pharmacovigilance"],
    dependencies=[Depends(require_permission("safety:read"))],
)


# ── ICSR ──────────────────────────────────────────

@router.get("/icsr", response_model=list[ICSRCaseListResponse], summary="ICSR列表")
def list_icsr(
    study_id: Optional[int] = None,
    status: Optional[str] = None,
    seriousness: Optional[str] = None,
    is_susar: Optional[bool] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None, min_length=1, max_length=100),
    db: Session = Depends(get_db),
):
    results, _total = pv_service.list_icsr(db, study_id=study_id, status=status, seriousness=seriousness,
                                           is_susar=is_susar, page=page, page_size=page_size, search=search)
    return [ICSRCaseListResponse(**r) for r in results]


@router.get("/icsr/{case_id}", response_model=ICSRCaseResponse, summary="ICSR详情")
def get_icsr(case_id: int, db: Session = Depends(get_db)):
    result = pv_service.get_icsr(db, case_id)
    if not result:
        raise HTTPException(status_code=404, detail="ICSR case not found")
    return ICSRCaseResponse(**result)


@router.post("/icsr", response_model=ICSRCaseResponse, status_code=201, summary="创建ICSR")
def create_icsr(data: ICSRCaseCreate, db: Session = Depends(get_db), user: User = Depends(require_permission("safety:write"))):
    result = pv_service.create_icsr(db, data.model_dump(), user_id=user.id)
    return ICSRCaseResponse(**result)


@router.put("/icsr/{case_id}", response_model=ICSRCaseResponse, summary="更新ICSR")
def update_icsr(
    case_id: int,
    data: ICSRCaseUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("safety:write")),
    _case=Depends(require_icsr_write),
):
    result = pv_service.update_icsr(db, case_id, data.model_dump(exclude_unset=True), user_id=user.id)
    if not result:
        raise HTTPException(status_code=404, detail="ICSR case not found")
    return ICSRCaseResponse(**result)


@router.post("/icsr/{case_id}/events/{event_id}/encode", summary="按 MedDRA 代码回填事件编码")
def encode_icsr_event(
    case_id: int,
    event_id: int,
    code: str = Query(..., min_length=1),
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("safety:write")),
    _case=Depends(require_icsr_write),
):
    result = pv_service.encode_event_from_dictionary(db, event_id, code=code, user_id=user.id)
    if not result:
        raise HTTPException(status_code=404, detail="事件或 MedDRA 代码不存在")
    return result


@router.post("/icsr/{case_id}/events/{event_id}/verify-coding", summary="双人复核 MedDRA 编码")
def verify_icsr_event_coding(
    case_id: int,
    event_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("safety:approve")),
):
    try:
        result = pv_service.verify_event_coding(db, event_id, user_id=user.id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not result:
        raise HTTPException(status_code=404, detail="事件不存在")
    return result


# ── MedDRA 搜索 ──────────────────────────────────────────

@router.get("/meddra/search", response_model=list[MedDRASearchResult], summary="MedDRA术语搜索")
def search_meddra(
    q: str = Query(..., min_length=1, max_length=200),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    version: Optional[str] = Query(None),
):
    return pv_service.search_meddra(db, q, limit=limit, version=version)


# ── 安全信号 ──────────────────────────────────────────

@router.get("/signals", response_model=list[SafetySignalResponse], summary="安全信号列表")
def list_signals(
    status: Optional[str] = None,
    priority: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    results, _total = pv_service.list_signals(db, status=status, priority=priority, page=page, page_size=page_size)
    return [SafetySignalResponse(**r) for r in results]


@router.get("/signals/{signal_id}", response_model=SafetySignalResponse, summary="信号详情")
def get_signal(signal_id: int, db: Session = Depends(get_db)):
    result = pv_service.get_signal(db, signal_id)
    if not result:
        raise HTTPException(status_code=404, detail="Signal not found")
    return SafetySignalResponse(**result)


@router.post("/signals", response_model=SafetySignalResponse, status_code=201, summary="创建信号")
def create_signal(data: SafetySignalCreate, db: Session = Depends(get_db), user: User = Depends(require_permission("safety:write"))):
    result = pv_service.create_signal(db, data.model_dump(), user_id=user.id)
    return SafetySignalResponse(**result)


@router.post("/signals/{signal_id}/assessments", response_model=SignalAssessmentResponse, status_code=201, summary="添加信号评估")
def add_signal_assessment(signal_id: int, data: SignalAssessmentCreate, db: Session = Depends(get_db), user: User = Depends(require_permission("safety:write"))):
    result = pv_service.add_assessment(db, signal_id, data.model_dump(), user_id=user.id)
    if not result:
        raise HTTPException(status_code=404, detail="Signal not found")
    return SignalAssessmentResponse(**result)


# ── 信号检测 ──────────────────────────────────────────

@router.post("/detect-signals", summary="运行信号检测（基于药物暴露，不使用试验分组）")
def detect_signals_global(
    study_id: Optional[int] = Query(None),
    persist: bool = Query(True),
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("safety:write")),
):
    return pv_service.detect_signals(db, study_id=study_id, persist=persist)


@router.post("/studies/{study_id}/detect-signals", summary="运行信号检测")
def detect_signals(
    study_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("safety:write")),
    _study=Depends(require_study_exists),
):
    return pv_service.detect_signals(db, study_id=study_id, persist=True)


# ── 定期安全性报告 ──────────────────────────────────────────

@router.get("/reports", response_model=list[PeriodicSafetyReportResponse], summary="定期报告列表")
def list_reports(
    study_id: Optional[int] = None,
    report_type: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    results, _total = pv_service.list_reports(db, study_id=study_id, report_type=report_type, page=page, page_size=page_size)
    return [PeriodicSafetyReportResponse(**r) for r in results]


@router.get("/reports/{report_id}", response_model=PeriodicSafetyReportResponse, summary="报告详情")
def get_report(report_id: int, db: Session = Depends(get_db)):
    result = pv_service.get_report(db, report_id)
    if not result:
        raise HTTPException(status_code=404, detail="Report not found")
    return PeriodicSafetyReportResponse(**result)


@router.post("/reports", response_model=PeriodicSafetyReportResponse, status_code=201, summary="创建报告")
def create_report(data: PeriodicSafetyReportCreate, db: Session = Depends(get_db), user: User = Depends(require_permission("safety:write"))):
    result = pv_service.create_report(db, data.model_dump(), user_id=user.id)
    return PeriodicSafetyReportResponse(**result)


@router.put("/reports/{report_id}", response_model=PeriodicSafetyReportResponse, summary="更新报告")
def update_report(
    report_id: int,
    data: PeriodicSafetyReportCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("safety:write")),
):
    report = db.query(PeriodicSafetyReport).filter(PeriodicSafetyReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    assert_owner_or_privileged(user, report.created_by, entity="安全性报告")
    result = pv_service.update_report(db, report_id, data.model_dump(exclude_unset=True), user_id=user.id)
    if not result:
        raise HTTPException(status_code=404, detail="Report not found")
    return PeriodicSafetyReportResponse(**result)


# ── 监管提交 ──────────────────────────────────────────

@router.get("/submissions", response_model=list[SafetySubmissionResponse], summary="提交记录列表")
def list_submissions(
    case_id: Optional[int] = None,
    authority: Optional[str] = None,
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    results, _total = pv_service.list_submissions(db, case_id=case_id, authority=authority, status=status,
                                                  page=page, page_size=page_size)
    return [SafetySubmissionResponse(**r) for r in results]


@router.post("/submissions", response_model=SafetySubmissionResponse, status_code=201, summary="创建提交")
def create_submission(data: SafetySubmissionCreate, db: Session = Depends(get_db), user: User = Depends(require_permission("safety:write"))):
    result = pv_service.create_submission(db, data.model_dump(), user_id=user.id)
    return SafetySubmissionResponse(**result)


@router.get("/icsr/{case_id}/e2b-xml", summary="生成 E2B(R2) XML")
def generate_e2b_xml(case_id: int, db: Session = Depends(get_db)):
    xml_content = pv_service.generate_e2b_xml(db, case_id)
    if not xml_content:
        raise HTTPException(status_code=404, detail="ICSR case not found")
    return Response(content=xml_content, media_type="application/xml")


@router.get("/icsr/{case_id}/e2b-xml/validate", summary="校验 E2B(R2) 强制段")
def validate_e2b_xml(case_id: int, db: Session = Depends(get_db)):
    result = pv_service.validate_e2b_xml(db, case_id)
    if not result:
        raise HTTPException(status_code=404, detail="ICSR case not found")
    return result


@router.get("/clocks", summary="加急报告时钟（逾期/临期）")
def list_reporting_clocks(study_id: Optional[int] = None, db: Session = Depends(get_db)):
    return pv_service.list_reporting_clocks(db, study_id=study_id)


@router.post("/exposures", status_code=201, summary="登记受试者药物暴露")
def create_exposure(data: dict, db: Session = Depends(get_db), user: User = Depends(require_permission("safety:write"))):
    if not data.get("subject_id") or not data.get("drug_name"):
        raise HTTPException(status_code=400, detail="subject_id 和 drug_name 必填")
    return pv_service.create_exposure(db, data, user_id=user.id)


@router.get("/exposures", summary="药物暴露列表")
def list_exposures(study_id: Optional[int] = None, subject_id: Optional[int] = None, db: Session = Depends(get_db)):
    return pv_service.list_exposures(db, study_id=study_id, subject_id=subject_id)


# ── PV 仪表盘 ──────────────────────────────────────────

@router.get("/dashboard", response_model=PVDashboardResponse, summary="药物警戒仪表盘")
def get_pv_dashboard(
    study_id: Optional[int] = None,
    db: Session = Depends(get_db),
):
    return pv_service.get_dashboard(db, study_id=study_id)
