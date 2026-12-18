# OmniStudio AI — Multi-Tenant Multi-Agent Content Creation & Social Automation SaaS Platform

OmniStudio AI is an enterprise multi-tenant SaaS platform that operates like an automated digital content agency, powered by **FastAPI**, **PostgreSQL 16 (with Row-Level Security)**, **LangGraph**, **Celery + Redis**, **FFmpeg**, and **Next.js 15 + Tailwind CSS**.

## Repository Structure
- `backend/` — FastAPI control plane, SQLAlchemy models (30+ tables), Alembic migrations + PostgreSQL RLS, 5 specialized AI agents, LangGraph `StateGraph` orchestration, FFmpeg post-production, Stripe billing, Celery workers, and acceptance tests.
- `frontend/` — Next.js 15 TypeScript + Tailwind CSS UI featuring the Midnight Blue & Electric Purple 20-module Client SaaS Dashboard (`/dashboard`) and separate Super Admin Portal (`/admin`).
- `docs/` — Pre-coding 10-part [Architecture Blueprint](docs/ARCHITECTURE.md), [REST API Reference](docs/API_REFERENCE.md), and [User & Handover Guide](docs/USER_AND_HANDOVER_GUIDE.md).
- `infra/` — Production Dockerfiles for Backend and Frontend.
- `docker-compose.yml` & `.env.example` — Full-stack orchestration and environment configuration template.
