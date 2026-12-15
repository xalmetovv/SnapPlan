from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Cookie, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import User

COOKIE = "snapplan_session"
# Compared against when the email is unknown, so both cases take the same time.
DUMMY_HASH = bcrypt.hashpw(b"no-such-user", bcrypt.gensalt()).decode()


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    raw = password.encode()
    return len(raw) <= 72 and bcrypt.checkpw(raw, hashed.encode())


def start_session(response: Response, user: User) -> None:
    settings = get_settings()
    expires = datetime.now(timezone.utc) + timedelta(hours=settings.jwt_hours)
    token = jwt.encode({"sub": str(user.id), "exp": expires}, settings.jwt_secret, "HS256")
    # HttpOnly keeps the token away from JavaScript; SameSite=Lax blocks
    # other sites from posting on the user's behalf.
    response.set_cookie(
        COOKIE, token, max_age=settings.jwt_hours * 3600, httponly=True,
        samesite="lax", secure=settings.cookie_secure, path="/",
    )


def current_user(
    snapplan_session: str | None = Cookie(default=None, include_in_schema=False),
    db: Session = Depends(get_db),
) -> User:
    user = None
    if snapplan_session:
        try:
            claims = jwt.decode(snapplan_session, get_settings().jwt_secret, ["HS256"])
            user = db.get(User, int(claims["sub"]))
        except (jwt.PyJWTError, ValueError, KeyError):
            pass
    if user is None:
        raise HTTPException(401, "Please log in.")
    return user
