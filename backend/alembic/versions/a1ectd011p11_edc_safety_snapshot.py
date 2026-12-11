"""Store the safety inputs for a fixed EDC batch."""

import sqlalchemy as sa
from alembic import op

revision = "a1ectd011p11"
down_revision = "a1ectd011p10"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("edc_import_batches", sa.Column("safety_snapshot", sa.JSON(), nullable=False))


def downgrade() -> None:
    op.drop_column("edc_import_batches", "safety_snapshot")
