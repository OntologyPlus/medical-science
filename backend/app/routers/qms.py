from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.qms import (
    CAPACreate, CAPAUpdate, CAPAResponse, CAPAListResponse,
    DeviationCreate, DeviationUpdate, DeviationResponse,
    ChangeControlCreate, ChangeControlUpdate, ChangeControlResponse,
    OOSInvestigationCreate, OOSInvestigationUpdate, OOSInvestigationResponse,
    SOPDocumentCreate, SOPDocumentUpdate, SOPDocumentResponse,
    QMSDashboardResponse,
)
from app.services.qms_service import qms_service
from app.models.user import User
from app.routers.auth import _get_current_user

router = APIRouter(prefix="/api/qms", tags=["QMS"])


# ── CAPA ──────────────────────────────────────────

@router.get("/capas", response_model=list[CAPAListResponse], summary="CAPA列表")
def list_capas(
    status: Optional[str] = None,
    source: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    results, total = qms_service.list_capas(db, status=status, source=source, page=page, page_size=page_size)
    return [CAPAListResponse(**r) for r in results]


@router.get("/capas/{capa_id}", response_model=CAPAResponse, summary="CAPA详情")
def get_capa(capa_id: int, db: Session = Depends(get_db)):
    result = qms_service.get_capa(db, capa_id)
    if not result:
        raise HTTPException(status_code=404, detail="CAPA not found")
    return CAPAResponse(**result)


@router.post("/capas", response_model=CAPAResponse, status_code=201, summary="创建CAPA")
def create_capa(data: CAPACreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    result = qms_service.create_capa(db, data.model_dump(), user_id=user.id)
    return CAPAResponse(
        id=result.id,
        capa_number=result.capa_number,
        title=result.title,
        description=result.description,
        source=result.source.value if result.source else None,
        source_reference=result.source_reference,
        is_corrective=result.is_corrective,
        is_preventive=result.is_preventive,
        status=result.status.value if result.status else None,
        root_cause=result.root_cause,
        root_cause_method=result.root_cause_method,
        corrective_action=result.corrective_action,
        preventive_action=result.preventive_action,
        deviation_id=result.deviation_id,
        responsible_person=result.responsible_person,
        assignee_id=result.assignee_id,
        due_date=result.due_date,
        implementation_date=result.implementation_date,
        verification_date=result.verification_date,
        closure_date=result.closure_date,
        verification_method=result.verification_method,
        verification_result=result.verification_result,
        effectiveness_check=result.effectiveness_check,
        notes=result.notes,
        created_by=result.created_by,
        created_at=result.created_at,
        updated_at=result.updated_at,
    )


@router.put("/capas/{capa_id}", response_model=CAPAResponse, summary="更新CAPA")
def update_capa(capa_id: int, data: CAPAUpdate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    result = qms_service.update_capa(db, capa_id, data.model_dump(exclude_unset=True), user_id=user.id)
    if not result:
        raise HTTPException(status_code=404, detail="CAPA not found")
    return CAPAResponse(
        id=result.id,
        capa_number=result.capa_number,
        title=result.title,
        description=result.description,
        source=result.source.value if result.source else None,
        source_reference=result.source_reference,
        is_corrective=result.is_corrective,
        is_preventive=result.is_preventive,
        status=result.status.value if result.status else None,
        root_cause=result.root_cause,
        root_cause_method=result.root_cause_method,
        corrective_action=result.corrective_action,
        preventive_action=result.preventive_action,
        deviation_id=result.deviation_id,
        responsible_person=result.responsible_person,
        assignee_id=result.assignee_id,
        due_date=result.due_date,
        implementation_date=result.implementation_date,
        verification_date=result.verification_date,
        closure_date=result.closure_date,
        verification_method=result.verification_method,
        verification_result=result.verification_result,
        effectiveness_check=result.effectiveness_check,
        notes=result.notes,
        created_by=result.created_by,
        created_at=result.created_at,
        updated_at=result.updated_at,
    )


# ── 偏差 ──────────────────────────────────────────

@router.get("/deviations", response_model=list[DeviationResponse], summary="偏差列表")
def list_deviations(
    status: Optional[str] = None,
    deviation_class: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    results, total = qms_service.list_deviations(db, status=status, deviation_class=deviation_class, page=page, page_size=page_size)
    return [DeviationResponse(**r) for r in results]


@router.get("/deviations/{deviation_id}", response_model=DeviationResponse, summary="偏差详情")
def get_deviation(deviation_id: int, db: Session = Depends(get_db)):
    result = qms_service.get_deviation(db, deviation_id)
    if not result:
        raise HTTPException(status_code=404, detail="Deviation not found")
    return DeviationResponse(**result)


@router.post("/deviations", response_model=DeviationResponse, status_code=201, summary="创建偏差")
def create_deviation(data: DeviationCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    result = qms_service.create_deviation(db, data.model_dump(), user_id=user.id)
    return DeviationResponse(
        id=result.id,
        deviation_number=result.deviation_number,
        title=result.title,
        description=result.description,
        deviation_class=result.deviation_class.value if result.deviation_class else None,
        deviation_type=result.deviation_type,
        status=result.status.value if result.status else None,
        discovery_date=result.discovery_date,
        discovery_location=result.discovery_location,
        impact_assessment=result.impact_assessment,
        impact_on_product=result.impact_on_product,
        impact_on_patient=result.impact_on_patient,
        investigation_summary=result.investigation_summary,
        root_cause=result.root_cause,
        capa_id=result.capa_id,
        responsible_person=result.responsible_person,
        due_date=result.due_date,
        closure_date=result.closure_date,
        notes=result.notes,
        created_by=result.created_by,
        created_at=result.created_at,
        updated_at=result.updated_at,
    )


@router.put("/deviations/{deviation_id}", response_model=DeviationResponse, summary="更新偏差")
def update_deviation(deviation_id: int, data: DeviationUpdate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    result = qms_service.update_deviation(db, deviation_id, data.model_dump(exclude_unset=True), user_id=user.id)
    if not result:
        raise HTTPException(status_code=404, detail="Deviation not found")
    return DeviationResponse(
        id=result.id,
        deviation_number=result.deviation_number,
        title=result.title,
        description=result.description,
        deviation_class=result.deviation_class.value if result.deviation_class else None,
        deviation_type=result.deviation_type,
        status=result.status.value if result.status else None,
        discovery_date=result.discovery_date,
        discovery_location=result.discovery_location,
        impact_assessment=result.impact_assessment,
        impact_on_product=result.impact_on_product,
        impact_on_patient=result.impact_on_patient,
        investigation_summary=result.investigation_summary,
        root_cause=result.root_cause,
        capa_id=result.capa_id,
        responsible_person=result.responsible_person,
        due_date=result.due_date,
        closure_date=result.closure_date,
        notes=result.notes,
        created_by=result.created_by,
        created_at=result.created_at,
        updated_at=result.updated_at,
    )


# ── 变更控制 ──────────────────────────────────────────

@router.get("/changes", response_model=list[ChangeControlResponse], summary="变更控制列表")
def list_changes(
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    results, total = qms_service.list_changes(db, status=status, page=page, page_size=page_size)
    return [ChangeControlResponse(**r) for r in results]


@router.get("/changes/{change_id}", response_model=ChangeControlResponse, summary="变更控制详情")
def get_change(change_id: int, db: Session = Depends(get_db)):
    result = qms_service.get_change(db, change_id)
    if not result:
        raise HTTPException(status_code=404, detail="Change control not found")
    return ChangeControlResponse(**result)


@router.post("/changes", response_model=ChangeControlResponse, status_code=201, summary="创建变更控制")
def create_change(data: ChangeControlCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    result = qms_service.create_change(db, data.model_dump(), user_id=user.id)
    return ChangeControlResponse(
        id=result.id,
        change_number=result.change_number,
        title=result.title,
        description=result.description,
        change_type=result.change_type,
        status=result.status.value if result.status else None,
        impact=result.impact.value if result.impact else None,
        impact_assessment=result.impact_assessment,
        affected_documents=result.affected_documents,
        affected_systems=result.affected_systems,
        proposed_by=result.proposed_by,
        reviewed_by=result.reviewed_by,
        approved_by=result.approved_by,
        proposed_date=result.proposed_date,
        approval_date=result.approval_date,
        implementation_date=result.implementation_date,
        closure_date=result.closure_date,
        implementation_plan=result.implementation_plan,
        implementation_result=result.implementation_result,
        capa_required=result.capa_required,
        capa_id=result.capa_id,
        notes=result.notes,
        created_by=result.created_by,
        created_at=result.created_at,
        updated_at=result.updated_at,
    )


@router.put("/changes/{change_id}", response_model=ChangeControlResponse, summary="更新变更控制")
def update_change(change_id: int, data: ChangeControlUpdate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    result = qms_service.update_change(db, change_id, data.model_dump(exclude_unset=True), user_id=user.id)
    if not result:
        raise HTTPException(status_code=404, detail="Change control not found")
    return ChangeControlResponse(
        id=result.id,
        change_number=result.change_number,
        title=result.title,
        description=result.description,
        change_type=result.change_type,
        status=result.status.value if result.status else None,
        impact=result.impact.value if result.impact else None,
        impact_assessment=result.impact_assessment,
        affected_documents=result.affected_documents,
        affected_systems=result.affected_systems,
        proposed_by=result.proposed_by,
        reviewed_by=result.reviewed_by,
        approved_by=result.approved_by,
        proposed_date=result.proposed_date,
        approval_date=result.approval_date,
        implementation_date=result.implementation_date,
        closure_date=result.closure_date,
        implementation_plan=result.implementation_plan,
        implementation_result=result.implementation_result,
        capa_required=result.capa_required,
        capa_id=result.capa_id,
        notes=result.notes,
        created_by=result.created_by,
        created_at=result.created_at,
        updated_at=result.updated_at,
    )


# ── OOS/OOT ──────────────────────────────────────────

@router.get("/oos", response_model=list[OOSInvestigationResponse], summary="OOS调查列表")
def list_oos(
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    results, total = qms_service.list_oos(db, status=status, page=page, page_size=page_size)
    return [OOSInvestigationResponse(**r) for r in results]


@router.post("/oos", response_model=OOSInvestigationResponse, status_code=201, summary="创建OOS调查")
def create_oos(data: OOSInvestigationCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    result = qms_service.create_oos(db, data.model_dump(), user_id=user.id)
    return OOSInvestigationResponse(
        id=result.id,
        oos_number=result.oos_number,
        title=result.title,
        investigation_type=result.investigation_type,
        product_name=result.product_name,
        batch_number=result.batch_number,
        test_name=result.test_name,
        specification=result.specification,
        result_value=result.result_value,
        limit_value=result.limit_value,
        unit=result.unit,
        phase_i_findings=result.phase_i_findings,
        phase_i_conclusion=result.phase_i_conclusion,
        phase_ii_findings=result.phase_ii_findings,
        phase_ii_conclusion=result.phase_ii_conclusion,
        root_cause=result.root_cause,
        is_confirmed_oos=result.is_confirmed_oos,
        conclusion=result.conclusion,
        capa_required=result.capa_required,
        capa_id=result.capa_id,
        status=result.status,
        responsible_person=result.responsible_person,
        due_date=result.due_date,
        closure_date=result.closure_date,
        notes=result.notes,
        created_by=result.created_by,
        created_at=result.created_at,
        updated_at=result.updated_at,
    )


@router.put("/oos/{oos_id}", response_model=OOSInvestigationResponse, summary="更新OOS调查")
def update_oos(oos_id: int, data: OOSInvestigationUpdate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    result = qms_service.update_oos(db, oos_id, data.model_dump(exclude_unset=True), user_id=user.id)
    if not result:
        raise HTTPException(status_code=404, detail="OOS investigation not found")
    return OOSInvestigationResponse(
        id=result.id,
        oos_number=result.oos_number,
        title=result.title,
        investigation_type=result.investigation_type,
        product_name=result.product_name,
        batch_number=result.batch_number,
        test_name=result.test_name,
        specification=result.specification,
        result_value=result.result_value,
        limit_value=result.limit_value,
        unit=result.unit,
        phase_i_findings=result.phase_i_findings,
        phase_i_conclusion=result.phase_i_conclusion,
        phase_ii_findings=result.phase_ii_findings,
        phase_ii_conclusion=result.phase_ii_conclusion,
        root_cause=result.root_cause,
        is_confirmed_oos=result.is_confirmed_oos,
        conclusion=result.conclusion,
        capa_required=result.capa_required,
        capa_id=result.capa_id,
        status=result.status,
        responsible_person=result.responsible_person,
        due_date=result.due_date,
        closure_date=result.closure_date,
        notes=result.notes,
        created_by=result.created_by,
        created_at=result.created_at,
        updated_at=result.updated_at,
    )


# ── SOP ──────────────────────────────────────────

@router.get("/sops", response_model=list[SOPDocumentResponse], summary="SOP文档列表")
def list_sops(
    status: Optional[str] = None,
    category: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    results, total = qms_service.list_sops(db, status=status, category=category, page=page, page_size=page_size)
    return [SOPDocumentResponse(**r) for r in results]


@router.get("/sops/{sop_id}", response_model=SOPDocumentResponse, summary="SOP文档详情")
def get_sop(sop_id: int, db: Session = Depends(get_db)):
    result = qms_service.get_sop(db, sop_id)
    if not result:
        raise HTTPException(status_code=404, detail="SOP document not found")
    return SOPDocumentResponse(**result)


@router.post("/sops", response_model=SOPDocumentResponse, status_code=201, summary="创建SOP文档")
def create_sop(data: SOPDocumentCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    result = qms_service.create_sop(db, data.model_dump(), user_id=user.id)
    return SOPDocumentResponse(
        id=result.id,
        sop_number=result.sop_number,
        title=result.title,
        category=result.category,
        version=result.version,
        status=result.status.value if result.status else None,
        content=result.content,
        document_path=result.document_path,
        author=result.author,
        reviewer=result.reviewer,
        approver=result.approver,
        effective_date=result.effective_date,
        review_date=result.review_date,
        retirement_date=result.retirement_date,
        training_required=result.training_required,
        training_deadline_days=result.training_deadline_days,
        notes=result.notes,
        created_by=result.created_by,
        created_at=result.created_at,
        updated_at=result.updated_at,
    )


@router.put("/sops/{sop_id}", response_model=SOPDocumentResponse, summary="更新SOP文档")
def update_sop(sop_id: int, data: SOPDocumentUpdate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    result = qms_service.update_sop(db, sop_id, data.model_dump(exclude_unset=True), user_id=user.id)
    if not result:
        raise HTTPException(status_code=404, detail="SOP document not found")
    return SOPDocumentResponse(
        id=result.id,
        sop_number=result.sop_number,
        title=result.title,
        category=result.category,
        version=result.version,
        status=result.status.value if result.status else None,
        content=result.content,
        document_path=result.document_path,
        author=result.author,
        reviewer=result.reviewer,
        approver=result.approver,
        effective_date=result.effective_date,
        review_date=result.review_date,
        retirement_date=result.retirement_date,
        training_required=result.training_required,
        training_deadline_days=result.training_deadline_days,
        notes=result.notes,
        created_by=result.created_by,
        created_at=result.created_at,
        updated_at=result.updated_at,
    )


# ── QMS 仪表盘 ──────────────────────────────────────────

@router.get("/dashboard", response_model=QMSDashboardResponse, summary="QMS仪表盘")
def get_qms_dashboard(db: Session = Depends(get_db)):
    return qms_service.get_dashboard(db)
