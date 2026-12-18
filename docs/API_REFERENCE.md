# OmniStudio AI — REST API Specification (`/api/v1`)

Interactive OpenAPI/Swagger documentation is served automatically at `/docs` and ReDoc at `/redoc` when running the FastAPI backend.

## Authentication & Tenant Lifecycle
- `POST /api/v1/auth/register` — Registers a new Tenant, Organization, Owner user, Default Workspace, 14-day Free Trial Subscription, and AI Credit Balance.
- `POST /api/v1/auth/login` — Issues JWT access + refresh tokens bound to `tenant_id`, `organization_id`, and `role`.
- `POST /api/v1/auth/refresh` — Rotates access and refresh tokens.
- `GET /api/v1/auth/me` — Returns current authenticated user & tenant profile.
- `POST /api/v1/auth/export-data` — Exports tenant workspaces, niches, and campaigns (Org Owner).
- `DELETE /api/v1/auth/account` — Deactivates tenant and user accounts with audit entry (Org Owner).

## Workspaces, Niches, Campaigns & Team
- `GET / POST /api/v1/workspaces`, `DELETE /api/v1/workspaces/{id}`
- `GET / POST /api/v1/team/members`, `PATCH /api/v1/team/members/{member_id}`
- `GET / POST /api/v1/niches`
- `GET / POST /api/v1/campaigns`
- `POST /api/v1/campaigns/{id}/workflow/start` — Launches LangGraph multi-agent workflow (sync or Celery async).
- `GET /api/v1/campaigns/{id}/workflow/status` — Returns checkpoint state and `AgentExecutionLog` entries.
- `POST /api/v1/campaigns/{id}/workflow/resume` — Resumes LangGraph HITL interrupt gates (`selected_topic_id` or `decision`).

## Specialized AI Agents & Studio
- `POST /api/v1/research/topics/discover`, `GET /api/v1/research/topics`, `POST /api/v1/research/topics/{id}/select`
- `GET / POST /api/v1/competitors`, `POST /api/v1/competitors/{id}/analyze`, `GET /api/v1/competitors/reports`
- `GET /api/v1/scripts`, `POST /api/v1/scripts/generate`
- `GET /api/v1/avatars`, `GET /api/v1/avatars/provider/{provider}`, `POST /api/v1/avatars/custom`
- `GET /api/v1/voiceovers`, `POST /api/v1/voiceovers/generate`
- `GET /api/v1/videos/providers/capabilities`, `GET /api/v1/videos`, `POST /api/v1/videos/generate`
- `POST /api/v1/videos/{id}/edit`, `GET /api/v1/videos/edited`, `GET /api/v1/media/download?key=...`

## Approval, Social OAuth & Publishing
- `GET / POST /api/v1/approvals`, `POST /api/v1/approvals/{id}/decide`
- `GET /api/v1/social/oauth/{platform}/authorize`, `GET /api/v1/social/oauth/{platform}/callback`
- `GET /api/v1/social/accounts`, `DELETE /api/v1/social/accounts/{id}`
- `POST /api/v1/publishing/schedule`, `GET /api/v1/publishing/calendar`, `POST /api/v1/publishing/{id}/retry`

## Billing, Analytics, Settings & Notifications
- `GET /api/v1/billing/plans`, `GET /api/v1/billing/subscription`, `POST /api/v1/billing/checkout`, `POST /api/v1/billing/webhooks/stripe`, `GET /api/v1/billing/invoices`
- `GET /api/v1/analytics/overview`
- `GET / PUT /api/v1/settings/ai-credentials`
- `GET /api/v1/notifications`, `PATCH /api/v1/notifications/{id}/read`

## Super Admin Portal (`/api/v1/admin/*`)
- `GET /api/v1/admin/overview`
- `GET /api/v1/admin/tenants`, `PATCH /api/v1/admin/tenants/{id}/status`, `POST /api/v1/admin/tenants/{id}/credits`
- `GET / POST /api/v1/admin/plans`
- `GET /api/v1/admin/logs/system`, `GET /api/v1/admin/logs/audit`
