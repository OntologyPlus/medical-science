from sqlalchemy import Column, Integer, BigInteger, String, Text, JSON, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class WikiPage(Base):
    __tablename__ = "wiki_pages"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    notebook_id = Column(BigInteger, ForeignKey("notebooks.id"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    slug = Column(String(200), nullable=False)  # URL友好的标识符
    content = Column(Text)  # Markdown内容
    page_type = Column(String(20), default="topic")  # entity/concept/topic/comparison
    source_document_ids = Column(JSON)  # [1, 2, 3] 来源文档ID列表
    tags = Column(JSON)  # ["银屑病", "III期", "PASI90"]
    version = Column(Integer, default=1)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    notebook = relationship("Notebook", backref="wiki_pages")
