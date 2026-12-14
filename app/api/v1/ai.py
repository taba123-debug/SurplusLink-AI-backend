from typing import Annotated

from fastapi import APIRouter, Body, Depends, Request
from sqlalchemy.orm import Session

from app.api.dependencies import Actor, get_db, get_seller_manager, get_buyer_manager
from app.schemas.extraction import ParseRequest, LotParseResponse, RequirementParseResponse
from app.services import ai_quota
from app.services.ai import get_provider, parse

router = APIRouter(prefix="/ai", tags=["AI"])


def body_example(text: str):
    """Pre-fill Swagger; its generated defaults for the optional fields are invalid."""
    return Body(openapi_examples={"ready": {"summary": "Ready to run", "value": {"description": text}}})


LotText = Annotated[ParseRequest, body_example(
    "200 sealed biscuit packs in Gulberg, Lahore, asking Rs. 140 per pack, minimum Rs. 110, expiry in 45 days.")]
RequirementText = Annotated[ParseRequest, body_example(
    "Need 150 biscuit packs under Rs. 20,000 in Lahore, minimum 30 days remaining.")]


def get_ai_quota(request: Request, identity: Actor, session: Annotated[Session, Depends(get_db)]):
    """Returned as a callable so only valid requests are counted."""
    return lambda: ai_quota.consume(session, request.app.state.settings, identity.user.id)


@router.post("/parse-lot", response_model=LotParseResponse, dependencies=[Depends(get_seller_manager)])
def parse_lot(data: LotText, provider: Annotated[object, Depends(get_provider)], quota: Annotated[object, Depends(get_ai_quota)]):
    quota()
    return parse("lot", data.text, provider, data.reference_date, data.timezone)


@router.post("/parse-requirement", response_model=RequirementParseResponse, dependencies=[Depends(get_buyer_manager)])
def parse_requirement(data: RequirementText, provider: Annotated[object, Depends(get_provider)], quota: Annotated[object, Depends(get_ai_quota)]):
    quota()
    return parse("requirement", data.text, provider, data.reference_date, data.timezone)
