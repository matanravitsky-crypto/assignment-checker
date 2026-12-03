# grading/: notes for Claude

Moved from the root `CLAUDE.md` on 2026-12-03 (it loads only when Claude reads, writes or edits a matching file). The root keeps the safety rules and an index.

| Path | What |
|---|---|
| `grading/` | Step 2: grading with Claude. `python -m grading <id>` or the dashboard's "Grade" button. Through the API with `ANTHROPIC_API_KEY`, otherwise through the logged-in Claude Code (`grading/claude_cli.py`). Its README has the input/output contract, the rubric format and the `Grades.csv` columns |

## Grading through Claude Code (no API key)

Without `ANTHROPIC_API_KEY`, `grading.claude_ask()` grades through the Claude Code that is logged in on the computer
(the team's subscription, like the upload), in `grading/claude_cli.py`: one `claude -p` per submission with
`--tools Read` only, `--no-chrome`, `--strict-mcp-config`, `--setting-sources project`, `--no-session-persistence`,
the same SYSTEM prompt (`--system-prompt-file`), `--json-schema SCHEMA`, `--effort high` and the chosen model, in a
fresh temp folder outside OneDrive that holds only that submission's page images (and the official solution). The
request goes in on stdin. The answer is the same JSON as through the API, so everything after it is shared.
The dashboard reports `claudeVia: "api" | "code" | null`. Checked on 2026-10-22 on a synthetic submission: graded,
flagged for review, marked PDF written, ~20 seconds with Opus. Claude Code 2.1.247 refused `claude-opus-5-5`
("version 2.1.280 or newer is required"); `start.bat` now runs `claude update`.

## What grading gets

For each assignment, in its folder:
- `1 - Submissions to grade/0001.pdf ...`: the submissions. Mostly phone scans of handwriting. For "הגשה 0" the rules say
  one PDF, each question on its own page, so a page usually maps to a question (students don't always follow it).
- `Assignment details.json`: which questions were asked (sheet and number), the rules, and `max_grade` / `rubric`
  (null until the lecturer gives them).
- The questions and solutions: `YallaLinearit/Course Material (tex)/exercises and solutions/` in the lecturer's OneDrive,
  and the exercise and solutions booklets on the course page in Moodle.

To start on the grading bot: open the shared folder, read the assignment's `README.txt` and `Assignment details.json`,
and try a handful of submissions before running on all of them.

## What grading must return

The feedback a student gets is **their own submission, marked**: the full PDF with the grader's comments
written on the page where each mistake is (say, at the determinant step that went wrong), not only a grade
and a line in a spreadsheet. So per submission the grader writes:
- `2 - Graded with comments/0001.pdf`: the student's whole submission with comments added in place.
  Many submissions are phone scans of handwriting, so comments go on top of the page images.
  **Keep each marked PDF around 1–2 MB** (pages as JPEG at ~150 dpi). BGU Moodle took 31 MB per upload
  when this was written (2026-10-22; 750 MB on 2026-11-15, so the ZIP count is no longer the problem, but a big file
  is a big upload): at the scans' own size (avg 4.7 MB, up to 56 MB) one assignment of 285 needed 45 ZIPs and 6 files
  didn't fit at all; at ~1.5 MB it was about 15 ZIPs. Compress in the grading code: on Ori's computer, Windows Smart App
  Control blocks PyMuPDF's DLLs, so check what runs on the grading machine.
- a row in `Grades.csv`: `number,grade,feedback`, where `feedback` is a short summary.
- `Grading notes/0001.json`: what Claude said per question (comment, mistakes, unsure), the marks, and why it needs a person.

**Manual review: only what really needs a person** (Ori, 2026-11-29). The site's "בדיקה ידנית" queue (`#/review`) gets
a work with a part that cannot be read even after zooming (`needs_review`, `review_kind` "unreadable", `review_reason`
saying which part, page and line), a work with files that were not graded, and a work whose grading failed. Every doubt in
the points, however big, and points above the rubric (cut to it) are decided by the rubric and the decision order
(`grade.parse_answer` drops any other request). There a TA picks ready-made
comments (the rubric's `deductions`, the assignment's common mistakes, Claude's own), the points follow, and "approve" calls
`grading.save_review`: it writes `approved = "<user> (<PC>) <time>"` in `Grades.csv` and redraws the marked PDF's summary page.

**Editing a grade** ("ערוך ציון", Matan 2026-11-07): the same page, with a required "סיבה לשינוי" for any work that
already has a grade (not for a first approval from the queue). Every save goes through one function,
`grading/grade_edit.edit_grade`, which updates each place in `TARGETS` in order (the event ledger, the marked PDF's summary
page, `Grading notes`, the editor's `Grades by <name>.csv` as an approved row, which wins the merge and is what goes to
Moodle, and last the statistics database in the Drive, `Statistics/`) and logs who, when, from, to and why to `activity_log/` (`<assignment>/Activity log/<who>.jsonl`, one file per
writer; any other action may write there too). A new place to update is one more target, not a change to the function.
The database is connected (2026-11-10): `DatabaseTarget` gets `datastore/ledger.LedgerStore` at dashboard start, and
`StatsTarget` rebuilds `Statistics/<course>/Assignment N.json`. A target with `optional = True` (the statistics: derived,
rebuilt by the next reader) does not stop an edit when it fails; it is logged as `not_updated`.

`python -m moodle upload` takes it from there.

## Problems already solved here (don't re-solve)

| Problem | Fix |
|---|---|
| A grading call hung for an hour although its limit is 15 minutes (2026-11-18): `subprocess.run` kills only `claude` itself and on Windows then waits with no limit for its output to close, so a process it started (or a run that does not die) stopped the whole grading run | `grading/claude_cli.run_bounded`: when the time is up it kills the run with everything it started (`taskkill /T /F`, a process group elsewhere), waits at most `KILL_WAIT_S` (30 s) more, then fails that work with "לא סיים תוך 15 דקות" and goes on |
| A submission PDF that opens but holds a broken object failed with "אין בהגשה קובץ שאפשר לבדוק" and went to the manual queue (LA1 0562, 2026-11-29: an iPhone markup stamp with `/AP <</N 0 0 R>>`; `insert_pdf` raised "source object number out of range") | `grade._insert_repaired`: when the copy fails, the PDF is saved again with its broken objects dropped (`tobytes(garbage=4, clean=True)`) and copied from that; a file that isn't a PDF at all is still skipped |
