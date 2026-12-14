"""Keep the public demo usable: replace sample records that can no longer be traded."""
from datetime import timedelta
from uuid import uuid4

from sqlalchemy import func, select

from app.models import BuyerRequirement, SurplusLot
from app.seed import demo_id
from app.services.marketplace import now, today


def renew_demo_data(session) -> None:
    """Add fresh samples when needed. Old records are never edited. Caller commits."""
    session.execute(select(func.pg_advisory_xact_lock(func.hashtext("surpluslink-demo-renewal"))))
    fresh_until = now() + timedelta(days=2)
    for i in range(3):
        name, seller = f"Sealed biscuit packs {i + 1}", demo_id(f"org-{i % 2}")
        usable = session.scalar(select(SurplusLot.id).where(
            SurplusLot.seller_org_id == seller, SurplusLot.product_name == name, SurplusLot.status == "ACTIVE",
            SurplusLot.expiry_date > today() + timedelta(days=31), SurplusLot.pickup_deadline > fresh_until,
            SurplusLot.quantity_total - SurplusLot.quantity_reserved - SurplusLot.quantity_sold >= 150).limit(1))
        if usable is None:
            session.add(SurplusLot(id=uuid4(), seller_org_id=seller, product_name=name, category="biscuits",
                description="Fictional sealed bakery inventory for demo only.", quantity_total=200 + i * 50, unit="pack",
                asking_unit_price_minor=14000, min_unit_price_minor=11000, minimum_order_quantity=10,
                packaging_type="sealed", storage_type="ambient", manufacture_date=today() - timedelta(days=5),
                expiry_date=today() + timedelta(days=45 + i), city="lahore", pickup_area="Gulberg",
                pickup_address="Private fictional pickup location", pickup_deadline=now() + timedelta(days=7),
                resale_confirmed=True, information_confirmed=True))
    # A requirement is used up once its deal completes.
    buyer = demo_id("org-2")
    title = "Biscuit packs for fictional store 1"
    if session.scalar(select(BuyerRequirement.id).where(BuyerRequirement.buyer_org_id == buyer,
            BuyerRequirement.title == title, BuyerRequirement.status == "ACTIVE").limit(1)) is None:
        session.add(BuyerRequirement(id=uuid4(), buyer_org_id=buyer, title=title,
            original_description="Need 150 biscuit packs in Lahore.", category="biscuits", required_quantity=150,
            unit="pack", max_total_budget_minor=2000000, min_shelf_life_days=30, city="lahore", preferred_area="Gulberg"))
    session.flush()
