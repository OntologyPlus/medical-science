"""
安全性监测 API 路由
实现需求文档 2.1.1.2: 安全性监测全部功能
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.rbac import require_permission, require_study_exists
from app.services.safety_engine import safety_engine

router = APIRouter(
    prefix="/api",
    tags=["safety"],
    dependencies=[
        Depends(require_permission("study:read")),
        Depends(require_study_exists),
    ],
)


@router.get(
    "/studies/{study_id}/safety/ae/subject/{subject_id}",
    summary="受试者 AE 列表",
)
def get_subject_ae_list(
    study_id: int,
    subject_id: int,
    soc: Optional[str] = Query(None),
    grade: Optional[int] = Query(None),
    serious: Optional[bool] = Query(None),
    db: Session = Depends(get_db),
):
    return safety_engine.get_subject_ae_list(db, subject_id, soc=soc, grade=grade, serious=serious)


@router.get(
    "/studies/{study_id}/safety/ae/subject/{subject_id}/tracking",
    summary="受试者 AESI 追踪",
)
def get_subject_aes_tracking(
    study_id: int,
    subject_id: int,
    db: Session = Depends(get_db),
):
    return safety_engine.get_subject_aes_tracking(db, subject_id)


@router.get(
    "/studies/{study_id}/safety/ae/subject/{subject_id}/upgrade-timeline",
    summary="AE→SAE 升级时间线",
)
def get_ae_sae_upgrade_timeline(
    study_id: int,
    subject_id: int,
    db: Session = Depends(get_db),
):
    return safety_engine.get_ae_sae_upgrade_timeline(db, subject_id)


@router.get(
    "/studies/{study_id}/safety/upgrades",
    summary="研究级 AE→SAE 升级列表",
)
def get_study_upgrades(
    study_id: int,
    db: Session = Depends(get_db),
):
    return safety_engine.get_study_ae_sae_upgrades(db, study_id)


@router.get(
    "/studies/{study_id}/safety/spectrum",
    summary="AE 谱分析（SOC+PT 分布）",
)
def get_ae_spectrum(
    study_id: int,
    db: Session = Depends(get_db),
):
    return safety_engine.compute_ae_spectrum(db, study_id)


@router.get(
    "/studies/{study_id}/safety/trend",
    summary="AE 发生率趋势",
)
def get_ae_trend(
    study_id: int,
    period: str = Query("month", pattern="^(month|week|quarter)$"),
    db: Session = Depends(get_db),
):
    return safety_engine.compute_ae_trend(db, study_id, period)


@router.get(
    "/studies/{study_id}/safety/site/compare",
    summary="分中心 AE 比较（森林图数据）",
)
def get_site_ae_compare(
    study_id: int,
    db: Session = Depends(get_db),
):
    return safety_engine.compute_site_ae_compare(db, study_id)


@router.get(
    "/studies/{study_id}/safety/site/anomalies",
    summary="分中心 AE 异常预警",
)
def get_site_anomalies(
    study_id: int,
    db: Session = Depends(get_db),
):
    data = safety_engine.compute_site_ae_compare(db, study_id)
    anomalies = []
    for site in data.get("sites", []):
        if site.get("teae_anomaly", {}).get("is_anomaly"):
            anomalies.append({
                "site_id": site["site_id"],
                "site_name": site["site_name"],
                "metric": "teae",
                "rate": site["teae_rate"],
                "ci_low": site["teae_ci_low"],
                "ci_high": site["teae_ci_high"],
                "anomaly_level": site["teae_anomaly"]["reason"],
                "z_score": site["teae_anomaly"]["z_score"],
            })
        if site.get("sae_anomaly", {}).get("is_anomaly"):
            anomalies.append({
                "site_id": site["site_id"],
                "site_name": site["site_name"],
                "metric": "sae",
                "rate": site["sae_rate"],
                "ci_low": site["sae_ci_low"],
                "ci_high": site["sae_ci_high"],
                "anomaly_level": site["sae_anomaly"]["reason"],
                "z_score": site["sae_anomaly"]["z_score"],
            })
    return anomalies
