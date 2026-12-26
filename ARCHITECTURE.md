# Architecture note

## Shape

```
Browser: React + TipTap  --->  FastAPI  --->  Postgres (deployed) or SQLite (local)
```

FastAPI serves both the API and the built frontend. That gives one URL, one deployment, and session cookies with no cross-origin setup.

Three tables: `users`, `documents` (owner, title, content, revision) and `shares` (document, user, role).

## What was prioritised

**1. Not losing anyone's work.** In a shared editor without live co-editing, the likely serious failure is one person silently overwriting another. Each document has a revision number. A save names the revision it started from, and the database compares and writes in a single statement. If someone else saved first, the save is refused and the person chooses: save their version as a copy, or take the newer one. If the connection drops, edits stay on the page and saving is retried.

**2. Access rules that hold on the server.** `access.py` decides every permission, and every document route goes through it. Hiding buttons in the browser is only a convenience. Someone without access gets the same "does not exist" answer as for a wrong address, so documents cannot be discovered by guessing.

**3. Import that produces a document you can really edit.** Word and Markdown are both converted to HTML and then, by one converter, to the editor's own format. When something cannot be kept, such as a table or an image, the app says so.

## Main decisions

| Decision | Reason | Cost |
| --- | --- | --- |
| Store TipTap JSON, not HTML | Formatting returns exactly as saved. The server can check it against a short list of allowed parts, so there is no HTML to sanitise. | Tied to the editor's format; other uses need a converter |
| Autosave the whole document | Simple and easy to reason about at this size (limit 1 MB) | Wasteful for very large documents |
| Check for changes every 10 seconds, and when the window regains focus | Shows other people's edits without a WebSocket server | Not instant, and two people typing at once will hit the conflict choice |
| Seeded accounts with a real login | Reviewers can test sharing at once, while sessions and permissions are real | No sign-up or password reset |
| SQLite locally, Postgres when deployed | No local setup, and data survives redeploys | Two databases to support; the backend tests were run on both |

## Left out on purpose

- **Live co-editing with cursors.** Doing it well needs a merge algorithm (such as Yjs) and a stateful server. Half of it would be worse than clear conflict handling.
- **Comments, version history, export.** Useful, but each is a feature of its own.
- **Sign-up, email invitations, public links.** They add screens without showing more about the sharing model.

The one optional extra is role-based sharing (viewer or editor), because it makes the access model worth testing.

## Known limits

- No limit on repeated sign-in attempts.
- Tables are created at startup; there are no database migrations yet.
- The document list is not paged or searchable.
- Text style, lists and quotes have buttons; links are recognised when typed or pasted but have no button.

## With another 2 to 4 hours

1. Version history: revisions already exist, so this means keeping old ones and adding a restore button.
2. Database migrations with Alembic, and a limit on sign-in attempts.
3. Export to Markdown, the reverse of the import converter.
