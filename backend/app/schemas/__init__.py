from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    organization_name: str = Field(min_length=2, max_length=200)
    full_name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    industry: str = "Digital Media"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: Dict[str, Any]


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    description: str = ""
    brand_voice: str = "Authoritative & Engaging"
    default_language: str = "en"
    watermark_text: Optional[str] = None


class TeamMemberInvite(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=200)
    password: str = Field(min_length=8, max_length=128)
    role_name: str = Field(pattern="^(organization_admin|content_manager|editor_reviewer)$")


class TeamRoleUpdate(BaseModel):
    role_name: str = Field(pattern="^(organization_owner|organization_admin|content_manager|editor_reviewer)$")


class NicheCreate(BaseModel):
    workspace_id: str
    name: str = Field(min_length=2, max_length=160)
    industry: str = Field(min_length=2, max_length=160)
    target_audience: str = ""
    seed_keywords: List[str] = Field(default_factory=list)
    tone_preferences: str = "Educational & High-Retention"


class CampaignCreate(BaseModel):
    workspace_id: str
    niche_id: str
    name: str = Field(min_length=2, max_length=200)
    objective: str = ""
    target_format: str = Field(default="short_form", pattern="^(short_form|long_form)$")
    target_platforms: List[str] = Field(default_factory=lambda: ["youtube_shorts"])
    language: str = "en"


class WorkflowStartRequest(BaseModel):
    video_provider: str = "ffmpeg_storyboard"
    run_async: bool = False


class WorkflowResumeRequest(BaseModel):
    selected_topic_id: Optional[str] = None
    decision: Optional[str] = None
    notes: str = ""


class TopicDiscoverRequest(BaseModel):
    niche_id: str
    campaign_id: Optional[str] = None
    custom_focus: str = ""


class CompetitorCreate(BaseModel):
    workspace_id: str
    niche_id: str
    name: str = Field(min_length=2, max_length=200)
    platform: str = Field(pattern="^(youtube|instagram|facebook|tiktok|linkedin|web)$")
    profile_url: str
    notes: str = ""


class ScriptGenerateRequest(BaseModel):
    workspace_id: str
    campaign_id: Optional[str] = None
    topic_id: Optional[str] = None
    title: str = Field(min_length=2, max_length=300)
    topic_summary: str
    target_format: str = Field(default="short_form", pattern="^(short_form|long_form)$")
    platform: str = "youtube_shorts"
    language: str = "en"
    tone: str = "engaging"
    revision_notes: str = ""


class CustomAvatarCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    provider: str = Field(default="heygen", pattern="^(heygen|did|custom)$")
    external_avatar_id: str = Field(min_length=1, max_length=200)
    style: str = "professional"
    preview_url: Optional[str] = None
    is_authorized: bool = True


class VoiceoverGenerateRequest(BaseModel):
    script_id: str
    provider: str = Field(default="elevenlabs", pattern="^(elevenlabs|openai_tts)$")
    voice_id: str = "21m00Tcm4TlvDq8ikWAM"
    style: str = "natural"
    pronunciation_map: Dict[str, str] = Field(default_factory=dict)


class VideoGenerateRequest(BaseModel):
    script_id: str
    video_format: str = Field(default="short_form", pattern="^(short_form|long_form)$")
    aspect_ratio: str = Field(default="9:16", pattern="^(9:16|16:9)$")
    target_platform: str = "youtube_shorts"
    provider: str = Field(default="ffmpeg_storyboard", pattern="^(heygen|did|runway|ffmpeg_storyboard)$")
    duration_seconds: float = Field(default=15.0, ge=3.0, le=1800.0)
    avatar_id: Optional[str] = None
    voiceover_id: Optional[str] = None
    watermark_text: Optional[str] = None


class VideoEditRequest(BaseModel):
    export_platform: str = "youtube_shorts"
    aspect_ratio: str = Field(default="9:16", pattern="^(9:16|16:9)$")
    remove_silence: bool = True
    normalize_audio: bool = True
    watermark_text: Optional[str] = None


class ApprovalDecisionRequest(BaseModel):
    decision: str = Field(pattern="^(approved|rejected|edit_requested|regeneration_requested)$")
    notes: str = ""


class PublishScheduleRequest(BaseModel):
    edited_video_id: str
    approval_request_id: str
    social_account_id: Optional[str] = None
    platform: str = Field(pattern="^(youtube|instagram|facebook|tiktok|linkedin)$")
    publish_mode: str = Field(default="immediate", pattern="^(immediate|scheduled|manual_handoff)$")
    scheduled_for: Optional[datetime] = None
    title: str = Field(min_length=1, max_length=300)
    caption: str = ""
    hashtags: List[str] = Field(default_factory=list)
    platform_settings: Dict[str, Any] = Field(default_factory=dict)


class AICredentialUpsert(BaseModel):
    provider_name: str = Field(pattern="^(openai|anthropic|gemini|tavily|serper|youtube|elevenlabs|heygen|did|runway)$")
    api_key: str = Field(min_length=4)
    extra_config: Dict[str, Any] = Field(default_factory=dict)


class CheckoutCreateRequest(BaseModel):
    plan_id: str
    success_url: str
    cancel_url: str


class PlanAdminUpsert(BaseModel):
    code: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=2, max_length=120)
    description: str = ""
    monthly_price_cents: int = Field(ge=0)
    annual_price_cents: int = Field(ge=0)
    currency: str = "usd"
    max_users: int = Field(ge=1)
    max_workspaces: int = Field(ge=1)
    max_niches: int = Field(ge=1)
    monthly_ai_credits: int = Field(ge=0)
    max_short_form_videos: int = Field(ge=0)
    max_long_form_videos: int = Field(ge=0)
    storage_limit_mb: int = Field(ge=100)
    max_social_accounts: int = Field(ge=0)
    feature_flags: Dict[str, Any] = Field(default_factory=dict)
    stripe_price_id: Optional[str] = None
    is_active: bool = True


class CreditAdjustRequest(BaseModel):
    credits_delta: int
    reason: str = Field(min_length=3, max_length=200)


class TenantStatusUpdate(BaseModel):
    status: str = Field(pattern="^(active|suspended)$")
