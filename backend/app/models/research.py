from typing import Optional
from sqlalchemy import Boolean, Float, ForeignKey, Index, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TenantScopedMixin, new_uuid


class ResearchTopic(Base, TenantScopedMixin):
    __tablename__ = "research_topics"
    __table_args__ = (
        Index("ix_research_topics_tenant_campaign", "tenant_id", "campaign_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    workspace_id: Mapped[str] = mapped_column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    niche_id: Mapped[str] = mapped_column(String(36), ForeignKey("niches.id", ondelete="CASCADE"), nullable=False)
    campaign_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True)

    title: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    target_audience: Mapped[str] = mapped_column(Text, default="", nullable=False)
    search_keywords: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    suggested_hashtags: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    trend_evidence: Mapped[str] = mapped_column(Text, default="", nullable=False)
    opportunity_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    suggested_format: Mapped[str] = mapped_column(String(64), default="short_form", nullable=False)
    provider_used: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    is_selected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    sources: Mapped[list["ResearchSource"]] = relationship(back_populates="topic", cascade="all, delete-orphan")


class ResearchSource(Base, TenantScopedMixin):
    __tablename__ = "research_sources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    topic_id: Mapped[str] = mapped_column(String(36), ForeignKey("research_topics.id", ondelete="CASCADE"), nullable=False)
    source_name: Mapped[str] = mapped_column(String(120), nullable=False)
    title: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    url: Mapped[str] = mapped_column(String(1000), nullable=False)
    snippet: Mapped[str] = mapped_column(Text, default="", nullable=False)

    topic: Mapped["ResearchTopic"] = relationship(back_populates="sources")


class Competitor(Base, TenantScopedMixin):
    __tablename__ = "competitors"
    __table_args__ = (
        Index("ix_competitors_tenant_niche", "tenant_id", "niche_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    workspace_id: Mapped[str] = mapped_column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    niche_id: Mapped[str] = mapped_column(String(36), ForeignKey("niches.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    platform: Mapped[str] = mapped_column(String(64), nullable=False)  # youtube, instagram, tiktok, linkedin, web
    profile_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)


class CompetitorReport(Base, TenantScopedMixin):
    __tablename__ = "competitor_reports"
    __table_args__ = (
        Index("ix_competitor_reports_tenant_comp", "tenant_id", "competitor_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    competitor_id: Mapped[str] = mapped_column(String(36), ForeignKey("competitors.id", ondelete="CASCADE"), nullable=False)
    campaign_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True)

    common_themes: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    popular_formats: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    hooks_and_captions: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    engagement_metrics: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    content_gaps: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    differentiated_ideas: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    data_source: Mapped[str] = mapped_column(String(120), default="public_api", nullable=False)
