# Architecture & Engineering Blueprint
## AI-Powered Multi-Agent Content Creation & Automation SaaS Platform (**OmniStudio AI**)

---

## 1. System Architecture

OmniStudio AI is a multi-tenant, event-driven, asynchronous SaaS platform built with strict separation between the presentation layer (Client SaaS Dashboard & Super Admin Portal), the REST API & orchestration control plane, and isolated background workers for AI inference, FFmpeg post-production, and social media publishing.

```mermaid
flowchart TB
    subgraph Clients["Client Layer (Next.js 15 / React / TypeScript / Tailwind)"]
        CD["Client SaaS Dashboard\n(/dashboard/*)"]
        SA["Super Admin Portal\n(/admin/*)"]
    end

    subgraph Edge["API Gateway & Security Layer"]
        NGINX["Reverse Proxy / HTTPS / Rate Limiter"]
        API["FastAPI Control Plane\n(JWT Auth + RBAC + Tenant Context + Encryption)"]
    end

    subgraph Orchestration["Multi-Agent Orchestration (LangGraph)"]
        LG["LangGraph StateGraph Engine\n(PostgreSQL Checkpointer + HITL Interrupts)"]
        A1["Agent 1: Viral Topic Researcher"]
        A2["Agent 2: Competitor Analyst"]
        A3["Agent 3: AI Video Generator\n(Script + Voice + Avatar + Scene)"]
        A4["Agent 4: Automated Video Editor\n(FFmpeg Pipeline)"]
        A5["Agent 5: Approval & Social Publisher"]
    end

    subgraph Workers["Async Execution Plane (Celery + Redis)"]
        WQ_AI["Queue: ai_agents\n(Research, Competitor, Script, Video)"]
        WQ_VID["Queue: video_processing\n(FFmpeg Transcode, Subtitles, Branding)"]
        WQ_PUB["Queue: publishing\n(Scheduled & Immediate Social Posts)"]
    end

    subgraph Data["Persistence & Storage Layer"]
        PG["PostgreSQL 16\n(Tenant-Isolated Relational DB + Checkpoints)"]
        RD["Redis 7\n(Broker, Result Backend, Rate Limits, Locks)"]
        OBJ["Object Storage (S3 / MinIO / Local Tenant Vault)\n/tenants/{tenant_id}/workspaces/{ws_id}/..."]
    end

    subgraph External["External Providers (Configured via Encrypted Vault)"]
        LLM["LLMs: OpenAI / Anthropic / Gemini"]
        RES["Research: Tavily / Serper / YouTube Data API"]
        AVT["Avatars & Video: HeyGen / Runway / D-ID"]
        TTS["TTS: ElevenLabs / OpenAI TTS"]
        PAY["Billing: Stripe"]
        SOC["Social OAuth: YouTube, Meta (IG/FB), TikTok, LinkedIn"]
    end

    CD --> NGINX
    SA --> NGINX
    NGINX --> API
    API --> PG
    API --> RD
    API --> LG
    API --> WQ_AI
    API --> WQ_VID
    API --> WQ_PUB

    LG --> A1 & A2 & A3 & A4 & A5
    WQ_AI --> A1 & A2 & A3
    WQ_VID --> A4
    WQ_PUB --> A5

    A1 & A2 & A3 & A4 & A5 --> PG
    A3 & A4 --> OBJ
    A1 & A2 --> RES & LLM
    A3 --> LLM & TTS & AVT
    A5 --> SOC
    API --> PAY
```

### Architectural Principles
1. **Control-Plane / Data-Plane Split**: FastAPI handles synchronous auth, RBAC, tenant-scoped CRUD, credit reservations, and webhook ingestion; long-running agent runs, FFmpeg rendering, and media uploads execute asynchronously in Celery workers.
2. **Zero-Trust Tenant Boundaries**: Every resource carries `tenant_id` (and `workspace_id` where applicable). Tokens bind `user_id`, `tenant_id`, and `role`; Super Admin operations use an explicit `is_super_admin` flag and separate `/api/v1/admin/*` routes that never expose decrypted tenant OAuth tokens or API secrets.
3. **Provider Abstraction & Graceful Capability Validation**: Every AI, TTS, Avatar, Video, and Social provider implements a typed adapter with explicit `ProviderCapabilities` (supported aspect ratios, max duration, OAuth scopes, API key availability) so unsupported formats fail fast before incurring API charges.

---

## 2. Multi-Agent & LangGraph Architecture

The 5 specialized AI agents are orchestrated by a persistent **LangGraph `StateGraph`** with PostgreSQL checkpointing (`langgraph-checkpoint-postgres` / SQLAlchemy checkpoint store) and **Human-in-the-Loop (HITL)** `interrupt` gates.

```mermaid
flowchart LR
    START((Campaign Start)) --> R["Agent 1:\nViral Topic Researcher"]
    R --> C["Agent 2:\nCompetitor Analyst"]
    C --> REC["Opportunity Scoring &\nTopic Recommendation"]
    REC --> HITL_T{{"HITL Gate 1:\nClient Selects Topic"}}
    HITL_T --> VG["Agent 3:\nAI Video Generator\n(Script -> Voice -> Avatar/Scenes)"]
    VG --> VE["Agent 4:\nAutomated Video Editor\n(FFmpeg Trim, Subs, Music, Brand, 9:16/16:9)"]
    VE --> HITL_A{{"HITL Gate 2:\nAgent 5 Human Approval"}}
    HITL_A -- "Request Revisions /\nRegenerate" --> VG
    HITL_A -- "Edit Requested" --> VE
    HITL_A -- "Approved" --> PUB["Agent 5:\nSocial Media Publisher\n(Idempotent Publish / Schedule)"]
    PUB --> REC_RES["Record Published URLs &\nAudit Trail"]
    REC_RES --> END((Complete))
```

### Shared LangGraph `ContentPipelineState`
- **Identity & Isolation**: `tenant_id`, `organization_id`, `workspace_id`, `campaign_id`, `niche_id`, `initiated_by_user_id`, `workflow_run_id`
- **Research Context**: `niche_config`, `audience_profile`, `researched_topics[]`, `research_sources[]`, `competitor_reports[]`, `opportunity_matrix[]`
- **Selection & Generation**: `selected_topic_id`, `target_format` (`short_form` | `long_form`), `target_platforms[]`, `script_id`, `script_payload`, `voiceover_id`, `avatar_job_id`, `raw_video_id`
- **Post-Production & Approval**: `edited_video_id`, `thumbnail_id`, `subtitle_id`, `approval_request_id`, `approval_status` (`pending` | `approved` | `rejected` | `revision_requested`), `revision_notes`
- **Publishing & Safety**: `idempotency_keys{}`, `publish_schedule_ids[]`, `published_urls{}`, `credit_reservation_id`, `error_history[]`, `retry_count`, `current_node`

### Idempotency & Cost-Protection Guarantees
- **Credit Pre-Authorization**: Before Agent 3 invokes paid TTS/Avatar/Video APIs, a `CreditReservation` row locks estimated credits; unused credits are released on cancellation or failure.
- **Step Checkpointing**: Completed expensive nodes (e.g., HeyGen render) persist `external_job_id` and artifact URLs immediately in PostgreSQL so retries resume from post-render rather than re-billing external APIs.
- **Publish Deduplication**: Every publishing attempt computes a deterministic `idempotency_key = sha256(tenant_id, edited_video_id, social_account_id, platform, scheduled_slot)` enforced by a DB unique constraint.

---

## 3. Database ER Diagram (PostgreSQL)

All tenant-owned tables include `tenant_id` indexed as the leading column of composite indexes `(tenant_id, id)` and `(tenant_id, created_at)`.

```mermaid
erDiagram
    TENANTS ||--o{ ORGANIZATIONS : owns
    TENANTS ||--o{ USERS : isolates
    TENANTS ||--o{ SUBSCRIPTIONS : holds
    SUBSCRIPTION_PLANS ||--o{ SUBSCRIPTIONS : defines
    SUBSCRIPTIONS ||--o{ PAYMENTS : bills
    TENANTS ||--|| AI_CREDIT_BALANCES : tracks
    AI_CREDIT_BALANCES ||--o{ USAGE_TRANSACTIONS : logs

    ORGANIZATIONS ||--o{ WORKSPACES : contains
    USERS ||--o{ ORGANIZATION_MEMBERS : joins
    ORGANIZATIONS ||--o{ ORGANIZATION_MEMBERS : has
    ROLES ||--o{ ORGANIZATION_MEMBERS : grants

    WORKSPACES ||--o{ NICHES : defines
    WORKSPACES ||--o{ CAMPAIGNS : runs
    NICHES ||--o{ CAMPAIGNS : targets
    NICHES ||--o{ COMPETITORS : tracks

    CAMPAIGNS ||--o{ RESEARCH_TOPICS : discovers
    RESEARCH_TOPICS ||--o{ RESEARCH_SOURCES : cites
    COMPETITORS ||--o{ COMPETITOR_REPORTS : produces
    CAMPAIGNS ||--o{ WORKFLOW_RUNS : executes

    RESEARCH_TOPICS ||--o{ SCRIPTS : inspires
    SCRIPTS ||--o{ VOICEOVERS : narrates
    TENANTS ||--o{ AVATARS : configures
    SCRIPTS ||--o{ GENERATED_VIDEOS : renders
    AVATARS ||--o{ GENERATED_VIDEOS : presents
    VOICEOVERS ||--o{ GENERATED_VIDEOS : voices

    GENERATED_VIDEOS ||--o{ EDITED_VIDEOS : produces
    EDITED_VIDEOS ||--o{ THUMBNAILS : pairs
    EDITED_VIDEOS ||--o{ SUBTITLES : captions
    EDITED_VIDEOS ||--o{ APPROVAL_REQUESTS : requires

    TENANTS ||--o{ SOCIAL_MEDIA_ACCOUNTS : connects
    EDITED_VIDEOS ||--o{ PUBLISHING_SCHEDULES : schedules
    SOCIAL_MEDIA_ACCOUNTS ||--o{ PUBLISHING_SCHEDULES : targets
    PUBLISHING_SCHEDULES ||--o{ PUBLISHING_HISTORY : records

    TENANTS ||--o{ AGENT_EXECUTION_LOGS : audits
    TENANTS ||--o{ NOTIFICATIONS : alerts
    TENANTS ||--o{ AUDIT_LOGS : secures
```

---

## 4. API Endpoint Specification (REST `/api/v1`)

| Domain | Method & Path | Role Required | Description |
|---|---|---|---|
| **Auth** | `POST /auth/register` | Public | Register new Tenant, Organization, Owner user & Free Trial subscription |
| | `POST /auth/login` | Public | Authenticate & issue JWT access + refresh tokens |
| | `POST /auth/refresh` | Authenticated | Rotate refresh token |
| | `GET /auth/me` | Authenticated | Current user, tenant, organization, role & permissions |
| | `POST /auth/export-data` | Org Owner | GDPR/tenant data archive export |
| | `DELETE /auth/account` | Org Owner | Soft/hard tenant & user deletion flow |
| **Workspaces & Team** | `GET/POST /workspaces` | Org Admin+ | List/create workspaces (plan limit checked) |
| | `PATCH/DELETE /workspaces/{id}` | Org Admin+ | Update or archive workspace |
| | `GET/POST /team/members` | Org Admin+ | List/invite organization members with RBAC roles |
| | `PATCH/DELETE /team/members/{id}` | Org Owner | Update role or revoke member |
| **Niches & Campaigns** | `GET/POST /niches` | Content Mgr+ | Manage tenant content niches (plan limit checked) |
| | `GET/POST /campaigns` | Content Mgr+ | Create & manage campaigns |
| | `POST /campaigns/{id}/workflow/start` | Content Mgr+ | Launch LangGraph end-to-end pipeline |
| | `GET /campaigns/{id}/workflow/status` | Editor+ | Inspect LangGraph state, node logs & HITL pauses |
| | `POST /campaigns/{id}/workflow/resume` | Content Mgr+ | Resume HITL gate (topic selection / approval) |
| **Agent 1: Research** | `POST /research/topics/discover` | Content Mgr+ | Run Viral Topic Researcher agent |
| | `GET /research/topics` | Editor+ | List researched topics, scores & source citations |
| | `POST /research/topics/{id}/select` | Content Mgr+ | Select topic for campaign production |
| **Agent 2: Competitors** | `GET/POST /competitors` | Content Mgr+ | Add competitors & public profile URLs |
| | `POST /competitors/{id}/analyze` | Content Mgr+ | Run Competitor Analysis agent (real public metadata + LLM synthesis) |
| | `GET /competitors/reports` | Editor+ | Fetch competitor reports & content gap matrix |
| **Agent 3: Generator** | `POST /scripts/generate` | Content Mgr+ | Generate/regenerate hook-driven or chaptered scripts |
| | `GET /avatars` / `POST /avatars/custom` | Content Mgr+ | List provider avatars & register custom authorized avatars |
| | `POST /voiceovers/generate` | Content Mgr+ | Generate TTS voiceover audio |
| | `POST /videos/generate` | Content Mgr+ | Validate provider capabilities & trigger short/long-form generation |
| **Agent 4: Video Editor** | `POST /videos/{id}/edit` | Content Mgr+ | Run FFmpeg pipeline (trim, silence cut, subs, music, watermark, export) |
| | `GET /videos/edited` | Editor+ | List edited videos, thumbnails, subtitle tracks & specs |
| **Agent 5: Approval & Publish** | `GET /approvals` | Editor+ | List pending/historical approval requests |
| | `POST /approvals/{id}/decide` | Editor+ | Approve, reject, request edit, or request regeneration |
| | `GET /social/oauth/{platform}/authorize` | Org Admin+ | Initiate OAuth 2.0 flow (YouTube, Meta, TikTok, LinkedIn) |
| | `GET /social/oauth/{platform}/callback` | Public/State | Exchange OAuth code & store Fernet-encrypted tokens |
| | `GET/DELETE /social/accounts` | Org Admin+ | Manage connected social accounts |
| | `POST /publishing/schedule` | Content Mgr+ | Schedule or immediately publish **approved** video (idempotent) |
| | `GET /publishing/calendar` | Editor+ | Calendar & publishing history with live URLs & retry controls |
| **Billing & Credits** | `GET /billing/plans` | Authenticated | List active subscription plans |
| | `GET /billing/subscription` | Org Admin+ | Current subscription, usage counters & credit balance |
| | `POST /billing/checkout` | Org Owner | Create Stripe checkout / upgrade / downgrade session |
| | `POST /billing/webhooks/stripe` | Stripe Sig | Verified webhook handler for activation, renewal & invoices |
| | `GET /billing/invoices` | Org Owner | Payment & invoice history |
| **Analytics & Settings** | `GET /analytics/overview` | Editor+ | Tenant dashboard KPIs & time-series metrics |
| | `GET/PUT /settings/ai-credentials` | Org Owner | Store encrypted tenant-specific provider API keys (never returned plaintext) |
| | `GET /notifications` / `PATCH /notifications/{id}/read` | Authenticated | In-app notifications |
| **Super Admin** | `GET /admin/overview` | Super Admin | Platform-wide KPIs, revenue & job health |
| | `GET/PATCH /admin/tenants` | Super Admin | Inspect, activate, suspend organizations |
| | `GET/POST/PATCH /admin/plans` | Super Admin | Configure plans, pricing, limits & credits (no hardcoded pricing) |
| | `POST /admin/tenants/{id}/credits` | Super Admin | Adjust tenant AI credits with audit entry |
| | `GET /admin/logs/system` / `GET /admin/logs/audit` | Super Admin | System errors, agent execution & security audit logs |

---

## 5. Third-Party API Integration Plan

Every external dependency uses a real HTTP/SDK client with explicit configuration checks, capability validation, and transparent surfacing when an external key or paid/partner approval is absent.

| Capability | Primary Real Provider(s) | Auth / Access Requirements | Capability & Policy Safeguards |
|---|---|---|---|
| **LLM & Scripting** | OpenAI (`gpt-4o`), Anthropic (`claude-3-5-sonnet`), Google Gemini (`gemini-2.5-flash` / `pro`) | Paid API key (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY` or tenant-encrypted key) | Strict JSON schema outputs, token usage logging, credit deduction per 1K tokens |
| **Viral Topic Research** | Tavily Search API, Google/Serper Trends & Search, YouTube Data API v3, Reddit public JSON | Paid API key for Tavily/Serper; Google Cloud OAuth/API Key for YouTube Data API | Real citation URLs stored in `research_sources`; zero fabricated search metrics |
| **Competitor Analysis** | YouTube Data API v3 (`channels`, `playlistItems`, `videos`), Instagram Graph API (business discovery), public HTML OpenGraph/RSS metadata | YouTube API key; Meta Business App Review for IG Graph; public HTTP GET respecting `robots.txt` | **Never bypasses login/auth or scrapes behind auth walls**; unavailable private metrics marked `unavailable` |
| **AI Voiceover (TTS)** | ElevenLabs API, OpenAI Audio Speech API | Paid API key (`ELEVENLABS_API_KEY`, `OPENAI_API_KEY`) | Language & voice ID validation, pronunciation dictionary support |
| **AI Avatar & Talking Head** | HeyGen API v2, D-ID API | Paid API tier required (`HEYGEN_API_KEY`, `DID_API_KEY`) | Pre-flight validation of aspect ratio (`9:16` vs `16:9`), max duration, and avatar ID |
| **Generative Scene B-Roll** | Runway Gen-3 / Luma / OpenAI Sora / local visual composition fallback via FFmpeg | Paid API key (`RUNWAY_API_KEY`); FFmpeg scene compositor for title/image/motion slides when generative video API is unconfigured | Provider capability matrix enforces max clip seconds before job dispatch |
| **Video Post-Production** | **FFmpeg** (`ffmpeg` / `ffprobe` CLI + `imageio-ffmpeg` bundled binary fallback) | Open-source local/worker binary | Trim, `silenceremove`, `xfade` transitions, ASS/SRT burned subtitles, `loudnorm`, watermark overlay, `9:16`/`16:9` scaling, thumbnail extraction |
| **Social Publishing** | YouTube Data API v3, Meta Graph API (Instagram Reels & Facebook Pages), TikTok Content Posting API, LinkedIn Videos/Posts API | Official OAuth 2.0 apps; Meta/TikTok require App Review & business/creator accounts for direct publish | Respects platform eligibility; provides **Supported Manual Publishing Package** (ready video + caption + checklist + manual URL recording) if direct API permission is restricted |
| **Payments & Billing** | Stripe Checkout & Webhooks (`stripe` Python SDK) | Stripe Secret Key + Webhook Signing Secret | Idempotent webhook processing; Super Admin configures Stripe Price IDs dynamically |

---

## 6. Tenant Isolation Strategy

1. **Database-Level Logical Isolation + PostgreSQL RLS**:
   - Every tenant-owned table has a non-null `tenant_id` foreign key with cascading indexing.
   - PostgreSQL migration generates Row-Level Security (RLS) policies (`CREATE POLICY tenant_isolation ON <table> USING (tenant_id = current_setting('app.current_tenant_id', true)::uuid)`) enabled in PostgreSQL environments, backed simultaneously by mandatory SQLAlchemy session-level `tenant_id` filtering and explicit ownership assertions in every service repository.
2. **Application & Auth Context**:
   - JWT claims embed `sub` (user_id), `tid` (tenant_id), `oid` (organization_id), `role`, and `sa` (is_super_admin).
   - A FastAPI `TenantContext` dependency extracts `tid` strictly from the verified JWT—never from request body or query params—and injects it into every DB query and Celery task payload.
3. **Credential Vault**:
   - Social OAuth tokens (`access_token`, `refresh_token`) and tenant-provided AI API keys are encrypted at rest with **Fernet (AES-128-CBC + HMAC-SHA256)** derived from `ENCRYPTION_MASTER_KEY` + tenant salt. Plaintext credentials are **never** serialized in API responses or Super Admin views.
4. **File & Object Storage Isolation**:
   - Media paths follow `storage/tenants/{tenant_id}/workspaces/{workspace_id}/campaigns/{campaign_id}/...` with path-traversal canonicalization checks and signed download endpoints enforcing `tenant_id` verification.
5. **Cross-Tenant Penetration Verification**:
   - Automated acceptance tests register Tenant A and Tenant B and assert `403`/`404` on every cross-tenant resource ID attempt (campaigns, topics, competitors, videos, approvals, social accounts, billing).

---

## 7. Subscription and Billing Design

- **Dynamic Admin-Configured Plans** (stored in `subscription_plans`, zero hardcoded pricing in business logic):
  - Seeded default templates (editable by Super Admin): **Free Trial**, **Basic**, **Professional**, **Enterprise**.
  - Configurable attributes per plan: `monthly_price_cents`, `annual_price_cents`, `currency`, `max_users`, `max_workspaces`, `max_niches`, `monthly_ai_credits`, `max_short_form_videos`, `max_long_form_videos`, `storage_limit_mb`, `max_social_accounts`, `feature_flags` (JSONB: custom avatars, 4K export, priority queue, API keys BYOK), `stripe_price_id`.
- **Credit & Quota Ledger**:
  - Every tenant has an `ai_credit_balances` record (`available_credits`, `reserved_credits`, `lifetime_used`) and immutable `usage_transactions` ledger (`reserve`, `commit`, `release`, `topup`, `monthly_reset`, `admin_adjust`).
  - Third-party API actions (LLM tokens, TTS characters, Avatar minutes, Video renders) calculate exact credit cost from configurable `credit_rate_card` weights—third-party API calls are **never** treated as unlimited.
- **Lifecycle**:
  - Registration provisions a `trialing` subscription with trial expiry (`trial_ends_at`).
  - Stripe Checkout + Webhooks handle `active`, `past_due`, `canceled`, upgrades/downgrades (prorated), monthly credit resets, and `payments` invoice records.
  - Quota middleware blocks resource creation (`402 Payment Required` / `403 Quota Exceeded`) when `max_*` limits or credits are exhausted or subscription is expired/suspended.

---

## 8. Development Timeline (12 Phases)

| Phase | Deliverable |
|---|---|
| **Phase 1** | Multi-tenant SaaS core, JWT auth, RBAC (`Super Admin`, `Owner`, `Admin`, `Content Manager`, `Editor`), Fernet credential encryption |
| **Phase 2** | PostgreSQL schema (30+ tables), Alembic migrations, RLS policies, Workspaces, Niches, Campaigns |
| **Phase 3** | Agent 1: Viral Topic Researcher (Tavily/YouTube/Web search + LLM scoring + citations) |
| **Phase 4** | Agent 2: Competitor Analysis Agent (YouTube/public metadata ingestion + content gap & hook reports) |
| **Phase 5** | Agent 3: Script Generator, AI Avatar Studio, TTS Voiceovers, Short-Form & Long-Form capability-validated video pipeline |
| **Phase 6** | Agent 4: Automated FFmpeg Video Editor (trim, silence removal, transitions, ASS subtitles, music, watermark, 9:16 & 16:9 exports, thumbnails) |
| **Phase 7** | Agent 5: Human Approval Center + Social Media OAuth & Publishing + Manual Publishing fallback |
| **Phase 8** | LangGraph Multi-Agent `StateGraph` with persistent checkpoints, HITL interrupts, retries & execution logs |
| **Phase 9** | Subscription, Stripe Billing, Credit Reservation Ledger & Quota Enforcement |
| **Phase 10** | Social Media OAuth adapters (YouTube, Instagram, Facebook, TikTok, LinkedIn) & Publishing Calendar |
| **Phase 11** | Separate Super Admin Dashboard + Complete 20-Module Client SaaS Dashboard (Midnight Blue & Electric Purple UI) |
| **Phase 12** | Docker Compose stack, OpenAPI docs, User/Handover docs, automated multi-tenant acceptance & security test suite |

---

## 9. Technical Risk Assessment

| Risk | Severity | Mitigation |
|---|---|---|
| **External API rate limits / downtime / paid tier gating** (HeyGen, Runway, ElevenLabs, Meta App Review) | High | Provider capability matrix pre-checks keys & format limits; graceful fallback to supported manual publishing or FFmpeg visual synthesis where authorized; clear `ProviderConfigurationError` surfaced in UI without silent mocking |
| **Duplicate social posts or double-charged AI renders on worker retry** | Critical | Deterministic idempotency keys in DB; checkpointed `external_job_id`; atomic `CreditReservation` pattern |
| **Cross-tenant data leakage (IDOR / S3 path / Redis cache)** | Critical | Mandatory `TenantContext` from JWT, composite `(tenant_id, id)` queries, PostgreSQL RLS, tenant-prefixed storage with canonical path checks, automated cross-tenant test suite |
| **FFmpeg OOM or blocking web threads during 16:9 long-form renders** | High | Dedicated Celery `video_processing` queue, bounded worker concurrency, `ffprobe` pre-validation, streaming file handling |
| **OAuth token expiration mid-schedule** | Medium | Pre-publish token refresh job with encrypted token rotation & instant notification + manual retry action |

---

## 10. Estimated Infrastructure & Third-Party API Expenses (Monthly Baseline)

*Estimates assume early commercial launch (10–50 active client organizations, ~500 short-form + 50 long-form videos/month).*

### Cloud Infrastructure (Production Baseline)
| Component | Specification | Est. Monthly Cost (USD) |
|---|---|---|
| **API & Next.js Hosting** | 2x App Containers (2 vCPU, 4 GB RAM each) | \$60 – \$100 |
| **Video Processing Workers** | 2x CPU-Optimized Workers (4 vCPU, 8 GB RAM, FFmpeg) | \$80 – \$160 |
| **Managed PostgreSQL 16** | 2 vCPU, 4 GB RAM, 100 GB SSD + Automated Backups | \$50 – \$90 |
| **Managed Redis 7** | 1–2 GB HA Cluster (Celery broker & locks) | \$20 – \$40 |
| **Object Storage & CDN** | S3 / Cloudflare R2 (500 GB video assets + egress) | \$15 – \$45 |
| **Monitoring & Error Tracking** | Sentry + Prometheus/Grafana or cloud logs | \$0 – \$30 |
| **Subtotal Infrastructure** | | **\$225 – \$465 / mo** |

### Third-Party AI & Publishing APIs (Variable Usage)
| Provider | Typical Pricing Model | Est. Monthly Cost (at 550 videos) |
|---|---|---|
| **LLM (OpenAI / Gemini / Anthropic)** | ~\$0.15–\$3.00 / 1M input tokens | \$25 – \$120 |
| **Research API (Tavily / Serper)** | ~\$0.005–\$0.01 / search query | \$15 – \$50 |
| **ElevenLabs TTS** | Creator/Pro plans (~100k–500k chars/mo) | \$22 – \$99 |
| **AI Avatar (HeyGen / D-ID)** | API Scale credits (~\$0.50–\$2.00 / video min) | \$150 – \$600 (pass-through via AI Credits) |
| **Generative B-Roll (Runway)** | ~\$0.05–\$0.10 / sec generated | \$50 – \$250 (pass-through via AI Credits) |
| **Stripe Billing** | 2.9% + \$0.30 per successful transaction | Variable (% of GMV) |
| **YouTube / Meta / TikTok / LinkedIn** | Free developer APIs (subject to app review & quota) | \$0 |
| **Total Variable AI Costs** | *Covered by tenant AI Credit pricing* | **\$262 – \$1,119 / mo** |
