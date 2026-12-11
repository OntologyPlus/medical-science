import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.competitor import (
    DrugCreate,
    DrugResponse,
    DrugListResponse,
    TrialCreate,
    TrialResponse,
    TrialListResponse,
    MilestoneCreate,
    MilestoneResponse,
    RegulatoryInfoCreate,
    RegulatoryInfoResponse,
    CompetitiveAnalysisResponse,
    MonthlyReportRequest,
    MonthlyReportResponse,
    SyncResponse,
    BatchSyncRequest,
)
from app.services.competitor_service import competitor_service
from app.services.competitor_report import generate_target_report
from app.models.competitor import Drug
from app.models.user import User
from app.routers.auth import _get_current_user

router = APIRouter(prefix="/api/competitor", tags=["competitor"])

logger = logging.getLogger(__name__)


# ====================================================================
# Drug endpoints
# ====================================================================

@router.get("/drugs", response_model=DrugListResponse, summary="药物列表")
def list_drugs(
    target: Optional[str] = Query(None, description="靶点筛选"),
    phase: Optional[str] = Query(None, description="研发阶段筛选"),
    disease_area: Optional[str] = Query(None, description="疾病领域筛选"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    db: Session = Depends(get_db),
):
    """获取药物列表（支持筛选和分页）"""
    drugs, total = competitor_service.list_drugs(
        db, target=target, phase=phase, disease_area=disease_area,
        page=page, page_size=page_size,
    )

    items = []
    for drug in drugs:
        trial_count = len(drug.clinical_trials) if drug.clinical_trials else 0
        milestone_count = len(drug.milestones) if drug.milestones else 0
        items.append(DrugResponse(
            id=drug.id,
            name=drug.name,
            name_en=drug.name_en,
            target=drug.target,
            manufacturer=drug.manufacturer,
            phase=drug.phase.value if drug.phase else None,
            indications=drug.indications,
            approval_dates=drug.approval_dates,
            description=drug.description,
            trial_count=trial_count,
            milestone_count=milestone_count,
            created_at=drug.created_at,
            updated_at=drug.updated_at,
        ))

    return DrugListResponse(items=items, total=total)


@router.post("/import-virtual-commercial", summary="虚拟导入药智/魔方结构数据")
def import_virtual_commercial(
    source: str = Query("yaozhi", description="yaozhi | mofang"),
    db: Session = Depends(get_db),
    user: User = Depends(_get_current_user),
):
    from app.services.virtual_sources import VIRTUAL_COMMERCIAL_NOTICE, commercial_catalog
    created = 0
    skipped = 0
    for item in commercial_catalog(source):
        exists = db.query(Drug).filter(Drug.name == item["name"]).first()
        if exists:
            skipped += 1
            continue
        competitor_service.add_drug(db, item)
        created += 1
    return {
        "virtual": True,
        "source": source,
        "notice": VIRTUAL_COMMERCIAL_NOTICE,
        "created": created,
        "skipped": skipped,
    }


@router.post("/drugs", response_model=DrugResponse, status_code=201, summary="新增药物")
def add_drug(
    data: DrugCreate,
    db: Session = Depends(get_db), user: User = Depends(_get_current_user),
):
    """新增竞品药物"""
    user_id = user.id
    try:
        drug = competitor_service.add_drug(db, data.model_dump())
        return DrugResponse(
            id=drug.id,
            name=drug.name,
            name_en=drug.name_en,
            target=drug.target,
            manufacturer=drug.manufacturer,
            phase=drug.phase.value if drug.phase else None,
            indications=drug.indications,
            approval_dates=drug.approval_dates,
            description=drug.description,
            trial_count=0,
            milestone_count=0,
            created_at=drug.created_at,
            updated_at=drug.updated_at,
        )
    except Exception as e:
        logger.error(f"Failed to add drug: {e}")
        raise HTTPException(status_code=500, detail=f"新增药物失败: {str(e)}")


@router.get("/drugs/{drug_id}", response_model=DrugResponse, summary="药物详情")
def get_drug_detail(
    drug_id: int,
    db: Session = Depends(get_db),
):
    """获取药物详情"""
    detail = competitor_service.get_drug_detail(db, drug_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Drug not found")
    return DrugResponse(**detail)


@router.put("/drugs/{drug_id}", response_model=DrugResponse, summary="更新药物")
def update_drug(
    drug_id: int,
    data: dict,
    db: Session = Depends(get_db),
):
    """更新竞品药物"""
    drug = competitor_service.update_drug(db, drug_id, data)
    if not drug:
        raise HTTPException(status_code=404, detail="Drug not found")
    return DrugResponse(
        id=drug.id, name=drug.name, name_en=drug.name_en, target=drug.target,
        manufacturer=drug.manufacturer, phase=drug.phase.value if drug.phase else None,
        indications=drug.indications, approval_dates=drug.approval_dates,
        description=drug.description, trial_count=len(drug.clinical_trials) if drug.clinical_trials else 0,
        milestone_count=len(drug.milestones) if drug.milestones else 0,
        created_at=drug.created_at, updated_at=drug.updated_at,
    )


@router.delete("/drugs/{drug_id}", status_code=204, summary="删除药物")
def delete_drug(
    drug_id: int,
    db: Session = Depends(get_db),
):
    """删除竞品药物"""
    competitor_service.delete_drug(db, drug_id)


@router.get("/targets", summary="靶点列表")
def list_targets(
    db: Session = Depends(get_db),
):
    """获取所有靶点及其药物数量"""
    drugs = db.query(Drug).filter(Drug.target.isnot(None)).all()
    target_counts = {}
    for d in drugs:
        target_counts[d.target] = target_counts.get(d.target, 0) + 1
    return [{"target": t, "drug_count": c} for t, c in sorted(target_counts.items(), key=lambda x: -x[1])]


@router.get(
    "/trials/{trial_id}/endpoints",
    response_model=list[dict],
    summary="试验终点",
)
def get_trial_endpoints(
    trial_id: int,
    db: Session = Depends(get_db),
):
    """获取临床试验的终点数据"""
    from app.models.competitor import ClinicalTrial
    trial = db.query(ClinicalTrial).filter(ClinicalTrial.id == trial_id).first()
    if not trial:
        raise HTTPException(status_code=404, detail="Trial not found")
    endpoints = []
    if trial.primary_endpoints:
        for ep in trial.primary_endpoints:
            endpoints.append({"id": len(endpoints)+1, "name": ep, "type": "primary"})
    if trial.secondary_endpoints:
        for ep in trial.secondary_endpoints:
            endpoints.append({"id": len(endpoints)+1, "name": ep, "type": "secondary"})
    return endpoints


@router.get(
    "/drugs/{drug_id}/regulatory",
    response_model=list[RegulatoryInfoResponse],
    summary="药物监管信息",
)
def get_regulatory_info(
    drug_id: int,
    db: Session = Depends(get_db),
):
    """获取药物的监管信息"""
    ris = competitor_service.get_regulatory_info(db, drug_id)
    return [
        RegulatoryInfoResponse(
            id=r.id, drug_id=r.drug_id, agency=r.agency.value,
            action_type=r.action_type.value, action_date=r.action_date,
            description=r.description, created_at=r.created_at,
        )
        for r in ris
    ]


@router.post(
    "/drugs/{drug_id}/regulatory",
    response_model=RegulatoryInfoResponse,
    status_code=201,
    summary="新增监管信息",
)
def add_regulatory_info(
    drug_id: int,
    data: dict,
    db: Session = Depends(get_db),
):
    """新增药物监管信息"""
    ri = competitor_service.add_regulatory_info(
        db, drug_id=drug_id,
        agency=data.get("agency", "cde"),
        action_type=data.get("submission_type", "acceptance"),
        action_date=data.get("date"),
        description=data.get("details", ""),
    )
    return RegulatoryInfoResponse(
        id=ri.id, drug_id=ri.drug_id, agency=ri.agency.value,
        action_type=ri.action_type.value, action_date=ri.action_date,
        description=ri.description, created_at=ri.created_at,
    )


# ====================================================================
# Trial endpoints
# ====================================================================

@router.get("/trials", response_model=TrialListResponse, summary="试验列表")
def list_trials(
    drug_id: Optional[int] = Query(None, description="按药物筛选"),
    phase: Optional[str] = Query(None, description="按阶段筛选"),
    status: Optional[str] = Query(None, description="按状态筛选"),
    db: Session = Depends(get_db),
):
    """获取临床试验列表"""
    trials = competitor_service.list_trials(
        db, drug_id=drug_id, phase=phase, status=status,
    )

    items = []
    for trial in trials:
        items.append(TrialResponse(
            id=trial.id,
            drug_id=trial.drug_id,
            nct_number=trial.nct_number,
            title=trial.title,
            phase=trial.phase.value if trial.phase else None,
            design=trial.design,
            enrollment_count=trial.enrollment_count,
            primary_endpoints=trial.primary_endpoints,
            secondary_endpoints=trial.secondary_endpoints,
            inclusion_criteria=trial.inclusion_criteria,
            exclusion_criteria=trial.exclusion_criteria,
            start_date=trial.start_date,
            completion_date=trial.completion_date,
            status=trial.status.value if trial.status else None,
            results_available=trial.results_available,
            created_at=trial.created_at,
            updated_at=trial.updated_at,
        ))

    return TrialListResponse(items=items, total=len(items))


@router.post("/trials", response_model=TrialResponse, status_code=201, summary="新增试验")
def add_trial(
    data: TrialCreate,
    db: Session = Depends(get_db), user: User = Depends(_get_current_user),
):
    """新增临床试验"""
    user_id = user.id
    try:
        trial = competitor_service.add_trial(db, data.model_dump())
        return TrialResponse(
            id=trial.id,
            drug_id=trial.drug_id,
            nct_number=trial.nct_number,
            title=trial.title,
            phase=trial.phase.value if trial.phase else None,
            design=trial.design,
            enrollment_count=trial.enrollment_count,
            primary_endpoints=trial.primary_endpoints,
            secondary_endpoints=trial.secondary_endpoints,
            inclusion_criteria=trial.inclusion_criteria,
            exclusion_criteria=trial.exclusion_criteria,
            start_date=trial.start_date,
            completion_date=trial.completion_date,
            status=trial.status.value if trial.status else None,
            results_available=trial.results_available,
            created_at=trial.created_at,
            updated_at=trial.updated_at,
        )
    except Exception as e:
        logger.error(f"Failed to add trial: {e}")
        raise HTTPException(status_code=500, detail=f"新增试验失败: {str(e)}")


@router.get("/trials/{trial_id}", response_model=TrialResponse, summary="试验详情")
def get_trial_detail(
    trial_id: int,
    db: Session = Depends(get_db),
):
    """获取临床试验详情"""
    detail = competitor_service.get_trial_detail(db, trial_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Trial not found")
    return TrialResponse(**detail)


# ====================================================================
# Milestone endpoints
# ====================================================================

@router.get(
    "/drugs/{drug_id}/milestones",
    response_model=list[MilestoneResponse],
    summary="药物里程碑",
)
def get_milestones(
    drug_id: int,
    db: Session = Depends(get_db),
):
    """获取药物开发里程碑"""
    milestones = competitor_service.get_milestones(db, drug_id)
    return [
        MilestoneResponse(
            id=m.id,
            drug_id=m.drug_id,
            event_type=m.event_type.value,
            event_date=m.event_date,
            description=m.description,
            region=m.region.value if m.region else None,
            created_at=m.created_at,
        )
        for m in milestones
    ]


@router.post(
    "/drugs/{drug_id}/milestones",
    response_model=MilestoneResponse,
    status_code=201,
    summary="新增里程碑",
)
def add_milestone(
    drug_id: int,
    data: MilestoneCreate,
    db: Session = Depends(get_db), user: User = Depends(_get_current_user),
):
    """新增药物开发里程碑"""
    user_id = user.id
    try:
        milestone = competitor_service.add_milestone(
            db,
            drug_id=drug_id,
            event_type=data.event_type,
            event_date=data.event_date,
            description=data.description,
            region=data.region,
        )
        return MilestoneResponse(
            id=milestone.id,
            drug_id=milestone.drug_id,
            event_type=milestone.event_type.value,
            event_date=milestone.event_date,
            description=milestone.description,
            region=milestone.region.value if milestone.region else None,
            created_at=milestone.created_at,
        )
    except Exception as e:
        logger.error(f"Failed to add milestone: {e}")
        raise HTTPException(status_code=500, detail=f"新增里程碑失败: {str(e)}")


# ====================================================================
# Analysis endpoints
# ====================================================================

@router.get(
    "/target/{target}",
    summary="靶点药物地图",
)
def get_target_drug_map(
    target: str,
    db: Session = Depends(get_db),
):
    """获取指定靶点的所有药物（靶点药物地图）"""
    drug_map = competitor_service.get_target_drug_map(db, target)
    return {"target": target, "drugs": drug_map, "drug_count": len(drug_map)}


@router.get(
    "/analysis/{target}",
    response_model=CompetitiveAnalysisResponse,
    summary="靶点竞争分析",
)
def get_competitive_analysis(
    target: str,
    db: Session = Depends(get_db),
):
    """获取靶点竞争格局分析"""
    analysis = competitor_service.get_competitive_analysis(db, target)
    return CompetitiveAnalysisResponse(**analysis)


@router.post(
    "/report/generate",
    summary="生成月度竞品报告",
)
def generate_monthly_report_endpoint(
    data: MonthlyReportRequest,
    db: Session = Depends(get_db), user: User = Depends(_get_current_user),
):
    """生成月度竞品报告"""
    try:
        date_from = data.date_from
        date_to = data.date_to
        if data.date_range and len(data.date_range) == 2:
            date_from, date_to = data.date_range[0], data.date_range[1]
        area = data.disease_area or data.target
        report = competitor_service.generate_monthly_report(
            db, disease_area=area, date_from=date_from, date_to=date_to,
        )
        return report
    except Exception as e:
        logger.error(f"Failed to generate report: {e}")
        raise HTTPException(status_code=500, detail=f"生成报告失败: {str(e)}")


@router.get(
    "/target/{target_name}/report",
    summary="生成靶点调研报告",
)
def generate_target_report_endpoint(
    target_name: str,
    db: Session = Depends(get_db),
):
    """生成指定靶点的深度调研报告"""
    try:
        report = generate_target_report(db, target_name)
        return report
    except Exception as e:
        logger.error(f"Failed to generate target report: {e}")
        raise HTTPException(status_code=500, detail=f"生成靶点报告失败: {str(e)}")


# ====================================================================
# Sync endpoints
# ====================================================================

@router.post(
    "/trials/sync",
    response_model=SyncResponse,
    summary="同步试验（前端兼容）",
)
def sync_trial_compat(
    data: dict,
    db: Session = Depends(get_db), user: User = Depends(_get_current_user),
):
    """前端兼容端点: POST /api/competitor/trials/sync {nct_id: ...}"""
    nct_id = data.get("nct_id", "")
    if not nct_id:
        raise HTTPException(status_code=400, detail="nct_id is required")
    user_id = user.id
    try:
        result = competitor_service.sync_from_ctgov(db, nct_id, drug_id=data.get("drug_id"))
        return SyncResponse(**result)
    except Exception as e:
        logger.error(f"Failed to sync from CT.gov: {e}")
        raise HTTPException(status_code=500, detail=f"同步失败: {str(e)}")


@router.post(
    "/sync/ctgov/{nct_id}",
    response_model=SyncResponse,
    summary="从 ClinicalTrials.gov 同步",
)
def sync_from_ctgov(
    nct_id: str,
    drug_id: Optional[int] = Query(None),
    db: Session = Depends(get_db), user: User = Depends(_get_current_user),
):
    """从 ClinicalTrials.gov 同步单个试验数据"""
    try:
        result = competitor_service.sync_from_ctgov(db, nct_id, drug_id=drug_id)
        return SyncResponse(**result)
    except Exception as e:
        logger.error(f"Failed to sync from CT.gov: {e}")
        raise HTTPException(status_code=500, detail=f"同步失败: {str(e)}")


@router.post(
    "/sync/batch",
    response_model=SyncResponse,
    summary="批量同步试验",
)
def batch_sync_trials(
    data: BatchSyncRequest,
    db: Session = Depends(get_db), user: User = Depends(_get_current_user),
):
    """批量同步多个试验数据"""
    try:
        result = competitor_service.batch_sync_trials(
            db, drug_ids=data.drug_ids, condition=data.condition, nct_ids=data.nct_ids,
        )
        return SyncResponse(**result)
    except Exception as e:
        logger.error(f"Failed to batch sync: {e}")
        raise HTTPException(status_code=500, detail=f"批量同步失败: {str(e)}")
