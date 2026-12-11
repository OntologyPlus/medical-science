"""受试者所属研究中心。"""
from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.models.ctms import Site
from app.models.monitoring import Subject


def site_for_subject(db: Session, subject: Subject) -> Optional[Site]:
    if not subject.site_id:
        return None
    return db.query(Site).filter(Site.id == subject.site_id).first()


def site_display(db: Session, subject: Subject) -> tuple[str, str]:
    site = site_for_subject(db, subject)
    if site:
        return site.site_number or str(site.id), site.site_name or site.institution or site.site_number
    return "unassigned", "未分配中心"


def find_site_by_number(db: Session, study_id: int, site_number: Optional[str]) -> Optional[Site]:
    if not site_number:
        return None
    return (
        db.query(Site)
        .filter(Site.study_id == study_id, Site.site_number == str(site_number).strip())
        .first()
    )
