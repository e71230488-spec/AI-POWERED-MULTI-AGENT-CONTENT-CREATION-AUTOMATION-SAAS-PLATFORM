from datetime import datetime
from typing import Optional
from sqlalchemy import DateTime, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import TenantScopedMixin, new_uuid


class ApprovalRequest(Base, TenantScopedMixin):
    __tablename__ = "approval_requests"
    __table_args__ = (
        Index("ix_approvals_tenant_status", "tenant_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    edited_video_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("edited_videos.id", ondelete="CASCADE"), nullable=False
    )
    campaign_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True)
    requested_by_user_id: Mapped[str] = mapped_column(String(36), nullable=False)
    reviewed_by_user_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)

    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)  # pending, approved, rejected, edit_requested, regeneration_requested
    target_platforms: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    caption_preview: Mapped[str] = mapped_column(Text, default="", nullable=False)
    hashtags_preview: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    reviewer_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    history_log: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class SocialMediaAccount(Base, TenantScopedMixin):
    __tablename__ = "social_media_accounts"
    __table_args__ = (
        Index("ix_social_accounts_tenant_platform", "tenant_id", "platform"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    workspace_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("workspaces.id", ondelete="SET NULL"), nullable=True)
    platform: Mapped[str] = mapped_column(String(32), nullable=False)  # youtube, instagram, facebook, tiktok, linkedin
    account_name: Mapped[str] = mapped_column(String(200), nullable=False)
    external_account_id: Mapped[str] = mapped_column(String(200), nullable=False)
    encrypted_access_token: Mapped[str] = mapped_column(Text, nullable=False)
    encrypted_refresh_token: Mapped[str] = mapped_column(Text, default="", nullable=False)
    token_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    scopes: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    account_type: Mapped[str] = mapped_column(String(64), default="business", nullable=False)
    direct_publish_eligible: Mapped[bool] = mapped_column(default=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="connected", nullable=False)


class PublishingSchedule(Base, TenantScopedMixin):
    __tablename__ = "publishing_schedules"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_publish_idempotency_key"),
        Index("ix_publish_schedule_tenant_status", "tenant_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    edited_video_id: Mapped[str] = mapped_column(String(36), ForeignKey("edited_videos.id", ondelete="CASCADE"), nullable=False)
    approval_request_id: Mapped[str] = mapped_column(String(36), ForeignKey("approval_requests.id", ondelete="CASCADE"), nullable=False)
    social_account_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("social_media_accounts.id", ondelete="SET NULL"), nullable=True)

    platform: Mapped[str] = mapped_column(String(32), nullable=False)
    publish_mode: Mapped[str] = mapped_column(String(32), default="immediate", nullable=False)  # immediate, scheduled, manual_handoff
    scheduled_for: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    title: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    caption: Mapped[str] = mapped_column(Text, default="", nullable=False)
    hashtags: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    platform_settings: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="queued", nullable=False)  # queued, publishing, published, manual_ready, failed
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class PublishingHistory(Base, TenantScopedMixin):
    __tablename__ = "publishing_history"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    schedule_id: Mapped[str] = mapped_column(String(36), ForeignKey("publishing_schedules.id", ondelete="CASCADE"), nullable=False)
    platform: Mapped[str] = mapped_column(String(32), nullable=False)
    external_post_id: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    published_url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    response_payload: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
