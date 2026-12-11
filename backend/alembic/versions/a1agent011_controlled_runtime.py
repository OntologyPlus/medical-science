"""Controlled agent runtime, true exposure dates and content signatures."""
from alembic import op
import sqlalchemy as sa

revision = "a1agent011"
down_revision = "a1ectd010p9"
branch_labels = None
depends_on = None


def upgrade():
    for table, columns in {
        "documents": [sa.Column("study_id", sa.BigInteger()), sa.Column("classification", sa.String(32), nullable=False, server_default="unclassified"), sa.Column("approved_for_ai", sa.Boolean(), nullable=False, server_default="0"), sa.Column("approved_content_hash", sa.String(64)), sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default="0")],
        "subjects": [sa.Column("first_dose_date", sa.DateTime()), sa.Column("last_dose_date", sa.DateTime())],
        "adverse_events": [sa.Column("worsened_at", sa.DateTime()), sa.Column("onset_precision", sa.String(16), nullable=False, server_default="unknown")],
        "electronic_signatures": [sa.Column("hash_scheme", sa.String(32), nullable=False, server_default="legacy-id-v0")],
        "approval_requests": [sa.Column("consumed_at", sa.DateTime())],
        "ai_call_records": [sa.Column("input_tokens", sa.Integer()), sa.Column("output_tokens", sa.Integer()), sa.Column("latency_ms", sa.Integer()), sa.Column("cost", sa.Float()), sa.Column("cost_currency", sa.String(8))],
    }.items():
        for column in columns:
            op.add_column(table, column)
    op.create_index("ix_documents_study_id", "documents", ["study_id"])
    from app.models.agent_runtime import AgentRun, AgentEvent, ToolInvocation, AgentReview, ClinicalRulePackage, CompetitorSnapshot, AgentSchedule
    for cls in (AgentRun, AgentEvent, ToolInvocation, AgentReview, ClinicalRulePackage, CompetitorSnapshot, AgentSchedule):
        cls.__table__.create(bind=op.get_bind(), checkfirst=False)


def downgrade():
    # Retain evidence and signature history; destructive downgrade requires a retention review.
    raise RuntimeError("Restore the previous application release; do not delete regulated task/audit data")
