"""决策、冲突、双时态与图谱边表

Revision ID: a1ectd010p9
Revises: a1ectd009p8
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a1ectd010p9"
down_revision: Union[str, None] = "a1ectd009p8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "decisions",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("scenario", sa.Text(), nullable=False),
        sa.Column("reasoning", sa.Text(), nullable=True),
        sa.Column("outcome", sa.String(200), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("study_id", sa.BigInteger(), nullable=True),
        sa.Column("subject_id", sa.BigInteger(), nullable=True),
        sa.Column("target_type", sa.String(64), nullable=True),
        sa.Column("target_id", sa.BigInteger(), nullable=True),
        sa.Column("target_ref", sa.String(500), nullable=True),
        sa.Column("agent_id", sa.BigInteger(), nullable=True),
        sa.Column("operation_log_id", sa.BigInteger(), nullable=True),
        sa.Column("record_hash", sa.String(64), nullable=True),
        sa.Column("extra", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_decision_category_created", "decisions", ["category", "created_at"])
    op.create_index("idx_decision_study", "decisions", ["study_id"])
    op.create_index("idx_decision_target", "decisions", ["target_type", "target_ref"])

    op.create_table(
        "decision_links",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("from_decision_id", sa.BigInteger(), nullable=False),
        sa.Column("to_decision_id", sa.BigInteger(), nullable=False),
        sa.Column("relationship_type", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["from_decision_id"], ["decisions.id"]),
        sa.ForeignKeyConstraint(["to_decision_id"], ["decisions.id"]),
    )
    op.create_index("idx_decision_link_from", "decision_links", ["from_decision_id"])
    op.create_index("idx_decision_link_to", "decision_links", ["to_decision_id"])

    op.create_table(
        "data_sources",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("display_name", sa.String(200), nullable=True),
        sa.Column("credibility_score", sa.Float(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )

    op.create_table(
        "field_conflicts",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("entity_type", sa.String(64), nullable=False),
        sa.Column("entity_key", sa.String(200), nullable=False),
        sa.Column("field_name", sa.String(100), nullable=False),
        sa.Column("conflict_type", sa.String(32), nullable=False),
        sa.Column("source_a", sa.String(64), nullable=False),
        sa.Column("value_a", sa.Text(), nullable=True),
        sa.Column("recorded_at_a", sa.DateTime(), nullable=True),
        sa.Column("source_b", sa.String(64), nullable=False),
        sa.Column("value_b", sa.Text(), nullable=True),
        sa.Column("recorded_at_b", sa.DateTime(), nullable=True),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("resolution_strategy", sa.String(40), nullable=True),
        sa.Column("resolved_value", sa.Text(), nullable=True),
        sa.Column("resolved_source", sa.String(64), nullable=True),
        sa.Column("resolved_by", sa.BigInteger(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_conflict_entity_field", "field_conflicts", ["entity_type", "entity_key", "field_name"])
    op.create_index("idx_conflict_status", "field_conflicts", ["status"])

    op.create_table(
        "temporal_facts",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("domain", sa.String(64), nullable=False),
        sa.Column("fact_key", sa.String(200), nullable=False),
        sa.Column("value_json", sa.JSON(), nullable=False),
        sa.Column("valid_from", sa.DateTime(), nullable=False),
        sa.Column("valid_until", sa.DateTime(), nullable=True),
        sa.Column("recorded_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("recorded_by", sa.BigInteger(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_temporal_domain_key", "temporal_facts", ["domain", "fact_key"])
    op.create_index("idx_temporal_valid", "temporal_facts", ["domain", "fact_key", "valid_from", "valid_until"])

    op.create_table(
        "graph_nodes",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("notebook_id", sa.BigInteger(), nullable=False),
        sa.Column("node_key", sa.String(200), nullable=False),
        sa.Column("node_type", sa.String(40), nullable=False),
        sa.Column("title", sa.String(500), nullable=True),
        sa.Column("properties", sa.JSON(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("uq_graph_node_notebook_key", "graph_nodes", ["notebook_id", "node_key"], unique=True)

    op.create_table(
        "graph_edges",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("notebook_id", sa.BigInteger(), nullable=False),
        sa.Column("source_key", sa.String(200), nullable=False),
        sa.Column("target_key", sa.String(200), nullable=False),
        sa.Column("relation", sa.String(40), nullable=False),
        sa.Column("weight", sa.Float(), nullable=False),
        sa.Column("properties", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_graph_edge_notebook", "graph_edges", ["notebook_id"])
    op.create_index("uq_graph_edge", "graph_edges", ["notebook_id", "source_key", "target_key", "relation"], unique=True)


def downgrade() -> None:
    op.drop_table("graph_edges")
    op.drop_table("graph_nodes")
    op.drop_table("temporal_facts")
    op.drop_table("field_conflicts")
    op.drop_table("data_sources")
    op.drop_table("decision_links")
    op.drop_table("decisions")
