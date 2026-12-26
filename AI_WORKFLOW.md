# AI workflow note

## Tools

- **Claude** (Claude Opus 5.6, used from Chrome's side panel) read the brief, proposed the scope, and wrote the application code, the tests and the first drafts of these documents.
- **Claude Code** (Claude Opus 5.6) set the project up from the README, reviewed the code, reproduced and fixed five problems with tests, and deployed it to Render.

## Where AI sped things up

- Setting up a full stack project, with tests and deployment files, in one session.
- The import converter, which has many small cases: nested lists, tables, damaged files.
- A browser script with two people signed in, which would normally be cut for time.

## What was corrected during the build

These came out of tests and review while the AI was building:

- **A click would have counted as an edit.** By default the editor library adds an empty paragraph after a closing list at the first click. That triggered a save without any typing, and would have caused false conflicts between two people. It was turned off, and the browser script now checks for it.
- **A rejected save would have stuck.** The first autosave version treated every refusal as final, so a document over the size limit could not be saved even after being shortened. It now tries again after the next edit, with a test.
- **A test that proved nothing.** One generated import test was marked as an expected failure. It was removed.
- **A form label was wrong.** The browser script could not find the "Access" menu by its name, so a screen reader would have read it badly too. It was fixed.

## What I changed or rejected myself

TODO(Hitesh): two or three real examples from your own review. For each: what the AI produced, what you did instead, and why.

## How it was verified

- 34 backend tests, all run on SQLite and the first 31 also on Postgres: permissions at every access level, stale saves, formatting after save and reopen, imports and bad files.
- 8 frontend tests for autosave: typing bursts, edits during a save, lost connection, lost answers, ended sessions, conflicts, lost access, rejected content.
- A browser run with two people: create, format, reload, share, change role, conflict, browser Back with unsaved work, ended session, import, delete, and phone width.
- A clean install following the README steps, in production mode on Postgres, including a server restart.
- TODO(Hitesh): what you checked by hand on the live site.
