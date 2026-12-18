"""Initial multi-tenant schema with PostgreSQL RLS policies.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-06
"""
from typing import Sequence, Union

from alembic import op
from sqlalchemy import text

from app.core.database import Base
import app.models  # noqa: F401

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TENANT_SCOPED_TABLES = [
    "organizations",
    "users",
    "organization_members",
    "ai_provider_credentials",
    "workspaces",
    "niches",
    "campaigns",
    "research_topics",
    "research_sources",
    "competitors",
    "competitor_reports",
    "scripts",
    "avatars",
    "voiceovers",
    "generated_videos",
    "edited_videos",
    "thumbnails",
    "subtitles",
    "approval_requests",
    "social_media_accounts",
    "publishing_schedules",
    "publishing_history",
    "subscriptions",
    "payments",
    "ai_credit_balances",
    "usage_transactions",
    "workflow_runs",
    "agent_execution_logs",
    "notifications",
]


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)

    if bind.dialect.name == "postgresql":
        for table in TENANT_SCOPED_TABLES:
            op.execute(text(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;"))
            op.execute(
                text(
                    f"""
                    CREATE POLICY tenant_isolation_{table} ON {table}
                    USING (
                        current_setting('app.current_tenant_id', true) IS NULL
                        OR current_setting('app.current_tenant_id', true) = ''
                        OR tenant_id = current_setting('app.current_tenant_id', true)
                    );
                    """
                )
            )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for table in TENANT_SCOPED_TABLES:
            op.execute(text(f"DROP POLICY IF EXISTS tenant_isolation_{table} ON {table};"))
    Base.metadata.drop_all(bind=bind)
