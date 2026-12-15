"""Turning confirmed details into a schedule entry with reminders."""
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Item, Reminder, User

# Items without a time are treated as starting at 09:00 for reminders.
ALL_DAY_HOUR = time(9, 0)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def local_now(user: User) -> datetime:
    return now_utc().astimezone(ZoneInfo(user.timezone))


def local_today(user: User) -> date:
    return local_now(user).date()


def absolute_start(item: Item, tz: str) -> datetime | None:
    if item.date is None:
        return None
    local = datetime.combine(item.date, item.start_time or ALL_DAY_HOUR, ZoneInfo(tz))
    return local.astimezone(timezone.utc)


def item_leads(item: Item) -> list[int]:
    return [r.lead_minutes for r in item.reminders if r.kind == "lead"]


def rebuild_reminders(item: Item, leads: list[int], now: datetime) -> None:
    """Replaces an item's reminders. Lead times that already passed are kept as 'skipped',
    so the user's choice survives a later date change."""
    item.reminders.clear()
    if item.starts_at is None:
        return
    for lead in sorted(set(leads), reverse=True):
        due = item.starts_at - timedelta(minutes=lead)
        item.reminders.append(Reminder(
            kind="lead", lead_minutes=lead, due_at=due,
            status="pending" if due > now else "skipped",
        ))
    # Added too late for every lead time, but still ahead: remind right away.
    if leads and item.starts_at > now and all(r.status == "skipped" for r in item.reminders):
        item.reminders[-1].due_at = now
        item.reminders[-1].status = "pending"


def schedule(item: Item, user: User, leads: list[int] | None = None) -> None:
    """Puts the item on the calendar, or in the inbox when it has no date."""
    if item.date is None:
        item.status = "inbox"
        item.starts_at = None
        item.reminders.clear()
        return
    before, was_scheduled = item.starts_at, item.status == "scheduled"
    item.status = "scheduled"
    item.starts_at = absolute_start(item, user.timezone)
    current = item_leads(item)
    if leads is None:
        leads = current if was_scheduled else user.default_leads
    # Leave reminders alone on edits that do not move them, or they would be sent again.
    if not was_scheduled or before != item.starts_at or sorted(leads) != sorted(current):
        rebuild_reminders(item, leads, now_utc())


def stop_reminders(item: Item) -> None:
    for reminder in item.reminders:
        if reminder.status == "pending":
            reminder.status = "skipped"


def snooze(item: Item, minutes: int) -> Reminder:
    until = now_utc() + timedelta(minutes=minutes)
    for reminder in item.reminders:
        if reminder.status == "pending" and (reminder.due_at <= until or reminder.kind == "snooze"):
            reminder.status = "skipped"
    reminder = Reminder(kind="snooze", due_at=until)
    item.reminders.append(reminder)
    return reminder


def move_timezone(db: Session, user: User) -> None:
    """Keeps wall-clock times as they are and re-times everything still ahead."""
    items = db.scalars(select(Item).where(Item.user_id == user.id, Item.status == "scheduled"))
    for item in items:
        schedule(item, user)


def busy_times(db: Session, user: User, start: date, end: date, ignore_exam: int | None = None
               ) -> list[tuple[datetime, datetime]]:
    """Timed items in local wall-clock time. Items without an end count as one hour."""
    query = select(Item).where(
        Item.user_id == user.id, Item.status == "scheduled",
        Item.date.between(start, end), Item.start_time.is_not(None),
    )
    busy = []
    for item in db.scalars(query.order_by(Item.date, Item.start_time)):
        if ignore_exam is not None and item.exam_id == ignore_exam:
            continue
        begins = datetime.combine(item.date, item.start_time)
        ends = datetime.combine(item.date, item.end_time) if item.end_time else begins + timedelta(hours=1)
        busy.append((begins, ends))
    return busy


def describe_when(item: Item, user: User) -> str:
    days = (item.date - local_today(user)).days
    day = {0: "Today", 1: "Tomorrow", -1: "Yesterday"}.get(days, f"{item.date:%A}, {item.date.day} {item.date:%B}")
    return f"{day} at {item.start_time:%H:%M}" if item.start_time else day
