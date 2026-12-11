from datetime import datetime
from typing import Optional
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func
import logging

from app.models.notebook import Notebook, NotebookMember, MemberRole
from app.models.document import Document

logger = logging.getLogger(__name__)


class NotebookService:
    """Notebook CRUD 和成员管理服务"""

    def create_notebook(
        self,
        db: Session,
        name: str,
        created_by: int,
        description: Optional[str] = None,
        disease_area: Optional[str] = None,
    ) -> Notebook:
        """创建笔记本，创建者自动成为 owner"""
        notebook = Notebook(
            name=name,
            description=description,
            disease_area=disease_area,
            created_by=created_by,
        )
        db.add(notebook)
        db.flush()

        # 创建者自动成为 owner
        member = NotebookMember(
            notebook_id=notebook.id,
            user_id=created_by,
            role=MemberRole.owner,
        )
        db.add(member)
        db.commit()
        db.refresh(notebook)
        logger.info(f"Notebook created: id={notebook.id}, name={name}, created_by={created_by}")
        return notebook

    def get_notebook(self, db: Session, notebook_id: int, include_deleted: bool = False) -> Optional[Notebook]:
        """根据 ID 获取笔记本"""
        query = db.query(Notebook).options(
            joinedload(Notebook.documents),
            joinedload(Notebook.members),
        ).filter(Notebook.id == notebook_id)
        if not include_deleted:
            query = query.filter(Notebook.is_deleted.is_(False))
        return query.first()

    def list_notebooks(
        self,
        db: Session,
        user_id: Optional[int] = None,
        disease_area: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Notebook], int]:
        """获取笔记本列表，支持筛选和分页"""
        query = db.query(Notebook).filter(Notebook.is_deleted.is_(False))

        if user_id:
            query = query.join(NotebookMember).filter(NotebookMember.user_id == user_id)
        if disease_area:
            query = query.filter(Notebook.disease_area == disease_area)

        total = query.count()
        notebooks = (
            query.order_by(Notebook.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return notebooks, total

    def update_notebook(
        self,
        db: Session,
        notebook_id: int,
        name: Optional[str] = None,
        description: Optional[str] = None,
        disease_area: Optional[str] = None,
    ) -> Optional[Notebook]:
        """更新笔记本信息"""
        notebook = db.query(Notebook).filter(
            Notebook.id == notebook_id, Notebook.is_deleted.is_(False)
        ).first()
        if not notebook:
            return None

        if name is not None:
            notebook.name = name
        if description is not None:
            notebook.description = description
        if disease_area is not None:
            notebook.disease_area = disease_area

        db.commit()
        db.refresh(notebook)
        logger.info(f"Notebook updated: id={notebook_id}")
        return notebook

    def delete_notebook(self, db: Session, notebook_id: int, deleted_by: Optional[int] = None) -> bool:
        """软删除笔记本：仅标记删除，不物理删除笔记本、文档或成员数据。

        之前的实现会级联硬删除 Document 和 NotebookMember 记录，一旦执行不可恢复，
        且没有留下"删除前是什么样"的记录。软删除后数据仍在数据库中，可审计、可恢复。
        """
        notebook = db.query(Notebook).filter(
            Notebook.id == notebook_id, Notebook.is_deleted.is_(False)
        ).first()
        if not notebook:
            return False

        notebook.is_deleted = True
        notebook.deleted_at = datetime.utcnow()
        notebook.deleted_by = deleted_by
        db.commit()
        logger.info(f"Notebook soft-deleted: id={notebook_id}, deleted_by={deleted_by}")
        return True

    def get_members(self, db: Session, notebook_id: int) -> list[NotebookMember]:
        """获取笔记本成员列表"""
        return (
            db.query(NotebookMember)
            .filter(NotebookMember.notebook_id == notebook_id)
            .order_by(NotebookMember.joined_at)
            .all()
        )

    def add_member(
        self,
        db: Session,
        notebook_id: int,
        user_id: int,
        role: MemberRole = MemberRole.readonly,
    ) -> Optional[NotebookMember]:
        """添加笔记本成员"""
        # 检查是否已存在
        existing = (
            db.query(NotebookMember)
            .filter(NotebookMember.notebook_id == notebook_id, NotebookMember.user_id == user_id)
            .first()
        )
        if existing:
            logger.warning(
                f"User {user_id} already member of notebook {notebook_id}"
            )
            return existing

        notebook = db.query(Notebook).filter(Notebook.id == notebook_id).first()
        if not notebook:
            return None

        member = NotebookMember(
            notebook_id=notebook_id,
            user_id=user_id,
            role=role,
        )
        db.add(member)
        db.commit()
        db.refresh(member)
        logger.info(f"Member added: notebook_id={notebook_id}, user_id={user_id}, role={role}")
        return member

    def update_member_role(
        self,
        db: Session,
        notebook_id: int,
        user_id: int,
        role: MemberRole,
    ) -> Optional[NotebookMember]:
        """更新成员角色"""
        member = (
            db.query(NotebookMember)
            .filter(NotebookMember.notebook_id == notebook_id, NotebookMember.user_id == user_id)
            .first()
        )
        if not member:
            return None

        member.role = role
        db.commit()
        db.refresh(member)
        logger.info(
            f"Member role updated: notebook_id={notebook_id}, user_id={user_id}, role={role}"
        )
        return member

    def remove_member(self, db: Session, notebook_id: int, user_id: int) -> bool:
        """移除成员，不允许移除 owner"""
        member = (
            db.query(NotebookMember)
            .filter(NotebookMember.notebook_id == notebook_id, NotebookMember.user_id == user_id)
            .first()
        )
        if not member:
            return False

        if member.role == MemberRole.owner:
            logger.warning(f"Cannot remove owner from notebook {notebook_id}")
            return False

        db.delete(member)
        db.commit()
        logger.info(f"Member removed: notebook_id={notebook_id}, user_id={user_id}")
        return True

    def check_permission(
        self,
        db: Session,
        notebook_id: int,
        user_id: int,
        required_role: MemberRole = MemberRole.readonly,
    ) -> bool:
        """检查用户对笔记本的权限"""
        role_hierarchy = {
            MemberRole.owner: 3,
            MemberRole.member: 2,
            MemberRole.readonly: 1,
        }

        member = (
            db.query(NotebookMember)
            .filter(NotebookMember.notebook_id == notebook_id, NotebookMember.user_id == user_id)
            .first()
        )
        if not member:
            return False

        return role_hierarchy[member.role] >= role_hierarchy[required_role]

    def get_notebook_stats(self, db: Session, notebook_id: int) -> dict:
        """获取笔记本统计信息"""
        doc_count = (
            db.query(func.count(Document.id))
            .filter(Document.notebook_id == notebook_id)
            .scalar() or 0
        )
        member_count = (
            db.query(func.count(NotebookMember.id))
            .filter(NotebookMember.notebook_id == notebook_id)
            .scalar() or 0
        )
        return {
            "document_count": doc_count,
            "member_count": member_count,
        }


notebook_service = NotebookService()
