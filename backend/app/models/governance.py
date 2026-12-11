"""决策留痕、冲突、双时态与持久化图谱。"""

from sqlalchemy import (
    Column, BigInteger, Integer, String, Text, Float, DateTime, ForeignKey, Index, JSON,
)
from sqlalchemy.orm import relationship as rel
from sqlalchemy.sql import func

from app.database import Base

PK = BigInteger().with_variant(Integer, "sqlite")


class Decision(Base):
    __tablename__ = "decisions"
    __table_args__ = (
        Index("idx_decision_category_created", "category", "created_at"),
        Index("idx_decision_study", "study_id"),
        Index("idx_decision_target", "target_type", "target_ref"),
    )

    id = Column(PK, primary_key=True, autoincrement=True)
    category = Column(String(64), nullable=False)
    scenario = Column(Text, nullable=False)
    reasoning = Column(Text, nullable=True)
    outcome = Column(String(200), nullable=False)
    confidence = Column(Float, nullable=True)
    study_id = Column(BigInteger, nullable=True)
    subject_id = Column(BigInteger, nullable=True)
    target_type = Column(String(64), nullable=True)
    target_id = Column(BigInteger, nullable=True)
    target_ref = Column(String(500), nullable=True)
    agent_id = Column(BigInteger, nullable=True)
    operation_log_id = Column(BigInteger, nullable=True)
    record_hash = Column(String(64), nullable=True)
    extra = Column(JSON, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    outgoing_links = rel(
        "DecisionLink", foreign_keys="DecisionLink.from_decision_id",
        back_populates="from_decision", lazy="select", cascade="all, delete-orphan",
    )
    incoming_links = rel(
        "DecisionLink", foreign_keys="DecisionLink.to_decision_id",
        back_populates="to_decision", lazy="select",
    )


class DecisionLink(Base):
    __tablename__ = "decision_links"
    __table_args__ = (
        Index("idx_decision_link_from", "from_decision_id"),
        Index("idx_decision_link_to", "to_decision_id"),
    )

    id = Column(PK, primary_key=True, autoincrement=True)
    from_decision_id = Column(PK, ForeignKey("decisions.id"), nullable=False)
    to_decision_id = Column(PK, ForeignKey("decisions.id"), nullable=False)
    relationship_type = Column(String(32), nullable=False)
    created_at = Column(DateTime, server_default=func.now())

    from_decision = rel("Decision", foreign_keys=[from_decision_id], back_populates="outgoing_links")
    to_decision = rel("Decision", foreign_keys=[to_decision_id], back_populates="incoming_links")


class DataSource(Base):
    __tablename__ = "data_sources"

    id = Column(PK, primary_key=True, autoincrement=True)
    name = Column(String(64), unique=True, nullable=False)
    display_name = Column(String(200), nullable=True)
    credibility_score = Column(Float, nullable=False, default=0.5)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class FieldConflict(Base):
    __tablename__ = "field_conflicts"
    __table_args__ = (
        Index("idx_conflict_entity_field", "entity_type", "entity_key", "field_name"),
        Index("idx_conflict_status", "status"),
    )

    id = Column(PK, primary_key=True, autoincrement=True)
    entity_type = Column(String(64), nullable=False)
    entity_key = Column(String(200), nullable=False)
    field_name = Column(String(100), nullable=False)
    conflict_type = Column(String(32), nullable=False, default="value")
    source_a = Column(String(64), nullable=False)
    value_a = Column(Text, nullable=True)
    recorded_at_a = Column(DateTime, nullable=True)
    source_b = Column(String(64), nullable=False)
    value_b = Column(Text, nullable=True)
    recorded_at_b = Column(DateTime, nullable=True)
    status = Column(String(20), nullable=False, default="open")
    resolution_strategy = Column(String(40), nullable=True)
    resolved_value = Column(Text, nullable=True)
    resolved_source = Column(String(64), nullable=True)
    resolved_by = Column(BigInteger, nullable=True)
    resolved_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())


class TemporalFact(Base):
    __tablename__ = "temporal_facts"
    __table_args__ = (
        Index("idx_temporal_domain_key", "domain", "fact_key"),
        Index("idx_temporal_valid", "domain", "fact_key", "valid_from", "valid_until"),
    )

    id = Column(PK, primary_key=True, autoincrement=True)
    domain = Column(String(64), nullable=False)
    fact_key = Column(String(200), nullable=False)
    value_json = Column(JSON, nullable=False)
    valid_from = Column(DateTime, nullable=False)
    valid_until = Column(DateTime, nullable=True)
    recorded_at = Column(DateTime, nullable=False, server_default=func.now())
    recorded_by = Column(BigInteger, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())


class GraphNode(Base):
    __tablename__ = "graph_nodes"
    __table_args__ = (
        Index("uq_graph_node_notebook_key", "notebook_id", "node_key", unique=True),
    )

    id = Column(PK, primary_key=True, autoincrement=True)
    notebook_id = Column(BigInteger, nullable=False, index=True)
    node_key = Column(String(200), nullable=False)
    node_type = Column(String(40), nullable=False)
    title = Column(String(500), nullable=True)
    properties = Column(JSON, nullable=True)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    created_at = Column(DateTime, server_default=func.now())


class GraphEdge(Base):
    __tablename__ = "graph_edges"
    __table_args__ = (
        Index("idx_graph_edge_notebook", "notebook_id"),
        Index("uq_graph_edge", "notebook_id", "source_key", "target_key", "relation", unique=True),
    )

    id = Column(PK, primary_key=True, autoincrement=True)
    notebook_id = Column(BigInteger, nullable=False)
    source_key = Column(String(200), nullable=False)
    target_key = Column(String(200), nullable=False)
    relation = Column(String(40), nullable=False, default="related")
    weight = Column(Float, nullable=False, default=1.0)
    properties = Column(JSON, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
