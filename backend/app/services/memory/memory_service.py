"""
多层记忆服务 - 核心实现

三层记忆系统：
- WorkingMemory: 对话上下文管理（短期记忆）
- WorkspaceMemory: 用户偏好和项目配置（中期记忆）
- LongTermMemory: 长期记忆提取和检索（长期记忆）

核心功能：
- 三层记忆架构实现
- 记忆自动提取（对话完成后）
- 记忆定期整理（定时任务）
- 记忆遗忘机制
- 向量检索支持

技术栈：
- SQLAlchemy 2.0 ORM
- OpenAI 兼容 API（用于记忆提取）
- Embedding 服务（用于向量检索）
"""

import json
import logging
import pickle
import struct
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Optional

from sqlalchemy import and_, desc, func, or_
from sqlalchemy.orm import Session

from app.config import settings
from app.models.memory import (
    LongTermMemory,
    MemoryCategory,
    MemoryExtraction,
    MemoryPriority,
    MemoryStatus,
    MemoryType,
    WorkspaceMemory,
    WorkingMemory,
)
from app.services.embedding_service import embedding_service
from app.services.llm_service import llm_service

logger = logging.getLogger(__name__)


class ExtractionType(str, Enum):
    """记忆提取类型"""

    post_conversation = "post_conversation"
    scheduled = "scheduled"
    manual = "manual"


class ExtractionStatus(str, Enum):
    """记忆提取状态"""

    success = "success"
    failed = "failed"
    partial = "partial"


def serialize_vector(vector: list[float]) -> bytes:
    """
    将浮点向量序列化为字节序列

    Args:
        vector: 浮点向量

    Returns:
        序列化后的字节序列
    """
    return pickle.dumps(vector)


def deserialize_vector(data: bytes) -> list[float]:
    """
    从字节序列反序列化浮点向量

    Args:
        data: 序列化后的字节序列

    Returns:
        浮点向量
    """
    if data is None:
        return []
    return pickle.loads(data)


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """
    计算两个向量的余弦相似度

    Args:
        vec_a: 向量 A
        vec_b: 向量 B

    Returns:
        余弦相似度（-1 到 1）
    """
    if not vec_a or not vec_b:
        return 0.0

    dot_product = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = sum(a * a for a in vec_a) ** 0.5
    norm_b = sum(b * b for b in vec_b) ** 0.5

    if norm_a == 0 or norm_b == 0:
        return 0.0

    return dot_product / (norm_a * norm_b)


class WorkingMemoryManager:
    """
    工作记忆管理器 - 当前对话上下文管理

    负责管理短期对话上下文，包括：
    - 存储和检索当前会话的上下文信息
    - 上下文窗口的动态裁剪
    - 过期记忆的自动清理

    工作记忆是对话进行时的"短期记忆"，在对话结束后会被提取关键信息
    存入长期记忆，然后被清理。
    """

    def __init__(self, db: Session):
        """
        初始化工作记忆管理器

        Args:
            db: SQLAlchemy 数据库会话
        """
        self.db = db
        self.max_token_budget = 8000
        self.default_ttl_hours = 24

    def create(
        self,
        session_id: int,
        user_id: int,
        category: MemoryCategory,
        key: str,
        content: dict[str, Any],
        notebook_id: Optional[int] = None,
        priority: MemoryPriority = MemoryPriority.medium,
        ttl_hours: Optional[int] = None,
        metadata: Optional[dict[str, Any]] = None,
    ) -> WorkingMemory:
        """
        创建工作记忆

        Args:
            session_id: 聊天会话 ID
            user_id: 用户 ID
            category: 记忆分类
            key: 记忆键名
            content: 记忆内容（字典格式）
            notebook_id: 关联的笔记本 ID
            priority: 优先级
            ttl_hours: 存活时间（小时）
            metadata: 附加元数据

        Returns:
            创建的工作记忆实例
        """
        expires_at = datetime.now() + timedelta(hours=ttl_hours or self.default_ttl_hours)
        token_count = self._estimate_token_count(content)

        memory = WorkingMemory(
            session_id=session_id,
            user_id=user_id,
            notebook_id=notebook_id,
            memory_type=MemoryType.working,
            category=category,
            key=key,
            content=content,
            token_count=token_count,
            priority=priority,
            expires_at=expires_at,
            status=MemoryStatus.active,
            metadata=metadata or {},
        )

        self.db.add(memory)
        self.db.flush()
        logger.debug(
            f"Created working memory: key={key}, session={session_id}, tokens={token_count}"
        )
        return memory

    def get_by_session(
        self,
        session_id: int,
        category: Optional[MemoryCategory] = None,
        status: MemoryStatus = MemoryStatus.active,
    ) -> list[WorkingMemory]:
        """
        获取指定会话的工作记忆

        Args:
            session_id: 聊天会话 ID
            category: 可选的记忆分类过滤
            status: 记忆状态过滤

        Returns:
            工作记忆列表
        """
        query = self.db.query(WorkingMemory).filter(
            and_(
                WorkingMemory.session_id == session_id,
                WorkingMemory.status == status,
                WorkingMemory.expires_at > datetime.now(),
            )
        )

        if category:
            query = query.filter(WorkingMemory.category == category)

        return query.order_by(desc(WorkingMemory.created_at)).all()

    def get_context_for_session(
        self,
        session_id: int,
        max_tokens: Optional[int] = None,
    ) -> list[dict[str, Any]]:
        """
        获取会话的上下文记忆（用于构建 prompt 上下文）

        根据 token 预算动态裁剪记忆，优先保留高优先级记忆。

        Args:
            session_id: 聊天会话 ID
            max_tokens: 最大 token 预算

        Returns:
            上下文记忆列表，每个元素包含 key 和 content
        """
        budget = max_tokens or self.max_token_budget
        memories = self.get_by_session(session_id, status=MemoryStatus.active)

        priority_weights = {
            MemoryPriority.critical: 4,
            MemoryPriority.high: 3,
            MemoryPriority.medium: 2,
            MemoryPriority.low: 1,
        }

        memories.sort(
            key=lambda m: (
                priority_weights.get(m.priority, 0),
                m.created_at,
            ),
            reverse=True,
        )

        context = []
        total_tokens = 0

        for memory in memories:
            token_count = memory.token_count or 0
            if total_tokens + token_count > budget:
                break

            context.append({
                "key": memory.key,
                "category": memory.category.value,
                "content": memory.content,
                "priority": memory.priority.value,
            })
            total_tokens += token_count

        logger.debug(
            f"Loaded {len(context)} context memories for session {session_id} "
            f"(tokens: {total_tokens}/{budget})"
        )
        return context

    def update_content(
        self,
        memory_id: int,
        content: dict[str, Any],
    ) -> Optional[WorkingMemory]:
        """
        更新工作记忆内容

        Args:
            memory_id: 记忆 ID
            content: 新的记忆内容

        Returns:
            更新后的记忆实例，如果不存在则返回 None
        """
        memory = self.db.query(WorkingMemory).filter(
            WorkingMemory.id == memory_id
        ).first()

        if not memory:
            return None

        memory.content = content
        memory.token_count = self._estimate_token_count(content)
        memory.updated_at = datetime.now()

        self.db.flush()
        logger.debug(f"Updated working memory: id={memory_id}")
        return memory

    def archive_expired(self) -> int:
        """
        归档过期的工作记忆

        将已过期的工作记忆标记为 archived 状态。

        Returns:
            归档的记忆数量
        """
        result = self.db.query(WorkingMemory).filter(
            and_(
                WorkingMemory.status == MemoryStatus.active,
                WorkingMemory.expires_at <= datetime.now(),
            )
        ).update(
            {WorkingMemory.status: MemoryStatus.archived},
            synchronize_session="fetch",
        )

        self.db.flush()
        logger.info(f"Archived {result} expired working memories")
        return result

    def cleanup_session(self, session_id: int) -> int:
        """
        清理指定会话的所有工作记忆

        在会话结束并提取长期记忆后调用。

        Args:
            session_id: 聊天会话 ID

        Returns:
            清理的记忆数量
        """
        result = self.db.query(WorkingMemory).filter(
            WorkingMemory.session_id == session_id
        ).update(
            {WorkingMemory.status: MemoryStatus.expired},
            synchronize_session="fetch",
        )

        self.db.flush()
        logger.info(f"Cleaned up {result} working memories for session {session_id}")
        return result

    def _estimate_token_count(self, content: dict[str, Any]) -> int:
        """
        估算内容的 token 数量

        使用简单的字符数估算（中文字符约 1.5 token，英文字符约 0.25 token）。

        Args:
            content: 记忆内容字典

        Returns:
            估算的 token 数量
        """
        text = json.dumps(content, ensure_ascii=False)
        chinese_chars = sum(1 for c in text if "\u4e00" <= c <= "\u9fff")
        other_chars = len(text) - chinese_chars
        return int(chinese_chars * 1.5 + other_chars * 0.25)


class WorkspaceMemoryManager:
    """
    工作空间记忆管理器 - 用户偏好和项目配置

    负责管理用户级别的长期偏好和项目配置，包括：
    - 用户研究偏好（如常用的疾病领域、研究类型等）
    - 项目配置（如项目特定的参数设置）
    - 用户习惯和模式

    工作空间记忆跨越多个会话，为用户提供个性化的体验。
    """

    MEMORY_TTL_HOURS = {
        MemoryPriority.critical: 8760,
        MemoryPriority.high: 4380,
        MemoryPriority.medium: 2190,
        MemoryPriority.low: 730,
    }

    def __init__(self, db: Session):
        """
        初始化工作空间记忆管理器

        Args:
            db: SQLAlchemy 数据库会话
        """
        self.db = db

    def create_or_update(
        self,
        user_id: int,
        category: MemoryCategory,
        key: str,
        content: dict[str, Any],
        notebook_id: Optional[int] = None,
        priority: MemoryPriority = MemoryPriority.medium,
        metadata: Optional[dict[str, Any]] = None,
    ) -> WorkspaceMemory:
        """
        创建或更新工作空间记忆

        如果已存在相同的 user_id + notebook_id + key 组合，则更新；否则创建。

        Args:
            user_id: 用户 ID
            category: 记忆分类
            key: 记忆键名
            content: 记忆内容
            notebook_id: 关联的笔记本 ID
            priority: 优先级
            metadata: 附加元数据

        Returns:
            创建或更新后的记忆实例
        """
        existing = self.db.query(WorkspaceMemory).filter(
            and_(
                WorkspaceMemory.user_id == user_id,
                WorkspaceMemory.notebook_id == notebook_id,
                WorkspaceMemory.key == key,
                WorkspaceMemory.status == MemoryStatus.active,
            )
        ).first()

        if existing:
            existing.content = content
            existing.category = category
            existing.priority = priority
            existing.updated_at = datetime.now()
            self.db.flush()
            logger.debug(f"Updated workspace memory: user={user_id}, key={key}")
            return existing
        else:
            memory = WorkspaceMemory(
                user_id=user_id,
                notebook_id=notebook_id,
                memory_type=MemoryType.workspace,
                category=category,
                key=key,
                content=content,
                priority=priority,
                status=MemoryStatus.active,
                metadata=metadata or {},
            )
            self.db.add(memory)
            self.db.flush()
            logger.debug(f"Created workspace memory: user={user_id}, key={key}")
            return memory

    def get(
        self,
        user_id: int,
        key: str,
        notebook_id: Optional[int] = None,
    ) -> Optional[WorkspaceMemory]:
        """
        获取指定的工作空间记忆

        Args:
            user_id: 用户 ID
            key: 记忆键名
            notebook_id: 关联的笔记本 ID

        Returns:
            记忆实例，如果不存在则返回 None
        """
        query = self.db.query(WorkspaceMemory).filter(
            and_(
                WorkspaceMemory.user_id == user_id,
                WorkspaceMemory.key == key,
                WorkspaceMemory.status == MemoryStatus.active,
            )
        )

        if notebook_id is not None:
            query = query.filter(WorkspaceMemory.notebook_id == notebook_id)
        else:
            query = query.filter(WorkspaceMemory.notebook_id.is_(None))

        memory = query.first()

        if memory:
            memory.access_count = (memory.access_count or 0) + 1
            memory.last_accessed_at = datetime.now()
            self.db.flush()

        return memory

    def get_by_category(
        self,
        user_id: int,
        category: MemoryCategory,
        notebook_id: Optional[int] = None,
        limit: int = 50,
    ) -> list[WorkspaceMemory]:
        """
        获取指定分类的所有工作空间记忆

        Args:
            user_id: 用户 ID
            category: 记忆分类
            notebook_id: 可选的笔记本 ID 过滤
            limit: 返回数量限制

        Returns:
            记忆列表
        """
        query = self.db.query(WorkspaceMemory).filter(
            and_(
                WorkspaceMemory.user_id == user_id,
                WorkspaceMemory.category == category,
                WorkspaceMemory.status == MemoryStatus.active,
            )
        )

        if notebook_id is not None:
            query = query.filter(WorkspaceMemory.notebook_id == notebook_id)

        return query.order_by(
            desc(WorkspaceMemory.priority),
            desc(WorkspaceMemory.updated_at),
        ).limit(limit).all()

    def get_all_for_user(
        self,
        user_id: int,
        notebook_id: Optional[int] = None,
    ) -> list[WorkspaceMemory]:
        """
        获取用户的所有工作空间记忆

        Args:
            user_id: 用户 ID
            notebook_id: 可选的笔记本 ID 过滤

        Returns:
            记忆列表
        """
        query = self.db.query(WorkspaceMemory).filter(
            and_(
                WorkspaceMemory.user_id == user_id,
                WorkspaceMemory.status == MemoryStatus.active,
            )
        )

        if notebook_id is not None:
            query = query.filter(WorkspaceMemory.notebook_id == notebook_id)

        return query.order_by(desc(WorkspaceMemory.updated_at)).all()

    def delete(
        self,
        user_id: int,
        key: str,
        notebook_id: Optional[int] = None,
    ) -> bool:
        """
        删除工作空间记忆（标记为 suppressed）

        Args:
            user_id: 用户 ID
            key: 记忆键名
            notebook_id: 可选的笔记本 ID

        Returns:
            是否成功删除
        """
        query = self.db.query(WorkspaceMemory).filter(
            and_(
                WorkspaceMemory.user_id == user_id,
                WorkspaceMemory.key == key,
                WorkspaceMemory.status == MemoryStatus.active,
            )
        )

        if notebook_id is not None:
            query = query.filter(WorkspaceMemory.notebook_id == notebook_id)

        memory = query.first()
        if memory:
            memory.status = MemoryStatus.suppressed
            memory.updated_at = datetime.now()
            self.db.flush()
            logger.info(f"Suppressed workspace memory: user={user_id}, key={key}")
            return True

        return False

    def cleanup_unused(
        self,
        days_threshold: int = 180,
    ) -> int:
        """
        清理长期未使用的工作空间记忆

        Args:
            days_threshold: 未使用天数阈值

        Returns:
            清理的记忆数量
        """
        threshold_date = datetime.now() - timedelta(days=days_threshold)

        result = self.db.query(WorkspaceMemory).filter(
            and_(
                WorkspaceMemory.status == MemoryStatus.active,
                WorkspaceMemory.priority == MemoryPriority.low,
                or_(
                    WorkspaceMemory.last_accessed_at.is_(None),
                    WorkspaceMemory.last_accessed_at <= threshold_date,
                ),
            )
        ).update(
            {WorkspaceMemory.status: MemoryStatus.archived},
            synchronize_session="fetch",
        )

        self.db.flush()
        logger.info(f"Archived {result} unused workspace memories (>{days_threshold} days)")
        return result


class LongTermMemoryManager:
    """
    长期记忆管理器 - 自动提取的关键信息

    负责管理从对话中自动提取的长期记忆，包括：
    - 关键事实的存储和检索
    - 决策记录的持久化
    - 研究洞察的积累
    - 基于向量的语义检索

    长期记忆具有较高的可信度（经过 LLM 提取和验证），
    会跨越所有会话长期保存。
    """

    def __init__(self, db: Session):
        """
        初始化长期记忆管理器

        Args:
            db: SQLAlchemy 数据库会话
        """
        self.db = db

    def create(
        self,
        user_id: int,
        category: MemoryCategory,
        title: str,
        content: str,
        summary: Optional[str] = None,
        notebook_id: Optional[int] = None,
        source_session_id: Optional[int] = None,
        priority: MemoryPriority = MemoryPriority.medium,
        confidence: float = 0.5,
        source_references: Optional[list[dict]] = None,
        tags: Optional[list[str]] = None,
        metadata: Optional[dict[str, Any]] = None,
        compute_embedding: bool = True,
    ) -> LongTermMemory:
        """
        创建长期记忆

        Args:
            user_id: 用户 ID
            category: 记忆分类
            title: 记忆标题
            content: 记忆内容
            summary: 内容摘要
            notebook_id: 关联的笔记本 ID
            source_session_id: 来源会话 ID
            priority: 优先级
            confidence: 置信度（0-1）
            source_references: 来源引用
            tags: 标签列表
            metadata: 附加元数据
            compute_embedding: 是否计算向量嵌入

        Returns:
            创建的长期记忆实例
        """
        vector_embedding = None
        if compute_embedding and content:
            try:
                vector = embedding_service.embed_text(content[:4000])
                vector_embedding = serialize_vector(vector)
            except Exception as e:
                logger.warning(f"Failed to compute embedding for memory: {e}")

        memory = LongTermMemory(
            user_id=user_id,
            notebook_id=notebook_id,
            source_session_id=source_session_id,
            memory_type=MemoryType.long_term,
            category=category,
            title=title,
            content=content,
            summary=summary,
            vector_embedding=vector_embedding,
            priority=priority,
            confidence=confidence,
            source_references=source_references or [],
            related_memory_ids=[],
            tags=tags or [],
            status=MemoryStatus.active,
            metadata=metadata or {},
        )

        self.db.add(memory)
        self.db.flush()

        self._update_related_memories(memory)

        logger.info(
            f"Created long-term memory: id={memory.id}, title={title}, "
            f"confidence={confidence:.2f}"
        )
        return memory

    def search_by_semantic(
        self,
        user_id: int,
        query: str,
        category: Optional[MemoryCategory] = None,
        notebook_id: Optional[int] = None,
        top_k: int = 10,
        min_confidence: float = 0.3,
    ) -> list[dict[str, Any]]:
        """
        基于语义相似度搜索长期记忆

        使用 embedding 向量进行语义检索，返回与查询最相关的记忆。

        Args:
            user_id: 用户 ID
            query: 查询文本
            category: 可选的记忆分类过滤
            notebook_id: 可选的笔记本 ID 过滤
            top_k: 返回结果数量
            min_confidence: 最低置信度阈值

        Returns:
            搜索结果列表，每个结果包含记忆信息和相似度分数
        """
        try:
            query_vector = embedding_service.embed_text(query)
        except Exception as e:
            logger.error(f"Failed to embed query: {e}")
            return []

        memories = self.db.query(LongTermMemory).filter(
            and_(
                LongTermMemory.user_id == user_id,
                LongTermMemory.status == MemoryStatus.active,
                LongTermMemory.confidence >= min_confidence,
                LongTermMemory.vector_embedding.isnot(None),
            )
        )

        if category:
            memories = memories.filter(LongTermMemory.category == category)

        if notebook_id is not None:
            memories = memories.filter(LongTermMemory.notebook_id == notebook_id)

        memories = memories.all()

        results = []
        for memory in memories:
            memory_vector = deserialize_vector(memory.vector_embedding)
            similarity = cosine_similarity(query_vector, memory_vector)

            if similarity > 0:
                results.append({
                    "memory": memory,
                    "similarity": similarity,
                })

        results.sort(key=lambda x: x["similarity"], reverse=True)

        for result in results[:top_k]:
            result["memory"].access_count = (result["memory"].access_count or 0) + 1
            result["memory"].last_accessed_at = datetime.now()

        self.db.flush()

        logger.debug(
            f"Semantic search returned {min(len(results), top_k)} results "
            f"for user {user_id}"
        )
        return results[:top_k]

    def search_by_keyword(
        self,
        user_id: int,
        keyword: str,
        category: Optional[MemoryCategory] = None,
        notebook_id: Optional[int] = None,
        top_k: int = 20,
        min_confidence: float = 0.3,
    ) -> list[LongTermMemory]:
        """
        基于关键词搜索长期记忆

        Args:
            user_id: 用户 ID
            keyword: 搜索关键词
            category: 可选的记忆分类过滤
            notebook_id: 可选的笔记本 ID 过滤
            top_k: 返回结果数量
            min_confidence: 最低置信度阈值

        Returns:
            匹配的记忆列表
        """
        query = self.db.query(LongTermMemory).filter(
            and_(
                LongTermMemory.user_id == user_id,
                LongTermMemory.status == MemoryStatus.active,
                LongTermMemory.confidence >= min_confidence,
                or_(
                    LongTermMemory.title.contains(keyword),
                    LongTermMemory.content.contains(keyword),
                    LongTermMemory.summary.contains(keyword),
                ),
            )
        )

        if category:
            query = query.filter(LongTermMemory.category == category)

        if notebook_id is not None:
            query = query.filter(LongTermMemory.notebook_id == notebook_id)

        results = query.order_by(
            desc(LongTermMemory.confidence),
            desc(LongTermMemory.updated_at),
        ).limit(top_k).all()

        for memory in results:
            memory.access_count = (memory.access_count or 0) + 1
            memory.last_accessed_at = datetime.now()

        self.db.flush()
        return results

    def get_by_category(
        self,
        user_id: int,
        category: MemoryCategory,
        notebook_id: Optional[int] = None,
        limit: int = 50,
        min_confidence: float = 0.0,
    ) -> list[LongTermMemory]:
        """
        获取指定分类的长期记忆

        Args:
            user_id: 用户 ID
            category: 记忆分类
            notebook_id: 可选的笔记本 ID 过滤
            limit: 返回数量限制
            min_confidence: 最低置信度阈值

        Returns:
            记忆列表
        """
        query = self.db.query(LongTermMemory).filter(
            and_(
                LongTermMemory.user_id == user_id,
                LongTermMemory.category == category,
                LongTermMemory.status == MemoryStatus.active,
                LongTermMemory.confidence >= min_confidence,
            )
        )

        if notebook_id is not None:
            query = query.filter(LongTermMemory.notebook_id == notebook_id)

        return query.order_by(
            desc(LongTermMemory.confidence),
            desc(LongTermMemory.updated_at),
        ).limit(limit).all()

    def get_by_id(self, memory_id: int, user_id: int) -> Optional[LongTermMemory]:
        """
        根据 ID 获取长期记忆

        Args:
            memory_id: 记忆 ID
            user_id: 用户 ID（用于权限验证）

        Returns:
            记忆实例，如果不存在则返回 None
        """
        memory = self.db.query(LongTermMemory).filter(
            and_(
                LongTermMemory.id == memory_id,
                LongTermMemory.user_id == user_id,
                LongTermMemory.status == MemoryStatus.active,
            )
        ).first()

        if memory:
            memory.access_count = (memory.access_count or 0) + 1
            memory.last_accessed_at = datetime.now()
            self.db.flush()

        return memory

    def update(
        self,
        memory_id: int,
        user_id: int,
        content: Optional[str] = None,
        title: Optional[str] = None,
        confidence: Optional[float] = None,
        tags: Optional[list[str]] = None,
    ) -> Optional[LongTermMemory]:
        """
        更新长期记忆

        Args:
            memory_id: 记忆 ID
            user_id: 用户 ID
            content: 新的内容
            title: 新的标题
            confidence: 新的置信度
            tags: 新的标签列表

        Returns:
            更新后的记忆实例，如果不存在则返回 None
        """
        memory = self.db.query(LongTermMemory).filter(
            and_(
                LongTermMemory.id == memory_id,
                LongTermMemory.user_id == user_id,
            )
        ).first()

        if not memory:
            return None

        if content is not None:
            memory.content = content
            try:
                vector = embedding_service.embed_text(content[:4000])
                memory.vector_embedding = serialize_vector(vector)
            except Exception as e:
                logger.warning(f"Failed to re-compute embedding: {e}")

        if title is not None:
            memory.title = title

        if confidence is not None:
            memory.confidence = confidence

        if tags is not None:
            memory.tags = tags

        memory.updated_at = datetime.now()
        self.db.flush()

        return memory

    def suppress(
        self,
        memory_id: int,
        user_id: int,
        reason: str = "",
    ) -> bool:
        """
        抑制长期记忆（标记为 suppressed）

        用于记忆整理过程中淘汰低价值记忆。

        Args:
            memory_id: 记忆 ID
            user_id: 用户 ID
            reason: 抑制原因

        Returns:
            是否成功抑制
        """
        memory = self.db.query(LongTermMemory).filter(
            and_(
                LongTermMemory.id == memory_id,
                LongTermMemory.user_id == user_id,
                LongTermMemory.status == MemoryStatus.active,
            )
        ).first()

        if memory:
            memory.status = MemoryStatus.suppressed
            memory.extra_meta = {
                **(memory.extra_meta or {}),
                "suppressed_reason": reason,
                "suppressed_at": datetime.now().isoformat(),
            }
            self.db.flush()
            logger.info(f"Suppressed long-term memory: id={memory_id}, reason={reason}")
            return True

        return False

    def merge_duplicates(self, memory_ids: list[int]) -> Optional[LongTermMemory]:
        """
        合并重复的记忆

        将多个相似记忆合并为一条，保留最高置信度的信息。

        Args:
            memory_ids: 要合并的记忆 ID 列表

        Returns:
            合并后的记忆实例
        """
        if len(memory_ids) < 2:
            return None

        memories = self.db.query(LongTermMemory).filter(
            LongTermMemory.id.in_(memory_ids)
        ).all()

        if not memories:
            return None

        primary = max(memories, key=lambda m: m.confidence)
        others = [m for m in memories if m.id != primary.id]

        contents = [primary.content]
        for other in others:
            if other.content and other.content not in contents:
                contents.append(other.content)
            other.status = MemoryStatus.archived
            other.extra_meta = {
                **(other.extra_meta or {}),
                "merged_into": primary.id,
            }

        primary.content = "\n\n---\n\n".join(contents)
        primary.related_memory_ids = [
            m.id for m in others
        ]
        primary.updated_at = datetime.now()

        self.db.flush()
        logger.info(f"Merged {len(memories)} memories into id={primary.id}")
        return primary

    def _update_related_memories(self, memory: LongTermMemory) -> None:
        """
        更新相关记忆链接

        基于标题和内容的相似度，自动发现并链接相关记忆。

        Args:
            memory: 新创建的记忆实例
        """
        if not memory.title:
            return

        related = self.db.query(LongTermMemory).filter(
            and_(
                LongTermMemory.user_id == memory.user_id,
                LongTermMemory.status == MemoryStatus.active,
                LongTermMemory.id != memory.id,
                or_(
                    LongTermMemory.title.contains(memory.title[:20]),
                    LongTermMemory.content.contains(memory.content[:100]) if memory.content else False,
                ),
            )
        ).limit(5).all()

        if related:
            memory.related_memory_ids = [m.id for m in related]

            for rel in related:
                existing_ids = rel.related_memory_ids or []
                if memory.id not in existing_ids:
                    rel.related_memory_ids = existing_ids + [memory.id]

    def cleanup_low_confidence(
        self,
        days_threshold: int = 90,
        min_confidence: float = 0.3,
    ) -> int:
        """
        清理低置信度的长期记忆

        Args:
            days_threshold: 创建时间阈值（天）
            min_confidence: 最低置信度阈值

        Returns:
            清理的记忆数量
        """
        threshold_date = datetime.now() - timedelta(days=days_threshold)

        result = self.db.query(LongTermMemory).filter(
            and_(
                LongTermMemory.status == MemoryStatus.active,
                LongTermMemory.confidence < min_confidence,
                LongTermMemory.created_at <= threshold_date,
                LongTermMemory.access_count <= 1,
            )
        ).update(
            {LongTermMemory.status: MemoryStatus.archived},
            synchronize_session="fetch",
        )

        self.db.flush()
        logger.info(
            f"Archived {result} low-confidence long-term memories "
            f"(confidence<{min_confidence}, age>{days_threshold}d)"
        )
        return result

    def cleanup_unused(
        self,
        days_threshold: int = 365,
    ) -> int:
        """
        清理长期未使用的记忆

        Args:
            days_threshold: 未使用天数阈值

        Returns:
            清理的记忆数量
        """
        threshold_date = datetime.now() - timedelta(days=days_threshold)

        result = self.db.query(LongTermMemory).filter(
            and_(
                LongTermMemory.status == MemoryStatus.active,
                LongTermMemory.priority == MemoryPriority.low,
                or_(
                    LongTermMemory.last_accessed_at.is_(None),
                    LongTermMemory.last_accessed_at <= threshold_date,
                ),
            )
        ).update(
            {LongTermMemory.status: MemoryStatus.archived},
            synchronize_session="fetch",
        )

        self.db.flush()
        logger.info(
            f"Archived {result} unused long-term memories (>{days_threshold} days)"
        )
        return result


class MemoryExtractionService:
    """
    记忆提取服务 - 从对话中自动提取关键信息

    使用 LLM 分析对话内容，提取有价值的信息并存储为长期记忆。
    支持对话后自动提取、定时提取和手动触发提取。
    """

    EXTRACTION_PROMPT_TEMPLATE = """
你是一个专业的记忆提取助手。请分析以下对话内容，提取有价值的信息并存储为长期记忆。

请提取以下类型的信息：
1. 关键事实（key_fact）：重要的医学事实、数据、统计信息
2. 决策记录（decision_record）：用户做出的决策或选择
3. 研究洞察（research_insight）：研究过程中的重要发现或见解
4. 用户偏好（user_preference）：用户的研究偏好、习惯或倾向
5. 系统知识（system_knowledge）：关于研究系统、流程或工具的知识

对于每条提取的记忆，请提供：
- title: 简短的标题（不超过 50 字）
- category: 记忆分类（key_fact/decision_record/research_insight/user_preference/system_knowledge）
- content: 详细内容
- summary: 摘要（不超过 100 字）
- priority: 优先级（critical/high/medium/low）
- confidence: 置信度（0-1 之间的小数，表示你对这条信息准确性的信心）
- tags: 相关标签列表（最多 5 个）

请以 JSON 格式返回，格式如下：
{{
    "memories": [
        {{
            "title": "标题",
            "category": "分类",
            "content": "详细内容",
            "summary": "摘要",
            "priority": "优先级",
            "confidence": 0.85,
            "tags": ["标签1", "标签2"]
        }}
    ]
}}

对话内容：
{conversation_text}

注意：
- 只提取真正有价值的信息，避免提取琐碎内容
- 如果对话中没有值得提取的信息，返回空列表
- 确保提取的信息准确反映对话内容
- 优先级分配要合理，critical 和 high 应该留给最重要的信息
"""

    def __init__(self, db: Session):
        """
        初始化记忆提取服务

        Args:
            db: SQLAlchemy 数据库会话
        """
        self.db = db
        self.long_term_manager = LongTermMemoryManager(db)

    def extract_from_session(
        self,
        user_id: int,
        session_id: int,
        conversation_text: str,
        notebook_id: Optional[int] = None,
    ) -> MemoryExtraction:
        """
        从对话会话中提取记忆

        Args:
            user_id: 用户 ID
            session_id: 聊天会话 ID
            conversation_text: 对话文本
            notebook_id: 关联的笔记本 ID

        Returns:
            记忆提取记录
        """
        start_time = datetime.now()
        extraction = MemoryExtraction(
            user_id=user_id,
            source_session_id=session_id,
            extraction_type=ExtractionType.post_conversation.value,
            status=ExtractionStatus.success.value,
        )

        self.db.add(extraction)
        self.db.flush()

        try:
            prompt = self.EXTRACTION_PROMPT_TEMPLATE.format(
                conversation_text=conversation_text[:8000]
            )
            extraction.llm_prompt = prompt[:4000]

            result = llm_service.extract_json(
                prompt=prompt,
                system_prompt="你是一个专业的记忆提取助手。请严格返回 JSON 格式，不要包含任何其他文本。",
                temperature=0.3,
            )

            extraction.llm_response = json.dumps(result, ensure_ascii=False)[:2000] if result else ""

            if not result or "memories" not in result:
                extraction.status = ExtractionStatus.partial.value
                extraction.extraction_result = {"error": "No memories extracted"}
                extraction.duration_ms = int((datetime.now() - start_time).total_seconds() * 1000)
                self.db.flush()
                return extraction

            extracted_ids = []
            for memory_data in result["memories"]:
                try:
                    category = MemoryCategory(memory_data.get("category", "key_fact"))
                    priority = MemoryPriority(memory_data.get("priority", "medium"))

                    memory = self.long_term_manager.create(
                        user_id=user_id,
                        category=category,
                        title=memory_data["title"],
                        content=memory_data["content"],
                        summary=memory_data.get("summary"),
                        notebook_id=notebook_id,
                        source_session_id=session_id,
                        priority=priority,
                        confidence=memory_data.get("confidence", 0.5),
                        tags=memory_data.get("tags", []),
                    )
                    extracted_ids.append(memory.id)
                except Exception as e:
                    logger.warning(f"Failed to create memory from extraction: {e}")

            extraction.extracted_memories = extracted_ids
            extraction.extraction_result = {
                "total_extracted": len(extracted_ids),
                "categories": list(set(
                    m.get("category", "key_fact")
                    for m in result["memories"]
                    if m.get("category")
                )),
            }

            if not extracted_ids:
                extraction.status = ExtractionStatus.partial.value

        except Exception as e:
            logger.error(f"Memory extraction failed: {e}")
            extraction.status = ExtractionStatus.failed.value
            extraction.error_message = str(e)[:1000]

        extraction.duration_ms = int((datetime.now() - start_time).total_seconds() * 1000)
        self.db.flush()

        logger.info(
            f"Memory extraction completed: session={session_id}, "
            f"extracted={len(extraction.extracted_memories or [])}, "
            f"duration={extraction.duration_ms}ms"
        )
        return extraction

    def extract_from_text(
        self,
        user_id: int,
        text: str,
        notebook_id: Optional[int] = None,
        source_session_id: Optional[int] = None,
    ) -> MemoryExtraction:
        """
        从纯文本中提取记忆

        Args:
            user_id: 用户 ID
            text: 源文本
            notebook_id: 关联的笔记本 ID
            source_session_id: 可选的来源会话 ID

        Returns:
            记忆提取记录
        """
        start_time = datetime.now()
        extraction = MemoryExtraction(
            user_id=user_id,
            source_session_id=source_session_id,
            extraction_type=ExtractionType.manual.value,
            status=ExtractionStatus.success.value,
        )

        self.db.add(extraction)
        self.db.flush()

        try:
            prompt = self.EXTRACTION_PROMPT_TEMPLATE.format(conversation_text=text[:8000])
            extraction.llm_prompt = prompt[:4000]

            result = llm_service.extract_json(
                prompt=prompt,
                system_prompt="你是一个专业的记忆提取助手。请严格返回 JSON 格式。",
                temperature=0.3,
            )

            if not result or "memories" not in result:
                extraction.status = ExtractionStatus.partial.value
                extraction.extraction_result = {"error": "No memories extracted"}
                extraction.duration_ms = int((datetime.now() - start_time).total_seconds() * 1000)
                self.db.flush()
                return extraction

            extracted_ids = []
            for memory_data in result["memories"]:
                try:
                    category = MemoryCategory(memory_data.get("category", "key_fact"))
                    priority = MemoryPriority(memory_data.get("priority", "medium"))

                    memory = self.long_term_manager.create(
                        user_id=user_id,
                        category=category,
                        title=memory_data["title"],
                        content=memory_data["content"],
                        summary=memory_data.get("summary"),
                        notebook_id=notebook_id,
                        source_session_id=source_session_id,
                        priority=priority,
                        confidence=memory_data.get("confidence", 0.5),
                        tags=memory_data.get("tags", []),
                    )
                    extracted_ids.append(memory.id)
                except Exception as e:
                    logger.warning(f"Failed to create memory from text extraction: {e}")

            extraction.extracted_memories = extracted_ids
            extraction.extraction_result = {"total_extracted": len(extracted_ids)}

        except Exception as e:
            logger.error(f"Text memory extraction failed: {e}")
            extraction.status = ExtractionStatus.failed.value
            extraction.error_message = str(e)[:1000]

        extraction.duration_ms = int((datetime.now() - start_time).total_seconds() * 1000)
        self.db.flush()
        return extraction

    def get_extractions(
        self,
        user_id: int,
        session_id: Optional[int] = None,
        extraction_type: Optional[str] = None,
        limit: int = 50,
    ) -> list[MemoryExtraction]:
        """
        获取用户的记忆提取记录

        Args:
            user_id: 用户 ID
            session_id: 可选的会话 ID 过滤
            extraction_type: 可选的提取类型过滤
            limit: 返回数量限制

        Returns:
            提取记录列表
        """
        query = self.db.query(MemoryExtraction).filter(
            MemoryExtraction.user_id == user_id
        )

        if session_id:
            query = query.filter(MemoryExtraction.source_session_id == session_id)

        if extraction_type:
            query = query.filter(MemoryExtraction.extraction_type == extraction_type)

        return query.order_by(desc(MemoryExtraction.created_at)).limit(limit).all()


class MemoryService:
    """
    多层记忆服务 - 统一入口

    整合三层记忆架构，提供统一的记忆管理接口：
    - WorkingMemory: 当前对话上下文（短期）
    - WorkspaceMemory: 用户偏好和项目配置（中期）
    - LongTermMemory: 自动提取的关键信息（长期）

    核心功能：
    - 记忆的创建、查询、更新、删除
    - 对话后自动记忆提取
    - 记忆定期整理和遗忘
    - 向量语义检索

    使用示例：
        memory_service = MemoryService(db)

        # 创建工作记忆
        memory_service.working.create(
            session_id=1, user_id=1,
            category=MemoryCategory.conversation_context,
            key="current_topic", content={"topic": "肺癌治疗"}
        )

        # 创建工作空间记忆
        memory_service.workspace.create_or_update(
            user_id=1, category=MemoryCategory.user_preference,
            key="preferred_therapeutic_area",
            content={"area": "肿瘤学"}
        )

        # 创建长期记忆
        memory_service.long_term.create(
            user_id=1, category=MemoryCategory.key_fact,
            title="PD-1 抑制剂疗效数据",
            content="ORR 达到 45%..."
        )

        # 语义检索
        results = memory_service.long_term.search_by_semantic(
            user_id=1, query="免疫治疗效果"
        )

        # 对话后提取记忆
        memory_service.extraction.extract_from_session(
            user_id=1, session_id=1,
            conversation_text="用户讨论了肺癌治疗方案..."
        )
    """

    def __init__(self, db: Session):
        """
        初始化记忆服务

        Args:
            db: SQLAlchemy 数据库会话
        """
        self.db = db
        self.working = WorkingMemoryManager(db)
        self.workspace = WorkspaceMemoryManager(db)
        self.long_term = LongTermMemoryManager(db)
        self.extraction = MemoryExtractionService(db)

    def build_context_for_chat(
        self,
        user_id: int,
        session_id: int,
        query: str,
        notebook_id: Optional[int] = None,
        max_working_memories: int = 20,
        max_workspace_memories: int = 10,
        max_long_term_memories: int = 10,
    ) -> dict[str, Any]:
        """
        为聊天构建完整的上下文

        整合三层记忆，返回与查询最相关的上下文信息。

        Args:
            user_id: 用户 ID
            session_id: 当前会话 ID
            query: 用户查询
            notebook_id: 关联的笔记本 ID
            max_working_memories: 最大工作记忆数量
            max_workspace_memories: 最大工作空间记忆数量
            max_long_term_memories: 最大长期记忆数量

        Returns:
            包含三层记忆上下文的字典
        """
        working_context = self.working.get_context_for_session(session_id)

        workspace_memories = self.workspace.get_all_for_user(user_id, notebook_id)
        workspace_context = [
            {
                "key": m.key,
                "category": m.category.value,
                "content": m.content,
            }
            for m in workspace_memories[:max_workspace_memories]
        ]

        semantic_results = self.long_term.search_by_semantic(
            user_id=user_id,
            query=query,
            notebook_id=notebook_id,
            top_k=max_long_term_memories,
        )
        long_term_context = [
            {
                "title": r["memory"].title,
                "content": r["memory"].content,
                "summary": r["memory"].summary,
                "category": r["memory"].category.value,
                "similarity": r["similarity"],
            }
            for r in semantic_results
        ]

        context = {
            "working": working_context[:max_working_memories],
            "workspace": workspace_context,
            "long_term": long_term_context,
            "total_memories": (
                len(working_context) + len(workspace_context) + len(long_term_context)
            ),
        }

        logger.debug(
            f"Built context for user {user_id}, session {session_id}: "
            f"working={len(context['working'])}, "
            f"workspace={len(context['workspace'])}, "
            f"long_term={len(context['long_term'])}"
        )
        return context

    def run_maintenance(
        self,
        archive_working_hours: int = 24,
        archive_workspace_days: int = 180,
        archive_longterm_low_conf_days: int = 90,
        archive_longterm_unused_days: int = 365,
    ) -> dict[str, int]:
        """
        运行记忆维护任务

        定期执行记忆整理，包括：
        - 归档过期的工作记忆
        - 清理长期未使用的工作空间记忆
        - 清理低置信度的长期记忆
        - 清理长期未使用的长期记忆

        建议每天执行一次。

        Args:
            archive_working_hours: 工作记忆归档时间（小时）
            archive_workspace_days: 工作空间记忆未使用归档天数
            archive_longterm_low_conf_days: 长期记忆低置信度归档天数
            archive_longterm_unused_days: 长期记忆未使用归档天数

        Returns:
            维护统计信息
        """
        logger.info("Starting memory maintenance...")

        working_archived = self.working.archive_expired()
        workspace_archived = self.workspace.cleanup_unused(archive_workspace_days)
        longterm_low_conf_archived = self.long_term.cleanup_low_confidence(
            days_threshold=archive_longterm_low_conf_days,
            min_confidence=0.3,
        )
        longterm_unused_archived = self.long_term.cleanup_unused(
            days_threshold=archive_longterm_unused_days,
        )

        stats = {
            "working_archived": working_archived,
            "workspace_archived": workspace_archived,
            "longterm_low_conf_archived": longterm_low_conf_archived,
            "longterm_unused_archived": longterm_unused_archived,
            "total_archived": (
                working_archived
                + workspace_archived
                + longterm_low_conf_archived
                + longterm_unused_archived
            ),
        }

        logger.info(f"Memory maintenance completed: {stats}")
        return stats


memory_service_factory = lambda db: MemoryService(db)
