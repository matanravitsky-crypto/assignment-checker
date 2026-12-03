# moodle/: notes for Claude

Moved from the root `CLAUDE.md` on 2026-12-03 (it loads only when Claude reads, writes or edits a matching file). The root keeps the safety rules and an index.

## The parts of moodle/

| Path | What |
|---|---|
| `moodle/` | Steps 1 and 3: Moodle ZIP → numbered submissions (`ingest`), grades + marked files → ZIPs (`upload`), and the automatic upload to Moodle (`send`, `record`). `python -m moodle ingest|status|upload|send|record <id>`, `guide` |
| `moodle/paths.py` | Every folder and file name in the shared folder (constants). Everything else imports names from here |
| `moodle/settings.py` | This computer's settings from `.env` (its docstring lists them: `ASSIGNMENT_CHECKER_ROOT`, `GRADER_NAME`, `GRADING_MODEL`, `MOODLE_MODEL`, `DOWNLOADS_DIR`...). Moved from `dashboard/` on 2026-11-12 with `shared_folder.py`; the old names are aliases |

## The data folder in full

The root `CLAUDE.md` has the short tree; this is every file with what it holds.

```
Exercise Checking System/                  the data folder (the synced one, found by itself; else ASSIGNMENT_DATA, default ~/Exercise Checking System)
  README.txt
  Linear Algebra/                           a folder per course
    README.txt
    Assignment 0 - Sets and Complex Numbers/   a folder per assignment (its Hebrew title is in the details)
      README.txt
      1 - Submissions to grade/   0001.pdf, 0002.pdf, ... (0001-2.pdf = second file)  ← grading reads only these
      2 - Graded with comments/   0001.pdf ... marked by the grader
      3 - Ready to upload to Moodle/  built by `upload`/`send`: ZIPs, grades sheet, Upload steps.txt,
                                  Upload log.csv (what went up, per number), Upload batch.json (the current batch),
                                  Upload batch <id>/ (that batch's ZIPs; `upload` never writes there)
      Assignment details.json     Moodle id, course, name, Hebrew title, due date, questions, rules, max_grade, rubric,
                                  official_key_points (the points per question from the lecturer's key)
      Official key/, Official key.txt   the lecturer's official grading key (המכוון), uploaded from the site's grading step
                                  (POST /api/official-key). When present every grading run sends it first and it wins over
                                  any other rubric (grading.official_key, KEY_RULE). Replaced ones go to Earlier official keys/
      Grades.csv                  number,grade,feedback: older grades and approvals typed by hand
      Grades by <name>.csv        each grader's own grades  ← grading output (readers merge all of them, moodle/grades.py)
      Who grades what/<name>.json the numbers each grader took (moodle/claims.py)
      Grading notes/              0001.json ...: per question comments, mistakes, "unsure", the marks, why a person should look (numbers only)
      Key - number to student.csv number → Moodle participant id → original folder  ← the one key
      Grades for Moodle.csv       every grade next to its Moodle participant id ("Participant N"): number, participant_id,
                                  moodle_identifier, grade, max_grade, feedback, approved, graded_by, graded_at.
                                  Derived (moodle/moodle_table.py) from the merged grades and the key, rebuilt on every
                                  grading and grade edit in the dashboard (connected at start; `python -m grading`
                                  leaves it) and on every upload; `python -m moodle table <id>`. The upload
                                  fills Moodle's own worksheet from it by participant id. A grade that can't be tied to
                                  exactly one participant (key problem, no id, invalid grade) stays out and is reported.
                                  When the details have `moodle_grade.basis = "submission"` (LA Assignment 0) its grade is
                                  the row's `course_grade`, not the rubric's (`grades.to_moodle`; every path to Moodle
                                  reads through it). A row without `course_grade` stays out
      Copying check.json          suspected copying: pairs of numbers and why, per-file hashes (`python -m copying`)
      Upload in progress.txt      exists only while an upload runs ("<user> (<PC>) pid=<pid>", since when; 30 minutes without an update = stuck)
      Pull in progress.txt        the same while a pull runs
      Pull log.csv                pulled_at,by,students,new,files,parts: one row per pull (numbers only), so every
                                  computer sees when it was pulled
      Pull check.json             the last pull's check: nothing lost, missed, doubled or changed (moodle/pull_check.py)
      (older pulls left "Moodle download <date>.zip" here; new ones keep it on the puller's computer only)

Moodle originals/                          on the downloader's computer only (ASSIGNMENT_WORK)
  <course>/<assignment>/   the extracted ZIP: one folder per student, "<full name>_<participant id>_assignsubmission_file"
  Backup - Moodle downloads/<course>/<assignment>/   every download exactly as Moodle gave it ("Moodle download <date>.zip",
                           or a "Moodle download <date>/" folder of parts). Never in OneDrive: names, and 2-3 GB a pull
```

The extracted ZIP never goes to OneDrive: students' file names break its sync (see below). It can be rebuilt
from the ZIP. Commands take the assignment's Moodle id; `paths.find_assignment` finds its folder through
`Assignment details.json`. A new assignment needs its folder names once, in English:
`python -m moodle ingest <id> --course "Linear Algebra" --name "Assignment 1 - Vectors"`
(its Hebrew title comes from the ZIP's file name).

## One puller per assignment, one key

Ori is the one who pulls (his decision, 2026-10-29), for any assignment he likes, from his own laptop, where the data
folder is a local copy (`~/Exercise Checking System`, `ASSIGNMENT_CHECKER_ROOT` in `.env`) that he uploads to the
lecturer's OneDrive with the browser sync (`onedrive/sync.js`). His university account has no OneDrive of its own
("Add shortcut to My files" fails with "Couldn't update", `/my` says the user does not exist), so his laptop cannot
sync YallaLinearit; that is why the earlier rule (2026-10-23: pull only where the shared folder is synced,
`NOT_SHARED`) was dropped the same day he asked. `paths.in_shared_folder` still tells a synced folder from a local
copy, but nothing refuses a pull by it: not the site's button, not the night pull, not `moodle ingest`.
The thing that keeps numbers right is **one key table per assignment**, the one in the folder the puller pulls into:
`anonymize.prepare` reads it before numbering, so every student keeps their number on every later pull.
**Anyone on the team may pull any assignment** (Ori, 2026-11-02): the site's pull button works for everyone, also when
the pull is registered to someone else (`claims.task_owners` decides only who pulls at night). Three things keep that safe:
- **The pull check** (`moodle/pull_check.py`). Before the new key is written, `prepare` looks at the disk again on its
  own: every student keeps their number, no number has two students; every numbered file that was there is still there
  as it was, or (for a student in this download whose file it replaced) its old version is in `Earlier versions`; a file
  of a student not in the download is unchanged (size and time); every file of the download is in the folder with
  exactly its bytes; nothing appeared that the download did not bring; no student came in two folders. Any failure
  raises `PullCheckFailed` and every file goes back, with no key written. Then, against Moodle (`moodle_side`): the
  students whose ZIPs came (the `ids` of every part in the list of `download_parts.js`) are exactly the extracted
  folders; if fewer came than the students Moodle's table shows with a submission date (`with_date`), the difference
  is counted for a person to look at (by count: the table knows user ids, the ZIP participant ids). First real run,
  Discrete 3453769 on 2026-11-02: 64 in the table, 64 with a date, 64 came, 14 earlier students kept as they were. The result is `Pull check.json` in the assignment folder (numbers
  only) and lines in the pull's report.
- **The key between computers** (`onedrive/sync.js`). Two computers that pulled the same assignment each have their own
  key, and uploading one over the other would drop students or give one number to two students. Before uploading an
  assignment whose key in OneDrive differs from this computer's, the sync compares them (`keyProblems`): the local key
  must hold every student of the OneDrive key with the same number, and no number of someone else. Otherwise nothing of
  that assignment is uploaded (`withoutConflicts`) and the report says which numbers clash. A key that only adds new
  students uploads as usual.
- The lock and the rest below.
`dashboard/actions.py` also guards the dashboard's pull:
- **Lock:** while a pull runs, the assignment folder has `Pull in progress.txt` (who and since when). Another
  pull of that assignment waits until it's gone (a lock older than 30 minutes counts as stuck and is ignored).
  The lock text is `<user> (<PC>) pid=<pid>` (`moodle/lock.py`): a fresh lock of the same person on the same PC
  still blocks when another process that is alive holds it (say the CLI and the dashboard). Messages show who
  without the pid; old lock text without a pid still works.
- **Conflicts:** if OneDrive still made a conflict copy of the key (`Key - number to student-<PC>.csv`), the
  dashboard shows it and refuses to pull until someone merges the copy into the main key and deletes it.
- Let OneDrive finish syncing (the cloud icon) before pulling on another computer.
- **A pull deletes nothing and overwrites nothing** (`anonymize.prepare`): files are written in place, a file that is
  byte for byte the same stays untouched, and one a newer download replaces (a resubmission, a second file that is gone)
  moves to `Earlier versions/<date>/` first. The key is checked before any file is touched (`check_key`: every old
  student keeps their number, no number has two students; otherwise `KeyBroken` and nothing changes), written whole
  through a temp file, and the old key is copied to `Key history/` (not next to the key: that would look like an
  OneDrive conflict copy). A kept download never replaces another (`ingest._free`).
  If the key changes on disk during the pull (another computer pulled the same assignment and OneDrive brought its
  key), the pull puts back every file it copied or moved and writes nothing. OneDrive conflict copies of submissions
  (`0571-DESKTOP-ABC.pdf`, `anonymize.submission_conflicts`) stop the pull and the upload until a person checks them.
- **The right folder:** a ZIP is taken only by its exact `-<id>` ending, and `paths.find_assignment` refuses an id that
  two assignment folders carry (`TwoFolders`), so הגשה 0 of Linear Algebra can never land in הגשה 1 of Discrete Mathematics.
  When Moodle's grading table listed fewer students than the key has (a filter left on), the pull says so.

Then:
- Team: grade from `1 - Submissions to grade`, write `Grades by <name>.csv` and `2 - Graded with comments` next to it
  (the dashboard's "Grade" button or `python -m grading <id>`). See "Splitting the grading" below.
- Whoever returns: `python -m moodle upload <id>` (or "Prepare return" in the dashboard) → upload to Moodle (below).

## Problems already solved here (don't re-solve)

| Problem | Fix |
|---|---|
| OneDrive refused to sync files whose names had invisible RTL marks (U+200E/2068/2069), a broken char (U+FFFD) or emoji, which phones add | Extracted originals stay in the local work folder; the shared folder only has clean names. `status` checks it |
| Students name files anything ("Untitled (7).pdf", their own name, ...) | Ignore filenames. Only the folder's participant id matters |
| A name with words after the extension ("x.pdf דיסקרטית מתוקן") or none at all became "0044.pdf דיסקרטית מתוקן" / "0474", which grading can't open as a PDF (2026-11-03) | `anonymize.extension`: a real extension stays; otherwise the file's first bytes decide (PDF, JPEG, PNG). The next pull of such a student writes `0044.pdf` and moves the old name to `Earlier versions` |
| Re-running ingest failed deleting folders 7-Zip extracted as read-only | `ingest.remove_tree` clears read-only and retries |
| A pull that failed halfway could leave an empty key (the next pull renumbered everyone) or lose the files of students not in the next download; two pulls in one minute overwrote the kept download | `anonymize.prepare` updates "1 - Submissions to grade" in place, only what changed, each file and the key via `.tmp` + `os.replace`; `check_key` refuses to pull (before Chrome opens) when the key is empty or broken but submissions exist; kept downloads are named to the second, with " (2)" when taken. `tests/moodle/test_repeated_pulls.py` pulls 8 times in a row with changing submissions |
| Folders the web upload never saw (empty ones) | `guide` puts a `README.txt` in "2 - Graded with comments" and "3 - Ready to upload to Moodle" so they exist from day one |
