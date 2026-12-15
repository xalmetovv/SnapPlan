"""Background jobs: reminders, daily summaries and the system's own health checks."""
import logging
import shutil
import time
from datetime import datetime, timedelta, timezone

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import func, select, text

from .. import metrics
from ..config import get_settings
from ..db import SessionLocal
from ..models import Item, LoginAttempt, Notification, Reminder, User
from . import push, summary
from .schedule import describe_when, local_now, now_utc

log = logging.getLogger("snapplan.scheduler")
TICK_SECONDS = 15
HEARTBEAT_LIMIT = 120

# Last known state, reported by /health without touching the database.
state = {"database": True, "heartbeat": time.time()}


def send_due_reminders() -> int:
    """One transaction marks each reminder sent and saves its notification, so a crash can
    neither lose it nor send it twice. SKIP LOCKED keeps a second run off the same rows."""
    with SessionLocal() as db:
        due = db.scalars(
            select(Reminder).join(Item)
            .where(Reminder.status == "pending", Reminder.due_at <= now_utc())
            .order_by(Reminder.due_at).limit(200)
            .with_for_update(of=Reminder, skip_locked=True)).all()
        sent = []
        for reminder in due:
            item = reminder.item
            if item.status != "scheduled":
                reminder.status = "skipped"
                continue
            user = db.get(User, item.user_id)
            body = " · ".join(filter(None, [describe_when(item, user), item.location]))
            notification = Notification(
                user_id=user.id, item_id=item.id, reminder_id=reminder.id,
                kind="reminder", title=item.title, body=body)
            db.add(notification)
            reminder.status, reminder.sent_at = "sent", now_utc()
            sent.append(notification)
        overdue = db.scalar(
            select(func.count()).select_from(Reminder).join(Item)
            .where(Reminder.status == "pending", Item.status == "scheduled",
                   Reminder.due_at < now_utc() - timedelta(minutes=5)))
        db.commit()
        metrics.OVERDUE.set(overdue)
        metrics.REMINDERS_SENT.inc(len(sent))
        state["heartbeat"] = time.time()
        metrics.HEARTBEAT.set(state["heartbeat"])
        for notification in sent:
            log.info("reminder %s sent to user %s", notification.reminder_id, notification.user_id)
            push.send(db, notification)
        return len(sent)


def send_daily_summaries() -> None:
    with SessionLocal() as db:
        for user in db.scalars(select(User).where(User.summary_enabled)).all():
            hour = local_now(user).hour
            # A three-hour window, so a short outage delays the summary instead of dropping it.
            if not user.summary_hour <= hour < user.summary_hour + 3:
                continue
            if summary.get(db, user) or not summary.coming_up(db, user):
                continue
            written = summary.write(db, user)
            notification = Notification(user_id=user.id, kind="summary",
                                        title="Your day at a glance", body=written.content)
            db.add(notification)
            db.commit()
            push.send(db, notification)


def check_health() -> None:
    disk = shutil.disk_usage(get_settings().data_dir)
    metrics.DISK_FREE.set(disk.free / disk.total)
    since = datetime.now(timezone.utc) - timedelta(minutes=5)
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
            failures = db.execute(
                select(LoginAttempt.user_id, func.count())
                .where(LoginAttempt.success.is_(False), LoginAttempt.created_at >= since)
                .group_by(LoginAttempt.user_id)).all()
    except Exception as exc:
        state["database"] = False
        metrics.DB_FAILURES.inc()
        log.error("database check failed: %s", type(exc).__name__)
        return
    state["database"] = True
    metrics.DB_FAILURES.set(0)
    metrics.FAILED_LOGINS.clear()
    for user_id, count in failures:
        metrics.FAILED_LOGINS.labels(str(user_id)).set(count)


def scheduler_alive() -> bool:
    return time.time() - state["heartbeat"] < HEARTBEAT_LIMIT


def start() -> BackgroundScheduler:
    state["heartbeat"] = time.time()
    metrics.HEARTBEAT.set(state["heartbeat"])
    scheduler = BackgroundScheduler(
        timezone="UTC", job_defaults={"coalesce": True, "max_instances": 1, "misfire_grace_time": 60})
    soon = datetime.now(timezone.utc) + timedelta(seconds=2)
    scheduler.add_job(send_due_reminders, "interval", seconds=TICK_SECONDS, next_run_time=soon)
    scheduler.add_job(check_health, "interval", seconds=15, next_run_time=soon)
    scheduler.add_job(send_daily_summaries, "interval", minutes=1, next_run_time=soon)
    scheduler.start()
    return scheduler
