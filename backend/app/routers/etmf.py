from typing import Optional
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.etmf import (
    TMFZoneDef, TMFSectionDef, TMFArtifactDef,
    TMFDocument, TMFCompletenessCheck, TMFArtifactStatus,
)
from app.schemas.etmf import (
    TMFZoneResponse, TMFDocumentCreate, TMFDocumentUpdate,
    TMFDocumentResponse, TMFCompletenessCheckResponse, TMFCompletenessDashboard,
)
from app.models.user import User
from app.routers.auth import _get_current_user

router = APIRouter(prefix="/api/etmf", tags=["eTMF"])


# ── TMF 参考模型 ──────────────────────────────────────────

@router.get("/zones", response_model=list[TMFZoneResponse], summary="TMF区域列表")
def list_zones(db: Session = Depends(get_db)):
    zones = (
        db.query(TMFZoneDef)
        .options(
            joinedload(TMFZoneDef.sections)
            .joinedload(TMFSectionDef.artifacts)
        )
        .order_by(TMFZoneDef.zone_order)
        .all()
    )
    return zones


# ── TMF 文档实例 ──────────────────────────────────────────

@router.get("/studies/{study_id}/documents", response_model=list[TMFDocumentResponse], summary="研究文档列表")
def list_documents(
    study_id: int,
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(TMFDocument).filter(TMFDocument.study_id == study_id)
    if status:
        query = query.filter(TMFDocument.status == status)
    query = query.order_by(TMFDocument.created_at.desc())
    offset = (page - 1) * page_size
    return query.offset(offset).limit(page_size).all()


@router.post("/studies/{study_id}/documents", response_model=TMFDocumentResponse, status_code=201, summary="上传/创建文档")
def create_document(study_id: int, data: TMFDocumentCreate, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    doc = TMFDocument(
        study_id=study_id,
        created_by=user.id,
        uploaded_by=user.id,
        **data.model_dump(),
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


@router.put("/documents/{doc_id}", response_model=TMFDocumentResponse, summary="更新文档(审阅/批准)")
def update_document(doc_id: int, data: TMFDocumentUpdate, db: Session = Depends(get_db)):
    doc = db.query(TMFDocument).filter(TMFDocument.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(doc, key, value)
    db.commit()
    db.refresh(doc)
    return doc


# ── 完整性检查 ──────────────────────────────────────────

@router.get("/studies/{study_id}/completeness", response_model=TMFCompletenessCheckResponse, summary="运行完整性检查")
def run_completeness_check(study_id: int, db: Session = Depends(get_db), user: User = Depends(_get_current_user)):
    # Count all mandatory artifact definitions
    total_artifacts = (
        db.query(TMFArtifactDef)
        .filter(TMFArtifactDef.is_mandatory == True)
        .count()
    )

    # Count documents by status for this study
    docs = db.query(TMFDocument).filter(TMFDocument.study_id == study_id).all()
    filed_count = sum(1 for d in docs if d.status == TMFArtifactStatus.filed)
    draft_count = sum(1 for d in docs if d.status == TMFArtifactStatus.draft)
    under_review_count = sum(1 for d in docs if d.status == TMFArtifactStatus.under_review)
    missing_count = max(0, total_artifacts - len(docs))

    completeness_percent = round((filed_count / total_artifacts * 100) if total_artifacts > 0 else 0, 2)

    # Identify missing artifacts
    filed_artifact_ids = {d.artifact_def_id for d in docs if d.artifact_def_id is not None}
    missing_defs = (
        db.query(TMFArtifactDef)
        .filter(TMFArtifactDef.is_mandatory == True, TMFArtifactDef.id.notin_(filed_artifact_ids))
        .all()
    )
    missing_artifacts = [
        {"artifact_def_id": a.id, "artifact_code": a.artifact_code, "artifact_name": a.artifact_name}
        for a in missing_defs
    ]

    findings = None
    if missing_count > 0:
        findings = f"{missing_count} mandatory artifact(s) missing"

    check = TMFCompletenessCheck(
        study_id=study_id,
        check_date=datetime.now(),
        total_artifacts=total_artifacts,
        filed_count=filed_count,
        missing_count=missing_count,
        draft_count=draft_count,
        under_review_count=under_review_count,
        completeness_percent=completeness_percent,
        missing_artifacts=missing_artifacts,
        findings=findings,
        checked_by=user.id,
    )
    db.add(check)
    db.commit()
    db.refresh(check)
    return check


@router.get("/studies/{study_id}/dashboard", response_model=TMFCompletenessDashboard, summary="完整性仪表盘")
def get_completeness_dashboard(study_id: int, db: Session = Depends(get_db)):
    total_artifacts = (
        db.query(TMFArtifactDef)
        .filter(TMFArtifactDef.is_mandatory == True)
        .count()
    )

    docs = db.query(TMFDocument).filter(TMFDocument.study_id == study_id).all()
    filed = sum(1 for d in docs if d.status == TMFArtifactStatus.filed)
    draft = sum(1 for d in docs if d.status == TMFArtifactStatus.draft)
    missing = max(0, total_artifacts - len(docs))
    percent = round((filed / total_artifacts * 100) if total_artifacts > 0 else 0, 2)

    # Breakdown by zone
    by_zone = {}
    zones = db.query(TMFZoneDef).order_by(TMFZoneDef.zone_order).all()
    for zone in zones:
        zone_total = 0
        zone_filed = 0
        for section in zone.sections:
            for artifact in section.artifacts:
                if artifact.is_mandatory:
                    zone_total += 1
                    if any(
                        d.artifact_def_id == artifact.id and d.status == TMFArtifactStatus.filed
                        for d in docs
                    ):
                        zone_filed += 1
        by_zone[zone.zone_name] = {
            "total": zone_total,
            "filed": zone_filed,
            "percent": round((zone_filed / zone_total * 100) if zone_total > 0 else 0, 2),
        }

    return TMFCompletenessDashboard(
        total=total_artifacts,
        filed=filed,
        missing=missing,
        draft=draft,
        percent=percent,
        by_zone=by_zone,
    )
