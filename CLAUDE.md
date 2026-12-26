# Notes for AI coding tools

Read README.md for commands and ARCHITECTURE.md for the reasons behind the design.

- Permissions: every document route calls `require_role` in `backend/app/access.py`. Do not check roles elsewhere on the server.
- Content saves must stay a single compare-and-write on `revision`.
- If the editor gains a new block or mark, add it to `backend/app/content.py` too, or saving will fail.
- `frontend/src/autosaver.ts` must not depend on React or TipTap.
- Before finishing: run the backend tests, the frontend tests and `npm run build`. Run `e2e/check.py` for changes to the editor, sharing or import.
- Keep the scope small. Do not add dependencies without a reason.
