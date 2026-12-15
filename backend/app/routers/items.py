from collections import Counter
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session, selectinload

from .. import metrics
from ..ai import features
from ..db import get_db
from ..models import Item, User
from ..schemas import ItemCreate, ItemFields, ItemOut, ItemStatus, PlanOut, PlanRequest, Snooze
from ..security import current_user
from ..services import ics, schedule
from .screenshots import own as own_screenshot

router = APIRouter(prefix="/api/items", tags=["Schedule"])


def own(db: Session, user: User, item_id: int) -> Item:
    item = db.scalar(select(Item).where(Item.id == item_id, Item.user_id == user.id)
                     .options(selectinload(Item.reminders)))
    if item is None:
        raise HTTPException(404, "Item not found.")
    return item


def require(item: Item, *statuses: str) -> None:
    if item.status not in statuses:
        raise HTTPException(409, f"This cannot be done while the item is {item.status}.")


def fill(item: Item, data: ItemFields) -> None:
    for field, value in data.model_dump(exclude={"leads", "screenshot_id"}).items():
        # Study sessions keep their own category.
        if not (field == "category" and item.exam_id):
            setattr(item, field, value)


def suggest_if_undated(item: Item, user: User) -> None:
    if item.status == "inbox" and item.suggested_date is None:
        item.suggested_date, item.suggestion_reason = features.suggest_by_rule(
            item.urgency, schedule.local_today(user))


@router.get("", response_model=list[ItemOut])
def search(
    q: str = Query("", max_length=100, description="Text in the title, description or place"),
    category: str | None = Query(None, pattern="^(event|task|exam|deadline|other|study)$"),
    status: list[ItemStatus] = Query(default=[]),
    date_from: date | None = None, date_to: date | None = None, exam_id: int | None = None,
    user: User = Depends(current_user), db: Session = Depends(get_db),
):
    """Finds the user's items, sorted by date; undated ones come last."""
    query = select(Item).where(Item.user_id == user.id).options(selectinload(Item.reminders))
    if q.strip():
        term = q.strip()
        query = query.where(or_(Item.title.icontains(term, autoescape=True),
                                Item.description.icontains(term, autoescape=True),
                                Item.location.icontains(term, autoescape=True)))
    if category:
        query = query.where(Item.category == category)
    if status:
        query = query.where(Item.status.in_(status))
    if date_from:
        query = query.where(Item.date >= date_from)
    if date_to:
        query = query.where(Item.date <= date_to)
    if exam_id:
        query = query.where(Item.exam_id == exam_id)
    return db.scalars(query.order_by(
        Item.date.nulls_last(), Item.start_time.nulls_first(), Item.id).limit(1000)).all()


@router.post("", response_model=ItemOut, status_code=201)
def create(data: ItemCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Adds an item by hand. Without a date it goes to the inbox with a suggested one."""
    if data.screenshot_id is not None:
        shot = own_screenshot(db, user, data.screenshot_id)
        if shot.status == "failed":
            shot.status, shot.error = "ready", None
    item = Item(user_id=user.id, screenshot_id=data.screenshot_id)
    fill(item, data)
    db.add(item)
    schedule.schedule(item, user, data.leads)
    suggest_if_undated(item, user)
    if item.status == "scheduled":
        metrics.ITEMS_CONFIRMED.inc()
    db.commit()
    return item


@router.get("/export.ics", response_class=Response)
def export(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """The whole schedule as a calendar file."""
    items = db.scalars(select(Item).where(Item.user_id == user.id, Item.status == "scheduled")
                       .options(selectinload(Item.reminders)).order_by(Item.date)).all()
    return Response(ics.build(items, user.timezone), media_type="text/calendar; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="snapplan.ics"'})


@router.get("/{item_id}", response_model=ItemOut)
def read(item_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return own(db, user, item_id)


@router.put("/{item_id}", response_model=ItemOut)
def edit(item_id: int, data: ItemFields, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Saves new details. Reminders move along with the date and time."""
    item = own(db, user, item_id)
    if item.status == "scheduled" and data.date is None:
        raise HTTPException(422, "A scheduled item needs a date.")
    fill(item, data)
    if item.status == "scheduled":
        schedule.schedule(item, user, data.leads)
    db.commit()
    return item


@router.post("/{item_id}/confirm", response_model=ItemOut)
def confirm(item_id: int, data: ItemFields, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Accepts the reviewed details and puts the item on the schedule.
    Without a date it stays in the inbox."""
    item = own(db, user, item_id)
    require(item, "draft", "inbox", "rejected")
    fill(item, data)
    schedule.schedule(item, user, data.leads)
    suggest_if_undated(item, user)
    if item.status == "scheduled":
        metrics.ITEMS_CONFIRMED.inc()
    db.commit()
    return item


@router.post("/{item_id}/reject", response_model=ItemOut)
def reject(item_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Turns down extracted details. Nothing is added to the schedule."""
    item = own(db, user, item_id)
    require(item, "draft", "inbox")
    item.status = "rejected"
    db.commit()
    return item


@router.post("/{item_id}/suggest", response_model=ItemOut)
def suggest(item_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Asks the AI for another date for an inbox item."""
    item = own(db, user, item_id)
    require(item, "inbox")
    today = schedule.local_today(user)
    busy = Counter(db.scalars(select(Item.date).where(
        Item.user_id == user.id, Item.status == "scheduled",
        Item.date.between(today, today + timedelta(days=31)))))
    item.suggested_date, item.suggestion_reason, _ = features.suggest_date(
        item.title, item.description, item.urgency, busy, today, item.suggested_date)
    db.commit()
    return item


@router.post("/{item_id}/done", response_model=ItemOut)
def done(item_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Marks the item as done and stops its reminders."""
    item = own(db, user, item_id)
    require(item, "scheduled", "inbox")
    item.status = "done"
    schedule.stop_reminders(item)
    db.commit()
    return item


@router.post("/{item_id}/reopen", response_model=ItemOut)
def reopen(item_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Undoes 'done' and sets the reminders that are still ahead again."""
    item = own(db, user, item_id)
    require(item, "done")
    schedule.schedule(item, user, schedule.item_leads(item))
    db.commit()
    return item


@router.post("/{item_id}/snooze", response_model=ItemOut)
def snooze(item_id: int, data: Snooze, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Holds back reminders and sends a new one after the given number of minutes."""
    item = own(db, user, item_id)
    require(item, "scheduled")
    schedule.snooze(item, data.minutes)
    db.commit()
    return item


@router.delete("/{item_id}", status_code=204)
def remove(item_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Deletes the item, its reminders and, for an exam, its study plan."""
    item = own(db, user, item_id)
    db.execute(delete(Item).where(Item.id == item.id))
    db.commit()


@router.post("/{item_id}/plan", response_model=PlanOut, status_code=201)
def make_plan(item_id: int, data: PlanRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Splits the study work into sessions before the exam and adds them to the schedule.
    Making a new plan replaces the sessions that are not done yet."""
    exam = own(db, user, item_id)
    if exam.category != "exam":
        raise HTTPException(422, "Only exams can have a preparation plan.")
    require(exam, "scheduled")
    now = schedule.local_now(user).replace(tzinfo=None)
    if exam.date <= now.date():
        raise HTTPException(422, "There is no day left before this exam to plan.")
    busy = schedule.busy_times(db, user, now.date(), exam.date, ignore_exam=exam.id)
    sessions, provider = features.plan_exam(
        exam.title, exam.description, exam.date, data.topics, data.session_minutes,
        data.preferred_time, busy, now)
    if not sessions:
        raise HTTPException(422, "No free time was found before the exam. Try shorter sessions.")
    db.execute(delete(Item).where(Item.exam_id == exam.id, Item.status == "scheduled"))
    # One reminder per session is enough.
    leads = [min(user.default_leads)] if user.default_leads else []
    created = []
    for s in sessions:
        item = Item(user_id=user.id, exam_id=exam.id, category="study", urgency="medium",
                    title=s.title, description=s.focus, date=s.date, start_time=s.start, end_time=s.end)
        db.add(item)
        schedule.schedule(item, user, leads)
        created.append(item)
    db.commit()
    return PlanOut(provider=provider, sessions=[ItemOut.model_validate(i) for i in created])


@router.delete("/{item_id}/plan", status_code=204)
def remove_plan(item_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Removes all study sessions of an exam."""
    exam = own(db, user, item_id)
    db.execute(delete(Item).where(Item.exam_id == exam.id))
    db.commit()
