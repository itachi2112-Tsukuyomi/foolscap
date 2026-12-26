from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session, joinedload

from .access import Role, require_role
from .auth import current_user
from .config import MAX_UPLOAD_BYTES
from .content import InvalidContent, empty_document, validate_content
from .database import get_db
from .importer import ImportedFile, ImportFailed, import_file
from .models import Document, Share, User, now
from .schemas import (
    ContentIn,
    DocumentCreate,
    DocumentOut,
    DocumentSummary,
    ImportedContent,
    ImportedDocument,
    RenameIn,
    ShareIn,
    ShareOut,
    UserOut,
)

router = APIRouter(prefix="/api", tags=["documents"])


def _summary_fields(document: Document, role: Role, share_count: int) -> dict:
    return {
        "id": document.id,
        "title": document.title,
        "role": role,
        "owner": UserOut.model_validate(document.owner),
        "shared_with_count": share_count,
        "revision": document.revision,
        "updated_at": document.updated_at,
        "updated_by": UserOut.model_validate(document.updated_by),
    }


def _full(document: Document, role: Role) -> dict:
    fields = _summary_fields(document, role, len(document.shares))
    return {**fields, "content": document.content}


def _checked(content: dict) -> dict:
    try:
        validate_content(content)
    except InvalidContent as error:
        raise HTTPException(422, str(error)) from error
    return content


def _create(db: Session, user: User, title: str, content: dict) -> Document:
    document = Document(owner=user, updated_by=user, title=title, content=content)
    db.add(document)
    db.commit()
    return document


# Documents


@router.get("/documents", response_model=list[DocumentSummary])
def list_documents(user: User = Depends(current_user), db: Session = Depends(get_db)):
    share_count = (
        select(func.count())
        .where(Share.document_id == Document.id)
        .correlate(Document)
        .scalar_subquery()
    )
    rows = db.execute(
        select(Document, Share.role, share_count)
        .outerjoin(Share, (Share.document_id == Document.id) & (Share.user_id == user.id))
        .where(or_(Document.owner_id == user.id, Share.user_id == user.id))
        .options(joinedload(Document.owner), joinedload(Document.updated_by))
        .order_by(Document.updated_at.desc())
    )
    return [
        _summary_fields(document, "owner" if document.owner_id == user.id else role, count)
        for document, role, count in rows
    ]


@router.post("/documents", response_model=DocumentOut, status_code=201)
def create_document(
    body: DocumentCreate, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    content = _checked(body.content) if body.content else empty_document()
    return _full(_create(db, user, body.title, content), "owner")


@router.get("/documents/{document_id}", response_model=DocumentOut)
def get_document(
    document_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    return _full(*require_role(db, document_id, user, "viewer"))


@router.put("/documents/{document_id}/title", response_model=DocumentOut)
def rename_document(
    document_id: str,
    body: RenameIn,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    document, role = require_role(db, document_id, user, "editor")
    document.title = body.title
    document.updated_at = now()
    document.updated_by = user
    db.commit()
    return _full(document, role)


@router.put("/documents/{document_id}/content", response_model=DocumentOut)
def save_content(
    document_id: str,
    body: ContentIn,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    document, role = require_role(db, document_id, user, "editor")
    content = _checked(body.content)
    # Compare and write in one statement, so two saves that arrive at the same
    # moment cannot both succeed and silently drop one person's work.
    result = db.execute(
        update(Document)
        .where(Document.id == document_id, Document.revision == body.base_revision)
        .values(
            content=content,
            revision=Document.revision + 1,
            updated_at=now(),
            updated_by_id=user.id,
        )
        .execution_options(synchronize_session=False)
    )
    if result.rowcount == 0:
        db.rollback()
        db.refresh(document)
        if document.content == content:
            # Already stored: an earlier try succeeded but its answer was lost.
            return _full(document, role)
        raise HTTPException(
            409, f"{document.updated_by.name} saved a newer version while you were editing."
        )
    db.commit()
    db.refresh(document)
    return _full(document, role)


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(
    document_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)
) -> None:
    document, _ = require_role(db, document_id, user, "owner")
    db.delete(document)
    db.commit()


# Importing files


def _read_upload(file: UploadFile) -> ImportedFile:
    # One byte past the limit is enough to know that the file is too big.
    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    try:
        return import_file(file.filename or "", data)
    except ImportFailed as error:
        raise HTTPException(422, str(error)) from error


@router.post("/imports/document", response_model=ImportedDocument, status_code=201)
def import_as_new_document(
    file: UploadFile, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    imported = _read_upload(file)
    document = _create(db, user, imported.title, imported.content)
    return {**_full(document, "owner"), "warnings": imported.warnings}


@router.post("/imports/content", response_model=ImportedContent)
def convert_file(file: UploadFile, _user: User = Depends(current_user)):
    """Converts a file without saving it. The editor inserts the result at the cursor."""
    return vars(_read_upload(file))


# Sharing


@router.get("/documents/{document_id}/shares", response_model=list[ShareOut])
def list_shares(
    document_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    require_role(db, document_id, user, "owner")
    return db.scalars(
        select(Share)
        .where(Share.document_id == document_id)
        .options(joinedload(Share.user))
        .order_by(Share.created_at)
    ).all()


@router.put("/documents/{document_id}/shares", response_model=ShareOut)
def share_document(
    document_id: str,
    body: ShareIn,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    """Grants access, or changes the role of someone who already has it."""
    require_role(db, document_id, user, "owner")
    recipient = db.scalar(select(User).where(User.email == body.email))
    if recipient is None:
        raise HTTPException(404, f"No account uses {body.email}. Check the address.")
    if recipient.id == user.id:
        raise HTTPException(422, "You already own this document.")
    share = db.get(Share, (document_id, recipient.id))
    if share is None:
        share = Share(document_id=document_id, user=recipient, role=body.role)
        db.add(share)
    else:
        share.role = body.role
    db.commit()
    return share


@router.delete("/documents/{document_id}/shares/{user_id}", status_code=204)
def remove_share(
    document_id: str,
    user_id: str,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> None:
    require_role(db, document_id, user, "owner")
    share = db.get(Share, (document_id, user_id))
    if share is None:
        raise HTTPException(404, "That person does not have access.")
    db.delete(share)
    db.commit()
