from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Notification, PushSubscription, User
from ..schemas import NotificationList, PushSubscribe, PushUnsubscribe, SummaryOut
from ..security import current_user
from ..services import push, summary
from ..services.schedule import now_utc

router = APIRouter(prefix="/api", tags=["Notifications"])


@router.get("/notifications", response_model=NotificationList)
def latest(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """The 50 newest notifications and the number still unread."""
    unread = db.scalar(select(func.count()).select_from(Notification).where(
        Notification.user_id == user.id, Notification.read_at.is_(None)))
    rows = db.scalars(select(Notification).where(Notification.user_id == user.id)
                      .order_by(Notification.id.desc()).limit(50)).all()
    return {"unread": unread, "notifications": rows}


@router.post("/notifications/read", status_code=204)
def read_all(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Marks every notification as read."""
    db.execute(update(Notification).where(
        Notification.user_id == user.id, Notification.read_at.is_(None)).values(read_at=now_utc()))
    db.commit()


@router.get("/push/key")
def push_key(user: User = Depends(current_user)) -> dict[str, str]:
    """The public key a browser needs to subscribe."""
    return {"key": push.public_key()}


@router.post("/push/subscribe", status_code=204)
def subscribe(data: PushSubscribe, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Registers this browser for push notifications."""
    if not push.is_push_service(data.endpoint):
        raise HTTPException(422, "This browser's push service is not supported.")
    values = {"user_id": user.id, "p256dh": data.keys.p256dh, "auth": data.keys.auth}
    db.execute(insert(PushSubscription).values(endpoint=data.endpoint, **values)
               .on_conflict_do_update(index_elements=["endpoint"], set_=values))
    db.commit()


@router.post("/push/unsubscribe", status_code=204)
def unsubscribe(data: PushUnsubscribe, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Stops push notifications on this browser."""
    db.execute(delete(PushSubscription).where(
        PushSubscription.user_id == user.id, PushSubscription.endpoint == data.endpoint))
    db.commit()


@router.post("/push/test")
def test_push(user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict[str, int]:
    """Sends a test notification; returns how many devices accepted it."""
    notification = Notification(user_id=user.id, kind="test", title="Reminders are working",
                                body="This is how SnapPlan will remind you.")
    db.add(notification)
    db.commit()
    return {"devices": push.send(db, notification)}


@router.get("/summary", response_model=SummaryOut | None, tags=["Daily summary"])
def read_summary(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Today's summary, or null when it has not been written yet."""
    return summary.get(db, user)


@router.post("/summary", response_model=SummaryOut, tags=["Daily summary"])
def write_summary(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Writes today's summary now, or rewrites it after the schedule changed."""
    return summary.write(db, user)
