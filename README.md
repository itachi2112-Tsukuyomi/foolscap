# Foolscap

A small collaborative document editor: write formatted documents in the browser, import Word, Markdown and text files, and share documents with other people as viewers or editors.

- Live app: https://foolscap-1ax4.onrender.com (the first visit can take about a minute)
- Why it is built this way: `ARCHITECTURE.md`
- How AI was used: `AI_WORKFLOW.md`

## Demo accounts

| Name | Email | Password |
| --- | --- | --- |
| Asha Rao | asha@example.com | foolscap-demo |
| Ben Carter | ben@example.com | foolscap-demo |
| Chitra Nair | chitra@example.com | foolscap-demo |

The sign-in page has a one-click button for each. To see sharing from both sides, sign in as Asha in a normal window and as Ben in a private window.

Two starter documents are already shared: Asha's "Launch plan" (Ben can edit, Chitra can view) and Ben's "Team meeting" (Asha can view).

## Try it in two minutes

1. As Asha, open **New document**, name it, and add a heading, bold text and a list. Reload the page: everything is still there.
2. Choose **Share**, enter `ben@example.com`, and give Ben **Can view**.
3. As Ben, open **Shared with me**. The document opens without a toolbar.
4. As Asha, change Ben to **Can edit**. Within 10 seconds Ben's toolbar appears.
5. Go back to the list and choose **Import file** to turn a `.docx`, `.md` or `.txt` file into a document. Inside a document, **Insert file** adds a file's text at the cursor.

## Run it locally

You need Python 3.11 or newer and Node.js 22.12 or newer. No database setup is needed: it uses a SQLite file, `backend/foolscap.db`, created on first start.

```bash
# 1. Build the frontend
cd frontend
npm ci
npm run build

# 2. Start the server, which also serves the frontend
cd ../backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --port 8000
```

Open http://localhost:8000. To start again with fresh data, stop the server and delete `backend/foolscap.db`.

While changing the frontend, run `npm run dev` in `frontend/` next to the server and open http://localhost:5173.

## Tests

```bash
# In backend/, with the virtual environment active: API, access rules, imports
pip install -r requirements-dev.txt
python -m pytest

# In frontend/: autosave logic
npm test
```

`e2e/check.py` drives the whole app in a real browser with two people signed in. Its first lines explain how to run it.

## File import

| Type | What is kept |
| --- | --- |
| `.docx` | Headings, bold, italic, underline, lists, links |
| `.md` | Headings, bold, italic, strikethrough, lists, quotes, code, links |
| `.txt` | Paragraphs and line breaks |

The limit is 2 MB. Tables become plain text and images are left out; the app says so when it happens. Other file types are refused with a message.

## Deploy

The repository has a `Dockerfile` and a Render Blueprint (`render.yaml`) for one web service and one Postgres database, both on free plans.

1. Push this folder to a GitHub repository.
2. In Render, choose **New**, then **Blueprint**, and select the repository.
3. Apply it. Render builds the image, creates the database and sets `SECRET_KEY`.

A free Render service sleeps after 15 minutes without traffic, so the first visit can take about a minute. A free Render database expires after 30 days.

## Settings

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | local SQLite file | Any SQLite or Postgres URL |
| `ENVIRONMENT` | `development` | `production` requires `SECRET_KEY` and sends cookies over HTTPS only |
| `SECRET_KEY` | development value | Signs session cookies |
| `DEMO_MODE` | `true` | Creates the demo accounts and shows them on the sign-in page |

## Layout

```
backend/app/
  access.py             who may do what: the only place that decides
  content.py            the document format and its validation
  importer.py           .txt, .md and .docx to document content
  routes_documents.py   documents, imports and sharing
  routes_auth.py        sign in and out
frontend/src/
  autosaver.ts          saving, retrying and conflict handling, separate from React
  pages/                sign in, document list, editor
  components/           toolbar, share dialog, file button
e2e/check.py            browser run with two people
```
