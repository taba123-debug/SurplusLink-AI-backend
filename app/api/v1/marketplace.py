from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session

from app.api.dependencies import (Actor, get_db, get_org, get_manager_org, get_seller, get_seller_manager,
    get_buyer, get_buyer_manager, release_unpaid)
from app.models import Organization, SurplusLot, BuyerRequirement
from app.schemas.marketplace import (LotCreate, LotPublic, LotPrivate, LotPatch, RequirementCreate, RequirementPublic,
    RequirementPatch, OfferCreate, OfferResponse, Respond, RespondResponse, DealResponse, CheckoutResponse, LotMatch, BuyerMatch)
from app.services import marketplace as service
from app.services import catalog

router = APIRouter()
DB = Annotated[Session, Depends(get_db)]
Org = Annotated[Organization, Depends(get_org)]
Manager = Annotated[Organization, Depends(get_manager_org)]
Seller = Annotated[Organization, Depends(get_seller)]
SellerManager = Annotated[Organization, Depends(get_seller_manager)]
Buyer = Annotated[Organization, Depends(get_buyer)]
BuyerManager = Annotated[Organization, Depends(get_buyer_manager)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]
RELEASE = [Depends(release_unpaid)]


@router.post("/lots", response_model=LotPublic, status_code=201, tags=["Listings"])
def create_lot(data: LotCreate, session: DB, organization: SellerManager):
    return service.create_lot(session, organization, data)


@router.get("/lots", response_model=list[LotPublic], tags=["Listings"], dependencies=RELEASE)
def list_lots(session: DB, limit: Limit = 50, offset: Offset = 0):
    return catalog.public_lots(session, limit, offset)


@router.get("/lots/mine", response_model=list[LotPrivate], tags=["Listings"], dependencies=RELEASE)
def own_lots(session: DB, organization: Seller, limit: Limit = 50, offset: Offset = 0):
    return catalog.own_lots(session, organization, limit, offset)


@router.get("/lots/{id}", response_model=LotPublic, tags=["Listings"], dependencies=RELEASE)
def get_lot(id: UUID, session: DB):
    return catalog.public_lot(session, id)


@router.patch("/lots/{id}", response_model=LotPrivate, tags=["Listings"])
def patch_lot(id: UUID, data: LotPatch, session: DB, organization: SellerManager):
    return catalog.patch_lot(session, organization, id, data)


@router.post("/lots/{id}/publish", response_model=LotPrivate, tags=["Listings"])
def publish_lot(id: UUID, session: DB, organization: SellerManager):
    return catalog.lot_state(session, organization, id, "ACTIVE")


@router.post("/lots/{id}/pause", response_model=LotPrivate, tags=["Listings"])
def pause_lot(id: UUID, session: DB, organization: SellerManager):
    return catalog.lot_state(session, organization, id, "PAUSED")


@router.post("/requirements", response_model=RequirementPublic, status_code=201, tags=["Requirements"])
def create_requirement(data: RequirementCreate, session: DB, organization: BuyerManager):
    return service.create_requirement(session, organization, data)


@router.get("/requirements", response_model=list[RequirementPublic], tags=["Requirements"])
def list_requirements(session: DB, identity: Actor, limit: Limit = 50, offset: Offset = 0):
    return catalog.visible_requirements(session, identity, limit, offset)


@router.get("/requirements/{id}", response_model=RequirementPublic, tags=["Requirements"])
def get_requirement(id: UUID, session: DB, identity: Actor):
    return catalog.visible_requirement(session, identity, id)


@router.patch("/requirements/{id}", response_model=RequirementPublic, tags=["Requirements"])
def patch_requirement(id: UUID, data: RequirementPatch, session: DB, organization: BuyerManager):
    return catalog.patch_requirement(session, organization, id, data)


@router.post("/requirements/{id}/pause", response_model=RequirementPublic, tags=["Requirements"])
def pause_requirement(id: UUID, session: DB, organization: BuyerManager):
    return catalog.pause_requirement(session, organization, id)


@router.get("/requirements/{id}/matches", response_model=list[LotMatch], tags=["Matching"])
def requirement_matches(id: UUID, session: DB, organization: Buyer):
    if service.require(session, BuyerRequirement, id).buyer_org_id != organization.id:
        raise HTTPException(403, "Only the requirement organization can view its matches.")
    return service.requirement_matches(session, id)


@router.get("/lots/{id}/matching-buyers", response_model=list[BuyerMatch], tags=["Matching"])
def matching_buyers(id: UUID, session: DB, organization: Seller):
    if service.require(session, SurplusLot, id).seller_org_id != organization.id:
        raise HTTPException(403, "Only the lot seller can view matching buyers.")
    return service.matching_buyers(session, id)


@router.post("/lots/{id}/offers", response_model=OfferResponse, status_code=201, tags=["Offers"], dependencies=RELEASE)
def create_offer(id: UUID, data: OfferCreate, session: DB, organization: BuyerManager):
    return service.make_offer(session, organization, id, data)


@router.get("/offers", response_model=list[OfferResponse], tags=["Offers"])
def list_offers(session: DB, organization: Org, limit: Limit = 50, offset: Offset = 0):
    return service.list_offers(session, organization, limit, offset)


@router.post("/offers/{id}/respond", response_model=RespondResponse, tags=["Offers"], dependencies=RELEASE)
def respond(id: UUID, data: Respond, session: DB, organization: SellerManager, actor: Actor):
    return service.respond(session, organization, id, data.action, actor.user.id)


@router.get("/deals/{id}", response_model=DealResponse, tags=["Deals"], dependencies=RELEASE)
def get_deal(id: UUID, session: DB, organization: Org):
    return service.get_deal(session, organization, id)


@router.post("/deals/{id}/checkout", response_model=CheckoutResponse, tags=["Payments (simulated)"], summary="Create a simulated payment")
def checkout(id: UUID, session: DB, organization: BuyerManager, actor: Actor):
    return service.checkout(session, organization, id, actor.user.id)
