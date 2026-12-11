from sqlalchemy import Column, Integer, BigInteger, String, Text, DateTime, ForeignKey, JSON, Index
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class Literature(Base):
    __tablename__ = "literature"
    __table_args__ = (
        Index("idx_literature_notebook_id_year", "notebook_id", "publication_year"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    notebook_id = Column(BigInteger, ForeignKey("notebooks.id"), nullable=False, index=True)
    title = Column(String(500), nullable=False)
    authors = Column(JSON)  # ["张三", "李四"]
    journal = Column(String(200))
    publication_year = Column(Integer)
    doi = Column(String(100))
    pmid = Column(String(50))
    disease_area = Column(String(100))
    abstract = Column(Text)
    pico = Column(JSON)  # {"population": "...", "intervention": "...", "comparison": "...", "outcome": "..."}
    file_path = Column(String(500))
    file_type = Column(String(20), default="pdf")
    page_count = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    notebook = relationship("Notebook", backref="literatures")
    annotations = relationship("LiteratureAnnotation", back_populates="literature", lazy="select")


class LiteratureAnnotation(Base):
    __tablename__ = "literature_annotations"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    literature_id = Column(BigInteger, ForeignKey("literature.id"), nullable=False, index=True)
    user_id = Column(BigInteger, nullable=False)
    page_number = Column(Integer)
    highlighted_text = Column(Text)
    note = Column(Text)
    color = Column(String(20), default="yellow")
    created_at = Column(DateTime, server_default=func.now())

    literature = relationship("Literature", back_populates="annotations")
