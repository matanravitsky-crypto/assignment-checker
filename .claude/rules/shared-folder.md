---
paths:
  - "moodle/shared_folder.py"
  - "moodle/settings.py"
  - "moodle/paths.py"
  - "dashboard/onedrive_check.py"
  - "dashboard/sync.py"
  - "onedrive/**"
  - "tests/onedrive/**"
  - ".claude/skills/teammate-setup/**"
  - "setup/**"
---

Moved from the root `CLAUDE.md` on 2026-12-03 (it loads only when Claude reads, writes or edits a matching file). The root keeps the safety rules and an index.

## The shared folder (lecturer's OneDrive)

`YallaLinearit/Exercise Checking System/` in the lecturer's (Nadav Meir) OneDrive (5 TB) mirrors Ori's
`~/Exercise Checking System`, with a folder per course (Linear Algebra, Discrete Mathematics):
https://bgu365-my.sharepoint.com/personal/mein_bgu_ac_il/_layouts/15/onedrive.aspx?id=%2Fpersonal%2Fmein%5Fbgu%5Fac%5Fil%2FDocuments%2FYallaLinearit%2FExercise%20Checking%20System
Next to it, `YallaLinearit/Course Material (tex)/exercises and solutions/` has the linear algebra questions and solutions as .tex.

Each teammate **syncs** the folder on their own computer through "Add shortcut to My files" on the shared folder (the
older note that the button fails is out of date); OneDrive names it `<owner> - YallaLinearit`, e.g. on Matan's PC
`C:\Users\PC\BGU\נדב מאיר - YallaLinearit`. The dashboard and the `moodle`/`grading`/`copying` commands find the synced
folder by themselves (`moodle/shared_folder.py`). To point at another path, set `ASSIGNMENT_CHECKER_ROOT` (both; also
in `.env`) to the synced path of `Exercise Checking System`, or `ASSIGNMENT_DATA` (the commands only; it wins), and check
with `python -m moodle status <id>`.
- A teammate without the shortcut can still open the link above (the lecturer shares it) and view or download what
  they need, e.g. `Linear Algebra/Assignment 0 - Sets and Complex Numbers/1 - Submissions to grade/0023.pdf`.
- Without sync, Ori works locally and uploads from the web: Create or upload → Folder upload → the course folder.
  Re-uploading replaces files with the same name. The folder picker is a native Windows dialog Claude can't see,
  so Ori picks the folder himself.

**Automatic upload to the lecturer's OneDrive (`onedrive/`).** Instead of dragging the course folder and pressing
"Replace", `onedrive/sync.js` runs in the lecturer's OneDrive tab (Claude in Chrome, `javascript_tool`) and uploads only
what is new or changed, through SharePoint REST with the signed-in user's own rights (no app, no admin consent):
`eval(await (await fetch("http://127.0.0.1:8765/api/sync/script.js")).text()); await window.__ecsSyncAll({dryRun: true})`,
then without `dryRun`. The files come from the dashboard (`/api/sync/`, `dashboard/sync.py`: course list, file list
with size and mtime, file bytes; only from inside a course folder of `ASSIGNMENT_DATA`, CORS only for
`https://bgu365-my.sharepoint.com`), so they go computer → browser → OneDrive and not through Claude (few tokens, no
10 MB limit). It never deletes, never overwrites a OneDrive file newer than the local one (a team's `Grades.csv`),
skips locks and temp files, and checks sizes after uploading. Don't sync while `Grading part N in progress.txt` exists.
Once per computer Chrome asks to allow the site to reach the local network: the user clicks "Allow" (each new port
asks again).
**Archived grading stays archived.** On 2026-11-03 Ori's test grading of 23/10-30/10 (Discrete Assignment 0, LA
Assignment 0: marked PDFs, `Grading notes`, `Who grades what`, `Grades*.csv`) was moved in OneDrive to
`<assignment>/Old test grading/` (its README says how to restore), so the site counts 0 graded there. A local copy that
still has those files in their old places would upload them again as "new", so `plan` holds back a grading file that
is missing in OneDrive when that assignment has `Old test grading/README.txt` in OneDrive and the file was saved before
that README (`archived` in the report, with advice to move them locally too). Grading saved after it uploads as usual.
`tests/onedrive/test_sync_plan.py` runs `plan` in Node.
Checked 2026-10-23: 12 MB from the computer in 10 s, byte-identical; a dry run found Discrete Mathematics identical.
