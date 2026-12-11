"""Track EDC exposure identity and the batch that opened a medical Query."""

import sqlalchemy as sa
from alembic import op

revision = "a1ectd011p12"
down_revision = "a1ectd011p11"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("drug_exposures", sa.Column("edc_record_key", sa.String(64), nullable=True))
    op.add_column("monitor_queries", sa.Column("import_batch_id", sa.BigInteger(), nullable=True))
    op.create_foreign_key(
        "fk_monitor_query_import_batch", "monitor_queries", "edc_import_batches", ["import_batch_id"], ["id"],
    )


def downgrade() -> None:
    op.drop_constraint("fk_monitor_query_import_batch", "monitor_queries", type_="foreignkey")
    op.drop_column("monitor_queries", "import_batch_id")
    op.drop_column("drug_exposures", "edc_record_key")
