"""Demo accounts and two starter documents, so sharing can be tried at once."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth import hash_password
from .importer import html_to_content
from .models import Document, Share, User

DEMO_PASSWORD = "foolscap-demo"
DEMO_USERS = [
    ("Asha Rao", "asha@example.com"),
    ("Ben Carter", "ben@example.com"),
    ("Chitra Nair", "chitra@example.com"),
]

_LAUNCH_PLAN = """
<h1>Launch plan</h1>
<p>Asha owns this document. Ben can <strong>edit</strong> it. Chitra can only <strong>view</strong>
it.</p>
<h2>Before launch</h2>
<ol><li>Agree on the <u>final scope</u></li><li>Write the help page</li>
<li>Test the import with real files<ul><li>Word</li><li>Markdown</li></ul></li></ol>
<h2>Open question</h2>
<p><em>Who answers support mail in the first week?</em></p>
"""
_MEETING_NOTES = """
<h1>Team meeting</h1>
<p>Ben owns these notes and shared them with Asha as a viewer.</p>
<ul><li>Release moved to <strong>Thursday</strong></li><li>Chitra to check the numbers</li></ul>
"""


def seed_demo_data(db: Session) -> None:
    if db.scalar(select(User).limit(1)):
        return
    asha, ben, chitra = (
        User(name=name, email=email, password_hash=hash_password(DEMO_PASSWORD))
        for name, email in DEMO_USERS
    )
    plan = Document(
        owner=asha, updated_by=asha, title="Launch plan", content=html_to_content(_LAUNCH_PLAN)[0]
    )
    notes = Document(
        owner=ben, updated_by=ben, title="Team meeting", content=html_to_content(_MEETING_NOTES)[0]
    )
    db.add_all(
        [
            asha,
            ben,
            chitra,
            plan,
            notes,
            Share(document=plan, user=ben, role="editor"),
            Share(document=plan, user=chitra, role="viewer"),
            Share(document=notes, user=asha, role="viewer"),
        ]
    )
    db.commit()
