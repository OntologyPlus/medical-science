"""P4: PV reporting clock, drug exposure, e-signature integrity columns

Revision ID: a1ectd005p4
Revises: a1ectd004p3
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a1ectd005p4"
down_revision: Union[str, None] = "a1ectd004p3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("icsr_cases", sa.Column("clock_type", sa.String(20), nullable=True))
    op.add_column("icsr_cases", sa.Column("clock_day0", sa.DateTime(), nullable=True))
    op.add_column("icsr_cases", sa.Column("regulatory_deadline", sa.DateTime(), nullable=True))
    op.add_column("icsr_cases", sa.Column("clock_status", sa.String(20), nullable=True))

    op.add_column("icsr_events", sa.Column("meddra_version", sa.String(20), nullable=True))
    op.add_column("icsr_events", sa.Column("coding_status", sa.String(20), server_default="pending", nullable=False))
    op.add_column("icsr_events", sa.Column("coded_by", sa.BigInteger(), nullable=True))
    op.add_column("icsr_events", sa.Column("coding_reviewed_by", sa.BigInteger(), nullable=True))
    op.add_column("icsr_events", sa.Column("coding_reviewed_at", sa.DateTime(), nullable=True))

    op.create_table(
        "drug_exposures",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("study_id", sa.BigInteger(), nullable=True),
        sa.Column("subject_id", sa.BigInteger(), nullable=False),
        sa.Column("drug_name", sa.String(500), nullable=False),
        sa.Column("drug_role", sa.String(50), server_default="investigational", nullable=False),
        sa.Column("dose", sa.String(200), nullable=True),
        sa.Column("route", sa.String(100), nullable=True),
        sa.Column("start_date", sa.DateTime(), nullable=True),
        sa.Column("end_date", sa.DateTime(), nullable=True),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_exposure_study_drug", "drug_exposures", ["study_id", "drug_name"])
    op.create_index("idx_exposure_subject", "drug_exposures", ["subject_id"])

    op.add_column("electronic_signatures", sa.Column("document_hash", sa.String(64), nullable=True))
    op.add_column("electronic_signatures", sa.Column("signature_hash", sa.String(64), nullable=True))
    op.add_column(
        "electronic_signatures",
        sa.Column("locked", sa.Boolean(), server_default=sa.text("0"), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("electronic_signatures", "locked")
    op.drop_column("electronic_signatures", "signature_hash")
    op.drop_column("electronic_signatures", "document_hash")
    op.drop_index("idx_exposure_subject", table_name="drug_exposures")
    op.drop_index("idx_exposure_study_drug", table_name="drug_exposures")
    op.drop_table("drug_exposures")
    op.drop_column("icsr_events", "coding_reviewed_at")
    op.drop_column("icsr_events", "coding_reviewed_by")
    op.drop_column("icsr_events", "coded_by")
    op.drop_column("icsr_events", "coding_status")
    op.drop_column("icsr_events", "meddra_version")
    op.drop_column("icsr_cases", "clock_status")
    op.drop_column("icsr_cases", "regulatory_deadline")
    op.drop_column("icsr_cases", "clock_day0")
    op.drop_column("icsr_cases", "clock_type")
