"""
Skill Package Data Models.

Provides SQLAlchemy ORM models for the skill package system:
- Skill: 技能包安装状态表（仅管理 name/version/status，SKILL.md 内容存储在文件系统）

官方规范对齐：
- SKILL.md 是 Skills 的唯一真相源（backend/skills/{category}/{name}/SKILL.md）
- 数据库仅用于跟踪安装/启用状态，不存储 prompt_template 或 tools 定义
- 运行时从文件系统扫描 SKILL.md，按需加载
"""
from __future__ import annotations

import enum
import uuid as _uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    Enum as SAEnum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.mysql import LONGTEXT
from sqlalchemy.orm import Mapped, relationship
from sqlalchemy.sql import func as sql_func

from app.database import Base


# ──────────────────────────────────────────────
# Enums
# ──────────────────────────────────────────────

class SkillStatus(str, enum.Enum):
    """技能包状态。"""
    draft = "draft"
    installed = "installed"
    enabled = "enabled"
    disabled = "disabled"
    uninstalled = "uninstalled"


class ToolTier(str, enum.Enum):
    """工具披露层级。"""
    core = "core"
    extension = "extension"


# ──────────────────────────────────────────────
# Models
# ──────────────────────────────────────────────

class Skill(Base):
    """
    技能包安装状态表。

    仅跟踪 Skill 的安装/启用状态，不存储 SKILL.md 内容。
    SKILL.md 内容存储在文件系统：backend/skills/{category}/{name}/SKILL.md
    运行时通过 SkillDirectoryScanner 从文件系统扫描加载。

    支持热加载：无需重启服务即可安装/卸载/启用/禁用。
    """

    __tablename__ = "skills"
    __table_args__ = (
        UniqueConstraint("name", "version", name="uq_skill_name_version"),
        Index("idx_skill_status", "status"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False, index=True)
    version = Column(String(50), nullable=False)
    description = Column(Text, nullable=True)
    status = Column(SAEnum(SkillStatus), default=SkillStatus.draft, nullable=False)
    created_at = Column(DateTime, server_default=sql_func.now())
    updated_at = Column(DateTime, server_default=sql_func.now(), onupdate=sql_func.now())

    def __repr__(self) -> str:
        return f"<Skill(id={self.id}, name='{self.name}', version='{self.version}', status={self.status})>"

    @property
    def is_active(self) -> bool:
        """技能包是否处于可用状态（已安装且已启用）。"""
        return self.status in (SkillStatus.installed, SkillStatus.enabled)
