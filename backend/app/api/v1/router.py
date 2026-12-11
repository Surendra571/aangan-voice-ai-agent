"""API v1 root router."""

from fastapi import APIRouter

from app.api.v1 import (
    analytics,
    callbacks,
    calls,
    conversations,
    customers,
    eligibility,
    health,
    retell,
    submissions,
    webhooks,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(customers.router)
api_router.include_router(conversations.router)
api_router.include_router(eligibility.router)
api_router.include_router(calls.router)
api_router.include_router(callbacks.router)
api_router.include_router(analytics.router)
api_router.include_router(retell.router)
api_router.include_router(submissions.router)
api_router.include_router(webhooks.router)
