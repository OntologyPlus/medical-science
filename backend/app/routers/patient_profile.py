"""
Patient Profile API 路由
实现需求文档 2.1.1.3: Patient Profile 全部功能
"""

from io import BytesIO
import zipfile

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.rbac import require_permission, require_study_exists
from app.models.monitoring import Study, Subject
from app.models.user import User
from app.services.patient_profile_service import (
    apply_profile_blind,
    build_patient_profile,
    render_patient_profile_html,
)

router = APIRouter(
    prefix="/api",
    tags=["patient-profile"],
    dependencies=[
        Depends(require_permission("study:read")),
        Depends(require_study_exists),
    ],
)


def _profile_for_user(db: Session, study_id: int, subject_id: int, user: User) -> dict:
    profile = build_patient_profile(db, study_id, subject_id)
    if not profile:
        return {}
    study = db.query(Study).filter(Study.id == study_id).first()
    return apply_profile_blind(profile, user, study)


@router.get(
    "/studies/{study_id}/profile/export-all",
    summary="批量导出 Patient Profile（ZIP/HTML）",
)
def export_all_patient_profiles(
    study_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("study:read")),
):
    subjects = (
        db.query(Subject)
        .filter(Subject.study_id == study_id)
        .order_by(Subject.subject_number)
        .all()
    )
    if not subjects:
        raise HTTPException(status_code=404, detail="该研究暂无受试者")
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for subj in subjects:
            profile = _profile_for_user(db, study_id, subj.id, user)
            if not profile:
                continue
            html = render_patient_profile_html(profile)
            number = (profile.get("basic_info") or {}).get("subject_number") or subj.subject_number
            zf.writestr(f"patient_profile_{number}.html", html.encode("utf-8"))
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="patient_profiles_study_{study_id}.zip"'},
    )


@router.get(
    "/studies/{study_id}/profile/{subject_id}",
    summary="Patient Profile 数据",
)
def get_patient_profile(
    study_id: int,
    subject_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("study:read")),
):
    profile = _profile_for_user(db, study_id, subject_id, user)
    if not profile:
        raise HTTPException(status_code=404, detail="Patient profile not found")
    request.state.study_blinding_checked = True
    return profile


@router.get(
    "/studies/{study_id}/profile/{subject_id}/export-pdf",
    summary="导出 Patient Profile（HTML，可另存为 PDF）",
)
def export_patient_profile(
    study_id: int,
    subject_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("study:read")),
):
    profile = _profile_for_user(db, study_id, subject_id, user)
    if not profile:
        raise HTTPException(status_code=404, detail="Patient profile not found")
    html = render_patient_profile_html(profile)
    number = (profile.get("basic_info") or {}).get("subject_number") or subject_id
    return HTMLResponse(
        content=html,
        headers={"Content-Disposition": f'attachment; filename="patient_profile_{number}.html"'},
    )
