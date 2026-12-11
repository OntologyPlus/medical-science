"""业务流挂钩：失败不影响主事务。"""

from __future__ import annotations

import logging
from typing import Any, Optional

from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def safe_record_decision(db: Session, **kwargs) -> Optional[dict[str, Any]]:
    try:
        from app.services.decision_service import decision_service
        return decision_service.record_decision(db, **kwargs)
    except Exception as exc:
        logger.warning("record_decision skipped: %s", exc)
        return None


def safe_detect_conflict(db: Session, **kwargs) -> Optional[dict[str, Any]]:
    try:
        from app.services.conflict_service import conflict_service
        return conflict_service.detect_and_record(db, **kwargs)
    except Exception as exc:
        logger.warning("conflict detect skipped: %s", exc)
        return None
