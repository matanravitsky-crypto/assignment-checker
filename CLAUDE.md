# Assignment Checker: notes for Claude

University project (BGU) that grades student assignments with Claude:
pull submissions from Moodle → grade by rubric → TA approves → return grades and marked files to Moodle.
Courses are large (up to ~1,000 students per assignment). The team works in Hebrew.

This file holds the rules that always apply and an index. The details live next to the code, in a `CLAUDE.md` per
folder and in `.claude/rules/*.md` (each with `paths:`), which Claude Code loads only when it reads, writes or
edits a matching file. To answer a question about a topic without touching its code, read the file the index names.

## Any teammate's computer

The system runs on the computer of whoever uses it, not on a server, and every teammate's computer can pull, grade
and return once it is set up. Nothing is tied to one person's PC: "Matan's PC" or "Ori's laptop" below says where
something was first seen or checked, not the only place it works. Names in tests and `docs/Roadmap.md` (יוסי and
the like) are made up. Never tell a teammate "it only works on Matan's computer"; find which of these is missing on
theirs, in this order, and say how to fix it:
1. **The repo on this computer, and its server up**: `curl http://127.0.0.1:8765/api/health`. If not, `start.bat`
   (once, `install-autostart.bat`); on a Mac `bash start.sh` (once, `bash install-autostart.sh`, a LaunchAgent).
   Setup of a new computer: README.md, "הפעלה אצל כל אחד מהצוות".
2. **The shared folder**: `/api/health` names it, or `python -m moodle status <id>`. The site and the commands find
   the synced OneDrive folder the same way (`shared_folder.find_root`, `use_for_commands`; before 2026-11-03 the
   commands looked only in `~/Exercise Checking System` and failed on every computer that only syncs OneDrive).
3. **Claude Code signed in to this person's own Claude account** (`claude auth status`): grading, pull and upload.
4. **Chrome with the Claude in Chrome extension, signed in to Moodle**: pull and upload.
5. **`GRADER_NAME` in the repo's `.env`** (the site asks for it): whose claims and grades these are.

**A Claude that sees only GitHub** (claude.ai with the GitHub connector, Claude Code on the web, any cloud session)
runs on Anthropic's machines, not on the user's computer. It can read and change the code and open PRs, but it cannot
reach the OneDrive folder, Moodle, Chrome or the local server, so it cannot pull, grade, check copying or upload. Say
so plainly and send the user to Claude Code on their own computer: the Claude desktop app → Code → the
`assignment-checker` folder they cloned (or `claude` in a terminal there).

## Student data: never in the repo

This repo is **public**. Submissions, names, ID numbers (ת"ז), emails and grades never go into git.
`.gitignore` blocks `data/` and `*.zip` as a safety net, but student data lives outside the repo.
When working with this data:
- Grade from `1 - Submissions to grade` only. Don't open the extracted originals or print names, ת"ז or emails into chat, commits or logs.
- The key table sits in the shared folder, so everyone with access to it can link numbers to students. Don't open it while grading.
- Some students write their name or ת"ז inside the PDF or its filename; the team accepted that. Don't copy it anywhere.
- Match grades to students **by number, never by row order**: one shifted row would give 1,000 students the wrong grade.

**The data folder.** Plain English names; every one is a constant in `moodle/paths.py`, so code never spells them
out by hand (the README.txt files inside explain them in Hebrew). Every file with what it holds: `moodle/CLAUDE.md`.

```
Exercise Checking System/        the data folder: the synced one, found by itself (moodle/shared_folder.py);
                                 else ASSIGNMENT_DATA, default ~/Exercise Checking System
  <course>/                      Linear Algebra, Discrete Mathematics
    Assignment N - <words>/      one per assignment, slots 0-9; commands find it by Moodle id (paths.find_assignment)
      1 - Submissions to grade/      0001.pdf, 0002.pdf, ... (0001-2.pdf = second file)  ← grading reads only these
      2 - Graded with comments/      0001.pdf ... marked by the grader
      3 - Ready to upload to Moodle/ ZIPs, worksheet, Upload steps.txt, Upload log.csv, Upload batch*
      Assignment details.json        Moodle id, course, name, Hebrew title, due, questions, rules, max_grade, rubric
      Official key/                  the lecturer's grading key (המכוון); wins over any other rubric
      Grades.csv, Grades by <name>.csv     grades (each grader writes only their own file; readers merge)
      Who grades what/, Grading notes/     claims; per-work notes (numbers only)
      Key - number to student.csv    number → Moodle participant id → original folder  ← the one key
      Grades for Moodle.csv          derived: every grade next to its participant id
      Pull log.csv, Pull check.json, Copying check.json, Activity log/, Reports/
Moodle originals/                on the downloader's computer only (ASSIGNMENT_WORK): the extracted ZIPs with
                                 names, and the kept downloads. Never in OneDrive.
```

**The key** that links a number back to a student is the Moodle *participant id* in the folder name (not the ת"ז).
It lives only in the key table. A student keeps their number on every later pull: `anonymize.prepare` reads the
existing key, and students who submitted since then get the next free numbers.
- Never delete or rebuild the key table of an assignment that is being graded.
- A pull deletes nothing and overwrites nothing: a replaced file moves to `Earlier versions/`, the old key to
  `Key history/`, and a broken key stops the pull before any file is touched (details: `moodle/CLAUDE.md`).

## Grades

- Grades are written only through `grades.update_own` (each grader's own `Grades by <name>.csv`).
- A grade edit goes only through `grade_edit.edit_grade`, which updates every place in order and logs who, when,
  from, to and why. A new place to update is one more target, not a change to the function (`grading/CLAUDE.md`).

## Moodle safety

- There is **no Moodle API**. The user logs in themselves; Claude never types Moodle passwords.
- **Claude never touches Moodle (Ori, 2026-11-16).** A person downloads and uploads in their own browser; the code
  checks, numbers, prepares, verifies and records. `python -m moodle list` (which data folder, which assignment is
  which id), `ingest [--expected N]` (every ZIP of the assignment waiting in Downloads, a page of the grading table
  each, numbered once; `Pull report.txt`), `upload` (a batch of new or changed marked work in ZIPs of Moodle's size,
  the grades filled into a hand-downloaded worksheet by participant id, then `moodle/return_check.py` re-reads every
  ZIP from the disk and checks every file against the key, the marked file and the grade, or removes the batch;
  `Return check.txt`, `Upload steps.txt`), `record` after each ZIP a person uploaded. The skill
  `.claude/skills/moodle-manual` runs it, the guide for people is `docs/Protocol - manual pull and return.md` (a copy
  in the data folder). The Claude-in-Chrome paths (`send`, `send-grades`, the site's pull, the night pull) stay in the
  code and are not used (`.claude/rules/moodle-pull.md`, `.claude/rules/moodle-upload.md`).
- Never upload without the user's yes for that batch, never to a different assignment than the ZIPs were built for,
  and never change assignment settings. Grades go up only through Moodle's grading worksheet, confirmed only when
  Moodle's preview matches.
- **Before the first real upload:** do it once on a test assignment (ask the lecturer for one). Never try it for the
  first time on an assignment with real students.
- **BGU Moodle imports at once**: "יבוא קבצי משוב" imports with no confirmation list, so a dry run never clicks it;
  it stops after attaching the file, at cancel.

**Open questions (ask Ori and Matan; don't resolve alone):** "Moodle uploads are open" with the site's "העלה למודל"
(Matan, in `moodle-upload.md`) vs "Claude never touches Moodle" above; the pull "first takes an unconsumed ZIP" in
Downloads (`moodle-pull.md`) vs "a ZIP already waiting in Downloads is not taken" (Noa, same file); "Ori is the one
who pulls" vs "Anyone on the team may pull any assignment" (`moodle/CLAUDE.md`).

## Repo layout and modularity

Each folder has a README.md that explains it, with a `## ממשק` section (what goes in, what comes out, what it depends on).
**Modularity** (docs/Modularity.md, checked by `tests/test_modularity.py`): the parts are layered
`moodle` ← `activity_log` ← `copying` ← `grading` ← `stats` ← `report` ← `datastore` ← `dashboard`, and a part uses only parts
below it, and from them only what their `INTERFACE` (in `__init__.py`) declares. The **core** (`moodle/paths.py`,
`settings`, `shared_folder`, `atomic`, `schema`, `grades`, `claims`, `lock`, `claude_code`) uses nothing outside itself.
`grading` never imports `stats`, `datastore` or `moodle.moodle_table`: the dashboard connects them at start
(`web_server.connect_stores`). `python -m grading` doesn't, so after it `Grades for Moodle.csv` may be older than the
grades until the next upload rebuilds it; nothing reaches Moodle from a stale table (see `grading/README.md`).
A part's own tests (`tests/<part>/`) need nothing above it; tests of how parts fit together go in `tests/integration/`.
A part goes out to a skill with `python tools/extract_skill.py <part>` (from `<part>/skill/SKILL.md` and the code as it is):
`copying` → `copying-check`, `grading` → `exercise-grader` (one submission: `python -m grading prepare|rules|rubric|mark`).

One line per part; the details are in the file named after the arrow.
- `moodle/`: steps 1 and 3, Moodle ZIP → numbered submissions and marked work → ZIPs; `paths.py`, `settings.py` → `moodle/CLAUDE.md`
- `grading/`: step 2, grading with Claude (API or the logged-in Claude Code), review and grade edits → `grading/CLAUDE.md`
- `activity_log/`: the activity log: `record(folder, action, by, **details)` and `read(folder, action, **match)`.
  `<folder>/Activity log/<who>.jsonl`, one file per writer, lines only added. Grade edits write `grade_edit` / `grade_edit_failed`
- `copying/`: suspected copying between submissions, no Claude → `copying/CLAUDE.md`
- `stats/`: the statistics database, numbers only; Claude reads statistics only through it (skill `stats-db`) → `stats/CLAUDE.md`
- `report/`: the lecturers' PDF report on an assignment → `report/CLAUDE.md`
- `datastore/`: the integrity gate of the file "database" (doctor, ledger, replay) → `datastore/CLAUDE.md`
- `dashboard/`: the local server between the site and the shared folder (`start.bat`, `python -m dashboard serve`) → `dashboard/CLAUDE.md`
- `website/`: the site "בודק חכם" on Vercel, https://bodek-hacham.vercel.app → `website/CLAUDE.md`
- `onedrive/`: upload to the lecturer's OneDrive from the browser → `.claude/rules/shared-folder.md`
- `.claude/skills/rubric-builder/`, `rubric-to-grader-factory/`: the rubric (מחוון) and a grading skill per rubric → `.claude/rules/rubric-skills.md`
- `tools/`: for developers (`modules.py`, `extract_skill.py`) → `tools/CLAUDE.md`
- `tests/`: all tests: one folder per part (`tests/moodle/`, `tests/grading/`...), `tests/integration/` for how parts
  fit together, `tests/test_modularity.py` for the rules above. Run `python -m pytest` from the repo root; CI runs them on every PR
- `start.bat`, `start.sh`, `install-autostart.*`, `website/connect.*`, `pages-redirect/`: setup, autostart, the Mac → `.claude/rules/setup.md`

## Where the details live

- Pull: one puller, one key, the pull check, locks, conflicts → `moodle/CLAUDE.md`
- Moodle by Claude in Chrome (night pull, download in parts, `require_moodle`) → `.claude/rules/moodle-pull.md`
- Upload to Moodle by Claude (the flow, the grades worksheet, facts from the first runs) → `.claude/rules/moodle-upload.md`
- Splitting the grading (claims, pull and return owners, live reload, "סנכרון", merging grades) → `.claude/rules/team-split.md`
- The shared folder (YallaLinearit in Nadav Meir's OneDrive, the sync shortcut, `onedrive/sync.js`, archived grading) → `.claude/rules/shared-folder.md`
- What grading gets and must return, manual review, editing a grade, grading through Claude Code → `grading/CLAUDE.md`
- Ten slots per course and a new assignment's first pull; the public numbers board → `dashboard/CLAUDE.md`
- Setup of a computer, `start.bat`, autostart, self-update, the Mac → `.claude/rules/setup.md`, README.md

## Problems already solved (don't re-solve)

One line each; the fix is in the file named.
- OneDrive refused names with RTL marks, U+FFFD or emoji → `moodle/CLAUDE.md`
- Students name files anything → `moodle/CLAUDE.md`
- A name with words after the extension, or none, could not be graded → `moodle/CLAUDE.md`
- Re-running ingest failed on read-only folders → `moodle/CLAUDE.md`
- A pull failing halfway could empty the key or lose files → `moodle/CLAUDE.md`
- Empty folders never reached the web upload → `moodle/CLAUDE.md`
- After a cut pull the next pull asked Moodle for everyone → `.claude/rules/moodle-pull.md`
- Stopping the headless pull did not stop the download → `.claude/rules/moodle-pull.md`
- Chrome left "Unconfirmed *.crdownload" → `.claude/rules/moodle-pull.md`
- Moodle skips a feedback file identical to the submission → `.claude/rules/moodle-upload.md`
- `claude update` in `start.bat` hung → `.claude/rules/setup.md`
- The site ran old code; merges reached teammates only on restart → `.claude/rules/setup.md`
- A grading call hung for an hour → `grading/CLAUDE.md`
- A PDF with a broken object went to manual review → `grading/CLAUDE.md`

## Working in git

This repo is public. Every teammate has write access (orimes-source, ezraariel, noa-rodnizky, tikochin; Shazumi178 is
Nadav). Work on a branch and open a Pull Request; `main` changes only through reviewed PRs.
Run `python -m pytest` before pushing (CI runs it on every PR too). The first push from a new computer opens a GitHub
sign-in in the browser (Git Credential Manager); `gh auth login` once for PRs from the command line.
