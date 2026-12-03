# dashboard/: notes for Claude

Moved from the root `CLAUDE.md` on 2026-12-03 (it loads only when Claude reads, writes or edits a matching file). The root keeps the safety rules and an index.

| Path | What |
|---|---|
| `dashboard/` | Local server that connects the website to the shared folder: `python -m dashboard serve` (or `start.bat`) |
| `dashboard/actions.py` | Pull (Claude in Chrome downloads the ZIP when none waits in Downloads, then `moodle ingest`, with a lock and a key-conflict check), prepare return (`moodle upload`), upload to Moodle in the background (`moodle send`) with a readiness check, and the state the site shows (numbers only, no names) |
| `dashboard/public_status.py` | The public numbers board (Matan, 2026-11-03: "numbers only, for everyone"). The public site shows nothing of the shared folder by itself, so one computer, the one with `PUBLIC_STATUS_GIST=<gist id>` in its `.env` (Matan's PC: gist f1d11991473c2ece643fc479ed963117) and `gh` signed in, publishes a summary of numbers only to that gist (`gh api --method PATCH gists/<id>`): per course and assignment, how many were pulled, graded, wait for manual review, approved and returned, when, and who pulls. No submission numbers, grades, averages, comments, copying, files or anything about one student (`tests/dashboard/test_public_status.py` checks it). Checked every 2 minutes against `actions.changes`; published only when the numbers changed, and hourly anyway as a heartbeat. The site (`PUBLIC_STATUS_URL` in `website/app.js`, the gist's raw URL) shows it as "מצב העבודה" to anyone without a connected system, refreshed every minute, and says the numbers may be old after 3 hours without an update |

**Ten assignments per course, two courses.** The site shows every course folder (Linear Algebra and Discrete
Mathematics, even before it has an assignment) with ten slots, "הגשה 0" to "הגשה 9" (`folder_view.SLOTS`). A folder
named `Assignment N` or `Assignment N - <words>` fills slot N; a slot with no folder is an empty one (`"empty": true`
in `/api/state`, no Moodle id). Its first pull takes the Moodle link or id from a field on the pull page
(`POST /api/pull` with `moodleId`): `actions.new_assignment` creates `<course>/Assignment N/` with its details
(id, course, name), refuses an id that another assignment already has, and the Hebrew title is filled from the ZIP's
name. The id is saved even if the download then fails, so the next pull doesn't ask again.
