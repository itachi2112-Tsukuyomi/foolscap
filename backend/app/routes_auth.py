from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth import current_user, end_session, hash_password, start_session, verify_password
from .config import DEMO_MODE
from .database import get_db
from .models import User
from .schemas import LoginIn, UserOut
from .seed import DEMO_PASSWORD, DEMO_USERS

router = APIRouter(prefix="/api/auth", tags=["auth"])

# Checked when the email is unknown, so both failures take about the same time.
_UNKNOWN_USER_HASH = hash_password("no such user")


@router.post("/login", response_model=UserOut)
def login(body: LoginIn, response: Response, db: Session = Depends(get_db)) -> User:
    user = db.scalar(select(User).where(User.email == body.email))
    matches = verify_password(body.password, user.password_hash if user else _UNKNOWN_USER_HASH)
    if user is None or not matches:
        raise HTTPException(401, "That email and password do not match.")
    start_session(response, user)
    return user


@router.post("/logout", status_code=204)
def logout(response: Response) -> None:
    end_session(response)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)) -> User:
    return user


@router.get("/demo-accounts")
def demo_accounts() -> list[dict[str, str]]:
    """Public on purpose: these accounts exist so reviewers can try sharing."""
    if not DEMO_MODE:
        return []
    return [{"name": n, "email": e, "password": DEMO_PASSWORD} for n, e in DEMO_USERS]
