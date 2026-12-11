from sqlalchemy import Column, BigInteger, String, JSON, DateTime
from sqlalchemy.sql import func
from app.database import Base


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, nullable=False, index=True)
    notebook_id = Column(BigInteger, nullable=False, index=True)
    action = Column(String(50), nullable=False)  # create/update/delete/upload/download/generate
    resource_type = Column(String(50), nullable=False)  # notebook/document/chat/annotation/literature/handover/wiki
    resource_id = Column(BigInteger)
    detail = Column(JSON)  # {"field": "name", "old_value": "...", "new_value": "..."}
    ip_address = Column(String(50))
    created_at = Column(DateTime, server_default=func.now())
