---
paths:
  - "moodle/claims.py"
  - "moodle/grades.py"
  - "grading/**"
  - "dashboard/**"
  - "website/**"
---

Moved from the root `CLAUDE.md` on 2026-12-03 (it loads only when Claude reads, writes or edits a matching file). The root keeps the safety rules and an index.

## Splitting the grading between the team

Each teammate grades on their own computer with their own Claude subscription, so an assignment is split between them:
- **Claims** (`moodle/claims.py`): in step 2 of the site each grader takes submissions ("קח" on a row, or "take N free ones").
  Each grader writes only their own file, `Who grades what/<name>.json` (number → when taken), so OneDrive never merges
  two versions of a file. Two claims of one number made before sync: the earlier one wins (then by name), on every computer.
- **Pull and return owners** (per assignment, `claims.task_owners`): `<course>/Who does what/<name>.json` holds take and
  release events keyed `"<slot>:pull"` / `"<slot>:return"`; the latest event in anyone's file decides, so a teammate can
  take over ("העבר אליי"). Pulling or uploading with no owner makes you the owner. Someone else's task turns that
  stage's button into "אצל <name>". Each stage page opens with a table of that stage across all the course's assignments
  (from the folder: counts, who took what, what's left).
- **Live**: the site polls `GET /api/changes` every 5 seconds (a hash of names, mtimes and sizes of the files the state
  is built from; folders count by name only, since Windows updates a folder's mtime late) and reloads when it changes.
  Numbers this computer is grading right now come back from `/api/state` as `"grading"`. A focused form field holds
  the reload only for 15 seconds after it was last touched (before 2026-11-03 a focused `<select>`, such as the
  assignment picker, stopped the reloads until the user clicked elsewhere, so a pull didn't show).
- **"סנכרון"** (top bar, `POST /api/refresh`): reads the whole folder again and lists what changed per assignment
  (pulled, graded, returned). It also checks OneDrive itself on this computer (`dashboard/onedrive_check.py`): the
  folder is inside OneDrive (Cloud Files API), OneDrive.exe runs (started if not), no AADSTS50076 in the AAD log in the
  last 20 minutes (BGU wants MFA, see the shortcut "חיבור OneDrive BGU"), and how many files from here are not uploaded yet.
  That shortcut exists only on Matan's PC (`%LOCALAPPDATA%\BodekHacham\onedrive-signin`, not in the repo); elsewhere
  the person signs in to OneDrive themselves. "Not synced" has three causes, checked in this order: a stale tab
  (`/api/state` already has it), a server still running old code (see "Problems already solved"), or OneDrive stuck.
  The button shows for everyone on the public site, also without a system on that computer (until 2026-11-03 it was
  hidden there, so only Matan saw it): then it fetches the public numbers board fresh from the gist (`syncPublic`,
  a `?t=` URL no cache has seen) and says what changed and when the publishing computer last published. A system from
  before the button answers 404 on `/api/refresh`; the site then says it is old and updates when it restarts.
- **Grading** skips numbers someone else holds and claims what it grades. Once anyone took something, the site's "Grade"
  button grades only my claimed, ungraded work; with no claims at all it grades everything pending, as before.
- **Grades never share a file**: grading writes `Grades by <name>.csv` (with `graded_at`, `graded_by`). Every reader
  (`grading.read_grades`, `moodle upload`/`send`/`status`, the dashboard) merges `Grades.csv` and all those files per number:
  an approved row wins, then the latest `graded_at`, and a row without it (old `Grades.csv`) loses to one with it.
- **My name**: `GRADER_NAME` in the repo's `.env`, set from the site (`POST /api/me`); renaming moves my claims. Without it,
  the Windows user name.
