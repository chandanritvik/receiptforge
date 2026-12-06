from __future__ import annotations

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from .database import get_db
from .models import Session as SessionModel
from .models import User, utcnow
from .security import SESSION_COOKIE, token_hash


def _lookup_user(request: Request, db: Session) -> User | None:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    record = (
        db.query(SessionModel)
        .filter(SessionModel.token_hash == token_hash(token))
        .first()
    )
    if record is None:
        return None
    if record.expires_at <= utcnow():
        db.delete(record)
        db.commit()
        return None
    return record.user


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    user = _lookup_user(request, db)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sign in to continue.",
        )
    return user


def get_optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    return _lookup_user(request, db)


def client_key(request: Request, email: str = "") -> str:
    # nginx sets X-Real-IP to the connection address. Do not trust the first
    # X-Forwarded-For entry, which a client can spoof.
    ip = request.headers.get("x-real-ip") or (
        request.client.host if request.client else "unknown"
    )
    return f"{ip}|{email.lower()}"
