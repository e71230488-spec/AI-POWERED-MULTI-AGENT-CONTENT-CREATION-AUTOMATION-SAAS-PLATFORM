from typing import Optional
from sqlalchemy import ForeignKey, Index, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import TenantScopedMixin, new_uuid


class Workspace(Base, TenantScopedMixin):
    __tablename__ = "workspaces"
    __table_args__ = (
        Index("ix_workspaces_tenant_id_id", "tenant_id", "id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    brand_voice: Mapped[str] = mapped_column(String(120), default="Authoritative & Engaging", nullable=False)
    default_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    watermark_text: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)


class Niche(Base, TenantScopedMixin):
    __tablename__ = "niches"
    __table_args__ = (
        Index("ix_niches_tenant_workspace", "tenant_id", "workspace_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    workspace_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    industry: Mapped[str] = mapped_column(String(160), nullable=False)
    target_audience: Mapped[str] = mapped_column(Text, default="", nullable=False)
    seed_keywords: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    tone_preferences: Mapped[str] = mapped_column(String(120), default="Educational & High-Retention", nullable=False)


class Campaign(Base, TenantScopedMixin):
    __tablename__ = "campaigns"
    __table_args__ = (
        Index("ix_campaigns_tenant_workspace", "tenant_id", "workspace_id"),
        Index("ix_campaigns_tenant_status", "tenant_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    workspace_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    niche_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("niches.id", ondelete="CASCADE"), nullable=False
    )
    created_by_user_id: Mapped[str] = mapped_column(String(36), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    objective: Mapped[str] = mapped_column(Text, default="", nullable=False)
    target_format: Mapped[str] = mapped_column(String(32), default="short_form", nullable=False)  # short_form | long_form
    target_platforms: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)  # draft, running, awaiting_topic, awaiting_approval, completed, failed
    settings_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
