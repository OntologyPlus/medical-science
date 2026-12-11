"""
实验室检查 API 路由
实现需求文档 2.1.1.5: 实验室检查分析全部功能
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.rbac import require_permission, require_study_exists
from app.services.ctcae_engine import detect_lab_abnormalities, detect_missing_ae_report, compute_grade, compute_lab_population
from app.services.lab_safety_views import compute_lab_shift_table, compute_edish

router = APIRouter(
    prefix="/api",
    tags=["laboratory"],
    dependencies=[
        Depends(require_permission("study:read")),
        Depends(require_study_exists),
    ],
)


@router.get(
    "/studies/{study_id}/lab/grade",
    summary="CTCAE Grade 计算",
)
def compute_ctcae_grade(
    study_id: int,
    test_name: str = Query(..., description="检验项目名称"),
    value: float = Query(..., description="检验值"),
    reference_high: Optional[float] = Query(None, description="参考值上限"),
    reference_low: Optional[float] = Query(None, description="参考值下限"),
    sex: Optional[str] = Query(None, description="性别"),
    unit: Optional[str] = Query(None, description="单位"),
    db: Session = Depends(get_db),
):
    grade = compute_grade(test_name, value, sex, unit, reference_high, reference_low)
    return {
        "test_name": test_name,
        "value": value,
        "grade": grade,
        "reference_low": reference_low,
        "reference_high": reference_high,
    }


@router.get(
    "/studies/{study_id}/lab/anomalies",
    summary="实验室异常检测",
)
def get_lab_anomalies(
    study_id: int,
    db: Session = Depends(get_db),
):
    return detect_lab_abnormalities(db, study_id)


@router.get(
    "/studies/{study_id}/lab/missing-ae-report/{subject_id}",
    summary="漏报 AE 风险提示",
)
def get_missing_ae_report(
    study_id: int,
    subject_id: int,
    db: Session = Depends(get_db),
):
    return detect_missing_ae_report(db, subject_id)


@router.get(
    "/studies/{study_id}/lab/missing-ae-report",
    summary="全研究实验室漏报 AE",
)
def get_missing_ae_report_study(
    study_id: int,
    db: Session = Depends(get_db),
):
    from app.models.monitoring import Subject
    out = []
    for sid, in db.query(Subject.id).filter(Subject.study_id == study_id).all():
        out.extend(detect_missing_ae_report(db, sid))
    return out


@router.get(
    "/studies/{study_id}/lab/population",
    summary="实验室群体汇总（按访视/中心）",
)
def get_lab_population(
    study_id: int,
    test_name: str = Query(..., description="检验项目名称"),
    db: Session = Depends(get_db),
):
    return compute_lab_population(db, study_id, test_name)


@router.get(
    "/studies/{study_id}/lab/shift",
    summary="实验室 Shift 表",
)
def get_lab_shift(
    study_id: int,
    test_name: Optional[str] = Query(None, description="检验项目，空则全部已分级项目"),
    db: Session = Depends(get_db),
):
    return compute_lab_shift_table(db, study_id, test_name)


@router.get(
    "/studies/{study_id}/lab/edish",
    summary="eDISH 肝安全性筛查",
)
def get_lab_edish(
    study_id: int,
    db: Session = Depends(get_db),
):
    return compute_edish(db, study_id)
