"""Password hashing and signed-cookie sessions."""

import hashlib
import hmac
import secrets

from fastapi import Depends, HTTPException, Request, Response
from itsdangerous import BadSignature, URLSafeTimedSerializer
from sqlalchemy.orm import Session

from . import config
from .database import get_db
from .models import User

_serializer = URLSafeTimedSerializer(config.SECRET_KEY, salt="session")


def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}${_scrypt(password, salt).hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt, expected = stored.split("$")
    return hmac.compare_digest(_scrypt(password, bytes.fromhex(salt)), bytes.fromhex(expected))


def start_session(response: Response, user: User) -> None:
    response.set_cookie(
        config.SESSION_COOKIE,
        _serializer.dumps(user.id),
        max_age=config.SESSION_MAX_AGE_SECONDS,
        httponly=True,
        secure=config.IS_PRODUCTION,
        samesite="lax",  # also stops other sites from posting with this cookie
    )


def end_session(response: Response) -> None:
    response.delete_cookie(config.SESSION_COOKIE)


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    try:
        user_id = _serializer.loads(
            request.cookies.get(config.SESSION_COOKIE, ""),
            max_age=config.SESSION_MAX_AGE_SECONDS,
        )
    except BadSignature:  # also covers expired and missing cookies
        user_id = None
    user = db.get(User, user_id) if user_id else None
    if user is None:
        raise HTTPException(401, "You are signed out. Sign in to continue.")
    return user
