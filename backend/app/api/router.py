"""Versioned API router aggregation."""

from fastapi import APIRouter, Depends

from app.api.deps import verify_csrf
from app.api.routes.analytics import router as analytics_router
from app.api.routes.applications import router as applications_router
from app.api.routes.auth import router as auth_router
from app.api.routes.companies import router as companies_router
from app.api.routes.gmail import router as gmail_router
from app.api.routes.health import router as health_router
from app.api.routes.reminders import router as reminders_router

api_router = APIRouter(dependencies=[Depends(verify_csrf)])
api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(companies_router)
api_router.include_router(applications_router)
api_router.include_router(analytics_router)
api_router.include_router(gmail_router)
api_router.include_router(reminders_router)
