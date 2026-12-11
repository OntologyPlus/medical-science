"""AESI 清单与 AE 升级父记录

Revision ID: a1ectd007p6
Revises: a1ectd006p5
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a1ectd007p6"
down_revision: Union[str, None] = "a1ectd006p5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("adverse_events", sa.Column("parent_ae_id", sa.BigInteger(), nullable=True))
    try:
        op.create_foreign_key(
            "fk_ae_parent_ae_id", "adverse_events", "adverse_events", ["parent_ae_id"], ["id"]
        )
    except Exception:
        pass
    op.create_index("idx_ae_parent_ae_id", "adverse_events", ["parent_ae_id"])

    op.create_table(
        "study_aesi_terms",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("study_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("keywords", sa.String(1000), nullable=False),
        sa.Column("meddra_soc", sa.String(200), nullable=True),
        sa.Column("active", sa.Boolean(), server_default=sa.text("1"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["study_id"], ["studies.id"]),
    )
    op.create_index("idx_aesi_study_id", "study_aesi_terms", ["study_id"])


def downgrade() -> None:
    op.drop_index("idx_aesi_study_id", table_name="study_aesi_terms")
    op.drop_table("study_aesi_terms")
    op.drop_index("idx_ae_parent_ae_id", table_name="adverse_events")
    try:
        op.drop_constraint("fk_ae_parent_ae_id", "adverse_events", type_="foreignkey")
    except Exception:
        pass
    op.drop_column("adverse_events", "parent_ae_id")
