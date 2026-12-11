from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.action_type import ActionType

logger = logging.getLogger(__name__)

DEFAULT_ACTION_TYPES = [
    {"name": "generate_protocol", "display_name": "生成方案", "target_object_type": "protocol", "ai_executable": True, "requires_approval": False},
    {"name": "submit_protocol", "display_name": "提交方案", "target_object_type": "protocol", "ai_executable": False, "requires_approval": True, "approval_role": "reviewer"},
    {"name": "approve_protocol", "display_name": "审批方案", "target_object_type": "protocol", "ai_executable": False, "requires_approval": True, "approval_role": "admin"},
    {"name": "generate_csr", "display_name": "生成CSR", "target_object_type": "csr", "ai_executable": True, "requires_approval": False},
    {"name": "submit_esig", "display_name": "电子签名", "target_object_type": "document_version", "ai_executable": False, "requires_approval": False},
    {"name": "check_enrollment", "display_name": "入排检查", "target_object_type": "study", "ai_executable": True, "requires_approval": False},
    {"name": "detect_pd", "display_name": "方案偏离检测", "target_object_type": "study", "ai_executable": True, "requires_approval": False},
    {"name": "monitor_safety", "display_name": "安全性监查", "target_object_type": "study", "ai_executable": True, "requires_approval": False},
    {"name": "add_milestone", "display_name": "添加里程碑", "target_object_type": "drug", "ai_executable": True, "requires_approval": False},
    {"name": "create_link", "display_name": "创建关联", "target_object_type": "link", "ai_executable": True, "requires_approval": False},
    {"name": "delete_link", "display_name": "删除关联", "target_object_type": "link", "ai_executable": False, "requires_approval": True, "approval_role": "admin"},
]


class ActionRegistry:
    def __init__(self, db: Session):
        self.db = db

    def ensure_default_action_types(self) -> None:
        for at_def in DEFAULT_ACTION_TYPES:
            existing = self.db.query(ActionType).filter(ActionType.name == at_def["name"]).first()
            if not existing:
                at = ActionType(**at_def)
                self.db.add(at)
        self.db.commit()

    def list_action_types(self, target_object_type: Optional[str] = None) -> List[Dict[str, Any]]:
        query = self.db.query(ActionType)
        if target_object_type:
            query = query.filter(ActionType.target_object_type == target_object_type)
        types = query.all()
        return [
            {
                "name": at.name,
                "display_name": at.display_name,
                "target_object_type": at.target_object_type,
                "requires_approval": at.requires_approval,
                "approval_role": at.approval_role,
                "ai_executable": at.ai_executable,
                "description": at.description,
            }
            for at in types
        ]

    def get_action_type(self, name: str) -> Optional[Dict[str, Any]]:
        at = self.db.query(ActionType).filter(ActionType.name == name).first()
        if not at:
            return None
        return {
            "name": at.name,
            "display_name": at.display_name,
            "target_object_type": at.target_object_type,
            "parameters_schema": at.parameters_schema,
            "requires_approval": at.requires_approval,
            "approval_role": at.approval_role,
            "side_effects": at.side_effects,
            "ai_executable": at.ai_executable,
        }

    def get_actions_for_object(self, object_type: str, ai_only: bool = False) -> List[Dict[str, Any]]:
        query = self.db.query(ActionType).filter(ActionType.target_object_type == object_type)
        if ai_only:
            query = query.filter(ActionType.ai_executable == True)
        types = query.all()
        return [
            {
                "name": at.name,
                "display_name": at.display_name,
                "requires_approval": at.requires_approval,
                "ai_executable": at.ai_executable,
            }
            for at in types
        ]
