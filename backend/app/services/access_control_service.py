from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import or_, and_
from sqlalchemy.orm import Session

from app.models.access_control import ObjectACL
from app.models.user import User

logger = logging.getLogger(__name__)


class AccessControlService:
    def __init__(self, db: Session):
        self.db = db

    def check_permission(
        self,
        user_id: int,
        object_type: str,
        object_id: int,
        permission: str,
    ) -> bool:
        user = self.db.query(User).filter(User.id == user_id).first()
        if not user:
            return False
        if user.role.value == "admin":
            return True
        acls = (
            self.db.query(ObjectACL)
            .filter(
                ObjectACL.object_type == object_type,
                ObjectACL.object_id == object_id,
                ObjectACL.permission == permission,
                or_(
                    ObjectACL.user_id == user_id,
                    ObjectACL.role == user.role.value,
                ),
                or_(
                    ObjectACL.expires_at == None,
                    ObjectACL.expires_at > datetime.utcnow(),
                ),
            )
            .all()
        )
        for acl in acls:
            if acl.conditions:
                if not self._evaluate_conditions(acl.conditions, user):
                    continue
            return True
        return False

    def _evaluate_conditions(self, conditions: Dict[str, Any], user: User) -> bool:
        for key, value in conditions.items():
            if key == "disease_area":
                pass
            elif key == "role":
                if user.role.value != value:
                    return False
        return True

    def grant_permission(
        self,
        object_type: str,
        object_id: int,
        permission: str,
        granted_by: int,
        user_id: Optional[int] = None,
        role: Optional[str] = None,
        conditions: Optional[Dict[str, Any]] = None,
        expires_at: Optional[datetime] = None,
    ) -> ObjectACL:
        acl = ObjectACL(
            object_type=object_type,
            object_id=object_id,
            user_id=user_id,
            role=role,
            permission=permission,
            conditions=conditions,
            granted_by=granted_by,
            expires_at=expires_at,
        )
        self.db.add(acl)
        self.db.commit()
        self.db.refresh(acl)
        return acl

    def revoke_permission(self, acl_id: int) -> bool:
        acl = self.db.query(ObjectACL).filter(ObjectACL.id == acl_id).first()
        if not acl:
            return False
        self.db.delete(acl)
        self.db.commit()
        return True

    def get_accessible_objects(
        self,
        user_id: int,
        object_type: str,
        permission: str,
    ) -> List[int]:
        user = self.db.query(User).filter(User.id == user_id).first()
        if not user:
            return []
        if user.role.value == "admin":
            return []
        acls = (
            self.db.query(ObjectACL)
            .filter(
                ObjectACL.object_type == object_type,
                ObjectACL.permission == permission,
                or_(
                    ObjectACL.user_id == user_id,
                    ObjectACL.role == user.role.value,
                ),
                or_(
                    ObjectACL.expires_at == None,
                    ObjectACL.expires_at > datetime.utcnow(),
                ),
            )
            .all()
        )
        return list(set(acl.object_id for acl in acls))

    def list_permissions(
        self,
        object_type: Optional[str] = None,
        object_id: Optional[int] = None,
        user_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        query = self.db.query(ObjectACL)
        if object_type:
            query = query.filter(ObjectACL.object_type == object_type)
        if object_id:
            query = query.filter(ObjectACL.object_id == object_id)
        if user_id:
            query = query.filter(ObjectACL.user_id == user_id)
        acls = query.all()
        return [
            {
                "id": acl.id,
                "object_type": acl.object_type,
                "object_id": acl.object_id,
                "user_id": acl.user_id,
                "role": acl.role,
                "permission": acl.permission,
                "conditions": acl.conditions,
                "granted_by": acl.granted_by,
                "created_at": acl.created_at.isoformat() if acl.created_at else None,
                "expires_at": acl.expires_at.isoformat() if acl.expires_at else None,
            }
            for acl in acls
        ]
