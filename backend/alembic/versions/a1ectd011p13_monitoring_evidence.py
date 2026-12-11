"""Store EDC laboratory evidence and the Query's reviewed snapshot."""

import sqlalchemy as sa
from alembic import op

revision = "a1ectd011p13"
down_revision = "a1ectd011p12"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("lab_tests", sa.Column("edc_evidence", sa.JSON()))
    op.add_column("monitor_queries", sa.Column("evidence_snapshot", sa.JSON()))
    op.create_table(
        "visit_deviation_reviews",
        sa.Column("finding_key", sa.String(64), primary_key=True),
        sa.Column("study_id", sa.BigInteger(), sa.ForeignKey("studies.id"), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=False),
        sa.Column("decision", sa.String(20), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("external_record", sa.String(120)),
        sa.Column("reviewed_by", sa.BigInteger(), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_visit_deviation_reviews_study_id", "visit_deviation_reviews", ["study_id"])
    op.create_table(
        "external_visit_deviations",
        sa.Column("study_id", sa.BigInteger(), sa.ForeignKey("studies.id"), primary_key=True),
        sa.Column("record_number", sa.String(120), primary_key=True),
        sa.Column("subject_number", sa.String(50), nullable=False),
        sa.Column("visit_name", sa.String(200), nullable=False),
        sa.Column("source_file", sa.String(500), nullable=False),
    )


def downgrade():
    op.drop_table("external_visit_deviations")
    op.drop_table("visit_deviation_reviews")
    op.drop_column("monitor_queries", "evidence_snapshot")
    op.drop_column("lab_tests", "edc_evidence")
