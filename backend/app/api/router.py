"""Versioned business endpoints."""

from fastapi import APIRouter, Depends

from app.api.auth_routes import router as auth_router
from app.api.browser_security import require_browser_csrf

business_router = APIRouter(prefix="/api/v1", dependencies=[Depends(require_browser_csrf)])
business_router.include_router(auth_router)
