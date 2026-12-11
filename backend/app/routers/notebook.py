from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.audit_context import audit_context_from_request
from app.services.audit_service import audit_service
from app.services.operation_log_service import operation_log_service
from app.schemas.notebook import (
    NotebookCreate,
    NotebookUpdate,
    NotebookResponse,
    NotebookDetailResponse,
    NotebookMemberAdd,
    NotebookMemberResponse,
)
from app.services.notebook_service import notebook_service
from app.models.notebook import MemberRole
from app.models.user import User, RoleEnum
from app.routers.auth import _get_current_user

router = APIRouter(prefix="/api/notebooks", tags=["notebooks"])


@router.get("", response_model=list[NotebookResponse], summary="列出笔记本")
def list_notebooks(
    disease_area: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db), user: User = Depends(_get_current_user),
):
    """获取笔记本列表，支持按疾病领域筛选"""
    user_id = user.id
    notebooks, _ = notebook_service.list_notebooks(
        db, user_id=user_id, disease_area=disease_area, page=page, page_size=page_size
    )
    return notebooks


@router.post("", response_model=NotebookResponse, status_code=201, summary="创建笔记本")
def create_notebook(
    data: NotebookCreate,
    db: Session = Depends(get_db), user: User = Depends(_get_current_user),
):
    """创建新笔记本，创建者自动成为 owner"""
    user_id = user.id
    notebook = notebook_service.create_notebook(
        db, name=data.name, created_by=user_id,
        description=data.description, disease_area=data.disease_area,
    )
    return notebook


def _require_member(db: Session, notebook_id: int, user: User, required_role: MemberRole = MemberRole.readonly):
    """管理员绕过成员校验；其他人必须是该 notebook 的成员且角色达标。

    之前这些接口完全没有对象级授权检查：任何登录用户都可以读取、修改、删除、
    增删成员任意 notebook，与自己是否是该 notebook 的成员无关（IDOR）。
    """
    if user.role == RoleEnum.admin:
        return
    if not notebook_service.check_permission(db, notebook_id, user.id, required_role=required_role):
        raise HTTPException(status_code=403, detail="Not a member of this notebook, or insufficient role")


@router.get("/{notebook_id}", response_model=NotebookDetailResponse, summary="获取笔记本详情")
def get_notebook(
    notebook_id: int,
    db: Session = Depends(get_db), user: User = Depends(_get_current_user),
):
    """获取笔记本详情，包括成员列表"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")
    _require_member(db, notebook_id, user, MemberRole.readonly)

    members = notebook_service.get_members(db, notebook_id)
    result = NotebookDetailResponse.model_validate(notebook)
    result.members = [NotebookMemberResponse.model_validate(m) for m in members]
    return result


@router.put("/{notebook_id}", response_model=NotebookResponse, summary="更新笔记本")
def update_notebook(
    notebook_id: int,
    data: NotebookUpdate,
    db: Session = Depends(get_db), user: User = Depends(_get_current_user),
):
    """更新笔记本信息"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")
    _require_member(db, notebook_id, user, MemberRole.member)

    notebook = notebook_service.update_notebook(
        db, notebook_id,
        name=data.name, description=data.description, disease_area=data.disease_area,
    )
    return notebook


@router.delete("/{notebook_id}", status_code=204, summary="删除笔记本")
def delete_notebook(
    notebook_id: int,
    request: Request,
    db: Session = Depends(get_db), user: User = Depends(_get_current_user),
):
    """删除笔记本（软删除，不物理删除关联数据）"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")
    _require_member(db, notebook_id, user, MemberRole.owner)

    success = notebook_service.delete_notebook(db, notebook_id, deleted_by=user.id)
    if not success:
        raise HTTPException(status_code=404, detail="Notebook not found")
    user_id = user.id
    ctx = audit_context_from_request(request)
    ctx.user_id = user_id
    audit_service.log_action(db, user_id=user_id, notebook_id=notebook_id,
                             action="delete", resource_type="notebook",
                             resource_id=notebook_id)
    operation_log_service.log_simple(
        db, ctx, "DELETE", resource_type="notebook", resource_id=notebook_id,
        notebook_id=notebook_id, change_summary="Soft-deleted notebook",
    )
    db.commit()


@router.post(
    "/{notebook_id}/members",
    response_model=NotebookMemberResponse,
    status_code=201,
    summary="添加成员",
)
def add_member(
    notebook_id: int,
    data: NotebookMemberAdd,
    db: Session = Depends(get_db), user: User = Depends(_get_current_user),
):
    """添加笔记本成员（仅 owner 可操作）"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")
    _require_member(db, notebook_id, user, MemberRole.owner)

    role = MemberRole(data.role.value)
    member = notebook_service.add_member(db, notebook_id, data.user_id, role=role)
    return member


@router.delete(
    "/{notebook_id}/members/{user_id}",
    status_code=204,
    summary="移除成员",
)
def remove_member(
    notebook_id: int,
    user_id: int,
    db: Session = Depends(get_db), user: User = Depends(_get_current_user),
):
    """移除笔记本成员（不能移除 owner，仅 owner 可操作）"""
    notebook = notebook_service.get_notebook(db, notebook_id)
    if not notebook:
        raise HTTPException(status_code=404, detail="Notebook not found")
    _require_member(db, notebook_id, user, MemberRole.owner)

    success = notebook_service.remove_member(db, notebook_id, user_id)
    if not success:
        raise HTTPException(
            status_code=400, detail="Failed to remove member (may be owner or not found)"
        )
