"""研究 AESI 清单：配置后对 AE 自动打标。"""
from sqlalchemy.orm import Session

from app.models.monitoring import AdverseEvent, StudyAesiTerm, Subject


def _keyword_list(keywords: str) -> list[str]:
    return [k.strip().lower() for k in (keywords or "").replace("；", ",").split(",") if k.strip()]


def matches_term(ae: AdverseEvent, term: StudyAesiTerm) -> bool:
    hay = " ".join(
        filter(None, [ae.ae_name, ae.meddra_pt, ae.meddra_soc])
    ).lower()
    return any(k in hay for k in _keyword_list(term.keywords))


def list_terms(db: Session, study_id: int) -> list[dict]:
    rows = (
        db.query(StudyAesiTerm)
        .filter(StudyAesiTerm.study_id == study_id)
        .order_by(StudyAesiTerm.id)
        .all()
    )
    return [
        {
            "id": t.id,
            "study_id": t.study_id,
            "name": t.name,
            "keywords": t.keywords,
            "meddra_soc": t.meddra_soc,
            "active": t.active,
        }
        for t in rows
    ]


def create_term(db: Session, study_id: int, name: str, keywords: str, meddra_soc: str | None = None) -> dict:
    term = StudyAesiTerm(study_id=study_id, name=name.strip(), keywords=keywords.strip(), meddra_soc=meddra_soc)
    db.add(term)
    db.flush()
    rematch_study(db, study_id)
    db.commit()
    db.refresh(term)
    return {
        "id": term.id,
        "study_id": term.study_id,
        "name": term.name,
        "keywords": term.keywords,
        "meddra_soc": term.meddra_soc,
        "active": term.active,
    }


def delete_term(db: Session, study_id: int, term_id: int) -> bool:
    term = db.query(StudyAesiTerm).filter(StudyAesiTerm.id == term_id, StudyAesiTerm.study_id == study_id).first()
    if not term:
        return False
    db.delete(term)
    db.flush()
    rematch_study(db, study_id)
    db.commit()
    return True


def rematch_study(db: Session, study_id: int) -> int:
    terms = (
        db.query(StudyAesiTerm)
        .filter(StudyAesiTerm.study_id == study_id, StudyAesiTerm.active == True)
        .all()
    )
    subject_ids = [row[0] for row in db.query(Subject.id).filter(Subject.study_id == study_id).all()]
    if not subject_ids:
        return 0
    aes = db.query(AdverseEvent).filter(AdverseEvent.subject_id.in_(subject_ids)).all()
    marked = 0
    for ae in aes:
        hit = any(matches_term(ae, t) for t in terms)
        if ae.is_aesi != hit:
            ae.is_aesi = hit
        if hit:
            marked += 1
    db.flush()
    return marked
