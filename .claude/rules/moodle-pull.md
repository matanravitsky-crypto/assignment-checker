---
paths:
  - "moodle/**"
  - "dashboard/actions.py"
  - "dashboard/scheduler.py"
  - "dashboard/web_server.py"
  - "website/**"
  - ".claude/skills/moodle-manual/**"
  - "docs/Protocol - manual pull and return.md"
---

# Pulling from Moodle (the Claude in Chrome paths)

Moved from the root `CLAUDE.md` on 2026-12-03 (it loads only when Claude reads, writes or edits a matching file). The root keeps the safety rules and an index.

Read together with "Moodle safety" in the root `CLAUDE.md` (Claude never touches Moodle; open questions).

- Download when someone on the team asks, and by itself at night after an assignment closes: `dashboard/scheduler.py` (a thread
  of the dashboard server) warns 30 minutes before `SCHEDULE_PULL_TIME` (default 00:05 on the day after `due`, so a 23:59
  deadline is in; `.env`), keeps the PC awake, and runs the same `actions.pull` as the button, of everyone. Then at the same
  time every night for `SCHEDULE_REPULL_DAYS` (default 7) it pulls only what changed (late submissions, extensions), and
  tells only when something new came in or it failed. A failed night pull tries again 30 minutes later, 3 times a night.
  **Only one computer pulls at night**: the one whose user took the assignment's pull on the site (`claims.task_owners`;
  the first pull with the button takes it), and only where the shared folder is synced. Nobody's pull, no night pull.
  `due` is read from Moodle on every pull (the assignment's page, by `download_parts.js`) and saved in
  `Assignment details.json`, so nobody types it. A closed Chrome is opened on Moodle's home page (`claude_driver.open_chrome`);
  it still needs the PC on and Chrome logged in to Moodle and to the Claude extension. `SCHEDULE_PULL=off` turns it off.
  No other scheduled downloads. Every **upload** to Moodle (grades or feedback) needs a person's yes.
- Submissions page: `https://moodle.bgu.ac.il/moodle/mod/assign/view.php?id=<assignment id>&action=grading`.
  The assignment id is the `id=` in that URL (the number at the end of the ZIP name too).
- Download by hand: Actions (פעולות) → "הורדת כל ההגשות (השתמש ב 7ZIP לפתיחה)", or straight `view.php?id=<id>&action=downloadall`.
  Keep "הורדת הגשות המאורגנות לתיקיות לפי סטודנט" (download in folders, next to פעולות) checked: `anonymize` needs a folder per student.
  The ZIP lands in Downloads as `<course code>-<assignment>-<id>.zip`. Open with 7-Zip, not Python's zipfile (it garbles some Hebrew names).
  **BGU Moodle cuts a big "download all" ZIP** (2026-10-23: 356, 913, 889 and 475 MB of ~2.4 GB, after 1-2 minutes) and
  Chrome still saves it as a finished .zip. `ingest.check_whole` tests every ZIP with 7-Zip before anything is touched and
  renames a broken one to `... (incomplete).zip`, so it is never taken again.
- **An expired Moodle session shows nginx "404 Not Found"**, not a login page. Opening `https://moodle.bgu.ac.il/moodle/my/`
  signs Chrome in again by itself (SSO). Every Claude prompt does that once before giving up (`SESSION_RULE`).
- **The pull button runs through the Claude of whoever clicks it** (2026-11-03, Matan: "the system tells the Claude on that
  user's computer to pull and put the files in the right place in the Drive"). On the site, "משוך" and "משוך הכול מחדש"
  first go through the same readiness list as the upload (`startPullFlow` → `readyLoop`, `then: "pull"`): Claude Code
  installed (button, after a yes), signed in to this person's account (the sign-in page opens by itself), the Claude in
  Chrome extension and Moodle connected (the short check, cached 30 minutes, so a connected computer pulls at once). When
  all are ✓ the pull starts with no further click, through `claude -p --chrome` on that computer. An empty slot (first pull,
  with its link) goes straight to `POST /api/pull`, where `require_moodle` checks the same. A computer that is not connected
  sees `website/connect.ps1` on the not-connected page.
- **A Claude Code that fails to start is run once more.** On 2026-11-03 at 12:01 a pull from the button failed with
  "Claude Code נכשל (קוד יציאה 4294967295)", right after a `claude update` that hung, and looked like it did nothing.
  `ClaudeChromeDriver.execute(again_if_crashed=True)` (the check and the download only, never an upload: Moodle may have
  imported) runs the same command again after `CRASH_PAUSE_S` when it ended with an error code and no output within
  `CRASH_WINDOW_S` (20 s; reaching Moodle takes Claude several turns, so the parts script cannot have started). A failure's
  message now carries the last line Claude Code wrote to stderr.
- **The pull button downloads by itself, in parts.** `POST /api/pull` first takes an unconsumed ZIP (or list of parts) of
  the assignment in Downloads. If there is none, `ClaudeChromeDriver.download` runs one locked-down `claude -p --chrome`
  (`--tools ""`, an empty temp folder, `download_prompt`): it opens the grading page, ticks the folders checkbox if it is off
  (the only click it may make), and runs `moodle/download_parts.js` with the javascript tool, inside `String.raw` with its
  SHA-256 (the page refuses a script that was not copied exactly). The script lists every student of the grading table, asks
  Moodle for ~40 at a time (POST `action=gradingbatchoperation&operation=downloadselected`, ~10 s per part), counts the
  students in each ZIP's central directory, asks again in two halves for a part that is not whole (a single student together
  with one who already came: Moodle sends one file without a ZIP), and saves each part to Downloads at once
  (`<name>-<id> part 003 of 015.zip`: "of" is the parts planned so far, so the bar knows the total from the first part); last comes `<name>-<id>.json`, the list of parts with their sizes. A student that fails 3 times
  stops it all with an error and no list. **Claude waits in its run until the script says "saved"**: Claude in Chrome closes
  the tab of an ended run within ~2 minutes (the parts stopped at 14 of 15). Meanwhile the dashboard counts the parts in
  Downloads for the progress bar (`GET /api/pull`, phases claude/parts/check/extract/number, with `eta_s`: the seconds left in
  the phase at its pace so far, shown as "נשארו בערך N דקות").
  The site asks `/api/changes` every 5 seconds (when visible and idle) and reloads when the folder changed, so a pull on another PC shows up through OneDrive without a refresh. `ingest.gather_parts` takes the
  list only if every part is there with its exact size, checks each, extracts all into one originals folder and numbers once;
  the parts are kept in `Moodle download <date>/` under `Backup - Moodle downloads` on the puller's computer, and the pull is
  logged in the assignment's `Pull log.csv`. Run for real on 3438636 on 2026-10-23: 566 students in 15 parts, every
  earlier number kept. The download shares the "one Chrome job at a time" guard with the connection check and the upload.
- **A pull after a pull asks only for what changed.** `actions._since` takes the last row of `Pull log.csv` minus an hour and
  passes it to the script (`__SINCE__`, ms): it asks Moodle only for students whose "עדכון אחרון (הגשה)" in the grading table
  is at or after it (a date it can't read counts as changed; no date = no submission). Everyone else keeps their files
  (`anonymize.prepare` keeps students who are not in a download). The list then has `since` and `changed`; with nothing
  changed it has no parts, and `ingest` only logs the pull (`nothing_changed`). The first night pull, a pull with no earlier
  log row, and the site's "משוך הכול מחדש" (`POST /api/pull` with `full: true`) ask for everyone.
- Feedback upload: Actions → "העלאת מספר קובצי משוב כקובץ 7Zip אחד" → the ZIPs in `3 - Ready to upload to Moodle`
  (`Graded - part 01.zip` ...), one at a time. **BGU Moodle imports at once**: clicking "יבוא קבצי משוב" imports
  immediately, with no confirmation list (file → student) before it. Moodle then lands on the grading page with a
  message saying how many files were imported; that count against the files in the ZIP is the only check.
  `Upload steps.txt` there has the steps and a checklist. That page takes .zip only, up to **750 MB** ("הגודל המירבי לקבצים חדשים"; it was 31 MB when checked on assignment 3438636 on 2026-10-22, and 750 MB on 2026-11-15, read from the page), so ZIPs are split at 730 MB
  (`--max-mb` to change; `MAX_ZIP_BYTES` in `moodle/upload.py`, used by the site's "Prepare return" and by `python -m moodle upload`; the automatic upload keeps 9 MB, Claude in Chrome's limit). The course's max upload size is a course setting, capped by the site.
- Grades upload needs **"Offline grading worksheet"** turned on in the assignment's feedback types (not on yet in
  assignment 3438636; the lecturer turns it on, we never change settings): it is the only page where Moodle takes
  many grades by participant id. The pull downloads it too (`actions._worksheet_with_pull`): `Moodle grading worksheet.csv`
  in the assignment folder keeps only the identifier and the grading columns (name, email, ID number emptied;
  `moodle_table.save_worksheet`) and is filled from `Grades for Moodle.csv` on every grading and edit. The upload sends
  the grades right after the files (`moodle/send_grades.py`, below). By hand: Actions → download the grading worksheet, run `python -m moodle upload <id>`,
  upload `Grades for Moodle worksheet.csv`.

**Real Moodle only (Noa's decision, 2026-10-26).** There is no demo or simulated mode: no fake data folder, no
simulated driver, no `MOODLE_DRIVER=simulate` / `MOODLE_READY=simulate`, no `send --simulate`. Every pull and every upload
first runs `actions.require_moodle`: the Claude extension in Chrome must be connected and Chrome logged in to Moodle (a
passing check from the last 30 minutes counts, otherwise a short Claude check runs now, opening a closed Chrome first).
If not, nothing is pulled or uploaded and the site says what to fix. A pull always downloads fresh from Moodle: a ZIP
already waiting in Downloads is not taken. Fakes live only in `tests/` (`tests/fakes.py`, the dashboard tests' conftest).

## Problems already solved (don't re-solve)

| Problem | Fix |
|---|---|
| After a pull cut to N students ("כמה?"), the next pull (also the night pulls) asked Moodle for everyone (2026-11-03) | By design: `_since` counts only complete pulls. Release the pull task after a cut pull unless the rest is wanted |
| Stopping the headless `claude -p --chrome` of a pull did not stop the download | `download_parts.js` keeps running in its Moodle tab and parts keep landing in Downloads until the tab is closed. Close it, and move those parts aside before the next pull |
| Chrome left the ZIP as "Unconfirmed *.crdownload" | Chrome was asking where to save. Turn off "Ask where to save each file" in Chrome settings |
