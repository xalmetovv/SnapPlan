import logging
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..models import LoginAttempt, User
from ..schemas import AccountUpdate, Login, Register, UserOut
from ..security import COOKIE, DUMMY_HASH, current_user, hash_password, start_session, verify_password
from ..services.schedule import move_timezone, now_utc

log = logging.getLogger("snapplan.auth")
router = APIRouter(prefix="/api/auth", tags=["Account"])


@router.post("/register", response_model=UserOut, status_code=201)
def register(data: Register, response: Response, db: Session = Depends(get_db)):
    """Creates an account and logs it in."""
    user = User(email=data.email.lower(), name=data.name, timezone=data.timezone,
                password_hash=hash_password(data.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "An account with this email already exists. Log in instead.")
    start_session(response, user)
    return user


@router.post("/login", response_model=UserOut)
def login(data: Login, response: Response, db: Session = Depends(get_db)):
    """Ten failed logins within five minutes lock the account's login for a few minutes."""
    settings = get_settings()
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    if user:
        since = now_utc() - timedelta(minutes=settings.login_window_minutes)
        failures = db.scalar(select(func.count()).select_from(LoginAttempt).where(
            LoginAttempt.user_id == user.id, LoginAttempt.success.is_(False),
            LoginAttempt.created_at >= since))
        if failures >= settings.login_max_failures:
            raise HTTPException(429, "Too many failed attempts. Try again in five minutes.")
    correct = verify_password(data.password, user.password_hash if user else DUMMY_HASH)
    if user:
        db.add(LoginAttempt(user_id=user.id, success=correct))
        db.commit()
    if not user or not correct:
        log.warning("failed login for %s", f"user {user.id}" if user else "an unknown email")
        raise HTTPException(401, "Email or password is incorrect.")
    start_session(response, user)
    return user


@router.post("/logout", status_code=204)
def logout(response: Response):
    response.delete_cookie(COOKIE, path="/")


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user


@router.patch("/me", response_model=UserOut)
def update_me(data: AccountUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Changes the name, timezone, default reminders or daily summary settings."""
    changes = data.model_dump(exclude_none=True)
    moved = "timezone" in changes and changes["timezone"] != user.timezone
    for field, value in changes.items():
        setattr(user, field, value)
    if moved:
        move_timezone(db, user)
    db.commit()
    return user
