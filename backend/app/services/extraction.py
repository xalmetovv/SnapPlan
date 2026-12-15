"""Reads uploaded screenshots in the background, one job per image."""
import logging
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import select

from ..ai import features
from ..config import get_settings
from ..db import SessionLocal
from ..models import Item, Screenshot, User
from .schedule import local_today

log = logging.getLogger("snapplan.extraction")
_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="extract")

NOTHING_FOUND = "We could not find anything to plan in this screenshot."
READ_ERROR = "Something went wrong while reading this screenshot."


def submit(screenshot_id: int) -> None:
    if get_settings().inline_jobs:
        run(screenshot_id)
    else:
        _pool.submit(run, screenshot_id)


def resume_unfinished() -> None:
    """Picks up work that was cut off by a restart."""
    with SessionLocal() as db:
        ids = db.scalars(select(Screenshot.id).where(
            Screenshot.status.in_(("queued", "processing"))).order_by(Screenshot.id)).all()
    for screenshot_id in ids:
        submit(screenshot_id)


def run(screenshot_id: int) -> None:
    try:
        _run(screenshot_id)
    except Exception:
        log.exception("screenshot %s could not be read", screenshot_id)
        with SessionLocal() as db:
            if shot := db.get(Screenshot, screenshot_id):
                shot.status, shot.error = "failed", READ_ERROR
                db.commit()


def _run(screenshot_id: int) -> None:
    with SessionLocal() as db:
        shot = db.get(Screenshot, screenshot_id)
        if shot is None:
            return
        user = db.get(User, shot.user_id)
        shot.status, shot.error = "processing", None
        db.commit()
        image = (get_settings().upload_dir / shot.file_path).read_bytes()
        mime, today, tz = shot.mime, local_today(user), user.timezone

    # No database connection is held during the slow part.
    found, provider, raw = features.extract(image, mime, today, tz)

    with SessionLocal() as db:
        shot = db.get(Screenshot, screenshot_id, with_for_update=True)
        if shot is None:  # deleted while it was being read
            return
        shot.provider, shot.raw_ai = provider, raw
        for entry in found:
            db.add(Item(
                user_id=shot.user_id, screenshot_id=shot.id,
                # Dated items wait for review; undated ones go to the inbox.
                status="draft" if entry.date else "inbox",
                **vars(entry),
            ))
        shot.status = "ready" if found else "failed"
        shot.error = None if found else NOTHING_FOUND
        db.commit()
        log.info("screenshot %s read by %s: %s item(s)", shot.id, provider, len(found))
