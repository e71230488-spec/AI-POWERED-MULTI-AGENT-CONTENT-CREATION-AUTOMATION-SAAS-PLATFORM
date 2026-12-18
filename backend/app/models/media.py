from typing import Optional
from sqlalchemy import Boolean, Float, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import TenantScopedMixin, new_uuid


class Script(Base, TenantScopedMixin):
    __tablename__ = "scripts"
    __table_args__ = (
        Index("ix_scripts_tenant_campaign", "tenant_id", "campaign_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    workspace_id: Mapped[str] = mapped_column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    campaign_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True)
    topic_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("research_topics.id", ondelete="SET NULL"), nullable=True)

    title: Mapped[str] = mapped_column(String(300), nullable=False)
    target_format: Mapped[str] = mapped_column(String(32), default="short_form", nullable=False)
    platform: Mapped[str] = mapped_column(String(64), default="youtube_shorts", nullable=False)
    language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    tone: Mapped[str] = mapped_column(String(80), default="engaging", nullable=False)
    hook: Mapped[str] = mapped_column(Text, default="", nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    cta: Mapped[str] = mapped_column(Text, default="", nullable=False)
    chapters: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    captions_and_hashtags: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)


class Avatar(Base, TenantScopedMixin):
    __tablename__ = "avatars"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)  # heygen, did, custom
    external_avatar_id: Mapped[str] = mapped_column(String(200), nullable=False)
    style: Mapped[str] = mapped_column(String(80), default="professional", nullable=False)
    preview_url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    is_custom: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_authorized: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    capabilities: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class Voiceover(Base, TenantScopedMixin):
    __tablename__ = "voiceovers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    script_id: Mapped[str] = mapped_column(String(36), ForeignKey("scripts.id", ondelete="CASCADE"), nullable=False)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)  # elevenlabs, openai_tts
    voice_id: Mapped[str] = mapped_column(String(160), nullable=False)
    language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    style: Mapped[str] = mapped_column(String(80), default="natural", nullable=False)
    pronunciation_map: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)


class GeneratedVideo(Base, TenantScopedMixin):
    __tablename__ = "generated_videos"
    __table_args__ = (
        Index("ix_generated_videos_tenant_campaign", "tenant_id", "campaign_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    workspace_id: Mapped[str] = mapped_column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    campaign_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True)
    script_id: Mapped[str] = mapped_column(String(36), ForeignKey("scripts.id", ondelete="CASCADE"), nullable=False)
    avatar_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("avatars.id", ondelete="SET NULL"), nullable=True)
    voiceover_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("voiceovers.id", ondelete="SET NULL"), nullable=True)

    video_format: Mapped[str] = mapped_column(String(32), nullable=False)  # short_form | long_form
    aspect_ratio: Mapped[str] = mapped_column(String(16), nullable=False)  # 9:16 | 16:9
    target_platform: Mapped[str] = mapped_column(String(64), nullable=False)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    external_job_id: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    duration_seconds: Mapped[float] = mapped_column(Float, default=30.0, nullable=False)
    raw_storage_key: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="queued", nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class EditedVideo(Base, TenantScopedMixin):
    __tablename__ = "edited_videos"
    __table_args__ = (
        Index("ix_edited_videos_tenant_status", "tenant_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    generated_video_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("generated_videos.id", ondelete="CASCADE"), nullable=False
    )
    campaign_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True)
    export_platform: Mapped[str] = mapped_column(String(64), default="youtube_shorts", nullable=False)
    aspect_ratio: Mapped[str] = mapped_column(String(16), default="9:16", nullable=False)
    resolution: Mapped[str] = mapped_column(String(32), default="1080x1920", nullable=False)
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    edited_storage_key: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    editing_operations: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    quality_report: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="processing", nullable=False)  # processing, ready_for_approval, approved, rejected


class Thumbnail(Base, TenantScopedMixin):
    __tablename__ = "thumbnails"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    edited_video_id: Mapped[str] = mapped_column(String(36), ForeignKey("edited_videos.id", ondelete="CASCADE"), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    width: Mapped[int] = mapped_column(Integer, default=1280, nullable=False)
    height: Mapped[int] = mapped_column(Integer, default=720, nullable=False)


class Subtitle(Base, TenantScopedMixin):
    __tablename__ = "subtitles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    edited_video_id: Mapped[str] = mapped_column(String(36), ForeignKey("edited_videos.id", ondelete="CASCADE"), nullable=False)
    language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    format: Mapped[str] = mapped_column(String(16), default="srt", nullable=False)
    content_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), default="", nullable=False)
