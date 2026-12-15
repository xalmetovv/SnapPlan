"""Web Push: reminders that reach the phone even when the app is closed."""
import base64
import json
import logging
from functools import lru_cache
from urllib.parse import urlparse

from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from py_vapid import Vapid02
from pywebpush import WebPushException, webpush
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import Notification, PushSubscription

log = logging.getLogger("snapplan.push")

# The server posts to the address a browser gives us, so only real push services are accepted.
PUSH_HOSTS = ("fcm.googleapis.com", ".push.services.mozilla.com", ".notify.windows.com", ".push.apple.com")


def is_push_service(endpoint: str) -> bool:
    url = urlparse(endpoint)
    host = url.hostname or ""
    return url.scheme == "https" and any(
        host == h or (h.startswith(".") and host.endswith(h)) for h in PUSH_HOSTS)


@lru_cache
def vapid() -> Vapid02:
    """The key that identifies this server to push services. Made once, kept on the data volume."""
    path = get_settings().secret_dir / "vapid.pem"
    if path.exists():
        return Vapid02.from_file(str(path))
    key = Vapid02()
    key.generate_keys()
    key.save_key(str(path))
    path.chmod(0o600)
    return key


def public_key() -> str:
    raw = vapid().public_key.public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def send(db: Session, notification: Notification) -> int:
    """Pushes to all of the user's devices; returns how many accepted it. Never raises:
    the in-app notification is already saved at this point."""
    payload = json.dumps({
        "title": notification.title, "body": notification.body,
        "item_id": notification.item_id, "tag": f"snapplan-{notification.id}",
    })
    delivered = 0
    subscriptions = db.scalars(
        select(PushSubscription).where(PushSubscription.user_id == notification.user_id)).all()
    for sub in subscriptions:
        try:
            webpush(
                {"endpoint": sub.endpoint, "keys": {"p256dh": sub.p256dh, "auth": sub.auth}},
                payload, vapid_private_key=vapid(),
                vapid_claims={"sub": get_settings().vapid_subject}, ttl=3600, timeout=10,
            )
            delivered += 1
        except WebPushException as exc:
            status = getattr(exc.response, "status_code", None)
            if status in (404, 410):  # the browser dropped this subscription
                db.delete(sub)
                db.commit()
            else:
                log.warning("push to subscription %s failed: HTTP %s", sub.id, status)
        except Exception as exc:
            log.warning("push to subscription %s failed: %s", sub.id, type(exc).__name__)
    return delivered
