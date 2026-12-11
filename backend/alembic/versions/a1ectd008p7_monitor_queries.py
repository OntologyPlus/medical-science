"""监察 Query 表

Revision ID: a1ectd008p7
Revises: a1ectd007p6
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a1ectd008p7"
down_revision: Union[str, None] = "a1ectd007p6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "monitor_queries",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("study_id", sa.BigInteger(), nullable=False),
        sa.Column("subject_id", sa.BigInteger(), nullable=True),
        sa.Column("signal_hash", sa.String(64), nullable=False),
        sa.Column("signal_ref", sa.String(500), nullable=False),
        sa.Column("domain", sa.String(20), nullable=False),
        sa.Column("visit_name", sa.String(200), nullable=True),
        sa.Column("rule_code", sa.String(80), nullable=True),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("evidence", sa.Text(), nullable=True),
        sa.Column("wording", sa.Text(), nullable=True),
        sa.Column("site_name", sa.String(200), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="open"),
        sa.Column("site_response", sa.Text(), nullable=True),
        sa.Column("close_reason", sa.String(500), nullable=True),
        sa.Column("disposition_reason", sa.String(500), nullable=True),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.Column("updated_by", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.Column("answered_at", sa.DateTime(), nullable=True),
        sa.Column("closed_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["study_id"], ["studies.id"]),
        sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"]),
    )
    op.create_index("idx_mq_study_status", "monitor_queries", ["study_id", "status"])
    op.create_index("uq_mq_study_signal", "monitor_queries", ["study_id", "signal_hash"], unique=True)


def downgrade() -> None:
    op.drop_index("uq_mq_study_signal", table_name="monitor_queries")
    op.drop_index("idx_mq_study_status", table_name="monitor_queries")
    op.drop_table("monitor_queries")
