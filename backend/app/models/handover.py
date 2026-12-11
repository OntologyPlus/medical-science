import enum
from sqlalchemy import Column, Integer, BigInteger, String, Text, DateTime, Enum as SAEnum, ForeignKey, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class HandoverStatus(str, enum.Enum):
    draft = "draft"
    ready = "ready"
    exported = "exported"


class HandoverPackage(Base):
    __tablename__ = "handover_packages"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    notebook_id = Column(BigInteger, ForeignKey("notebooks.id"), nullable=False)
    title = Column(String(200), nullable=False)
    status = Column(SAEnum(HandoverStatus), default=HandoverStatus.draft, nullable=False)
    summary = Column(Text)  # AI生成的项目要点摘要
    risk_level = Column(String(10))  # high/medium/low
    risk_assessment = Column(JSON)  # 风险评估详情
    onboarding_path = Column(JSON)  # 新人上手路径
    zip_file_path = Column(String(500))  # ZIP文件路径
    created_by = Column(BigInteger, default=2)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    notebook = relationship("Notebook", backref="handover_packages")
