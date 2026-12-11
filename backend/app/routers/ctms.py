from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.ctms import (
    SiteCreate, SiteUpdate, SiteResponse, SiteListResponse,
    SiteContactCreate, SiteContactResponse,
    MonitoringVisitCreate, MonitoringVisitUpdate, MonitoringVisitResponse,
    VisitFindingCreate, VisitFindingResponse,
    SiteContractCreate, SiteContractResponse,
    RiskIndicatorCreate, RiskIndicatorResponse,
    RiskAssessmentCreate, RiskAssessmentResponse,
    CTMSDashboardResponse,
)
from app.services.ctms_service import ctms_service
from app.models.user import User
from app.routers.auth import _get_current_user

router = APIRouter(prefix="/api/ctms", tags=["CTMS"])


# ── 研究中心 ──────────────────────────────────────────

@router.get("/studies/{study_id}/sites", response_model=list[SiteListResponse], summary="中心列表")
def list_sites(
    study_id: int,
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    results, _total = ctms_service.list_sites(db, study_id=study_id, status=status, page=page, page_size=page_size)
    return [SiteListResponse(**r) for r in results]


@router.get("/sites/{site_id}", response_model=SiteResponse, summary="中心详情")
def get_site(site_id: int, db: Session = Depends(get_db)):
    result = ctms_service.get_site(db, site_id)
    if not result:
        raise HTTPException(status_code=404, detail="Site not found")
    return SiteResponse(**result)


@router.post("/studies/{study_id}/sites", response_model=SiteResponse, status_code=201, summary="创建中心")
def create_site(study_id: int, data: SiteCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    data_dict = data.model_dump()
    data_dict["study_id"] = study_id
    result = ctms_service.create_site(db, data_dict, user_id=user.id)
    return SiteResponse(**result)


@router.put("/sites/{site_id}", response_model=SiteResponse, summary="更新中心")
def update_site(site_id: int, data: SiteUpdate, db: Session = Depends(get_db)):
    result = ctms_service.update_site(db, site_id, data.model_dump(exclude_unset=True))
    if not result:
        raise HTTPException(status_code=404, detail="Site not found")
    return SiteResponse(**result)


@router.get("/sites/{site_id}/enrollment", summary="中心入组数据")
def get_site_enrollment(site_id: int, db: Session = Depends(get_db)):
    return ctms_service.get_site_enrollment(db, site_id)


# ── 中心联系人 ──────────────────────────────────────────

@router.post("/sites/{site_id}/contacts", response_model=SiteContactResponse, status_code=201, summary="添加联系人")
def add_contact(site_id: int, data: SiteContactCreate, db: Session = Depends(get_db)):
    result = ctms_service.add_contact(db, site_id, data.model_dump())
    if not result:
        raise HTTPException(status_code=404, detail="Site not found")
    return SiteContactResponse(**result)


@router.put("/contacts/{contact_id}", response_model=SiteContactResponse, summary="更新联系人")
def update_contact(contact_id: int, data: SiteContactCreate, db: Session = Depends(get_db)):
    result = ctms_service.update_contact(db, contact_id, data.model_dump())
    if not result:
        raise HTTPException(status_code=404, detail="Contact not found")
    return SiteContactResponse(**result)


@router.delete("/contacts/{contact_id}", summary="删除联系人")
def delete_contact(contact_id: int, db: Session = Depends(get_db)):
    ctms_service.delete_contact(db, contact_id)
    return {"message": "Contact deleted"}


# ── 监查访视 ──────────────────────────────────────────

@router.get("/studies/{study_id}/visits", response_model=list[MonitoringVisitResponse], summary="监查访视列表")
def list_visits(
    study_id: int,
    site_id: Optional[int] = None,
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    results, _total = ctms_service.list_visits(db, study_id=study_id, site_id=site_id, status=status, page=page, page_size=page_size)
    return [VisitListResponse(**r) for r in results]


@router.get("/visits/{visit_id}", response_model=MonitoringVisitResponse, summary="访视详情")
def get_visit(visit_id: int, db: Session = Depends(get_db)):
    result = ctms_service.get_visit(db, visit_id)
    if not result:
        raise HTTPException(status_code=404, detail="Visit not found")
    return MonitoringVisitResponse(**result)


@router.post("/studies/{study_id}/visits", response_model=MonitoringVisitResponse, status_code=201, summary="创建访视")
def create_visit(study_id: int, data: MonitoringVisitCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    data_dict = data.model_dump()
    data_dict["study_id"] = study_id
    result = ctms_service.create_visit(db, data_dict, user_id=user.id)
    return MonitoringVisitResponse(**result)


@router.put("/visits/{visit_id}", response_model=MonitoringVisitResponse, summary="更新访视")
def update_visit(visit_id: int, data: MonitoringVisitUpdate, db: Session = Depends(get_db)):
    result = ctms_service.update_visit(db, visit_id, data.model_dump(exclude_unset=True))
    if not result:
        raise HTTPException(status_code=404, detail="Visit not found")
    return MonitoringVisitResponse(**result)


# ── 访视发现 ──────────────────────────────────────────

@router.post("/visits/{visit_id}/findings", response_model=VisitFindingResponse, status_code=201, summary="添加访视发现")
def add_finding(visit_id: int, data: VisitFindingCreate, db: Session = Depends(get_db)):
    result = ctms_service.add_finding(db, visit_id, data.model_dump())
    if not result:
        raise HTTPException(status_code=404, detail="Visit not found")
    return VisitFindingResponse(**result)


@router.put("/findings/{finding_id}", response_model=VisitFindingResponse, summary="更新访视发现")
def update_finding(finding_id: int, data: VisitFindingCreate, db: Session = Depends(get_db)):
    result = ctms_service.update_finding(db, finding_id, data.model_dump())
    if not result:
        raise HTTPException(status_code=404, detail="Finding not found")
    return VisitFindingResponse(**result)


# ── 合同与预算 ──────────────────────────────────────────

@router.get("/sites/{site_id}/contracts", response_model=list[SiteContractResponse], summary="中心合同列表")
def list_contracts(site_id: int, db: Session = Depends(get_db)):
    results = ctms_service.list_contracts(db, site_id)
    return [SiteContractResponse(**r) for r in results]


@router.post("/sites/{site_id}/contracts", response_model=SiteContractResponse, status_code=201, summary="创建合同")
def create_contract(site_id: int, data: SiteContractCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    data_dict = data.model_dump()
    data_dict["site_id"] = site_id
    result = ctms_service.create_contract(db, data_dict, user_id=user.id)
    return SiteContractResponse(**result)


# ── 风险管理 ──────────────────────────────────────────

@router.get("/studies/{study_id}/risk-indicators", response_model=list[RiskIndicatorResponse], summary="风险指标列表")
def list_risk_indicators(study_id: int, db: Session = Depends(get_db)):
    results = ctms_service.list_indicators(db, study_id)
    return [RiskIndicatorResponse(**r) for r in results]


@router.post("/studies/{study_id}/risk-indicators", response_model=RiskIndicatorResponse, status_code=201, summary="创建风险指标")
def create_risk_indicator(study_id: int, data: RiskIndicatorCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    data_dict = data.model_dump()
    data_dict["study_id"] = study_id
    result = ctms_service.create_indicator(db, data_dict, user_id=user.id)
    return RiskIndicatorResponse(**result)


@router.post("/risk-indicators/{indicator_id}/assessments", response_model=RiskAssessmentResponse, status_code=201, summary="创建风险评估")
def create_risk_assessment(indicator_id: int, data: RiskAssessmentCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    data_dict = data.model_dump()
    data_dict["indicator_id"] = indicator_id
    result = ctms_service.create_assessment(db, data_dict, user_id=user.id)
    return RiskAssessmentResponse(**result)


@router.get("/risk-indicators/{indicator_id}/assessments", response_model=list[RiskAssessmentResponse], summary="风险评估列表")
def list_risk_assessments(indicator_id: int, db: Session = Depends(get_db)):
    results = ctms_service.list_assessments(db, indicator_id)
    return [RiskAssessmentResponse(**r) for r in results]


# ── CTMS 仪表盘 ──────────────────────────────────────────

@router.get("/studies/{study_id}/dashboard", response_model=CTMSDashboardResponse, summary="CTMS仪表盘")
def get_ctms_dashboard(study_id: int, db: Session = Depends(get_db)):
    return ctms_service.get_dashboard(db, study_id)
