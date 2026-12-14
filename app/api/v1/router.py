from fastapi import APIRouter
from app.api.responses import enveloped_router

from app.schemas.health import PingResponse
from app.api.v1.marketplace import router as marketplace_router
from app.api.v1.ai import router as ai_router
from app.api.v1.organizations import router as organizations_router
from app.api.v1.offers import router as offers_router
from app.api.v1.deals import router as deals_router
from app.api.v1.payments import router as payments_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.auth import router as auth_router

ping_router = APIRouter(tags=["Health"])


@ping_router.get("/ping", response_model=PingResponse)
def ping() -> PingResponse:
    return PingResponse()


router = APIRouter()
response_router = APIRouter()
for source in (auth_router, marketplace_router, ai_router, organizations_router, offers_router,
               deals_router, payments_router, dashboard_router, ping_router):
    router.include_router(source)
    response_router.include_router(enveloped_router(source))
