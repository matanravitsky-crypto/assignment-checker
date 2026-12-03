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

# Uploading to Moodle with Claude

Moved from the root `CLAUDE.md` on 2026-12-03 (it loads only when Claude reads, writes or edits a matching file). The root keeps the safety rules and an index.

Read together with "Moodle safety" in the root `CLAUDE.md`: the safety rules (a person's yes per batch, a test assignment first, a dry run never imports), Claude never touches Moodle, and the open questions.

**Moodle uploads are open** (Matan, 2026-11-10; on hold from 2026-10-22 until then): the site's "העלה למודל" uploads
the marked files and, in the same run after the same yes, their grades (Matan, 2026-11-10 evening: "no reason for
another button; it should happen with the pull and the upload". It replaced the separate "העלה ציונים" button of
earlier that day). Every upload still needs a person's yes, and the first real run of the grades should be on a test
assignment (see "Uploading to Moodle with Claude").

The site (or the CLI) uploads the marked files through Claude in Chrome, ZIP after ZIP. A person can always do
the same by hand with the ZIPs from `3 - Ready to upload to Moodle` (see `Upload steps.txt`).

**The flow**
1. Step 3 of the site (local mode): the button "העלה N למודל" calls `POST /api/upload/prepare`, which builds the batch:
   only marked work that is new or changed since its last upload (`Upload log.csv`), packed into ZIPs of at most
   9 MB (`CLAUDE_MAX_ZIP_BYTES = 9_000_000`; Claude in Chrome's `file_upload` takes about 10 MB) in a folder of
   their own, `3 - Ready to upload to Moodle/Upload batch <id>/Graded - part NN.zip`, and writes `Upload batch.json`
   with each ZIP's sha256. "Prepare return" writes its ZIPs straight into the upload folder, so it can't overwrite
   a batch; a new batch removes the folders of earlier ones, but only the ZIPs this code wrote (OneDrive conflict
   copies are never deleted). A number resubmitted after grading, or with a file over 9 MB, stays out and is reported.
   Prepare is refused (numbers only, never names) while a pull or an upload of the assignment runs, while OneDrive
   left a conflict copy of the key, `Upload log.csv` or `Upload batch.json`, and when the key doesn't hold together:
   a number with two participant ids, a participant id with two numbers, or a row whose `original_folder` carries
   another participant id than its `participant_id`.
2. A readiness checklist: is Claude Code installed (with an install button), is it logged in (the site starts the
   login itself and the browser sign-in completes it), and are Chrome and Moodle connected (a short Claude check,
   cached for 30 minutes).
3. A confirm panel (assignment, number of ZIPs, number of students). **Every batch goes up only after a person's yes**:
   the button in that panel, or `y` / `--yes` on the CLI.
4. `moodle/send.py` `run_batch` loops over the ZIPs under a lock (`Upload in progress.txt`), one headless
   `claude -p --chrome` run per ZIP (`moodle/claude_driver.py`, prompt in `moodle/claude_upload.md`). The site shows
   progress, can stop after the current ZIP, and can resume. Right before each ZIP and again before logging it,
   Python hashes the ZIP against the batch list: missing or changed stops the run ("stale") and logs nothing. After
   each ZIP Python (not Claude) checks Moodle's "N files imported" against the ZIP's file count and appends the files
   to `Upload log.csv` (`number,file,sha256,zip,uploaded_at,by`: numbers only, never names). Imported with counts
   that don't add up stops as "mismatch": Moodle already imported, so a person checks Moodle before anything runs
   again (the site offers "resume" only for `needs_login`, `user` and `error`). "Prepare return" (dashboard) and
   `send` (CLI) are refused while an upload of the assignment runs.
5. **The grades, right after the files**, in the same run (`actions._grades_after_files`, `phase: "grades"` on
   `GET /api/upload`): the confirm panel says how many grades follow the files (`prepare_send` → `grades`). A fresh
   worksheet from Moodle (so its "last modified" times match), filled by participant id into its own run file
   (`send_grades.RUN_FILE`), confirmed only when Moodle's preview matches. When the files are all in Moodle and only
   grades wait (`gradesToSend`), the same button uploads the grades (`POST /api/grades/start`). Grades that failed
   after the files (worksheet off, login, mismatch) leave the files in Moodle and say so; the next press tries again.
   What goes up (`send_grades.pending`, shown as `gradesToSend`): the numbers whose marked files are in Moodle, with a
   valid grade that `Grades upload log.csv` doesn't have as it is now.
   `ClaudeChromeDriver.download_worksheet` runs a checked script in the grading page (`--tools ""`) that fetches
   `pluginaction=downloadgrades` with the user's session and saves `Grading worksheet-<id>.csv` to Downloads, so Claude
   never sees names or emails; no download link and an HTML answer = "not_enabled". Python fills only those numbers, by
   participant id (`upload.fill_for_upload`), into `3 - Ready to upload to Moodle/Grades for Moodle worksheet.csv`,
   counts the grade changes, and deletes Moodle's sheet from Downloads. `upload_grades` (`--tools "Read"`, a temp copy
   checked by sha256) uploads it on `pluginaction=uploadgrades` with the form's options untouched; Moodle's confirmation
   page lists every change before saving, and Claude confirms only when its grade lines equal Python's count and
   nothing is skipped, otherwise it cancels ("mismatch", nothing changed). Then `Grades upload log.csv`
   (`number,grade,feedback_sha256,uploaded_at,by`). Uploading the same grades again is harmless. CLI:
   `python -m moodle send-grades <id> [--dry-run] [--yes]`. Not yet run against real Moodle: the Hebrew wording of the preview and the result is unchecked.
6. Uploaded by hand instead? `python -m moodle record <id> "<zip name>"` writes that ZIP's files to the log. It looks
   for the ZIP in the current batch's folder and refuses one that is missing or changed since it was prepared.

CLI: `python -m moodle send <id> [--dry-run] [--yes]` (files only) and `send-grades <id> [--dry-run] [--yes]` (a dry run stops at Moodle's preview and cancels).

**Facts from the first real runs (2026-10-22)**
- **BGU Moodle imports at once.** Clicking "יבוא קבצי משוב" on the uploadzip page imports immediately. There is NO
  confirmation list (file → student) before the import; Moodle then lands on the grading page with a message about
  how many files were imported. So a **dry run must never click it**: it stops after attaching the file, at cancel.
  The only check is Moodle's result count against the files in the ZIP.
- **The ZIP format is verified.** A ZIP built by `prepare_batch` (folder `<name>_<participant id>_assignsubmission_file/`
  with `feedback.pdf`) was imported by BGU Moodle into the right student's feedback on assignment 3438636.
- **Headless Claude.** `claude -p --chrome` reaches the user's Chrome and their logged-in Moodle. The structured
  answer is in `structured_output`. `--allowedTools` alone does not restrict tools; `--tools` does, so the driver
  passes `--tools "Read"` (all other built-ins off) plus `--allowedTools mcp__claude-in-chrome`, `--no-session-persistence`,
  `--json-schema`, `--max-budget-usd` and `--model claude-sonnet-5-5`. With the default (Opus) model a run cost about
  $0.5 in 4 turns; with Sonnet about $0.10-0.35 per run. That counts against the Claude subscription's usage and is
  not billed separately.
- **Claude Code login: once per computer that uploads.** What worked: sign out of the wrong claude.ai account in
  Chrome, run `claude auth login` (or use the site's readiness button), and sign in in the browser; the browser
  callback completes the login. Pasting the code into the terminal did not work, neither in the Claude desktop app's
  terminal nor in Windows Terminal.
- **The run's folder.** Each upload run starts in a fresh temp folder outside OneDrive (`tempfile.mkdtemp`) that holds
  only a copy of the ZIP, checked against the batch's sha256. That folder is the run's working folder and its only
  `--add-dir`, and it is deleted afterwards. The run never starts in the shared upload folder: anyone on the team
  can write there, and with `--setting-sources project` a `.claude/settings.json` (hooks) or `CLAUDE.md` there would
  be loaded.
- **Resolved (read permission):** the first fully automatic test had `file_upload` refused because `--tools ""` left
  the run no file-read permission. The upload run now has `--tools "Read"` only (no Bash, Edit or Write), scoped to its
  temp folder with the single ZIP. The user approved this on 2026-10-22. The connection check keeps `--tools ""`.

## Problems already solved (don't re-solve)

| Problem | Fix |
|---|---|
| Moodle skips a feedback file identical in name/content to the submission | Feedback files are named `feedback.pdf` inside each student's folder |
