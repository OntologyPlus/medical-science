"""AE/实验室行写入 schema 与模板版本

Revision ID: a1ectd009p8
Revises: a1ectd008p7
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a1ectd009p8"
down_revision: Union[str, None] = "a1ectd008p7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("lab_tests", sa.Column("schema_version", sa.String(32), nullable=True))
    op.add_column("lab_tests", sa.Column("validator_version", sa.String(32), nullable=True))
    op.add_column("lab_tests", sa.Column("template_version", sa.String(64), nullable=True))
    op.add_column("adverse_events", sa.Column("schema_version", sa.String(32), nullable=True))
    op.add_column("adverse_events", sa.Column("validator_version", sa.String(32), nullable=True))
    op.add_column("adverse_events", sa.Column("template_version", sa.String(64), nullable=True))


def downgrade() -> None:
    op.drop_column("adverse_events", "template_version")
    op.drop_column("adverse_events", "validator_version")
    op.drop_column("adverse_events", "schema_version")
    op.drop_column("lab_tests", "template_version")
    op.drop_column("lab_tests", "validator_version")
    op.drop_column("lab_tests", "schema_version")
