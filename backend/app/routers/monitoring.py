from datetime import date
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, UploadFile, File
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.monitoring import (
    StudyCreate,
    StudyResponse,
    EfficacyResponse,
    SafetySummary,
    SiteSafetyData,
    AeReviewCreate,
    AeQueryCreate,
)
from app.schemas.pd import PDRecord, PDSummary, PDSiteSummary
from app.services.monitoring_service import monitoring_service
from app.services.pd_service import pd_service, ALL_PD_TYPES
from app.services.enrollment_check import enrollment_check_service
from app.services.data_masking_service import data_masking_service
from app.models.monitoring import Study, Subject
from app.models.user import User
from app.dependencies.rbac import require_permission, require_study_exists, require_study_write
from app.routers.auth import _get_current_user
from app.services.edc_parser import LISTING_TEMPLATE_CSV, build_listing_xlsx_bytes
from app.services.virtual_sources import virtual_rave_xlsx_bytes
from app.services.blind_service import (
    apply_safety_visibility,
    can_view_arm_labels,
    mask_arm_on_records,
    mask_group_compare_list,
    arm_label_map,
)

router = APIRouter(
    prefix="/api",
    tags=["monitoring"],
    dependencies=[Depends(require_permission("study:read"))],
)
study_router = APIRouter(
    prefix="/studies/{study_id}",
    tags=["monitoring"],
    dependencies=[Depends(require_study_exists)],
)


@router.get("/edc/listing-template", summary="下载 EDC Listing 模板（CSV）")
def download_edc_listing_template():
    """固定列 CSV。多厂商 Rave/InForm 全量格式待确认前，导入仅保证此布局。"""
    return Response(
        content=LISTING_TEMPLATE_CSV.encode("utf-8-sig"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=edc_listing_template.csv"},
    )


@router.get("/edc/listing-template.xlsx", summary="下载 EDC Listing 多 sheet 模板")
def download_edc_listing_template_xlsx():
    data = build_listing_xlsx_bytes()
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=edc_listing_template.xlsx"},
    )


@router.get("/edc/listing-template-rave.xlsx", summary="下载虚拟 Rave 列名 Listing 模板")
def download_virtual_rave_template():
    data = virtual_rave_xlsx_bytes()
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=virtual_rave_listing.xlsx"},
    )


_ENROLLMENT_JOBS: dict[str, dict] = {}


@router.get("/enrollment/{task_id}", summary="入排检查任务状态")
def get_enrollment_job(task_id: str):
    job = _ENROLLMENT_JOBS.get(task_id)
    if not job:
        raise HTTPException(status_code=404, detail="入排任务不存在或已过期")
    return job


@router.get("/studies", response_model=list[StudyResponse], summary="研究列表")
def list_studies(
    status: Optional[str] = None,
    disease_area: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None, min_length=1, max_length=100),
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("study:read")),
):
    """获取临床试验研究列表。有 study:read 的角色可看全部研究（监察数据按试验共享）。"""
    studies, _ = monitoring_service.list_studies(
        db,
        user_id=user.id,
        page=page,
        page_size=page_size, search=search,
        status=status,
        disease_area=disease_area,
    )

    results = []
    for study in studies:
        detail = monitoring_service.get_study(db, study.id)
        if detail:
            results.append(StudyResponse(**detail))
    return results


@router.post("/studies", response_model=StudyResponse, status_code=201, summary="创建研究")
def create_study(
    data: StudyCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("study:write")),
):
    """创建新的临床试验研究"""
    payload = data.model_dump()
    payload["created_by"] = user.id
    study = monitoring_service.create_study(db, payload)
    detail = monitoring_service.get_study(db, study.id)
    return StudyResponse(**detail)


@study_router.get("", response_model=StudyResponse, summary="研究详情")
def get_study(
    study_id: int,
    db: Session = Depends(get_db),
):
    """获取研究详情"""
    detail = monitoring_service.get_study(db, study_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Study not found")
    return StudyResponse(**detail)


@study_router.get(
    "/subjects",
    summary="受试者列表",
)
def get_subjects(
    study_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(_get_current_user),
):
    """获取研究的受试者列表"""
    detail = monitoring_service.get_study(db, study_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Study not found")
    study = db.query(Study).filter(Study.id == study_id).first()
    rows = monitoring_service.list_subjects(db, study_id)
    request.state.study_blinding_checked = True
    return mask_arm_on_records(rows, user, study)


@study_router.get(
    "/patient/{subject_id}/events",
    summary="受试者事件时间线",
)
def get_patient_events(
    study_id: int,
    subject_id: str,
    db: Session = Depends(get_db),
):
    """获取受试者事件时间线（访视+AE+实验室检查+疗效）"""
    subj = db.query(Subject).join(Study).filter(
        Study.id == study_id, Subject.id == int(subject_id)).first()
    if not subj:
        raise HTTPException(status_code=404, detail="Subject not found")
    return monitoring_service.get_subject_events(db, subj.id)


@study_router.post(
    "/import-edc",
    summary="导入EDC数据",
    dependencies=[Depends(require_study_write)],
)
@study_router.post(
    "/edc/import",
    summary="导入EDC数据（前端路径）",
    dependencies=[Depends(require_study_write)],
)
def import_edc(
    study_id: int,
    file: UploadFile = File(...),
    import_mode: str = Query("incremental"),
    batch_label: Optional[str] = Query(None),
    business_cutoff: Optional[str] = Query(None),
    preview: bool = Query(False),
    db: Session = Depends(get_db),
    user: User = Depends(_get_current_user),
):
    """导入 EDC 数据列表文件（Excel/CSV）。请使用 /api/edc/listing-template 列布局。"""
    import tempfile
    import os
    from datetime import date, datetime, time, timezone

    cutoff = None
    if business_cutoff:
        try:
            if len(business_cutoff) == 10:
                cutoff = datetime.combine(date.fromisoformat(business_cutoff), time(23, 59, 59))
            else:
                cutoff = datetime.fromisoformat(business_cutoff)
                if cutoff.tzinfo is not None:
                    cutoff = cutoff.astimezone(timezone.utc).replace(tzinfo=None)
                cutoff = cutoff.replace(microsecond=0)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=f"business_cutoff 无效: {e}")

    with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file.filename or "")[1]) as tmp:
        tmp.write(file.file.read())
        tmp_path = tmp.name

    try:
        if preview:
            from app.services.edc_parser import edc_parser
            parsed = edc_parser.parse_file(tmp_path)
            return {"message": "EDC 导入预览", "coverage": parsed.get("coverage", [])}
        stats = monitoring_service.import_edc_data(
            db,
            study_id,
            tmp_path,
            user_id=user.id,
            import_mode=import_mode,
            batch_label=batch_label,
            business_cutoff=cutoff,
            source_filename=file.filename,
        )
        return {"message": "EDC 数据导入成功", "stats": stats}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"导入失败: {str(e)}")
    finally:
        os.unlink(tmp_path)


@study_router.get(
    "/efficacy/subject/{subject_id}",
    response_model=list[EfficacyResponse],
    summary="受试者疗效",
)
def get_subject_efficacy(
    study_id: int,
    subject_id: int,
    endpoint_name: Optional[str] = Query(None),
    metric: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """获取受试者级别的疗效数据"""
    detail = monitoring_service.get_study(db, study_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Study not found")

    return monitoring_service.get_subject_efficacy(
        db, subject_id, endpoint_name or metric,
    )


@study_router.get(
    "/efficacy/endpoints",
    summary="本研究已有疗效指标名称",
)
def list_study_efficacy_endpoints(
    study_id: int,
    db: Session = Depends(get_db),
):
    from app.models.monitoring import EfficacyEndpoint, Subject
    names = (
        db.query(EfficacyEndpoint.endpoint_name)
        .join(Subject, EfficacyEndpoint.subject_id == Subject.id)
        .filter(Subject.study_id == study_id, EfficacyEndpoint.endpoint_name.isnot(None))
        .distinct()
        .all()
    )
    return [{"value": n[0], "label": n[0]} for n in names if n[0]]


@study_router.get(
    "/lab/tests",
    summary="本研究已有检验项目",
)
def list_study_lab_tests(
    study_id: int,
    db: Session = Depends(get_db),
):
    from app.models.monitoring import LabTest, Subject
    rows = (
        db.query(LabTest.test_name, LabTest.test_code)
        .join(Subject, LabTest.subject_id == Subject.id)
        .filter(Subject.study_id == study_id)
        .distinct()
        .all()
    )
    seen = set()
    items = []
    for name, code in rows:
        key = name or code
        if not key or key in seen:
            continue
        seen.add(key)
        items.append({"value": name or code, "label": name or code, "test_code": code})
    return items


@study_router.get(
    "/efficacy/population",
    summary="人群疗效",
)
def get_population_efficacy(
    study_id: int,
    endpoint_name: str = Query(..., min_length=1),
    db: Session = Depends(get_db),
):
    """获取人群级别的疗效统计（按访视）"""
    detail = monitoring_service.get_study(db, study_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Study not found")

    return monitoring_service.get_population_efficacy(db, study_id, endpoint_name)


@study_router.get(
    "/efficacy/group-compare",
    summary="组间疗效比较",
)
def get_group_compare_efficacy(
    study_id: int,
    request: Request,
    endpoint_name: str = Query(..., min_length=1),
    db: Session = Depends(get_db),
    user: User = Depends(_get_current_user),
):
    """获准时返回描述性分组；盲态未授权不返回分组与 p 值。"""
    detail = monitoring_service.get_study(db, study_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Study not found")
    study = db.query(Study).filter(Study.id == study_id).first()
    rows = monitoring_service.get_group_compare_efficacy(db, study_id, endpoint_name)
    masked = mask_group_compare_list(rows, user, study)
    if masked.get("visibility") == "group_authorized":
        for row in masked.get("visits") or []:
            row["p_value"] = None
            row["significant"] = None
        masked["inferential_removed"] = True
        masked["inferential_note"] = "医学监察常规疗效视图仅提供获准的描述性分组统计，不返回组间 p 值"
    request.state.study_blinding_checked = True
    return masked


@study_router.get(
    "/efficacy/alerts",
    summary="疗效告警",
)
def get_efficacy_alerts(
    study_id: int,
    db: Session = Depends(get_db),
):
    """获取疗效异常告警（阈值违反、恶化趋势、缺失数据）"""
    detail = monitoring_service.get_study(db, study_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Study not found")

    return monitoring_service.get_efficacy_alerts(db, study_id)


@study_router.get(
    "/safety/subject/{subject_id}",
    summary="受试者安全性",
)
def get_subject_safety(
    study_id: int,
    subject_id: int,
    db: Session = Depends(get_db),
):
    """获取受试者级别的安全性分析"""
    detail = monitoring_service.get_study(db, study_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Study not found")

    return monitoring_service.get_subject_safety(db, subject_id)


@study_router.get(
    "/safety/summary",
    response_model=SafetySummary,
    summary="人群安全性",
)
def get_population_safety(
    study_id: int,
    request: Request,
    batch_id: Optional[int] = Query(None, gt=0),
    rule_version: Optional[str] = Query(None, max_length=64),
    db: Session = Depends(get_db),
    user: User = Depends(_get_current_user),
):
    """获取人群级别的安全性统计"""
    detail = monitoring_service.get_study(db, study_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Study not found")
    study = db.query(Study).filter(Study.id == study_id).first()
    try:
        result = monitoring_service.get_population_safety(db, study_id, batch_id, rule_version)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    request.state.study_blinding_checked = True
    return apply_safety_visibility(result, user, study)


@study_router.get(
    "/safety/ae",
    summary="不良事件列表",
)
def get_ae_list(
    study_id: int,
    request: Request,
    soc: Optional[str] = Query(None),
    grade: Optional[int] = Query(None),
    serious: Optional[bool] = Query(None),
    change_status: Optional[str] = Query(None),
    review_status: Optional[str] = Query(None),
    batch_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    user: User = Depends(_get_current_user),
):
    """全研究 AE/SAE Listing，支持增量与审阅状态筛选。"""
    detail = monitoring_service.get_study(db, study_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Study not found")
    study = db.query(Study).filter(Study.id == study_id).first()
    try:
        payload = monitoring_service.get_ae_list(
            db, study_id, soc=soc, grade=grade, serious=serious,
            change_status=change_status, review_status=review_status, batch_id=batch_id,
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    payload["items"] = mask_arm_on_records(payload.get("items") or [], user, study)
    request.state.study_blinding_checked = True
    return payload


@study_router.get(
    "/safety/ae/export.csv",
    summary="导出 AE/SAE Listing CSV",
)
def export_ae_list_csv(
    study_id: int,
    soc: Optional[str] = Query(None),
    grade: Optional[int] = Query(None),
    serious: Optional[bool] = Query(None),
    change_status: Optional[str] = Query(None),
    review_status: Optional[str] = Query(None),
    batch_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    user: User = Depends(_get_current_user),
):
    import csv
    import io

    study = db.query(Study).filter(Study.id == study_id).first()
    try:
        payload = monitoring_service.get_ae_list(
            db, study_id, soc=soc, grade=grade, serious=serious,
            change_status=change_status, review_status=review_status, batch_id=batch_id,
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    items = mask_arm_on_records(payload.get("items") or [], user, study)
    buf = io.StringIO()
    fields = [
        "id", "subject_number", "ae_name", "meddra_soc", "meddra_pt", "onset_date", "end_date",
        "study_day", "severity_grade", "is_sae", "serious_criteria", "relationship",
        "action_taken", "outcome", "change_status", "review_status", "source_record_id", "record_version",
    ]
    writer = csv.DictWriter(buf, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for item in items:
        writer.writerow({k: item.get(k) for k in fields})
    return Response(
        content=buf.getvalue().encode("utf-8-sig"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="ae_listing_study_{study_id}.csv"'},
    )


@study_router.get(
    "/safety/distribution",
    summary="不良事件分布",
)
def get_ae_distribution(
    study_id: int,
    db: Session = Depends(get_db),
):
    """获取不良事件按 SOC/PT 的分布"""
    detail = monitoring_service.get_study(db, study_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Study not found")
    return monitoring_service.get_ae_distribution(db, study_id)


@study_router.get(
    "/safety/site-compare",
    response_model=list[SiteSafetyData],
    summary="中心安全性比较",
)
def get_site_compare_safety(
    study_id: int,
    db: Session = Depends(get_db),
):
    """获取中心级别的安全性比较数据（用于森林图）"""
    detail = monitoring_service.get_study(db, study_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Study not found")

    return monitoring_service.get_site_compare_safety(db, study_id)


@study_router.get(
    "/safety/trend",
    summary="安全性趋势",
)
def get_safety_trend(
    study_id: int,
    period: str = Query("month", pattern="^(month|week)$"),
    db: Session = Depends(get_db),
):
    """获取安全性趋势（TEAE/TRAE/SAE 随时间变化）"""
    detail = monitoring_service.get_study(db, study_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Study not found")

    return monitoring_service.get_safety_trend(db, study_id, period)


@study_router.get(
    "/lab/subject/{subject_id}",
    summary="受试者实验室检查",
)
def get_subject_lab(
    study_id: int,
    subject_id: int,
    db: Session = Depends(get_db),
):
    """获取受试者级别的实验室检查数据"""
    detail = monitoring_service.get_study(db, study_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Study not found")

    return monitoring_service.get_subject_lab(db, subject_id)


@study_router.get(
    "/lab",
    summary="人群实验室检查",
)
def get_population_lab(
    study_id: int,
    test_name: Optional[str] = Query(None),
    subject_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """获取人群级别的实验室检查统计"""
    detail = monitoring_service.get_study(db, study_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Study not found")
    if subject_id:
        return monitoring_service.get_subject_lab(db, int(subject_id))
    if test_name:
        return monitoring_service.get_population_lab(db, study_id, test_name)
    return {"tests": []}


# ---- Protocol Deviation (PD) 端点 ----

@study_router.get(
    "/pd/subject/{subject_id}",
    response_model=list[PDRecord],
    summary="受试者方案偏离",
)
def get_subject_pds(
    study_id: int,
    subject_id: int,
    db: Session = Depends(get_db),
):
    """获取受试者级别的所有方案偏离"""
    detail = monitoring_service.get_study(db, study_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Study not found")

    pds = pd_service.identify_subject_pds(db, subject_id)

    subj = db.query(Subject).filter(Subject.id == subject_id).first()
    subject_number = subj.subject_number if subj else None

    results = []
    for pd in pds:
        results.append(PDRecord(
            id=pd["id"],
            subject_id=pd["subject_id"],
            subject_number=subject_number,
            pd_type=pd["pd_type"],
            pd_description=pd["pd_description"],
            visit_name=pd.get("visit_name"),
            planned_date=pd.get("planned_date"),
            actual_date=pd.get("actual_date"),
            window_days=pd.get("window_days"),
            identified_at=pd["identified_at"],
        ))
    return results


@study_router.get(
    "/pd/population",
    response_model=PDSummary,
    summary="人群方案偏离汇总",
)
def get_population_pd_summary(
    study_id: int,
    db: Session = Depends(get_db),
):
    """获取研究级别 PD 汇总统计"""
    detail = monitoring_service.get_study(db, study_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Study not found")

    summary = pd_service.get_population_pd_summary(db, study_id)
    return PDSummary(
        total_pds=summary["total_pds"],
        pd_count_by_type=summary["pd_count_by_type"],
        pd_count_by_site=summary["pd_count_by_site"],
        top_pd_types=summary["top_pd_types"],
        avg_pds_per_subject=summary["avg_pds_per_subject"],
    )


@study_router.get(
    "/pd/by-type/{pd_type}",
    response_model=list[PDRecord],
    summary="按类型筛选方案偏离",
)
def get_pd_by_type(
    study_id: int,
    pd_type: str,
    db: Session = Depends(get_db),
):
    """获取指定类型的 PD 记录"""
    detail = monitoring_service.get_study(db, study_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Study not found")

    if pd_type not in ALL_PD_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid PD type: {pd_type}. Valid types: {', '.join(ALL_PD_TYPES)}",
        )

    pds = pd_service.get_pd_by_type(db, study_id, pd_type)
    return [
        PDRecord(
            id=pd["id"],
            subject_id=pd["subject_id"],
            subject_number=pd.get("subject_number"),
            pd_type=pd["pd_type"],
            pd_description=pd["pd_description"],
            visit_name=pd.get("visit_name"),
            planned_date=pd.get("planned_date"),
            actual_date=pd.get("actual_date"),
            window_days=pd.get("window_days"),
            identified_at=pd["identified_at"],
        )
        for pd in pds
    ]


@study_router.get(
    "/pd/by-site",
    response_model=list[PDSiteSummary],
    summary="按中心筛选方案偏离",
)
def get_pd_by_site(
    study_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(_get_current_user),
):
    """获取各中心的 PD 统计（用于中心比较）"""
    detail = monitoring_service.get_study(db, study_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Study not found")

    site_data = pd_service.get_pd_by_site(db, study_id)
    study = db.query(Study).filter(Study.id == study_id).first()
    if not can_view_arm_labels(user, study):
        mapping = arm_label_map([d["site_id"] for d in site_data])
        for d in site_data:
            label = mapping.get(d["site_id"], "组别")
            d["site_id"] = label
            d["site_name"] = label
    return [
        PDSiteSummary(
            site_id=d["site_id"],
            site_name=d["site_name"],
            subject_count=d["subject_count"],
            pd_count=d["pd_count"],
            pd_rate_per_subject=d["pd_rate_per_subject"],
            pd_by_type=d.get("pd_by_type", {}),
        )
        for d in site_data
    ]


# ──────────────────── 前端兼容端点 ────────────────────

@study_router.get(
    "/pd",
    summary="方案偏离列表（前端兼容）",
)
def get_pd_list_compat(
    study_id: int,
    pd_type: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """获取 PD 列表（供前端 getPDRecords 调用）"""
    detail = monitoring_service.get_study(db, study_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Study not found")
    if pd_type and pd_type in ALL_PD_TYPES:
        pds = pd_service.get_pd_by_type(db, study_id, pd_type)
    else:
        pds = pd_service.get_all_pds(db, study_id)
    return [
        PDRecord(
            id=pd["id"],
            subject_id=pd["subject_id"],
            subject_number=pd.get("subject_number"),
            pd_type=pd["pd_type"],
            pd_description=pd["pd_description"],
            visit_name=pd.get("visit_name"),
            planned_date=pd.get("planned_date"),
            actual_date=pd.get("actual_date"),
            window_days=pd.get("window_days"),
            identified_at=pd["identified_at"],
        )
        for pd in pds
    ]


@study_router.get(
    "/pd/summary",
    summary="方案偏离汇总（前端兼容）",
)
def get_pd_summary_compat(
    study_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(_get_current_user),
):
    """获取 PD 汇总（供前端 getPDSummary 调用）"""
    detail = monitoring_service.get_study(db, study_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Study not found")
    summary = pd_service.get_population_pd_summary(db, study_id)
    study = db.query(Study).filter(Study.id == study_id).first()
    site_counts = summary["pd_count_by_site"]
    if not can_view_arm_labels(user, study):
        mapping = arm_label_map(list(site_counts.keys()))
        site_counts = {mapping.get(k, k): v for k, v in site_counts.items()}
    return {
        "total_pds": summary["total_pds"],
        "pd_count_by_type": summary["pd_count_by_type"],
        "pd_by_type": summary["pd_count_by_type"],
        "pd_count_by_site": site_counts,
        "top_pd_types": summary["top_pd_types"],
        "avg_pds_per_subject": summary["avg_pds_per_subject"],
    }


@study_router.get(
    "/enrollment/results",
    summary="入排检查结果（前端兼容）",
)
def get_enrollment_results_compat(
    study_id: int,
    db: Session = Depends(get_db),
):
    """获取入排检查结果：默认按已导入 Listing 规则复核。"""
    from app.services.enrollment_listing import check_from_listing
    try:
        return check_from_listing(db, study_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@study_router.post(
    "/enrollment/check-listing",
    summary="按已导入 Listing 复核入排",
)
def enrollment_check_listing(
    study_id: int,
    db: Session = Depends(get_db),
):
    from app.services.enrollment_listing import check_from_listing
    try:
        return check_from_listing(db, study_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ──────────────────── Enrollment Check Endpoints ────────────────────


@study_router.post(
    "/enrollment/upload",
    summary="上传入排监察文件",
    dependencies=[Depends(require_study_write)],
)
async def enrollment_upload(
    study_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """上传源文件。无视觉 OCR 时走虚拟 OCR（结论来自 Listing，页码占位）。"""
    import uuid
    content = await file.read()
    stored = enrollment_check_service.upload_documents(db, study_id, [(file.filename, content)])
    check = enrollment_check_service.check_enrollment(db, study_id, stored.get("file_paths") or [])
    task_id = str(uuid.uuid4())
    payload = {
        "task_id": task_id,
        "status": "completed",
        "progress": 100,
        **check,
    }
    _ENROLLMENT_JOBS[task_id] = payload
    return payload


@study_router.post(
    "/enrollment/check",
    summary="执行入排标准检查",
    dependencies=[Depends(require_study_write)],
)
async def enrollment_check(
    study_id: int,
    file_paths: list[str],
    db: Session = Depends(get_db),
):
    """对上传的文件执行入组标准检查。未配置 OCR 时不编造结论，请改用 Listing 复核。"""
    try:
        result = enrollment_check_service.check_enrollment(db, study_id, file_paths)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"入排检查失败: {str(e)}")


@study_router.post(
    "/enrollment/completeness",
    summary="检查文档完整性",
    dependencies=[Depends(require_study_write)],
)
async def enrollment_completeness(
    study_id: int,
    file_paths: list[str],
    db: Session = Depends(get_db),
):
    """检查是否已上传所有必需的访视文档"""
    try:
        result = enrollment_check_service.check_completeness(db, study_id, file_paths)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"完整性检查失败: {str(e)}")


@study_router.get("/monitor/queue", summary="监察待办队列")
def get_monitor_queue(study_id: int, db: Session = Depends(get_db)):
    from app.services.monitor_queue import build_monitor_queue
    return build_monitor_queue(db, study_id)


class VisitReviewInput(BaseModel):
    finding_key: str = Field(min_length=64, max_length=64)
    cutoff: date
    decision: Literal["confirmed", "dismissed"]
    reason: str = Field(min_length=1, max_length=2000)
    external_record: str | None = Field(None, max_length=120)


class ExternalDeviationInput(BaseModel):
    record_number: str = Field(min_length=1, max_length=120)
    subject_number: str = Field(min_length=1, max_length=50)
    visit_name: str = Field(min_length=1, max_length=200)


@study_router.get("/monitor/clinical", summary="访视监察与研究依据")
def get_clinical_review(study_id: int, cutoff: date | None = None, db: Session = Depends(get_db)):
    from app.services.clinical_review import clinical_review
    return clinical_review(db, study_id, cutoff or date.today())


@study_router.post("/monitor/clinical/external-deviations", dependencies=[Depends(require_study_write)])
def upload_external_deviations(study_id: int, file: UploadFile = File(...), db: Session = Depends(get_db)):
    import csv
    from io import StringIO
    from pathlib import Path
    from pydantic import ValidationError
    from app.services.clinical_review import import_external_visit_deviations

    columns = ("record_number", "subject_number", "visit_name")
    source_file = Path(file.filename or "").name
    if not source_file.lower().endswith(".csv"):
        raise HTTPException(400, "请上传 UTF-8 CSV 文件")
    try:
        reader = csv.DictReader(StringIO(file.file.read().decode("utf-8-sig")))
        if not set(columns).issubset(reader.fieldnames or []):
            raise HTTPException(400, "需要 record_number、subject_number 和 visit_name 三列")
        rows = [
            ExternalDeviationInput(**{name: (raw.get(name) or "").strip() for name in columns})
            for raw in reader
        ]
    except (UnicodeDecodeError, csv.Error, ValidationError):
        raise HTTPException(400, "偏离清单包含无效字段，请核对编号、受试者和访视")
    if not rows or len({row.record_number for row in rows}) != len(rows):
        raise HTTPException(400, "偏离清单不能为空，且外部记录编号须唯一")
    return {"imported": import_external_visit_deviations(db, study_id, rows, source_file)}


@study_router.post("/monitor/clinical/review", dependencies=[Depends(require_study_write)])
def save_visit_review(study_id: int, body: VisitReviewInput, db: Session = Depends(get_db),
                      user: User = Depends(_get_current_user)):
    from app.models.monitoring import VisitDeviationReview
    from app.services.clinical_review import clinical_review

    result = clinical_review(db, study_id, body.cutoff)
    finding = next((row for row in result["rows"] if row["key"] == body.finding_key), None)
    if finding is None or finding["review"] or finding["status"] not in ("outside_window", "overdue_unseen"):
        raise HTTPException(409, "访视发现已处理、已变更或当前无需复核，请刷新")
    reason = body.reason.strip()
    if not reason:
        raise HTTPException(400, "请填写复核依据")
    db.add(VisitDeviationReview(
        finding_key=body.finding_key, study_id=study_id, evidence=finding,
        decision=body.decision, reason=reason, external_record=(body.external_record or "").strip() or None,
        reviewed_by=user.id,
    ))
    db.commit()
    return {"finding_key": body.finding_key}


@study_router.get("/aesi", summary="AESI 清单")
def list_aesi(study_id: int, db: Session = Depends(get_db)):
    from app.services.aesi_service import list_terms
    return list_terms(db, study_id)


@study_router.post("/aesi", summary="新增 AESI 并重匹配", dependencies=[Depends(require_study_write)])
def create_aesi(study_id: int, body: dict, db: Session = Depends(get_db)):
    from app.services.aesi_service import create_term
    name = (body or {}).get("name") or ""
    keywords = (body or {}).get("keywords") or name
    if not name.strip():
        raise HTTPException(status_code=400, detail="需要 AESI 名称")
    return create_term(db, study_id, name, keywords, (body or {}).get("meddra_soc"))


@study_router.delete("/aesi/{term_id}", summary="删除 AESI", dependencies=[Depends(require_study_write)])
def delete_aesi(study_id: int, term_id: int, db: Session = Depends(get_db)):
    from app.services.aesi_service import delete_term
    if not delete_term(db, study_id, term_id):
        raise HTTPException(status_code=404, detail="AESI 条目不存在")
    return {"ok": True}


@study_router.post("/aesi/rematch", summary="按清单重打 AESI", dependencies=[Depends(require_study_write)])
def rematch_aesi(study_id: int, db: Session = Depends(get_db)):
    from app.services.aesi_service import rematch_study
    n = rematch_study(db, study_id)
    db.commit()
    return {"matched": n}


@study_router.get("/edc/batches", summary="EDC 导入批次")
def list_edc_batches(study_id: int, db: Session = Depends(get_db)):
    from app.services.ae_review_service import list_batches
    return list_batches(db, study_id)


@study_router.post(
    "/safety/ae/{ae_id}/review",
    summary="提交 AE 审阅结论",
    dependencies=[Depends(require_study_write)],
)
def review_ae(
    study_id: int,
    ae_id: int,
    body: AeReviewCreate,
    db: Session = Depends(get_db),
    user: User = Depends(_get_current_user),
):
    from app.services.ae_review_service import submit_review
    try:
        return submit_review(
            db, study_id, ae_id, user.id,
            conclusion=body.conclusion,
            status=body.status or "reviewed",
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@study_router.post(
    "/safety/ae/{ae_id}/query",
    summary="从 AE/SAE 发起医学 Query",
    dependencies=[Depends(require_study_write)],
)
def create_ae_query(
    study_id: int,
    ae_id: int,
    body: AeQueryCreate,
    db: Session = Depends(get_db),
    user: User = Depends(_get_current_user),
):
    from app.services.query_service import create_from_ae
    try:
        return create_from_ae(
            db, study_id, ae_id, user.id,
            wording=body.wording,
            title=body.title,
            external_query_number=body.external_query_number,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@study_router.get("/monitor/queries", summary="监察 Query 列表")
def list_monitor_queries(
    study_id: int,
    status: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    from app.services.query_service import list_queries
    return list_queries(db, study_id, status)


@study_router.post("/monitor/queries", summary="从待办开 Query 或驳回", dependencies=[Depends(require_study_write)])
def create_monitor_query(
    study_id: int,
    body: dict,
    db: Session = Depends(get_db),
    user: User = Depends(_get_current_user),
):
    from app.services.query_service import create_from_signal, create_from_ae
    try:
        if (body or {}).get("source_ae_id"):
            return create_from_ae(
                db, study_id, int(body["source_ae_id"]), user.id,
                wording=(body or {}).get("wording"),
                title=(body or {}).get("title"),
                external_query_number=(body or {}).get("external_query_number"),
            )
        return create_from_signal(
            db, study_id, body or {}, user.id,
            dismiss=bool((body or {}).get("dismiss")),
            reason=(body or {}).get("disposition_reason") or (body or {}).get("reason"),
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@study_router.post("/monitor/queries/{query_id}/respond", summary="登记中心回复", dependencies=[Depends(require_study_write)])
def respond_monitor_query(
    study_id: int,
    query_id: int,
    body: dict,
    db: Session = Depends(get_db),
    user: User = Depends(_get_current_user),
):
    from app.services.query_service import record_site_response
    try:
        return record_site_response(db, study_id, query_id, (body or {}).get("site_response") or "", user.id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@study_router.post("/monitor/queries/{query_id}/close", summary="关闭 Query", dependencies=[Depends(require_study_write)])
def close_monitor_query(
    study_id: int,
    query_id: int,
    body: dict,
    db: Session = Depends(get_db),
    user: User = Depends(_get_current_user),
):
    from app.services.query_service import close_query
    try:
        return close_query(db, study_id, query_id, (body or {}).get("close_reason") or "", user.id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


router.include_router(study_router)
