# Submission: Foolscap, a collaborative document editor

Candidate: Hitesh Chandak

- **Live app:** https://foolscap-1ax4.onrender.com
- **Walkthrough video:** TODO(Hitesh): paste the video URL (also put it in `VIDEO_URL.txt`)
- **Google Drive folder:** TODO(Hitesh): paste the folder link

The live app is on a free plan and sleeps when unused. The first visit can take about a minute.

## Test accounts

Password for all three: `foolscap-demo`. The sign-in page also has one-click buttons.

- `asha@example.com` owns "Launch plan" and can view "Team meeting"
- `ben@example.com` owns "Team meeting" and can edit "Launch plan"
- `chitra@example.com` can view "Launch plan"

To test sharing, sign in as Asha in a normal window and as Ben in a private window.

## What is included

| Item | Where |
| --- | --- |
| Source code | `backend/`, `frontend/` |
| Setup and run instructions | `README.md` |
| Architecture note | `ARCHITECTURE.md` |
| AI workflow note | `AI_WORKFLOW.md` |
| Automated tests | `backend/tests/`, `frontend/src/autosaver.test.ts`, `e2e/check.py` |
| Deployment files | `Dockerfile`, `render.yaml` |
| Screenshots | `docs/screenshots/` |
| Video link | `VIDEO_URL.txt` |

## What works

- Create, rename, edit, autosave, reopen and delete documents
- Bold, italic, underline, strikethrough, three heading levels, bulleted and numbered lists, quotes, undo and redo
- Import `.docx`, `.md` and `.txt` (up to 2 MB) as a new document or into an open one
- Share as viewer or editor, change or remove access, and see owned and shared documents apart
- A clear choice when two people edit at once, so nobody's work is overwritten
- Documents, formatting and sharing are stored in a database

## What is partial or left out

- Other people's changes appear within about 10 seconds, not live as they type
- Imported tables become plain text and images are left out
- Accounts are seeded; there is no sign-up
- No comments, version history or export

## Next, with another 2 to 4 hours

Version history, database migrations, a limit on sign-in attempts, and export to Markdown.
