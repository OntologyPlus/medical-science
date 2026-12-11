"""P3: soft delete for notebooks, audit log hash-chain integrity columns

Revision ID: a1ectd004p3
Revises: a1ectd003p2
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a1ectd004p3"
down_revision: Union[str, None] = "a1ectd003p2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Notebooks: hard delete -> soft delete
    op.add_column(
        "notebooks",
        sa.Column("is_deleted", sa.Boolean(), server_default=sa.text("0"), nullable=False),
    )
    op.add_column("notebooks", sa.Column("deleted_at", sa.DateTime(), nullable=True))
    op.add_column("notebooks", sa.Column("deleted_by", sa.BigInteger(), nullable=True))
    op.create_index("idx_notebooks_is_deleted", "notebooks", ["is_deleted"])

    # Operation logs: append-only hash chain so tampering/rewriting a row after
    # the fact is detectable. record_hash covers the row's own content;
    # prev_hash links to the previous log row, forming a chain.
    op.add_column("operation_logs", sa.Column("prev_hash", sa.String(64), nullable=True))
    op.add_column("operation_logs", sa.Column("record_hash", sa.String(64), nullable=True))


def downgrade() -> None:
    op.drop_column("operation_logs", "record_hash")
    op.drop_column("operation_logs", "prev_hash")
    op.drop_index("idx_notebooks_is_deleted", table_name="notebooks")
    op.drop_column("notebooks", "deleted_by")
    op.drop_column("notebooks", "deleted_at")
    op.drop_column("notebooks", "is_deleted")
