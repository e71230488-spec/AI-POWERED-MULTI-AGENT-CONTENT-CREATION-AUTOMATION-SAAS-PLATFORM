import asyncio
import json
import os
import sys
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_omnistudio.db"
os.environ["SYNC_DATABASE_URL"] = "sqlite:///./test_omnistudio.db"
os.environ["CELERY_TASK_ALWAYS_EAGER"] = "true"
os.environ["SUPER_ADMIN_EMAIL"] = "superadmin@omnistudio.ai"
os.environ["SUPER_ADMIN_PASSWORD"] = "SuperAdminPass!2026"
os.environ["LOCAL_STORAGE_PATH"] = str(Path(__file__).resolve().parent / "test_storage")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings
from app.core.database import Base, db_session_context, get_engine, reset_engine
from app.main import create_app
from app.services.seed import seed_core_data
from app.services.providers.llm import llm_router
from app.services.providers.research import research_client


@pytest_asyncio.fixture(scope="module")
async def client():
    db_file = Path("./test_omnistudio.db")
    if db_file.exists():
        db_file.unlink()
    get_settings.cache_clear()
    reset_engine()

    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with db_session_context() as db:
        await seed_core_data(db)

    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    await engine.dispose()
    if db_file.exists():
        db_file.unlink()


@pytest.mark.asyncio
async def test_multi_tenant_registration_and_isolation(client: AsyncClient):
    # 1. Register Tenant A & Tenant B
    reg_a = await client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Alpha Creative Agency",
            "full_name": "Alice Owner",
            "email": "alice@alpha-example.com",
            "password": "StrongPassword123!",
            "industry": "Marketing",
        },
    )
    assert reg_a.status_code == 201, reg_a.text
    token_a = reg_a.json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    reg_b = await client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Beta Media Labs",
            "full_name": "Bob Owner",
            "email": "bob@beta-example.com",
            "password": "StrongPassword123!",
            "industry": "FinTech",
        },
    )
    assert reg_b.status_code == 201, reg_b.text
    token_b = reg_b.json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # 2. Tenant A lists its default workspace; Free Trial enforces max_workspaces = 1
    ws_a_resp = await client.get("/api/v1/workspaces", headers=headers_a)
    assert ws_a_resp.status_code == 200
    ws_a_id = ws_a_resp.json()[0]["id"]

    ws_quota_resp = await client.post(
        "/api/v1/workspaces",
        headers=headers_a,
        json={"name": "Extra Workspace"},
    )
    assert ws_quota_resp.status_code == 402  # Quota enforced

    # 3. Tenant B cannot delete or use Tenant A's workspace (strict tenant isolation)
    cross_del = await client.delete(f"/api/v1/workspaces/{ws_a_id}", headers=headers_b)
    assert cross_del.status_code == 404

    cross_niche = await client.post(
        "/api/v1/niches",
        headers=headers_b,
        json={"workspace_id": ws_a_id, "name": "Hijack Niche", "industry": "Tech"},
    )
    assert cross_niche.status_code == 404

    # 4. Tenant A creates multiple niches & a campaign
    niche1 = await client.post(
        "/api/v1/niches",
        headers=headers_a,
        json={
            "workspace_id": ws_a_id,
            "name": "AI Automation",
            "industry": "Software",
            "target_audience": "Founders",
            "seed_keywords": ["ai agents", "workflow"],
        },
    )
    assert niche1.status_code == 201
    niche2 = await client.post(
        "/api/v1/niches",
        headers=headers_a,
        json={
            "workspace_id": ws_a_id,
            "name": "SaaS Growth",
            "industry": "B2B",
            "seed_keywords": ["retention"],
        },
    )
    assert niche2.status_code == 201
    niche_id = niche1.json()["id"]

    camp = await client.post(
        "/api/v1/campaigns",
        headers=headers_a,
        json={
            "workspace_id": ws_a_id,
            "niche_id": niche_id,
            "name": "Q4 Viral Shorts",
            "target_format": "short_form",
            "target_platforms": ["youtube"],
        },
    )
    assert camp.status_code == 201
    campaign_id = camp.json()["id"]

    # Tenant B cannot read Tenant A's campaigns
    b_camps = await client.get("/api/v1/campaigns", headers=headers_b)
    assert b_camps.status_code == 200
    assert len(b_camps.json()) == 0

    # 5. Encrypted BYOK AI credentials are masked on retrieval (never exposed plaintext)
    cred_res = await client.put(
        "/api/v1/settings/ai-credentials",
        headers=headers_a,
        json={"provider_name": "openai", "api_key": "sk-test-secret-value-9988"},
    )
    assert cred_res.status_code == 200
    assert "9988" in cred_res.json()["key_hint"]
    assert "secret-value" not in json.dumps(cred_res.json())

    # 6. Provider capability validation blocks unsupported Runway duration (60s > 10s max)
    # Create script directly via DB-backed test helper or mocked LLM for deterministic offline CI
    orig_llm = llm_router.complete_json
    orig_research = research_client.gather_topic_signals

    async def _stub_research(**kwargs):
        return {
            "providers_used": ["tavily"],
            "sources": [
                {
                    "source_name": "tavily",
                    "title": "AI Agents 2026 Report",
                    "url": "https://example.com/ai-agents-2026",
                    "snippet": "Multi-agent adoption surged 300%.",
                }
            ],
        }

    async def _stub_llm(**kwargs):
        sys_p = kwargs["system_prompt"]
        if "Agent 1" in sys_p:
            return {
                "provider": "openai",
                "data": {
                    "topics": [
                        {
                            "title": "Why Multi-Agent Workflows Win in 2026",
                            "description": "Breakdown of LangGraph orchestration",
                            "target_audience": "SaaS Founders",
                            "search_keywords": ["langgraph", "ai agents"],
                            "suggested_hashtags": ["AI", "SaaS"],
                            "trend_evidence": "300% adoption spike",
                            "opportunity_score": 92,
                            "suggested_format": "short_form",
                            "source_urls": ["https://example.com/ai-agents-2026"],
                        }
                    ]
                },
            }
        if "Agent 2" in sys_p:
            return {
                "provider": "openai",
                "data": {
                    "common_themes": ["AI tutorials"],
                    "popular_formats": ["Shorts"],
                    "hooks_and_captions": ["Stop doing this manually"],
                    "content_gaps": ["Production multi-tenant architectures"],
                    "differentiated_ideas": ["Live LangGraph walkthrough"],
                    "summary": "Competitor focuses on basics; opportunity in enterprise workflows.",
                },
            }
        return {
            "provider": "openai",
            "data": {
                "hook": "Stop building brittle single-prompt bots.",
                "body": "Use LangGraph with human approval gates and FFmpeg automation.",
                "cta": "Subscribe for more architecture breakdowns.",
                "chapters": [{"title": "Intro", "start_sec": 0, "summary": "Hook"}],
                "captions_and_hashtags": {"caption": "LangGraph Production Guide", "hashtags": ["AI", "LangGraph"]},
            },
        }

    llm_router.complete_json = _stub_llm
    research_client.gather_topic_signals = _stub_research

    try:
        # Run LangGraph workflow end-to-end up to HITL Gate 1 (topic_selection)
        wf_start = await client.post(
            f"/api/v1/campaigns/{campaign_id}/workflow/start",
            headers=headers_a,
            json={"video_provider": "ffmpeg_storyboard", "run_async": False},
        )
        assert wf_start.status_code == 200, wf_start.text
        assert wf_start.json()["status"] == "interrupted_topic"

        topics_res = await client.get("/api/v1/research/topics", headers=headers_a)
        assert len(topics_res.json()) >= 1
        topic_id = topics_res.json()[0]["id"]

        # Resume HITL Gate 1 -> runs Agent 3 (Script + FFmpeg Video) -> Agent 4 (FFmpeg Edit + SRT + Thumbnail) -> pauses at HITL Gate 2 (Approval)
        wf_resume_1 = await client.post(
            f"/api/v1/campaigns/{campaign_id}/workflow/resume",
            headers=headers_a,
            json={"selected_topic_id": topic_id},
        )
        assert wf_resume_1.status_code == 200, wf_resume_1.text
        assert wf_resume_1.json()["status"] == "interrupted_approval"
        snap = wf_resume_1.json()["state_snapshot"]
        edited_video_id = snap["edited_video_id"]
        approval_id = snap["approval_request_id"]
        script_id = snap["script_id"]

        # Verify Runway capability validation blocks 60s video before external charge
        cap_fail = await client.post(
            "/api/v1/videos/generate",
            headers=headers_a,
            json={
                "script_id": script_id,
                "video_format": "short_form",
                "aspect_ratio": "9:16",
                "target_platform": "youtube_shorts",
                "provider": "runway",
                "duration_seconds": 60,
            },
        )
        assert cap_fail.status_code == 422

        # Verify Long-form 16:9 generation works via FFmpeg storyboard + editor
        lf_vid = await client.post(
            "/api/v1/videos/generate",
            headers=headers_a,
            json={
                "script_id": script_id,
                "video_format": "long_form",
                "aspect_ratio": "16:9",
                "target_platform": "youtube",
                "provider": "ffmpeg_storyboard",
                "duration_seconds": 5,
            },
        )
        assert lf_vid.status_code == 201, lf_vid.text
        assert lf_vid.json()["aspect_ratio"] == "16:9"

        # 9. Approval Gate enforcement: publishing BEFORE approval must fail (409)
        premature_pub = await client.post(
            "/api/v1/publishing/schedule",
            headers=headers_a,
            json={
                "edited_video_id": edited_video_id,
                "approval_request_id": approval_id,
                "platform": "youtube",
                "publish_mode": "manual_handoff",
                "title": "Premature",
            },
        )
        assert premature_pub.status_code == 409

        # Approve in Approval Center, then resume LangGraph HITL Gate 2 -> completes publishing
        dec_res = await client.post(
            f"/api/v1/approvals/{approval_id}/decide",
            headers=headers_a,
            json={"decision": "approved", "notes": "Looks crisp!"},
        )
        assert dec_res.status_code == 200

        wf_resume_2 = await client.post(
            f"/api/v1/campaigns/{campaign_id}/workflow/resume",
            headers=headers_a,
            json={"decision": "approved", "notes": "Approved for release"},
        )
        assert wf_resume_2.status_code == 200, wf_resume_2.text
        assert wf_resume_2.json()["status"] == "completed"

        # Verify idempotent publishing deduplication
        pub1 = await client.post(
            "/api/v1/publishing/schedule",
            headers=headers_a,
            json={
                "edited_video_id": edited_video_id,
                "approval_request_id": approval_id,
                "platform": "youtube",
                "publish_mode": "manual_handoff",
                "title": "Approved Post",
            },
        )
        pub2 = await client.post(
            "/api/v1/publishing/schedule",
            headers=headers_a,
            json={
                "edited_video_id": edited_video_id,
                "approval_request_id": approval_id,
                "platform": "youtube",
                "publish_mode": "manual_handoff",
                "title": "Approved Post",
            },
        )
        assert pub1.status_code == 201
        assert pub1.json()["id"] == pub2.json()["id"]  # Deduplicated!

        # 12. Super Admin access control & management
        non_admin = await client.get("/api/v1/admin/overview", headers=headers_a)
        assert non_admin.status_code == 403

        admin_login = await client.post(
            "/api/v1/auth/login",
            json={"email": "superadmin@omnistudio.ai", "password": "SuperAdminPass!2026"},
        )
        assert admin_login.status_code == 200, admin_login.text
        admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

        admin_ov = await client.get("/api/v1/admin/overview", headers=admin_headers)
        assert admin_ov.status_code == 200
        assert admin_ov.json()["total_clients"] >= 2

        # Super Admin suspends Tenant B -> Tenant B's subsequent calls fail with 403
        tenants_list = (await client.get("/api/v1/admin/tenants", headers=admin_headers)).json()
        tenant_b_id = next(t["id"] for t in tenants_list if "Beta Media" in t["name"])
        susp = await client.patch(
            f"/api/v1/admin/tenants/{tenant_b_id}/status",
            headers=admin_headers,
            json={"status": "suspended"},
        )
        assert susp.status_code == 200
        b_blocked = await client.get("/api/v1/workspaces", headers=headers_b)
        assert b_blocked.status_code == 403
    finally:
        llm_router.complete_json = orig_llm
        research_client.gather_topic_signals = orig_research


@pytest.mark.asyncio
async def test_storage_isolation_rbac_and_provider_config_errors(client: AsyncClient):
    from app.core.exceptions import TenantIsolationError
    from app.core.storage import storage_service

    # Cross-tenant storage traversal must raise TenantIsolationError
    with pytest.raises(TenantIsolationError):
        storage_service.resolve_tenant_file("tenant-a", "../../tenant-b/edited_videos/secret.mp4")

    # Register Tenant C and verify RBAC + unconfigured external API surfacing
    reg_c = await client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Gamma Productions",
            "full_name": "Carol Owner",
            "email": "carol@gamma-example.com",
            "password": "StrongPassword123!",
        },
    )
    assert reg_c.status_code == 201
    headers_c = {"Authorization": f"Bearer {reg_c.json()['access_token']}"}

    # Invite an Editor/Reviewer and verify RBAC blocks team:manage
    inv = await client.post(
        "/api/v1/team/members",
        headers=headers_c,
        json={
            "email": "editor@gamma-example.com",
            "full_name": "Eddie Reviewer",
            "password": "EditorPassword123!",
            "role_name": "editor_reviewer",
        },
    )
    assert inv.status_code == 201

    ed_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "editor@gamma-example.com", "password": "EditorPassword123!"},
    )
    ed_headers = {"Authorization": f"Bearer {ed_login.json()['access_token']}"}

    blocked_invite = await client.post(
        "/api/v1/team/members",
        headers=ed_headers,
        json={
            "email": "another@gamma-example.com",
            "full_name": "Blocked User",
            "password": "BlockedUser123!",
            "role_name": "content_manager",
        },
    )
    assert blocked_invite.status_code == 403

    # Unconfigured HeyGen API key returns explicit 424 ProviderConfigurationError (not mocked)
    heygen_err = await client.get("/api/v1/avatars/provider/heygen", headers=headers_c)
    assert heygen_err.status_code == 424
    assert "heygen" in heygen_err.json()["detail"]["message"].lower()

    # Super Admin configures a new dynamic plan (no hardcoded prices)
    admin_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "superadmin@omnistudio.ai", "password": "SuperAdminPass!2026"},
    )
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}
    plan_res = await client.post(
        "/api/v1/admin/plans",
        headers=admin_headers,
        json={
            "code": "agency_plus",
            "name": "Agency Plus",
            "description": "Custom configured tier",
            "monthly_price_cents": 29900,
            "annual_price_cents": 299000,
            "currency": "usd",
            "max_users": 25,
            "max_workspaces": 15,
            "max_niches": 40,
            "monthly_ai_credits": 12000,
            "max_short_form_videos": 250,
            "max_long_form_videos": 40,
            "storage_limit_mb": 102400,
            "max_social_accounts": 40,
            "feature_flags": {"custom_avatars": True},
            "is_active": True,
        },
    )
    assert plan_res.status_code == 201
    assert plan_res.json()["monthly_price_cents"] == 29900
