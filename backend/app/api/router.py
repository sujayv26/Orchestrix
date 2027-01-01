"""Versioned business endpoints."""

from fastapi import APIRouter, Depends

from app.api.auth_routes import router as auth_router
from app.api.beta import router as beta_router
from app.api.browser_security import require_browser_csrf
from app.api.evidence_routes import router as evidence_router
from app.api.github_access import proposal_permission
from app.api.github_routes import router as github_router
from app.api.intelligence_routes import router as intelligence_router
from app.api.plan_routes import router as plan_router
from app.api.planning_routes import router as planning_router
from app.api.proposal_routes import router as proposal_router
from app.api.workspace_routes import router as workspace_router

business_router = APIRouter(prefix="/api/v1", dependencies=[Depends(require_browser_csrf)])
business_router.include_router(auth_router)
business_router.include_router(beta_router)
business_router.include_router(workspace_router)
business_router.include_router(plan_router)
business_router.include_router(proposal_router, dependencies=[Depends(proposal_permission)])
business_router.include_router(planning_router)
business_router.include_router(evidence_router)
business_router.include_router(github_router)
business_router.include_router(intelligence_router)
