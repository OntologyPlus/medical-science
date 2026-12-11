"""监察：受试者中心、既往病史、合并用药、暴露剂量调整字段

Revision ID: a1ectd006p5
Revises: a1ectd005p4
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a1ectd006p5"
down_revision: Union[str, None] = "a1ectd005p4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("subjects", sa.Column("site_id", sa.BigInteger(), nullable=True))
    op.create_index("idx_subject_site_id", "subjects", ["site_id"])
    try:
        op.create_foreign_key("fk_subjects_site_id", "subjects", "sites", ["site_id"], ["id"])
    except Exception:
        pass

    op.add_column(
        "drug_exposures",
        sa.Column("dose_changed", sa.Boolean(), server_default=sa.text("0"), nullable=False),
    )
    op.add_column("drug_exposures", sa.Column("change_reason", sa.String(500), nullable=True))

    op.create_table(
        "medical_histories",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("subject_id", sa.BigInteger(), nullable=False),
        sa.Column("category", sa.String(50), nullable=False, server_default="condition"),
        sa.Column("condition_name", sa.String(500), nullable=False),
        sa.Column("start_date", sa.DateTime(), nullable=True),
        sa.Column("ongoing", sa.Boolean(), server_default=sa.text("1"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"]),
    )
    op.create_index("idx_mh_subject_id", "medical_histories", ["subject_id"])

    op.create_table(
        "concomitant_medications",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("subject_id", sa.BigInteger(), nullable=False),
        sa.Column("drug_name", sa.String(500), nullable=False),
        sa.Column("dose", sa.String(200), nullable=True),
        sa.Column("frequency", sa.String(100), nullable=True),
        sa.Column("indication", sa.String(500), nullable=True),
        sa.Column("start_date", sa.DateTime(), nullable=True),
        sa.Column("end_date", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"]),
    )
    op.create_index("idx_cm_subject_id", "concomitant_medications", ["subject_id"])


def downgrade() -> None:
    op.drop_index("idx_cm_subject_id", table_name="concomitant_medications")
    op.drop_table("concomitant_medications")
    op.drop_index("idx_mh_subject_id", table_name="medical_histories")
    op.drop_table("medical_histories")
    op.drop_column("drug_exposures", "change_reason")
    op.drop_column("drug_exposures", "dose_changed")
    op.drop_constraint("fk_subjects_site_id", "subjects", type_="foreignkey")
    op.drop_index("idx_subject_site_id", table_name="subjects")
    op.drop_column("subjects", "site_id")
