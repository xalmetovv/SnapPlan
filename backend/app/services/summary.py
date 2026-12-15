"""The daily summary: today's items and the next three days."""
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..ai import features
from ..models import DailySummary, Item, User
from .schedule import local_today, now_utc


def coming_up(db: Session, user: User) -> list[dict]:
    today = local_today(user)
    items = db.scalars(
        select(Item)
        .where(Item.user_id == user.id, Item.status == "scheduled",
               Item.date.between(today, today + timedelta(days=3)))
        .order_by(Item.date, Item.start_time.nulls_first()))
    return [{
        "date": i.date, "title": i.title, "time": f"{i.start_time:%H:%M}" if i.start_time else None,
        "location": i.location, "category": i.category, "urgency": i.urgency,
    } for i in items]


def write(db: Session, user: User) -> DailySummary:
    """Writes today's summary, replacing an earlier one from the same day."""
    today = local_today(user)
    content, provider = features.daily_summary(user.name, today, coming_up(db, user))
    values = {"content": content, "provider": provider, "created_at": now_utc()}
    statement = insert(DailySummary).values(user_id=user.id, day=today, **values)
    db.execute(statement.on_conflict_do_update(constraint="uq_summary_user_day", set_=values))
    db.commit()
    return get(db, user)


def get(db: Session, user: User) -> DailySummary | None:
    return db.scalar(select(DailySummary).where(
        DailySummary.user_id == user.id, DailySummary.day == local_today(user)
    ).execution_options(populate_existing=True))
