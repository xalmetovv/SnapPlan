import hashlib
import io
import uuid
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response
from PIL import Image
from sqlalchemy import delete, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from .. import metrics
from ..config import get_settings
from ..db import get_db
from ..models import Item, Screenshot, User
from ..schemas import Category, ItemStatus, Rejected, ScreenshotOut, UploadOut
from ..security import current_user
from ..services import extraction, samples
from ..services.schedule import local_today

router = APIRouter(prefix="/api/screenshots", tags=["Screenshots"])

FORMATS = {"PNG": ("image/png", "png"), "JPEG": ("image/jpeg", "jpg")}
MAX_PIXELS = 50_000_000
WITH_ITEMS = selectinload(Screenshot.items).selectinload(Item.reminders)


def own(db: Session, user: User, screenshot_id: int) -> Screenshot:
    """Someone else's screenshot looks exactly like one that does not exist."""
    shot = db.scalar(select(Screenshot).where(
        Screenshot.id == screenshot_id, Screenshot.user_id == user.id
    ).options(WITH_ITEMS).execution_options(populate_existing=True))
    if shot is None:
        raise HTTPException(404, "Screenshot not found.")
    return shot


def image_format(content: bytes) -> str | None:
    """Looks at the bytes, not the file name."""
    try:
        with Image.open(io.BytesIO(content), formats=tuple(FORMATS)) as image:
            if image.width * image.height > MAX_PIXELS:
                return None
            kind = image.format
            image.verify()
            return kind
    except Exception:
        return None


@router.post("", response_model=UploadOut, status_code=201)
def upload(files: list[UploadFile] = File(description="PNG or JPG images"),
           user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Saves one or more screenshots and starts reading them. Files that cannot be used are
    listed under `rejected` with the reason; the others still go through."""
    settings = get_settings()
    user_id = user.id
    if len(files) > settings.max_files_per_upload:
        raise HTTPException(422, f"Upload at most {settings.max_files_per_upload} screenshots at a time.")
    accepted, rejected = [], []
    limit = settings.max_upload_mb * 1024 * 1024
    for file in files:
        name = (file.filename or "screenshot")[-255:]
        content = file.file.read(limit + 1)
        if len(content) > limit:
            rejected.append(Rejected(name=name, reason=f"Larger than {settings.max_upload_mb} MB"))
            continue
        kind = image_format(content)
        if kind is None:
            rejected.append(Rejected(name=name, reason="Not a readable PNG or JPG image"))
            continue
        mime, extension = FORMATS[kind]
        path = f"{uuid.uuid4().hex}.{extension}"
        shot = Screenshot(user_id=user_id, file_path=path, original_name=name, mime=mime,
                          size_bytes=len(content), sha256=hashlib.sha256(content).hexdigest())
        db.add(shot)
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            rejected.append(Rejected(name=name, reason="Already uploaded"))
            continue
        target = settings.upload_dir / path
        target.write_bytes(content)
        try:
            db.commit()
        except Exception:
            target.unlink(missing_ok=True)
            raise
        accepted.append(shot.id)
    metrics.SCREENSHOTS.inc(len(accepted))
    for screenshot_id in accepted:
        extraction.submit(screenshot_id)
    return UploadOut(accepted=[own(db, user, i) for i in accepted], rejected=rejected)


@router.get("", response_model=list[ScreenshotOut])
def search(
    q: str = Query("", max_length=100, description="Text in the file name or in the extracted items"),
    category: Category | None = None, status: ItemStatus | None = None,
    date_from: date | None = Query(None, description="Uploaded on or after"),
    date_to: date | None = Query(None, description="Uploaded on or before"),
    user: User = Depends(current_user), db: Session = Depends(get_db),
):
    """Finds the user's screenshots, newest first."""
    query = select(Screenshot).where(Screenshot.user_id == user.id).options(WITH_ITEMS)
    if q.strip():
        term = q.strip()
        query = query.where(or_(
            Screenshot.original_name.icontains(term, autoescape=True),
            Screenshot.items.any(or_(
                Item.title.icontains(term, autoescape=True),
                Item.description.icontains(term, autoescape=True),
                Item.location.icontains(term, autoescape=True)))))
    if category:
        query = query.where(Screenshot.items.any(Item.category == category))
    if status:
        query = query.where(Screenshot.items.any(Item.status == status))
    zone = ZoneInfo(user.timezone)
    if date_from:
        query = query.where(Screenshot.created_at >= datetime.combine(date_from, time.min, zone))
    if date_to:
        query = query.where(Screenshot.created_at <= datetime.combine(date_to, time.max, zone))
    return db.scalars(query.order_by(Screenshot.created_at.desc(), Screenshot.id.desc()).limit(300)).all()


@router.get("/samples", response_model=list[str])
def list_samples(user: User = Depends(current_user)):
    """Names of the example screenshots for trying the app."""
    return list(samples.SAMPLES)


@router.get("/samples/{name}", response_class=Response)
def sample(name: str, user: User = Depends(current_user)):
    if name not in samples.SAMPLES:
        raise HTTPException(404, "No such example.")
    return Response(samples.render(name, local_today(user)), media_type="image/png")


@router.get("/{screenshot_id}", response_model=ScreenshotOut)
def read(screenshot_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return own(db, user, screenshot_id)


@router.get("/{screenshot_id}/image", response_class=FileResponse)
def image(screenshot_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    shot = own(db, user, screenshot_id)
    path = get_settings().upload_dir / shot.file_path
    if not path.exists():
        raise HTTPException(404, "The image file is missing.")
    # No caching: a deleted screenshot or a logged-out session must not leave a copy behind.
    return FileResponse(path, media_type=shot.mime, headers={
        "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


@router.post("/{screenshot_id}/retry", response_model=ScreenshotOut)
def retry(screenshot_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Reads the screenshot again. Details not confirmed yet are replaced; confirmed items stay."""
    shot = own(db, user, screenshot_id)
    if shot.status in ("queued", "processing"):
        raise HTTPException(409, "This screenshot is already being read.")
    db.execute(delete(Item).where(
        Item.screenshot_id == shot.id, Item.status.in_(("draft", "inbox", "rejected"))))
    shot.status, shot.error = "queued", None
    db.commit()
    extraction.submit(shot.id)
    return own(db, user, screenshot_id)


@router.delete("/{screenshot_id}", status_code=204)
def remove(screenshot_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Deletes the image and everything that came from it: items, study plans, reminders."""
    shot = own(db, user, screenshot_id)
    path = get_settings().upload_dir / shot.file_path
    db.execute(delete(Screenshot).where(Screenshot.id == shot.id))
    db.commit()
    path.unlink(missing_ok=True)
