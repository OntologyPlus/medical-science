"""
疗效监测 API 路由
实现需求文档 2.1.1.1: 疗效监测全部功能
"""

from urllib.parse import unquote
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.rbac import require_permission, require_study_exists
from app.services.efficacy_engine import efficacy_engine
from app.routers.auth import _get_current_user
from app.models.user import User
from app.models.monitoring import Study
from app.services.blind_service import mask_group_compare

router = APIRouter(
    prefix="/api",
    tags=["efficacy"],
    dependencies=[
        Depends(require_permission("study:read")),
        Depends(require_study_exists),
    ],
)


@router.get(
    "/studies/{study_id}/efficacy/population/{endpoint_name}",
    summary="人群疗效汇总",
)
def get_population_efficacy(
    study_id: int,
    endpoint_name: str,
    db: Session = Depends(get_db),
):
    """合并描述性统计；不含组间比较。"""
    return efficacy_engine.compute_population_efficacy(db, study_id, unquote(endpoint_name))


@router.get(
    "/studies/{study_id}/efficacy/group-compare/{endpoint_name}",
    summary="分组疗效对比",
)
def get_group_compare_efficacy(
    study_id: int,
    endpoint_name: str,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(_get_current_user),
):
    study = db.query(Study).filter(Study.id == study_id).first()
    data = efficacy_engine.compute_group_compare(db, study_id, unquote(endpoint_name))
    masked = mask_group_compare(data, user, study)
    request.state.study_blinding_checked = True
    # 医学监察常规视图不返回组间 p 值；获准期中比较由研究计划另行授权
    if masked.get("visibility") != "group_authorized":
        return masked
    descriptive = dict(masked)
    descriptive["p_values"] = {}
    descriptive["inferential_removed"] = True
    descriptive["inferential_note"] = "医学监察常规疗效视图仅提供获准的描述性分组统计，不返回组间 p 值"
    return descriptive


@router.get(
    "/studies/{study_id}/efficacy/alerts",
    summary="疗效异常告警",
)
def get_efficacy_alerts(
    study_id: int,
    db: Session = Depends(get_db),
):
    alerts = efficacy_engine.detect_efficacy_alerts(db, study_id)
    return [
        {
            "subject_id": a.subject_id,
            "subject_number": a.subject_number,
            "endpoint_name": a.endpoint_name,
            "visit": a.visit,
            "alert_type": a.alert_type,
            "severity": a.severity,
            "value": a.value,
            "message": a.message,
            "identified_at": a.identified_at,
        }
        for a in alerts
    ]


@router.get(
    "/studies/{study_id}/efficacy/boxplot/{endpoint_name}",
    summary="疗效箱线图数据",
)
def get_boxplot_efficacy(
    study_id: int,
    endpoint_name: str,
    db: Session = Depends(get_db),
):
    data = efficacy_engine.compute_population_efficacy(db, study_id, endpoint_name)
    statistics = data.get("statistics", {})
    return {
        "study_id": study_id,
        "endpoint_name": endpoint_name,
        "boxplot_data": [
            {
                "visit_name": stats["visit_name"],
                "visit_number": stats["visit_number"],
                "mean": stats["mean"],
                "median": stats["median"],
                "q1": stats["q1"],
                "q3": stats["q3"],
                "min": stats["min"],
                "max": stats["max"],
            }
            for stats in statistics.values()
        ],
    }
