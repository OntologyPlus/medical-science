"""
Authentication Router.

Provides login, token refresh, user info, and user management endpoints.
"""
from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Header
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User, RoleEnum
from app.services.auth_service import auth_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth", tags=["auth"])


# ──────────────────── Schemas ────────────────────


class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: dict


class RefreshRequest(BaseModel):
    refresh_token: str


class UserCreateRequest(BaseModel):
    username: str
    password: str
    email: Optional[str] = None
    display_name: Optional[str] = None
    role: RoleEnum = RoleEnum.readonly
    is_blind_authorized: bool = False


class UserUpdateRequest(BaseModel):
    email: Optional[str] = None
    display_name: Optional[str] = None
    role: Optional[RoleEnum] = None
    is_active: Optional[bool] = None
    is_blind_authorized: Optional[bool] = None


class PasswordChangeRequest(BaseModel):
    old_password: str
    new_password: str


# ──────────────────── Helpers ────────────────────


def _get_current_user(
    authorization: Optional[str] = Header(None, alias="Authorization"),
    db: Session = Depends(get_db),
) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid authorization header")
    token = authorization[7:]
    user = auth_service.get_current_user(db, token)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return user


def _get_optional_user(
    authorization: Optional[str] = Header(None, alias="Authorization"),
    db: Session = Depends(get_db),
) -> Optional[User]:
    if not authorization or not authorization.startswith("Bearer "):
        return None
    token = authorization[7:]
    return auth_service.get_current_user(db, token)


def _require_admin(user: User = Depends(_get_current_user)) -> User:
    if user.role != RoleEnum.admin:
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


# ──────────────────── Endpoints ────────────────────


@router.post("/login", response_model=LoginResponse, summary="用户登录")
def login(request: LoginRequest, db: Session = Depends(get_db)):
    user = auth_service.authenticate_user(db, request.username, request.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid username or password")

    access_token = auth_service.create_access_token(user)
    refresh_token = auth_service.create_refresh_token(user)

    return LoginResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user={
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "role": user.role.value if isinstance(user.role, RoleEnum) else user.role,
            "display_name": user.display_name,
            "is_blind_authorized": user.is_blind_authorized,
            "permissions": user.permissions,
        },
    )


@router.post("/refresh", summary="刷新令牌")
def refresh_token(request: RefreshRequest, db: Session = Depends(get_db)):
    payload = auth_service.decode_token(request.refresh_token)
    if not payload or payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    user_id = int(payload.get("sub", 0))
    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")

    access_token = auth_service.create_access_token(user)
    return {"access_token": access_token, "token_type": "bearer"}


@router.get("/me", summary="获取当前用户信息")
def get_current_user_info(user: User = Depends(_get_current_user)):
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "role": user.role.value if isinstance(user.role, RoleEnum) else user.role,
        "display_name": user.display_name,
        "is_blind_authorized": user.is_blind_authorized,
        "permissions": user.permissions,
    }


@router.post("/change-password", summary="修改密码")
def change_password(
    request: PasswordChangeRequest,
    user: User = Depends(_get_current_user),
    db: Session = Depends(get_db),
):
    if not user.password_hash or not auth_service.verify_password(request.old_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Old password is incorrect")
    user.password_hash = auth_service.hash_password(request.new_password)
    db.flush()
    return {"message": "Password changed successfully"}


@router.post("/users", summary="创建用户（管理员）")
def create_user(
    request: UserCreateRequest,
    admin: User = Depends(_require_admin),
    db: Session = Depends(get_db),
):
    existing = db.query(User).filter(User.username == request.username).first()
    if existing:
        raise HTTPException(status_code=400, detail="Username already exists")

    user = User(
        username=request.username,
        password_hash=auth_service.hash_password(request.password),
        email=request.email,
        display_name=request.display_name,
        role=request.role,
        is_blind_authorized=request.is_blind_authorized,
    )
    db.add(user)
    db.flush()
    return {"id": user.id, "username": user.username, "role": user.role.value}


@router.get("/users", summary="用户列表（管理员）")
def list_users(admin: User = Depends(_require_admin), db: Session = Depends(get_db)):
    users = db.query(User).all()
    return [
        {
            "id": u.id,
            "username": u.username,
            "email": u.email,
            "role": u.role.value if isinstance(u.role, RoleEnum) else u.role,
            "display_name": u.display_name,
            "is_active": u.is_active,
            "is_blind_authorized": u.is_blind_authorized,
        }
        for u in users
    ]


@router.put("/users/{user_id}", summary="更新用户（管理员）")
def update_user(
    user_id: int,
    request: UserUpdateRequest,
    admin: User = Depends(_require_admin),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if request.email is not None:
        user.email = request.email
    if request.display_name is not None:
        user.display_name = request.display_name
    if request.role is not None:
        user.role = request.role
    if request.is_active is not None:
        user.is_active = request.is_active
    if request.is_blind_authorized is not None:
        user.is_blind_authorized = request.is_blind_authorized

    db.flush()
    return {"message": "User updated successfully"}


@router.post("/init-admin", summary="初始化默认管理员（仅限系统首次启动、无任何用户时可用）")
def init_admin(db: Session = Depends(get_db)):
    if db.query(User).count() > 0:
        raise HTTPException(
            status_code=403,
            detail="System already initialized; use POST /api/auth/users as an admin to create accounts",
        )
    admin = auth_service.create_default_admin(db)
    logger.warning(
        "Default admin bootstrapped via /init-admin (username=admin). "
        "Change the password immediately via /api/auth/change-password."
    )
    return {"id": admin.id, "username": admin.username, "role": admin.role.value}
