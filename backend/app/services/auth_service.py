"""
Authentication & Authorization Service.

JWT + RBAC authentication system:
- JWT token generation and validation
- Password hashing with bcrypt
- Role-based access control (5 roles)
- Blind data authorization
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.config import settings
from app.models.user import User, RoleEnum

logger = logging.getLogger(__name__)

_INSECURE_DEFAULTS = {"", "your-secret-key-change-in-production", "ai-kg-jwt-secret-change-in-production"}

# Previously this read a separate JWT_SECRET env var that was never set in .env,
# so tokens were always signed with the hardcoded fallback below regardless of
# configuration. Now it reads the same secret_key used elsewhere in the app.
JWT_SECRET = settings.secret_key or "ai-kg-jwt-secret-change-in-production"
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = 24
JWT_REFRESH_EXPIRATION_DAYS = 7

if not settings.debug and JWT_SECRET in _INSECURE_DEFAULTS:
    raise RuntimeError(
        "SECRET_KEY is unset or a known placeholder while DEBUG=false. "
        "Set a strong, unique SECRET_KEY before running in production; "
        "otherwise anyone can forge valid JWTs for any user."
    )
if JWT_SECRET in _INSECURE_DEFAULTS:
    logger.warning(
        "SECRET_KEY is a known placeholder value. This is only acceptable for local development; "
        "it MUST be replaced before deploying anywhere reachable by real users."
    )

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class AuthService:
    """认证鉴权服务"""

    def hash_password(self, password: str) -> str:
        return pwd_context.hash(password)

    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        return pwd_context.verify(plain_password, hashed_password)

    def create_access_token(self, user: User) -> str:
        payload = {
            "sub": str(user.id),
            "username": user.username,
            "role": user.role.value if isinstance(user.role, RoleEnum) else user.role,
            "is_blind_authorized": user.is_blind_authorized,
            "exp": datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRATION_HOURS),
            "iat": datetime.now(timezone.utc),
            "type": "access",
        }
        return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

    def create_refresh_token(self, user: User) -> str:
        payload = {
            "sub": str(user.id),
            "username": user.username,
            "exp": datetime.now(timezone.utc) + timedelta(days=JWT_REFRESH_EXPIRATION_DAYS),
            "iat": datetime.now(timezone.utc),
            "type": "refresh",
        }
        return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

    def decode_token(self, token: str) -> Optional[dict]:
        try:
            payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
            return payload
        except jwt.ExpiredSignatureError:
            logger.warning("Token expired")
            return None
        except jwt.InvalidTokenError as e:
            logger.warning(f"Invalid token: {e}")
            return None

    def authenticate_user(self, db: Session, username: str, password: str) -> Optional[User]:
        user = db.query(User).filter(User.username == username).first()
        if not user:
            return None
        if not user.is_active:
            return None
        if not user.password_hash:
            return None
        if not self.verify_password(password, user.password_hash):
            return None
        return user

    def get_current_user(self, db: Session, token: str) -> Optional[User]:
        payload = self.decode_token(token)
        if not payload:
            return None
        if payload.get("type") != "access":
            return None
        user_id = int(payload.get("sub", 0))
        user = db.query(User).filter(User.id == user_id).first()
        if not user or not user.is_active:
            return None
        return user

    def require_permission(self, user: User, permission: str) -> bool:
        return user.has_permission(permission)

    def require_blind_access(self, user: User) -> bool:
        return user.is_blind_authorized and user.has_permission("blind_data:access")

    def create_default_admin(self, db: Session) -> User:
        existing = db.query(User).filter(User.username == "admin").first()
        if existing:
            return existing

        admin = User(
            username="admin",
            email="admin@example.com",
            password_hash=self.hash_password("admin123"),
            role=RoleEnum.admin,
            display_name="系统管理员",
            is_active=True,
            is_blind_authorized=True,
        )
        db.add(admin)
        db.flush()
        logger.info("Created default admin user")
        return admin


auth_service = AuthService()
