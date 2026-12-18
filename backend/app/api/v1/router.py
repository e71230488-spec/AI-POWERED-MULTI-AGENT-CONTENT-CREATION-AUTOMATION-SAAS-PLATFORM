from fastapi import APIRouter

from app.api.v1 import (
    admin,
    approvals_publishing,
    auth,
    billing_analytics,
    niches_campaigns,
    research_competitors,
    studio,
    workspaces,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(workspaces.router)
api_router.include_router(niches_campaigns.router)
api_router.include_router(research_competitors.router)
api_router.include_router(studio.router)
api_router.include_router(approvals_publishing.router)
api_router.include_router(billing_analytics.router)
api_router.include_router(admin.router)
