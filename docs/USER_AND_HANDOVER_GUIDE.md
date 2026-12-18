# OmniStudio AI — User & Handover Documentation

## 1. Quick Start (Docker Compose)
1. Copy `.env.example` to `.env` and populate `SECRET_KEY`, `ENCRYPTION_MASTER_KEY`, and your external provider keys.
2. Start the full stack:
   ```bash
   docker compose up --build -d
   ```
3. Access:
   - **Client SaaS Dashboard & Onboarding**: `http://localhost:3000`
   - **Super Admin Portal**: `http://localhost:3000/admin`
   - **Backend OpenAPI Docs**: `http://localhost:8000/docs`

## 2. Local Development (Without Docker)
### Backend (Python 3.12)
```bash
cd backend
.venv\Scripts\activate
uvicorn app.main:app --reload --port 8000
```
### Frontend (Next.js 15)
```bash
cd frontend
npm run dev
```

## 3. External Paid API & Permission Dependencies
OmniStudio AI uses real third-party integrations and never substitutes mock data:
- **LLM Scripting & Analysis**: Requires at least one of `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, or `GEMINI_API_KEY` (configurable globally or per-tenant in **Organization Settings -> AI Credentials**).
- **Topic Research**: Uses `TAVILY_API_KEY`, `SERPER_API_KEY`, `YOUTUBE_API_KEY`, and public Reddit signals.
- **TTS Voiceovers**: Requires `ELEVENLABS_API_KEY` or `OPENAI_API_KEY`.
- **Talking-Head AI Avatars**: Requires paid `HEYGEN_API_KEY` or `DID_API_KEY` (capability validation blocks unsupported aspect ratios or durations before billing).
- **Generative B-Roll**: Requires `RUNWAY_API_KEY` (max 10s clips). When external avatar/video keys are not selected, the **FFmpeg Storyboard Engine** generates real MP4 videos locally.
- **Social Media Direct Publishing**: Requires official OAuth app credentials (`YOUTUBE_CLIENT_ID/SECRET`, `META_APP_ID/SECRET`, `TIKTOK_CLIENT_KEY/SECRET`, `LINKEDIN_CLIENT_ID/SECRET`) and platform App Review for production publishing scopes. If direct API publishing is unavailable for an account, OmniStudio AI prepares a **Supported Manual Publishing Package** with downloadable video and captions.
- **Billing**: Requires `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, and Super Admin configured `stripe_price_id` values on plans.

## 4. Client Workflow Walkthrough
1. Register an Organization Workspace (`POST /api/v1/auth/register`).
2. Add Content Niches and Competitors in **Content Niches** and **Competitor Analysis**.
3. Create a Campaign and launch the **LangGraph Multi-Agent Workflow**.
4. Select a researched topic at HITL Gate 1, or generate scripts/videos directly in **AI Script Generator**, **AI Video Generator**, and **Video Editing Studio**.
5. Review the FFmpeg-edited video in **Approval Center** and click **Approve** (publishing is blocked until explicitly approved).
6. Schedule or publish in **Publishing Calendar**.
