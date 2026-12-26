"""The one place that decides who may do what with a document."""

from typing import Literal

from fastapi import HTTPException
from sqlalchemy.orm import Session

from .models import Document, Share, User

Role = Literal["owner", "editor", "viewer"]
_RANK = {"viewer": 1, "editor": 2, "owner": 3}
_DENIED = {
    "editor": "You can view this document but not change it.",
    "owner": "Only the owner can do that.",
}


def role_for(db: Session, document: Document, user: User) -> Role | None:
    if document.owner_id == user.id:
        return "owner"
    share = db.get(Share, (document.id, user.id))
    return share.role if share else None


def require_role(
    db: Session, document_id: str, user: User, minimum: Role
) -> tuple[Document, Role]:
    document = db.get(Document, document_id)
    role = role_for(db, document, user) if document else None
    if document is None or role is None:
        # Same answer in both cases, so nobody can probe for documents.
        raise HTTPException(404, "This document does not exist or is not shared with you.")
    if _RANK[role] < _RANK[minimum]:
        raise HTTPException(403, _DENIED[minimum])
    return document, role
