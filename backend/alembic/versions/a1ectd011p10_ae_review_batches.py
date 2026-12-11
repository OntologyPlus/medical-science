"""AE 源记录标识、导入批次与审阅记录

Revision ID: a1ectd011p10
Revises: a1agent011
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a1ectd011p10"
down_revision: Union[str, None] = "a1agent011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "edc_import_batches",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("study_id", sa.BigInteger(), nullable=False),
        sa.Column("batch_label", sa.String(120), nullable=False),
        sa.Column("source_filename", sa.String(500), nullable=True),
        sa.Column("business_cutoff", sa.DateTime(), nullable=True),
        sa.Column("import_mode", sa.String(20), nullable=False, server_default="incremental"),
        sa.Column("file_hash", sa.String(64), nullable=True),
        sa.Column("stats_json", sa.Text(), nullable=True),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["study_id"], ["studies.id"]),
    )
    op.create_index("idx_edc_batch_study", "edc_import_batches", ["study_id", "created_at"])

    op.add_column("adverse_events", sa.Column("source_record_id", sa.String(200), nullable=True))
    op.add_column("adverse_events", sa.Column("import_batch_id", sa.BigInteger(), nullable=True))
    op.add_column("adverse_events", sa.Column("last_seen_batch_id", sa.BigInteger(), nullable=True))
    op.add_column("adverse_events", sa.Column("content_hash", sa.String(64), nullable=True))
    op.add_column("adverse_events", sa.Column("change_status", sa.String(20), nullable=False, server_default="unchanged"))
    op.add_column("adverse_events", sa.Column("serious_criteria", sa.String(500), nullable=True))
    op.add_column("adverse_events", sa.Column("deleted_at", sa.DateTime(), nullable=True))
    op.create_index("idx_ae_study_source", "adverse_events", ["source_record_id"])
    op.create_index("idx_ae_change_status", "adverse_events", ["change_status"])
    op.create_foreign_key(
        "fk_ae_import_batch", "adverse_events", "edc_import_batches", ["import_batch_id"], ["id"],
    )
    op.create_foreign_key(
        "fk_ae_last_seen_batch", "adverse_events", "edc_import_batches", ["last_seen_batch_id"], ["id"],
    )

    op.create_table(
        "ae_review_records",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("study_id", sa.BigInteger(), nullable=False),
        sa.Column("ae_id", sa.BigInteger(), nullable=False),
        sa.Column("record_version", sa.String(64), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="reviewed"),
        sa.Column("conclusion", sa.Text(), nullable=True),
        sa.Column("reviewed_by", sa.BigInteger(), nullable=True),
        sa.Column("import_batch_id", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["study_id"], ["studies.id"]),
        sa.ForeignKeyConstraint(["ae_id"], ["adverse_events.id"]),
        sa.ForeignKeyConstraint(["import_batch_id"], ["edc_import_batches.id"]),
    )
    op.create_index("idx_ae_review_ae", "ae_review_records", ["ae_id", "created_at"])
    op.create_index("idx_ae_review_study_status", "ae_review_records", ["study_id", "status"])

    op.add_column("monitor_queries", sa.Column("source_ae_id", sa.BigInteger(), nullable=True))
    op.add_column("monitor_queries", sa.Column("record_version", sa.String(64), nullable=True))
    op.add_column("monitor_queries", sa.Column("external_query_number", sa.String(100), nullable=True))
    op.create_foreign_key(
        "fk_mq_source_ae", "monitor_queries", "adverse_events", ["source_ae_id"], ["id"],
    )


def downgrade() -> None:
    op.drop_constraint("fk_mq_source_ae", "monitor_queries", type_="foreignkey")
    op.drop_column("monitor_queries", "external_query_number")
    op.drop_column("monitor_queries", "record_version")
    op.drop_column("monitor_queries", "source_ae_id")
    op.drop_index("idx_ae_review_study_status", table_name="ae_review_records")
    op.drop_index("idx_ae_review_ae", table_name="ae_review_records")
    op.drop_table("ae_review_records")
    op.drop_constraint("fk_ae_last_seen_batch", "adverse_events", type_="foreignkey")
    op.drop_constraint("fk_ae_import_batch", "adverse_events", type_="foreignkey")
    op.drop_index("idx_ae_change_status", table_name="adverse_events")
    op.drop_index("idx_ae_study_source", table_name="adverse_events")
    op.drop_column("adverse_events", "deleted_at")
    op.drop_column("adverse_events", "serious_criteria")
    op.drop_column("adverse_events", "change_status")
    op.drop_column("adverse_events", "content_hash")
    op.drop_column("adverse_events", "last_seen_batch_id")
    op.drop_column("adverse_events", "import_batch_id")
    op.drop_column("adverse_events", "source_record_id")
    op.drop_index("idx_edc_batch_study", table_name="edc_import_batches")
    op.drop_table("edc_import_batches")
