"""
多层记忆系统 - SQLAlchemy 数据模型

三层记忆体系：
- WorkingMemory: 当前对话上下文，动态裁剪
- WorkspaceMemory: 工作空间记忆（用户偏好、项目配置等）
- LongTermMemory: 长期记忆（自动提取的关键信息）
- MemoryExtraction: 记忆提取记录

"""

from datetime import datetime
from enum import Enum as PyEnum
from typing import Any, Optional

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
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.mysql import JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class MemoryType(str, PyEnum):
    """记忆类型枚举"""

    working = "working"
    workspace = "workspace"
    long_term = "long_term"


class MemoryCategory(str, PyEnum):
    """记忆分类枚举"""

    user_preference = "user_preference"
    project_config = "project_config"
    conversation_context = "conversation_context"
    key_fact = "key_fact"
    decision_record = "decision_record"
    research_insight = "research_insight"
    system_knowledge = "system_knowledge"


class MemoryPriority(str, PyEnum):
    """记忆优先级枚举"""

    critical = "critical"
    high = "high"
    medium = "medium"
    low = "low"


class MemoryStatus(str, PyEnum):
    """记忆状态枚举"""

    active = "active"
    archived = "archived"
    expired = "expired"
    suppressed = "suppressed"


class WorkingMemory(Base):
    """
    工作记忆表 - 当前对话上下文

    存储当前会话的短期上下文信息，用于维持对话连贯性。
    对话结束后会被清理或归档到长期记忆。

    Attributes:
        id: 主键 ID
        session_id: 关联的聊天会话 ID
        user_id: 用户 ID
        notebook_id: 关联的笔记本 ID
        memory_type: 记忆类型（固定为 working）
        category: 记忆分类
        key: 记忆键名
        content: 记忆内容（JSON 格式存储上下文）
        vector_embedding: 向量嵌入（用于语义检索）
        token_count: token 数量估算
        priority: 优先级
        expires_at: 过期时间
        status: 记忆状态
        extra_meta: 附加元数据
        created_at: 创建时间
        updated_at: 更新时间
    """

    __tablename__ = "working_memories"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    session_id = Column(
        BigInteger,
        ForeignKey("chat_sessions.id"),
        nullable=False,
        index=True,
        comment="关联的聊天会话 ID",
    )
    user_id = Column(BigInteger, nullable=False, index=True, comment="用户 ID")
    notebook_id = Column(
        BigInteger,
        ForeignKey("notebooks.id"),
        nullable=True,
        index=True,
        comment="关联的笔记本 ID",
    )
    memory_type = Column(
        SAEnum(MemoryType),
        nullable=False,
        default=MemoryType.working,
        comment="记忆类型",
    )
    category = Column(
        SAEnum(MemoryCategory),
        nullable=False,
        index=True,
        comment="记忆分类",
    )
    key = Column(String(255), nullable=False, index=True, comment="记忆键名")
    content = Column(JSON, nullable=False, comment="记忆内容")
    vector_embedding = Column(
        LargeBinary,
        nullable=True,
        comment="向量嵌入（序列化存储）",
    )
    token_count = Column(Integer, nullable=True, default=0, comment="token 数量估算")
    priority = Column(
        SAEnum(MemoryPriority),
        nullable=False,
        default=MemoryPriority.medium,
        comment="优先级",
    )
    expires_at = Column(DateTime, nullable=True, comment="过期时间")
    status = Column(
        SAEnum(MemoryStatus),
        nullable=False,
        default=MemoryStatus.active,
        index=True,
        comment="记忆状态",
    )
    extra_meta = Column(JSON, nullable=True, comment="附加元数据")
    created_at = Column(
        DateTime, server_default=func.now(), nullable=False, comment="创建时间"
    )
    updated_at = Column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
        comment="更新时间",
    )

    __table_args__ = (
        Index("idx_working_user_session", "user_id", "session_id"),
        Index("idx_working_expires", "expires_at", "status"),
    )

    session = relationship("ChatSession", backref="working_memories")
    notebook = relationship("Notebook", backref="working_memories")


class WorkspaceMemory(Base):
    """
    工作空间记忆表 - 用户偏好和项目配置

    存储用户级别的长期偏好、项目配置、研究习惯等信息。
    这些信息跨越多个会话，帮助用户获得个性化体验。

    Attributes:
        id: 主键 ID
        user_id: 用户 ID
        notebook_id: 关联的笔记本 ID（可选，为空表示全局偏好）
        memory_type: 记忆类型（固定为 workspace）
        category: 记忆分类
        key: 记忆键名
        content: 记忆内容（JSON 格式）
        vector_embedding: 向量嵌入（用于语义检索）
        priority: 优先级
        access_count: 访问次数
        last_accessed_at: 最后访问时间
        status: 记忆状态
        extra_meta: 附加元数据
        created_at: 创建时间
        updated_at: 更新时间
    """

    __tablename__ = "workspace_memories"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, nullable=False, index=True, comment="用户 ID")
    notebook_id = Column(
        BigInteger,
        ForeignKey("notebooks.id"),
        nullable=True,
        index=True,
        comment="关联的笔记本 ID，为空表示全局偏好",
    )
    memory_type = Column(
        SAEnum(MemoryType),
        nullable=False,
        default=MemoryType.workspace,
        comment="记忆类型",
    )
    category = Column(
        SAEnum(MemoryCategory),
        nullable=False,
        index=True,
        comment="记忆分类",
    )
    key = Column(String(255), nullable=False, index=True, comment="记忆键名")
    content = Column(JSON, nullable=False, comment="记忆内容")
    vector_embedding = Column(
        LargeBinary,
        nullable=True,
        comment="向量嵌入（序列化存储）",
    )
    priority = Column(
        SAEnum(MemoryPriority),
        nullable=False,
        default=MemoryPriority.medium,
        comment="优先级",
    )
    access_count = Column(Integer, nullable=False, default=0, comment="访问次数")
    last_accessed_at = Column(DateTime, nullable=True, comment="最后访问时间")
    status = Column(
        SAEnum(MemoryStatus),
        nullable=False,
        default=MemoryStatus.active,
        index=True,
        comment="记忆状态",
    )
    extra_meta = Column(JSON, nullable=True, comment="附加元数据")
    created_at = Column(
        DateTime, server_default=func.now(), nullable=False, comment="创建时间"
    )
    updated_at = Column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
        comment="更新时间",
    )

    __table_args__ = (
        UniqueConstraint("user_id", "notebook_id", "key", name="uq_workspace_user_notebook_key"),
        Index("idx_workspace_user_category", "user_id", "category"),
    )

    notebook = relationship("Notebook", backref="workspace_memories")


class LongTermMemory(Base):
    """
    长期记忆表 - 自动提取的关键信息

    存储从对话中自动提取的重要信息，包括关键事实、决策记录、
    研究洞察等。这些信息经过 LLM 提取和验证，具有较高的可信度。

    Attributes:
        id: 主键 ID
        user_id: 用户 ID
        notebook_id: 关联的笔记本 ID（可选）
        source_session_id: 来源会话 ID
        memory_type: 记忆类型（固定为 long_term）
        category: 记忆分类
        title: 记忆标题
        content: 记忆内容（文本）
        summary: 内容摘要
        vector_embedding: 向量嵌入（用于语义检索）
        priority: 优先级
        confidence: 置信度（0-1，由 LLM 评估）
        source_references: 来源引用（JSON 格式）
        related_memory_ids: 相关记忆 ID 列表
        tags: 标签列表
        access_count: 访问次数
        last_accessed_at: 最后访问时间
        status: 记忆状态
        extra_meta: 附加元数据
        created_at: 创建时间
        updated_at: 更新时间
    """

    __tablename__ = "long_term_memories"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, nullable=False, index=True, comment="用户 ID")
    notebook_id = Column(
        BigInteger,
        ForeignKey("notebooks.id"),
        nullable=True,
        index=True,
        comment="关联的笔记本 ID",
    )
    source_session_id = Column(
        BigInteger,
        ForeignKey("chat_sessions.id"),
        nullable=True,
        index=True,
        comment="来源会话 ID",
    )
    memory_type = Column(
        SAEnum(MemoryType),
        nullable=False,
        default=MemoryType.long_term,
        comment="记忆类型",
    )
    category = Column(
        SAEnum(MemoryCategory),
        nullable=False,
        index=True,
        comment="记忆分类",
    )
    title = Column(String(500), nullable=False, comment="记忆标题")
    content = Column(Text, nullable=False, comment="记忆内容")
    summary = Column(Text, nullable=True, comment="内容摘要")
    vector_embedding = Column(
        LargeBinary,
        nullable=True,
        comment="向量嵌入（序列化存储）",
    )
    priority = Column(
        SAEnum(MemoryPriority),
        nullable=False,
        default=MemoryPriority.medium,
        comment="优先级",
    )
    confidence = Column(
        Float,
        nullable=False,
        default=0.5,
        comment="置信度（0-1）",
    )
    source_references = Column(JSON, nullable=True, comment="来源引用")
    related_memory_ids = Column(JSON, nullable=True, comment="相关记忆 ID 列表")
    tags = Column(JSON, nullable=True, comment="标签列表")
    access_count = Column(Integer, nullable=False, default=0, comment="访问次数")
    last_accessed_at = Column(DateTime, nullable=True, comment="最后访问时间")
    status = Column(
        SAEnum(MemoryStatus),
        nullable=False,
        default=MemoryStatus.active,
        index=True,
        comment="记忆状态",
    )
    extra_meta = Column(JSON, nullable=True, comment="附加元数据")
    created_at = Column(
        DateTime, server_default=func.now(), nullable=False, comment="创建时间"
    )
    updated_at = Column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
        comment="更新时间",
    )

    __table_args__ = (
        Index("idx_longterm_user_category", "user_id", "category"),
        Index("idx_longterm_confidence", "confidence"),
        Index("idx_longterm_status_priority", "status", "priority"),
    )

    notebook = relationship("Notebook", backref="long_term_memories")
    source_session = relationship("ChatSession", backref="long_term_memories")


class MemoryExtraction(Base):
    """
    记忆提取记录表 - 追踪记忆提取过程

    记录每次记忆提取的详细信息，包括提取源、提取结果、
    LLM 响应等。用于审计、调试和优化提取策略。

    Attributes:
        id: 主键 ID
        user_id: 用户 ID
        source_session_id: 来源会话 ID
        extraction_type: 提取类型（post_conversation/scheduled/manual）
        source_messages: 源消息 ID 列表
        extracted_memories: 提取出的记忆 ID 列表
        llm_prompt: 使用的 LLM prompt
        llm_response: LLM 响应原文
        extraction_result: 提取结果（JSON 格式）
        status: 提取状态（success/failed/partial）
        error_message: 错误信息
        duration_ms: 提取耗时（毫秒）
        metadata: 附加元数据
        created_at: 创建时间
    """

    __tablename__ = "memory_extractions"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, nullable=False, index=True, comment="用户 ID")
    source_session_id = Column(
        BigInteger,
        ForeignKey("chat_sessions.id"),
        nullable=True,
        index=True,
        comment="来源会话 ID",
    )
    extraction_type = Column(
        String(50),
        nullable=False,
        index=True,
        comment="提取类型：post_conversation/scheduled/manual",
    )
    source_messages = Column(JSON, nullable=True, comment="源消息 ID 列表")
    extracted_memories = Column(JSON, nullable=True, comment="提取出的记忆 ID 列表")
    llm_prompt = Column(Text, nullable=True, comment="使用的 LLM prompt")
    llm_response = Column(Text, nullable=True, comment="LLM 响应原文")
    extraction_result = Column(JSON, nullable=True, comment="提取结果")
    status = Column(
        String(20),
        nullable=False,
        default="success",
        index=True,
        comment="提取状态：success/failed/partial",
    )
    error_message = Column(Text, nullable=True, comment="错误信息")
    duration_ms = Column(Integer, nullable=True, comment="提取耗时（毫秒）")
    extra_meta = Column(JSON, nullable=True, comment="附加元数据")
    created_at = Column(
        DateTime, server_default=func.now(), nullable=False, comment="创建时间"
    )

    __table_args__ = (
        Index("idx_extraction_user_type", "user_id", "extraction_type"),
        Index("idx_extraction_status", "status"),
    )

    source_session = relationship("ChatSession", backref="memory_extractions")
