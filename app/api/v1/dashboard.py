from fastapi import APIRouter, Request

from app.api.dependencies import Actor
from app.api.v1.marketplace import DB, RELEASE
from app.schemas.marketplace import DashboardResponse
from app.services.dashboard_service import summary

router = APIRouter(tags=["Dashboard"])


@router.get("/dashboard/summary", response_model=DashboardResponse, dependencies=RELEASE)
def dashboard(request: Request, session: DB, actor: Actor):
    # Hosted demo logins are shared, so platform-wide totals stay local.
    return summary(session, actor, show_platform=request.app.state.settings.app_env == "development")
