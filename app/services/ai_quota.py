"""Daily AI limits, so public visitors cannot use up the hosted model quota."""
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from app.models import AIUsage
from app.seed import demo_id
from app.services.marketplace import today

MESSAGE = "Daily AI limit reached. You can still enter the details manually."


def consume(session, settings, user_id) -> None:
    """Count one AI call for this user, or refuse with 429."""
    session.execute(select(func.pg_advisory_xact_lock(func.hashtext("surpluslink-ai-quota"))))
    day = today()

    def used(*conditions):
        return session.scalar(select(func.coalesce(func.sum(AIUsage.count), 0)).where(AIUsage.day == day, *conditions))

    demo_users = [demo_id(f"user-{i}") for i in range(5)]
    if user_id in demo_users:
        over = used(AIUsage.user_id.in_(demo_users)) >= settings.ai_daily_limit_demo
    else:
        over = used(AIUsage.user_id == user_id) >= settings.ai_daily_limit_user
    if over or used() >= settings.ai_daily_limit_total:
        raise HTTPException(429, MESSAGE)
    session.execute(insert(AIUsage).values(user_id=user_id, day=day, count=1)
                    .on_conflict_do_update(index_elements=["user_id", "day"], set_={"count": AIUsage.count + 1}))
    session.commit()
