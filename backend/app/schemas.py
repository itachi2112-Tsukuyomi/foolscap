from datetime import datetime, timezone
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field

from .config import MAX_TITLE_LENGTH


def _as_utc(value: datetime) -> datetime:
    # SQLite returns times without a zone. We only ever store UTC.
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


UtcTime = Annotated[datetime, AfterValidator(_as_utc)]
Title = Annotated[
    str,
    BeforeValidator(lambda v: v.strip() if isinstance(v, str) else v),
    Field(min_length=1, max_length=MAX_TITLE_LENGTH),
]
Email = Annotated[
    str,
    BeforeValidator(lambda v: v.strip().lower() if isinstance(v, str) else v),
    Field(min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+$"),
]
ShareRole = Literal["viewer", "editor"]


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    email: str


class LoginIn(BaseModel):
    email: Email
    password: str = Field(max_length=200)


class DocumentCreate(BaseModel):
    title: Title = "Untitled document"
    content: dict[str, Any] | None = None


class RenameIn(BaseModel):
    title: Title


class ContentIn(BaseModel):
    content: dict[str, Any]
    base_revision: int


class DocumentSummary(BaseModel):
    id: str
    title: str
    role: Literal["owner", "editor", "viewer"]
    owner: UserOut
    shared_with_count: int
    revision: int
    updated_at: UtcTime
    updated_by: UserOut


class DocumentOut(DocumentSummary):
    content: dict[str, Any]


class ImportedDocument(DocumentOut):
    warnings: list[str]


class ImportedContent(BaseModel):
    title: str
    content: dict[str, Any]
    warnings: list[str]


class ShareIn(BaseModel):
    email: Email
    role: ShareRole


class ShareOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user: UserOut
    role: ShareRole
