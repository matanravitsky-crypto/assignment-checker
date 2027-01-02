# Assignment Checker: notes for Claude

University project (BGU) that grades student assignments with Claude:
pull submissions from Moodle → grade by rubric → TA approves → return grades and marked files to Moodle.
Courses are large (up to ~1,000 students per assignment). The team works in Hebrew.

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

**GitHub**: every teammate has write access (orimes-source, ezraariel, noa-rodnizky, tikochin, ratsonl is Liraz;
Shazumi178 is Nadav). Work on a branch and open a PR, and merge it yourself once CI passes: no one's approval is
needed, not Matan's and not Ori's (Matan, 2026-12-08; see "Working in git"). The first push from a new computer opens a GitHub sign-in in the browser
(Git Credential Manager); `gh auth login` once for PRs from the command line.

**Moodle uploads are open** (Matan, 2026-11-10; on hold from 2026-10-22 until then): the site's "העלה למודל" uploads
the marked files and, in the same run after the same yes, their grades (Matan, 2026-11-10 evening: "no reason for
another button; it should happen with the pull and the upload". It replaced the separate "העלה ציונים" button of
earlier that day). Every upload still needs a person's yes, and the first real run of the grades should be on a test
assignment (see "Uploading to Moodle with Claude").

## Repo layout

Each folder has a README.md that explains it, with a `## ממשק` section (what goes in, what comes out, what it depends on).
**Modularity** (docs/Modularity.md, checked by `tests/test_modularity.py`): the parts are layered
`moodle` ← `activity_log` ← `copying` ← `grading` ← `rubric` ← `stats` ← `report` ← `datastore` ← `dashboard`, and a part uses only parts
below it, and from them only what their `INTERFACE` (in `__init__.py`) declares. The **core** (`moodle/paths.py`,
`settings`, `shared_folder`, `atomic`, `schema`, `grades`, `claims`, `reviewed`, `course_settings`, `lock`, `claude_code`) uses nothing outside itself.
`grading` never imports `stats`, `datastore` or `moodle.moodle_table`: the dashboard connects them at start
(`web_server.connect_stores`). `python -m grading` doesn't, so after it `Grades for Moodle.csv` may be older than the
grades until the next upload rebuilds it; nothing reaches Moodle from a stale table (see `grading/README.md`).
A part's own tests (`tests/<part>/`) need nothing above it; tests of how parts fit together go in `tests/integration/`.
A part goes out to a skill with `python tools/extract_skill.py <part>` (from `<part>/skill/SKILL.md` and the code as it is):
`copying` → `copying-check`, `grading` → `exercise-grader` (one submission: `python -m grading prepare|rules|rubric|mark`).

| Path | What |
|---|---|
| `moodle/` | Steps 1 and 3: Moodle ZIP → numbered submissions (`ingest`), grades + marked files → ZIPs (`upload`), and the automatic upload to Moodle (`send`, `record`). `python -m moodle ingest|status|upload|send|record <id>`, `guide` |
| `moodle/paths.py` | Every folder and file name in the shared folder (constants). Everything else imports names from here |
| `moodle/new_folders.py` | The site's "הוספה" button (Ariel, 2026-12-21): opens a year (with A, B, C), a course (Hebrew and English name) and `Assignment N` folders in `<year>/<semester>/<course>/`, all names made in one place; assignments only grow, nothing is deleted. `open_years(root, first, last)` opens years ahead. Years and semesters: see "Years and semesters" below |
| `moodle/settings.py` | This computer's settings from `.env` (its docstring lists them: `ASSIGNMENT_CHECKER_ROOT`, `GRADER_NAME`, `GRADING_MODEL`, `MOODLE_MODEL`, `DOWNLOADS_DIR`...). Moved from `dashboard/` on 2026-11-12 with `shared_folder.py`; the old names are aliases |
| `grading/` | Step 2: grading with Claude. `python -m grading <id>` or the dashboard's "Grade" button. Through the API with `ANTHROPIC_API_KEY`, otherwise through the logged-in Claude Code (`grading/claude_cli.py`). Its README has the input/output contract, the rubric format and the `Grades.csv` columns |
| `rubric/` | The rubric engine of the new interface (Plan B). Builds, edits and delivers a rubric from the site, with the same roles as the `rubric-builder` skill, which it reads at run time (`skill.py`: roles, sections, scripts; a changed wording raises `SkillChanged`). `build.py` (Steps 1-4 with headless roles, a draft), `draft.py` (the draft in `פדגוגי/Working notes/Draft/`, its lock `Rubric run in progress.txt`, the OneDrive-conflict guard), `edit.py` (table editor, approve), `deliver.py` (the one delivery function, also `python -m rubric deliver`), `dilemmas.py` + `patches.py` (`Dilemmas.json`), `questions.py` (what Claude asks the team about the rubric, ten at a time; an unanswered question gets its first option when the person moves on), `remarks.py` + `rounds.py` (remarks, committee rounds), `importing.py` + `import_points.py` (an existing rubric: transcribed as it is, its questions, sections and points checked against the details, or written into details that have none at approve), `samples.py` (5 works graded by the draft, results only on this computer), `stale.py` (works graded by an older rubric, from `rubric_fp` in `Grading notes`), `calibration.py` (after 50 graded works), `taught.py` (a note on a note: why a note of the system is not good, a proposal for a rule), `learned.py` (proposals for the course's rules; a course manager accepts), `team_words.py` (what the team wrote about this assignment, `grading/guidance.py`, in every role's instructions), `work.py` (`~/.rubric-work/<moodle id>/`, student pages, never in OneDrive or git; deleted at approve and after 14 idle days). The draft is never read by grading until approve delivers it. `tests/integration/test_rubric_flow.py` runs the whole flow with a fake Claude. Its README has the interface |
| `activity_log/` | The activity log: `record(folder, action, by, **details)` and `read(folder, action, **match)`. `<folder>/Activity log/<who>.jsonl`, one file per writer, lines only added. Grade edits write `grade_edit` / `grade_edit_failed` |
| `stats/` | The statistics database: per assignment and per question, averages, distribution, common mistakes, review counts. Numbers only. Saved as a derived `Statistics/<year>/<semester>/<course>/Assignment N.json` in the data folder (recomputed when the grades or notes change, after every grading run and approval), shown in the site's "סטטיסטיקה" tab (`#/stats`, `GET /api/stats`), read from the CLI with `python -m stats show <id>` / `show --all --brief` / `rebuild` / `export --sqlite`. The skill `stats-db` explains it. Claude reads statistics only through it, never from `Grades by` or `Grading notes` by hand. Plan and phases: `docs/Statistics database plan.md` |
| `report/` | The lecturers' PDF report on an assignment (Ariel, 2026-11-27), from the site's "הפקת דוח" button (the stats tab's detail and the assignment page's stats card; `website/report.js`; `GET/POST /api/report`, `GET /api/report/file`): first an opening part "מה למדנו" (Ariel, 2026-12-03; `report/summary.py`: mistakes grouped into themes with no person, in % of students, chart, central problems with a lesson recommendation, less common, mean, median and the grade histogram at the top (no open-questions section: Ariel, 2026-12-03); the team edits a draft that is usable as it is, or asks Claude for a suggestion, `report/suggest.py`; saved in `Reports/Summary edits.json`), then the detailed report: page 1 (date and, when there is no opening part, counts, mean and median, histogram; the only place with counts of works; "not checked yet" and "waiting for manual review" only when some wait), a table of contents with page numbers and links to the question or section, per question a summary and per section (`סעיף`) the question, the lecturer's answer, the common mistakes (shown only at 2% of the works and two works or more; similar wordings in a section are one row, same opening before the first comma, colon or "כמו"). **No recommendations in the detailed part**: they are in the opening part. Built as HTML (KaTeX vendored in `report/assets`) and printed by Chrome or Edge already on the computer (`--headless --print-to-pdf`, no MiKTeX), so every teammate can make it; `pypdf` finds the pages for the contents. A **full** report is saved as the team's latest in the assignment's own folder, `<assignment>/Reports/Lecturers report.pdf` + `.json` (when, by whom, how many of how many works) and is **never built by itself** (until 2026-12-03 it appeared in the background when everything was checked): someone presses "הפקת דוח" after the draft; a partial report is never saved. The question text and the lecturer's solution come from the lecturer's tex sheets in `For bot/` (`report/tex.py`, `report/sources.py`), with `פדגוגי/Working notes/rubric.json` as the fallback; the dialog can print the full solution or only the boxed final answer. Its README has the details |
| `datastore/` | The integrity gate of the file "database" (DB_UPGRADE_PLAN.md, proposal B; `atomic` and `schema` moved to the core in `moodle/` on 2026-11-12, `datastore/atomic.py` and `schema.py` are aliases): `atomic` (atomic writes, O_EXCL lock files, a local process lock around read-modify-write), `schema` (what a valid grade row, notes file, details file and key table are; `reject` for new writes, `warn` for old rows), `doctor` (`python -m datastore check <id>` / `fix`, `GET /api/integrity`, the site's integrity banner): duplicates, marked PDF without a grade row, conflict copies of every kind, stuck locks, invalid files. Grades are written only through `grades.update_own`. `ledger` (proposal A): every grade change is an event in `activity_log` (`grade_set`, `grade_failed`, `grade_edit_intent`, `grade_edit`, `grade_edit_failed`, `grade_replayed`; deterministic `id`, per-writer `seq`); `projection` says what the grade should be (approval wins, then time, then id), `compare`/`replay` (`python -m datastore replay <id> [--yes]`, also inside `fix`) put a lost row back into the original writer's file, `history <id> <number>` lists a work's grade events (also `/api/grade-log` → `history`, shown on the review page). The dashboard connects `LedgerStore` at startup (`web_server.connect_stores`) so an edit writes "started" before the other targets |
| `copying/` | Suspected copying between submissions, no Claude and no tokens: `python -m copying <id>` only: the site's "העתקות" page was removed and a pull no longer starts it (Matan, 2026-11-10: "not needed"). Layer 0: the same file, or the same PDF document id / author / creation time. Layer 1: the same page (dHash for scans, rare shared 3-word sequences for typed pages). Writes `Copying check.json` (numbers and hashes only). Its README has the thresholds and what it can't catch |
| `.claude/skills/rubric-builder/` | "מחוון לדף X, תמשוך Y עבודות": the one rubric skill (the older `rubric` skill and its workflow were retired on 2026-10-29). A committee of agents builds the rubric from the full solution and all Y submissions, with `rubric.json` as the one source, and writes everything into `פדגוגי/`: `Solutions.md`, `Solution methods.md`, `Manual review rules.md`, and `Working notes/` (`rubric.json`, `findings.md`, the agents' reports). `scripts/make_pdf.py` renders from it both `פדגוגי/Rubric.md` (the grading bot's rubric; the bot deducts by רגיל) and `פדגוגי/Rubric.pdf` (people: steps and points, error tables with רגיל/מחמיר = רגיל + 1, alternative methods) in the course's fixed format. A council `Rubric.md` from the `rubric` skill is an input (its numbers) and is archived on delivery. Then a committee loop on the TA's remarks until approved. Needs MiKTeX once per computer (`setup/check.ps1`, `setup/install-windows.ps1 -NoPerl -NoUpdate`). Its README.md explains it to people. The site delivers the same way (`rubric.deliver.deliver`, also `python -m rubric deliver`; the skill delivers by its own Step 5): approve in the new interface writes `Rubric.md`, `Rubric.pdf`, `Solutions.md`, `Solution methods.md` and `הערות לבדיקה.md` to `פדגוגי/`, the working files to `Working notes/`, and publishes the assignment's grading skill (`assignment_skill.build`). |
| `.claude/skills/rubric-to-grader-factory/`, `tools/assignment_skill.py` | A grading skill per rubric (meeting of 2026-11-15; Ori 2026-11-26: "skeleton + rubric = the skill for rubric X"). Six layers, each with its files (`references/layers.md`, `layers.json`): the rubric and the assignment material (the rubric of X), then course rules, grading rules (`grade.SYSTEM`), the engine (code) and the procedure (`grading/skill/SKILL.md`) (the skeleton). Every remark of the person in the loop goes to exactly one layer and is logged as a regression case with it (`scripts/regress.py add --layer`). The **skeleton** is exercise-grader: `grading/skill/SKILL.md` (its rubric-specific places marked `<!-- rubric-slot: NAME -->`, filled from `assignment_skill.SLOTS`) and the grading engine (`extract_skill.build("grading")`). The **rubric package** `<course>/Grading skills/grade-<course>-<N>/` (course folder, never the assignment folder or the data folder's top, where the site would take it for an assignment or a course) is a frozen copy of exactly what grading reads (checked to give the same context and points) + `MANIFEST.json`. Each computer assembles skeleton + package into `~/.claude/skills` at start (`dashboard/skills.assignment_skills`), so a skeleton fix reaches every rubric's skill while a rubric changes only by `build`. **Standard rules of every new skill** (Ori, 2026-12-01: "מובנים ותמיד"; the pedagogical team's decisions of 29.11-1.12): `build` writes `grading_options` (`grading/options.py` `STANDARD`) into the details of a rubric dressed for the first time: every note whole in its place (no "ראו הערה בסעיף X"), manual review when the doubt in the points adds up to more than 5 (3 until the team's decision of 3.12; an unreadable part is 0, not a person), only a photo of a solution the student did not write counts as typed and is not graded (`typed_rule`), the technical note on the grade page, one long page not graded, no "מבחן", dark pages inverted. An assignment with no `grading_options` (0, 1, 3) is graded exactly as before, the same `SYSTEM` byte for byte; one that already has a published skill is never switched by a rebuild. The maker: `build --draft` (this computer only) → a calibration run (meta-evaluator `offline.py`) → an improvement round (R items to the rubric via rubric-builder, G items to the skeleton) → `build` publishes. `check <id>` / `list` find a package behind its rubric. The package also freezes the course's settings from the new interface (`assignment/Course settings.json`), and `check` reports it behind when they change. **A whole skill** (Calculus 1, assignment 7, 2026-12-29): it has marks of its own (half a ✓, "טוב מאוד") that the skeleton does not draw, so `assignment_skill.py whole <skill> <id>` puts it in the same folder as it is, and every start copies it, only when its files are exactly the ones `tools/whole_skills.json` names. The site's own "בדוק" does not use it: Calculus works are graded with the skill, in Claude Code. A new version = `whole` again + the new hash in that file, in a PR |
| `dashboard/` | Local server that connects the website to the shared folder: `python -m dashboard serve` (or `start.bat`) |
| `dashboard/actions.py` | Pull (Claude in Chrome downloads the ZIP when none waits in Downloads, then `moodle ingest`, with a lock and a key-conflict check), prepare return (`moodle upload`), upload to Moodle in the background (`moodle send`) with a readiness check, and the state the site shows (numbers only, no names) |
| `website/` | The dashboard site "בודק חכם" (static HTML/JS, Hebrew RTL). Published to Vercel (project `bodek-hacham`, root dir `website`, https://bodek-hacham.vercel.app) from `main` through Vercel's Git integration. No demo data: it shows only what `dashboard/` reads from the shared folder, and the Vercel page connects to the dashboard on the same PC at `http://127.0.0.1:8765` (CORS for that exact origin only, `SITE_ORIGINS` in `dashboard/web_server.py`) |
| `website/new/` | The new interface for every TA, built from Matan's approved prototype (README in Hebrew). Next to the current site, on the same folder, grades and sign-in: the current site's "לממשק החדש" button opens it (shown only when the local server answers `newSite` in `/api/health`), "האתר הנוכחי" goes back, and `NEW_IS_MAIN` in `website/app.js` decides which one opens first. **Read `website/new/README.md` first: it is the map** (which file, which logic and which server address belong to each screen, and how to add a button, a page or a call); `SCREENS.md` says what each screen does. ES modules in layers, each using only what is below it: `main.js` → `screens/` (a page each, never importing one another) → `parts/` → `core/` → `api.js` (the one place that talks to the server, `NA`) → `model/` (pure logic, `NM`). `tests/new_ui/modules_test.mjs` keeps the layers, one owner per button and small files. Uses the server's existing endpoints plus `/api/new/reviewed`, `/api/new/reviewed-sections`, `/api/new/marked` (the marked PDF's own pages, `dashboard/new_marked.py`), `/api/new/course-settings`, `/api/new/regrade`, `/api/new/details`, `/api/new/material` (`dashboard/new_api.py`; these two are the "פרטי המטלה" screen, `#details`) and `/api/new/rubric` (`dashboard/new_rubric.py`: the rubric screen's state, with the registry of background rubric jobs in `dashboard/new_jobs.py`, which the self-update waits for; `/api/new/rubric/note-why`, `/api/new/rubric/guidance`). Try it with no real data: `python -m tests.new_ui.serve --port 8766` (made-up folder, cannot reach Moodle, Chrome or Claude; never port 8765). Years and semesters as on the current site (year, semester, course and assignment pickers, `NM.settle`/`goToPeriod`); `/api/new/*` take the course id `<year>/<semester>/<course>` exactly as `/api/state` spells it, and course settings are per semester |
| `pages-redirect/` | The old address `matanravitsky-crypto.github.io/assignment-checker` (GitHub Pages) kept serving the demo site with fake data after the move to Vercel. It now only forwards to bodek-hacham.vercel.app (`.github/workflows/pages-redirect.yml`). Never publish the site there again |
| `tests/` | All tests: one folder per part (`tests/moodle/`, `tests/grading/`...), `tests/integration/` for how parts fit together, `tests/test_modularity.py` for the rules above. Run `python -m pytest` from the repo root; CI runs them on every PR |
| `tools/` | For developers: `modules.py` (who imports what, read from the code) and `extract_skill.py` (a part out to a skill; `copying` → `copying-check`, `grading` → `exercise-grader`). The dashboard also runs `extract_skill.install` at every start (`dashboard/skills.py`): every teammate's computer builds `exercise-grader` into `~/.claude/skills` from its own checkout, only when it is missing or behind, after copying a hand-made one (the old ZIP) to `~/.claude/skill-backups/`, and removes a skill it installed once its part is off `TEAM_SKILLS` (never one built or made by hand). `INSTALL_SKILLS=off` turns it off. Add, remove and test a skill: `docs/Modularity.md`; every `<part>/skill/` is built and run alone by `tests/integration/test_every_skill.py` |
| `install-autostart.bat`, `autostart.vbs` | Once per computer: a shortcut in the Windows Startup folder runs `autostart.vbs` at every sign-in, a watchdog that checks `/api/health` every minute and runs `start.bat background` hidden when the system is down (no browser, no pause; output to `%TEMP%odek-hacham.log`). The Vercel page talks to the local system directly (`BASE` = `http://127.0.0.1:8765/`, CORS for that origin only), so the address bar stays bodek-hacham.vercel.app (Matan, 2026-11-03). Chrome asks once per computer to allow it (Local Network Access, `loopback-network`; "prompt" on Matan's Chrome 156 on 2026-11-03). From 10-23 to 11-03 the page forwarded to `http://localhost:8765` instead (localStorage `ac:openLocal`, no longer read): teammates whose system was down at that moment (just booted, or the self-update restart) got Chrome's error page with no way back to the instructions. The not-connected page now reads the permission state (`localAccess`) and says which step is missing. Installed on Matan's PC on 2026-10-22 |
| `start.bat` | Double-click: updates from GitHub (`git pull --ff-only`, skipped with a message if it can't), runs `claude update` (an old Claude Code refuses the new models; stopped after `CLAUDE_UPDATE_WAIT_S`, default 120 seconds), sets up `.venv` once, installs `requirements.txt`, starts the dashboard. Teammate setup (folder shortcut, Python, 7-Zip, Git, `git clone`) is in `README.md` and on the site's not-connected page |
| `dashboard/public_status.py` | The public numbers board (Matan, 2026-11-03: "numbers only, for everyone"). The public site shows nothing of the shared folder by itself, so one computer, the one with `PUBLIC_STATUS_GIST=<gist id>` in its `.env` (Matan's PC: gist f1d11991473c2ece643fc479ed963117) and `gh` signed in, publishes a summary of numbers only to that gist (`gh api --method PATCH gists/<id>`): per course and assignment, how many were pulled, graded, wait for manual review, approved and returned, when, and who pulls. No submission numbers, grades, averages, comments, copying, files or anything about one student (`tests/dashboard/test_public_status.py` checks it). Checked every 2 minutes against `actions.changes`; published only when the numbers changed, and hourly anyway as a heartbeat. The site (`PUBLIC_STATUS_URL` in `website/app.js`, the gist's raw URL) shows it as "מצב העבודה" to anyone without a connected system, refreshed every minute, and says the numbers may be old after 3 hours without an update |
| `website/connect.ps1` | Teammate setup in one command, shown with a copy button on the site's not-connected page: `irm https://bodek-hacham.vercel.app/connect.ps1 \| iex`. Installs what is missing (Git, Python 3.12, 7-Zip with winget; Claude Code with Anthropic's installer, the same `INSTALL_COMMAND` the site's button runs), clones to `%USERPROFILE%\Bodek Hacham\assignment-checker` (a computer whose Startup shortcut already exists keeps that folder; a running server skips all of it), runs `install-autostart.bat quiet` (no `pause`), waits up to 8 minutes for `/api/health`, and opens the site, where Chrome asks once to allow it to reach the system on this computer. ASCII-only English output: Hebrew prints backwards in a PowerShell window. `website/vercel.json` serves it as UTF-8 text. It cannot add the OneDrive shortcut; it says so when `/api/health` has no root |
| `website/connect.sh`, `start.sh`, `install-autostart.sh` | **The Mac** (2026-11-19: until then everything above was Windows-only and nobody with a Mac could connect). `curl -fsSL https://bodek-hacham.vercel.app/connect.sh \| bash`, shown by the site to a Mac (`IS_MAC` in `website/app.js`). No password: Git from Apple's command line tools (it opens their installer and asks to run it again), Python 3.12 through uv when there is no 3.10+ (Apple's python3 is 3.9), 7-Zip 25.01 from 7-zip.org pinned by SHA-256 (`7zz`, in `~/.local/bin`; `ingest.seven_zip` finds `7zz`), Claude Code with Anthropic's `install.sh` (`actions.install_command`). Clones to `~/Bodek Hacham/assignment-checker` (`BODEK_BRANCH=<branch>` clones a branch, to try one before merging), and `install-autostart.sh` writes the LaunchAgent `com.bodek-hacham.server` (`start.sh background`, `KeepAlive`, log `~/Library/Logs/bodek-hacham.log`): launchd runs it again whenever it ends, so it is also the watchdog of the self-update (`updater.launch_agent_running`). `start.sh background` waits a minute and ends when the system already answers. `shared_folder` looks in `~/Library/CloudStorage/OneDrive*` (Mac OneDrive: `OneDrive-<org>`, `OneDrive-SharedLibraries-<org>`) and never opens `~/Library` or the media folders (macOS asks the person for leave). `.github/workflows/mac.yml` runs the tests and connect.sh for real on a macOS runner on every PR; when GitHub has no free Mac (12-07 to 12-09 six runs were cancelled after 15 minutes, "not acquired by Runner") `mac-retry.yml` runs those jobs again, never a job that ran and failed. **Not known yet:** whether OneDrive on a Mac can sync YallaLinearit at all. The team's post.bgu.ac.il accounts are guests in bgu365 (B2B Sync), Microsoft says the sync client has no sign-in UI for guests so an MFA policy blocks it, and the Windows workaround (WAM, "חיבור OneDrive BGU") has no Mac twin. Also unchecked: a pull from the site's server reading `~/Downloads` (macOS privacy may deny a background process) |

## Student data: never in the repo

This repo is **public**. Submissions, names, ID numbers (ת"ז), emails and grades never go into git.
`.gitignore` blocks `data/` and `*.zip` as a safety net, but student data lives outside the repo.
Folders and files have plain English names that say what they are (the README.txt files inside explain
them in Hebrew). The names are constants
in `moodle/paths.py`, so code never spells them out by hand:

```
Exercise Checking System/                  the data folder (the synced one, found by itself; else ASSIGNMENT_DATA, default ~/Exercise Checking System)
  README.txt
  Access/, Statistics/, from nadav/ ...     at the root, not courses (`paths.NOT_COURSES`): the permissions list, the statistics database
  2026-2027/                                an academic year (`YYYY-YYYY`, the second is the next one), always with A, B and C inside
    A/                                      a semester, the "period" (A = fall, B = spring, C = summer; `paths.SEMESTERS`)
      Linear Algebra/                       a folder per course IN THAT SEMESTER: the same course next semester is a new folder
                                            (the site's and the statistics' id of it is `2026-2027/A/Linear Algebra`, `paths.course_id`)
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
          Moodle count.json           how many submitted in Moodle and how many of them were not pulled yet, as the pull script
                                      read them there, and whom it already asked for (moodle/moodle_count.py)
          (older pulls left "Moodle download <date>.zip" here; new ones keep it on the puller's computer only)

Moodle originals/                          on the downloader's computer only (ASSIGNMENT_WORK)
  <year>/<semester>/<course>/<assignment>/   the extracted ZIP: one folder per student, "<full name>_<participant id>_assignsubmission_file"
  Backup - Moodle downloads/<year>/<semester>/<course>/<assignment>/   a download exactly as Moodle gave it ("Moodle download <date>.zip",
                           or a "Moodle download <date>/" folder of parts), only while its pull runs or after it failed:
                           a pull that ends well deletes its download (Ori, 2026-12-28; `ingest.drop_download`;
                           `KEEP_DOWNLOADS=on` in `.env` keeps them, as before). Never in OneDrive: names, and 2-3 GB a pull
```

The extracted ZIP never goes to OneDrive: students' file names break its sync (see below). It can be rebuilt
from the ZIP. Commands take the assignment's Moodle id; `paths.find_assignment` finds its folder through
`Assignment details.json`. A new assignment needs its folder names once, in English:
`python -m moodle ingest <id> --course "2026-2027/A/Linear Algebra" --name "Assignment 1 - Vectors"` (`--course` is
`<year>/<semester>/<course>`)
(its Hebrew title comes from the ZIP's file name).

**Years and semesters** (Ariel, 2026-12-21; the data folder moved to `2026-2027/A` that day, by hand, checked file by
file against a backup). The site has two pickers, year and semester (years oldest first, the semester picker always
lists A/B/C) and opens on the assignment of the LAST PULL, skipping trial courses (`TRIAL_COURSES` in `website/app.js` and
`website/new/model/courses.js`: "Shira and Matan"); a course or assignment missing in the chosen period shows
"יש לבחור…". No settings file and no "active semester". There is **no compatibility with the old layout**: a data
folder with `<course>/<assignment>` at its root shows nothing (`paths.assignment_dirs` looks only in
`<year>/<semester>`), so a data folder that is a separate copy, not the synced one, is empty to it (see below). The
button "הוספה" (admin-only when permissions are on; `moodle/new_folders.py`) opens a year (a new year gets A, B and C by
itself), a course (an existing name fills in its other language; a new one takes a Hebrew and an English name) and
1-15 assignments, numbered from 0 or 1; assignments only grow, nothing is deleted. Assignment folders are exactly
`Assignment N`. `new_folders.open_years` opens years ahead (on 2026-12-21 it opened 2025-2026 to 2030-2031).
**The site's word for a rubric is "מכוון"** (Matan, 2026-12-30), never "מחוון"; the lecturer's own key is always "מכוון
המרצה" there, so the two don't mix. The instructions Claude grades by, file names (`מחוון.md`), the headings code reads and
the texts kept in grade files (`grading.NO_ROW`) keep "מחוון": changing them would change how works are graded.
Permissions (`moodle/access.py`) are per course NAME ("Linear Algebra"), valid in every semester
(`paths.course_name`); everything else names a course by its id, `2026-2027/A/Linear Algebra` (`paths.course_id`).

**How a computer gets the new layout.** Nobody moves folders by hand and there is no migration script. Everyone works in
the synced OneDrive folder (pulls and returns to Moodle are manual, but they read and write there), and OneDrive already
brought the move of 2026-12-21 to every computer; the server shows it after it updates from `main` (the site's "סנכרון"
only refreshes the view). The data folders were moved once by hand on that day, and checked file by file against a
backup. The 6 grading skill packages' `MANIFEST.json` (`assignment`) start with the new path
(`2026-2027/A/Linear Algebra/Assignment 3`); `python -m tools.assignment_skill list` says if they are right. A computer
whose data folder is NOT the synced one (a separate copy) would not see the old assignments and would number a new pull
from 0001: don't pull into such a copy.

**Courses and their assignments.** The site shows every course folder of every semester (Linear Algebra and Discrete
Mathematics, even before it has an assignment; before 2026-12-21 each had a fixed ten slots, `folder_view.SLOTS`, now gone). A folder
named `Assignment N` or `Assignment N - <words>` fills slot N; one that has no Moodle id yet is an empty one (`"empty": true`
in `/api/state`, no Moodle id). Its first pull takes the Moodle link or id from a field on the pull page
(`POST /api/pull` with `moodleId`): `actions.new_assignment` fills in `<year>/<semester>/<course>/Assignment N/` with its details
(id, course, name), refuses an id that another assignment already has, and the Hebrew title is filled from the ZIP's
name. The id is saved even if the download then fails, so the next pull doesn't ask again.

The **key** that links a number back to a student is the Moodle *participant id* in the folder name
(not the ת"ז). It lives only in the key table. A student keeps their number on every later download:
`anonymize.prepare` reads the existing key, and students who submitted since then get the next free numbers.
Never delete or rebuild the key table of an assignment that is being graded.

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
- **A practice assignment** (Matan, 2026-12-30; the course "Shira and Matan"): its works come from a real assignment that
  already has a folder of its own. Its `Assignment details.json` has `"practice_of": "<the real Moodle id>"`
  (`paths.PRACTICE_OF`) and a made-up `id`, `99` + that number, so the rule above stays whole. The script opens the real
  assignment's page and the works land in the practice folder with its own key; the real folder is not touched. Nothing
  goes back: the site refuses files and grades (`actions._not_practice`), and Moodle has no assignment with the made-up
  id. No night pull and no team skill are made from it.

Then:
- Team: grade from `1 - Submissions to grade`, write `Grades by <name>.csv` and `2 - Graded with comments` next to it
  (the dashboard's "Grade" button or `python -m grading <id>`). See "Splitting the grading" below.
- Whoever returns: `python -m moodle upload <id>` (or "Prepare return" in the dashboard) → upload to Moodle (below).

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

## The shared folder (lecturer's OneDrive)

`YallaLinearit/Exercise Checking System/` in the lecturer's (Nadav Meir) OneDrive (5 TB) mirrors Ori's
`~/Exercise Checking System`, with a folder per academic year and semester (`2026-2027/A/`) and in it a folder per course (Linear Algebra, Discrete Mathematics):
https://bgu365-my.sharepoint.com/personal/mein_bgu_ac_il/_layouts/15/onedrive.aspx?id=%2Fpersonal%2Fmein%5Fbgu%5Fac%5Fil%2FDocuments%2FYallaLinearit%2FExercise%20Checking%20System
Next to it, `YallaLinearit/Course Material (tex)/exercises and solutions/` has the linear algebra questions and solutions as .tex.

Each teammate **syncs** the folder on their own computer through "Add shortcut to My files" on the shared folder (the
older note that the button fails is out of date); OneDrive names it `<owner> - YallaLinearit`, e.g. on Matan's PC
`C:\Users\PC\BGU\נדב מאיר - YallaLinearit`. The dashboard and the `moodle`/`grading`/`copying` commands find the synced
folder by themselves (`moodle/shared_folder.py`). To point at another path, set `ASSIGNMENT_CHECKER_ROOT` (both; also
in `.env`) to the synced path of `Exercise Checking System`, or `ASSIGNMENT_DATA` (the commands only; it wins), and check
with `python -m moodle status <id>`.
- A teammate without the shortcut can still open the link above (the lecturer shares it) and view or download what
  they need, e.g. `2026-2027/A/Linear Algebra/Assignment 0 - Sets and Complex Numbers/1 - Submissions to grade/0023.pdf`.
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

When working with this data:
- Grade from `1 - Submissions to grade` only. Don't open the extracted originals or print names, ת"ז or emails into chat, commits or logs.
- The key table sits in the shared folder, so everyone with access to it can link numbers to students. Don't open it while grading.
- Some students write their name or ת"ז inside the PDF or its filename; the team accepted that. Don't copy it anywhere.
- Match grades to students **by number, never by row order**: one shifted row would give 1,000 students the wrong grade.

## Moodle (moodle.bgu.ac.il)

There is **no Moodle API**. Claude in Chrome works in the user's own logged-in Chrome.
- The user logs in themselves. Claude never types Moodle passwords.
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
  the parts wait in `Moodle download <date>/` under `Backup - Moodle downloads` on the puller's computer and are deleted
  when the pull ends well (kept with `KEEP_DOWNLOADS=on`), and the pull is
  logged in the assignment's `Pull log.csv`. Run for real on 3438636 on 2026-10-23: 566 students in 15 parts, every
  earlier number kept. The download shares the "one Chrome job at a time" guard with the connection check and the upload.
- **How many Moodle has** (`moodle/moodle_count.py`, `console_count.js`; the new interface's pull page, 2026-12-31). The numbers
  come only from the script a person pastes: it reads the whole grading table, tells the site's tab (postMessage, one paste) how
  many submitted and how many wait, and downloads after the person chose there how many. Every script pull also leaves them in its
  list. A pull with `rest` (`POST /api/pull`, or that script) skips whom an earlier pull asked for and who did not submit
  since (`__HAVE__`), so 25 and then 25 more are 50 works; the current site's pull does not send `rest` and is as it was.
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

## Uploading to Moodle with Claude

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
- **That sign-in ends 30 days after it was made**, however much it is used, on every computer (code.claude.com/docs,
  Authentication). From 10 days before, `GET /api/health` has `claudeEnds` (the day) and "Claude" in the side menu of both
  sites says "לחדש עד 26.1"; signed out, it says "לחיצה מחברת". One click there opens Claude's page, the person presses
  Authorize, and it holds for 30 more days. A person may instead put a year-long key of their own
  (`claude setup-token`) in their own `.env` as `CLAUDE_CODE_OAUTH_TOKEN`: the grading then works also when the sign-in
  ended, and the site stops reminding them to renew. Claude in Chrome refuses that key, so its runs never see it (`claude_code.login_env`). The site never asks for
  that key, shows it or saves it: Anthropic's terms forbid an app to collect or store people's Claude sign-ins.
- **The run's folder.** Each upload run starts in a fresh temp folder outside OneDrive (`tempfile.mkdtemp`) that holds
  only a copy of the ZIP, checked against the batch's sha256. That folder is the run's working folder and its only
  `--add-dir`, and it is deleted afterwards. The run never starts in the shared upload folder: anyone on the team
  can write there, and with `--setting-sources project` a `.claude/settings.json` (hooks) or `CLAUDE.md` there would
  be loaded.
- **Resolved (read permission):** the first fully automatic test had `file_upload` refused because `--tools ""` left
  the run no file-read permission. The upload run now has `--tools "Read"` only (no Bash, Edit or Write), scoped to its
  temp folder with the single ZIP. The user approved this on 2026-10-22. The connection check keeps `--tools ""`.

**Before the first real upload:** do it once on a test assignment (ask the lecturer for one). Never try it for the
first time on an assignment with real students.

**Claude never touches Moodle (Ori, 2026-11-16).** A person downloads and uploads in their own browser; the code checks,
numbers, prepares, verifies and records. `python -m moodle list` (which data folder, which assignment is which id),
`script` (Ori, 2026-12-18: the pull script, `download_parts.js` inside `console_watch.js`, on the clipboard; the person pastes it into the Console of the grading page, F12, and it downloads in parts with their own session; `moodle/console_script.py`; the site's "משוך" does the same with two clicks: `POST /api/pull` `{script: true}` gives the script and the page, the button copies it and opens Moodle's grading page, and `{byScript: true}` waits for the parts in Downloads and takes them, `actions._list_from_script`, with no Claude and no Chrome check; a server without `pullByScript` in `/api/health` still pulls the old way), `ingest [--expected N]` (every ZIP of the assignment waiting in Downloads, a page of the grading table each, numbered
once; `Pull report.txt`), `upload` (a batch of new or changed marked work in ZIPs of Moodle's size, the grades filled
into a hand-downloaded worksheet by participant id, then `moodle/return_check.py` re-reads every ZIP from the disk and
checks every file against the key, the marked file and the grade, or removes the batch; `Return check.txt`,
`Upload steps.txt`), `grades` (Moodle's worksheet a person downloaded, filled on its own without touching the ZIPs, in
the one format BGU Moodle read, checked again, written to Downloads because it has names; Moodle's form needs "update grades
even if more recent" ticked, since Hebrew Moodle cannot read its own dates; `--done` deletes the sheets; LA5, 2026-12-13),
`record` after each ZIP a person uploaded. **The site's "העלה למודל" uploads by a pasted script too** (Ori, 2026-12-21;
`moodle/console_upload.js`, `dashboard/script_upload.py`): prepare (`{byScript: true}`: ZIPs of 50 MB, no grades), the
person's yes, then `POST /api/upload/start` `{byScript: true}` gives the script and waits; the person pastes it into
the Console of the grading page. The script asks the system on this computer (`/api/upload/script/next|zip|result`,
CORS for Moodle's origin only, every call with the run's token) for each ZIP, checks its sha256, puts it into Moodle's
feedback-ZIP form with the person's own session and reports the numbers in Moodle's answer; `run_batch` checks and logs
as with any driver (`ScriptDriver`). A ZIP is given out once; a form it does not know, or a confirm step, uploads
nothing; an answer it cannot read is a "mismatch" for a person. `{dryRun: true}` ("בדיקה יבשה") attaches the first ZIP
and imports nothing. **The grades follow the files through the same script** (Ori, 2026-12-21, the same evening;
`ScriptDriver` is also the `GradesDriver`): the script fetches Moodle's fresh worksheet and hands it to this computer
(`POST /api/upload/script/worksheet`, kept only in the run's temp folder, never Downloads or the shared folder),
Python fills it by participant id, the script puts it into Moodle's form with "ignoremodified" ticked (Hebrew dates),
counts the grade lines of the confirmation page (told from feedback lines by Moodle's own `gradeupdate` /
`feedbackupdate` strings, `core_get_strings`, so no wording is assumed) and confirms only when they equal Python's
count; otherwise it does not confirm and no grade changes. When only grades wait, `POST /api/grades/start`
`{byScript: true}` gives the script the same way. A server without `uploadByScript` in `/api/health` still uploads the old way.
**What the first real run showed** (LA Assignment 6, 3493911, 2026-12-21, 1000 works in 31 ZIPs of ~37 MB, about a
minute a ZIP; don't re-solve):
- **Moodle's page may not connect to this computer.** BGU Moodle sends `Content-Security-Policy: connect-src 'self'
  https: ...`, so `fetch("http://127.0.0.1:...")` from its page is refused. The script asks through a tab of the
  site instead (`postMessage`): `window.opener` when the site's button opened Moodle, otherwise a click on the
  script's bar opens the site (`http://127.0.0.1:<port>/#/return`) and uses that tab. The site (`website/app.js`,
  the `message` listener) answers only Moodle's origin (`moodleOrigin` in `/api/health`) and only
  `next|zip|result|worksheet`; the server still checks the run's token. Both tabs stay open until the bar is green.
- **BGU Moodle does list the files before importing** when the form is posted: a second form with `confirm` and one
  `<li>` per file it will import (the older note "imports at once, no confirmation list" was what Claude in Chrome
  saw). The script counts that list and confirms it; a list longer than the ZIP, or empty, is never confirmed.
- **Moodle lists fewer files than the ZIP holds in some ZIPs** (31 of 32 in part 10; ~1.5% in LA1): a student who
  left the assignment, or a file Moodle already has. Ori, 2026-12-21: confirm such a ZIP too, log the whole ZIP and
  say at the end how many Moodle left out and in which ZIPs (`ScriptDriver.left_out`); who they are shows in the
  grades step (numbers not found in Moodle's worksheet).
- **Never prepare a batch again while an upload waits for its script**: a prepare that was already running when the
  upload started deleted the batch folder under it, and the script got 404 for its first ZIP.
- The form's fields were the standard ones (`feedbackzip`, the file picker's `M.form_filepicker.init`), and the
  draft upload through `repository_ajax.php?action=upload` worked as written.
- The clipboard is easy to lose: the CLI path also saves the script to Downloads.
- **The grades' confirmation page**: its lines were not recognized by the strings `core_get_strings` gave by default
  (1000 lines, none counted). Asking the strings also in the page's language, `he` and `en` fixed it: 1000 of 1000,
  confirmed, and Moodle's fresh worksheet then showed every grade.
- **The check against Moodle after the upload** (Ori, 2026-12-21: "I verify nothing; nobody may get what is not
  theirs"): `moodle/moodle_verify.py`, the script's "verify" job, last in every script upload and alone by
  `POST /api/upload/verify/start`. The script reads Moodle back (reads only): a fresh worksheet, and per row of the
  grading table the SHA-256 of the feedback files and of the submission files; Python compares by number and
  participant id (rows are tied to the worksheet by email, in memory only). `Upload verification.json` / `.txt`
  (numbers only). The bar is green only when everything was read and matches. LA6: 1000 students, ~2,000 files read
  in 6 minutes; 1000/1000 grades, 997/1000 feedback files (3 Moodle left out, named by number), 999/1000 submissions
  the same bytes as in Moodle (1 changed since the pull), 0 with another student.
- **The grading table shows what the person's filter lets through**: with "requires grading" on, the table had 1000
  rows before the grades and 8 after them, so the first two checks read 8 students. The check says "N of M" (M = the
  worksheet's participants) and is not a pass then; the person clears the filter and runs the check again.
- **The count of Moodle's confirmation list is not the last word**: part 10 listed 31 of 32 and all 32 were in
  Moodle afterwards, while the 3 files that were missing afterwards went up in parts 13 and 16. Only the read-back
  check tells.
**The upload window, and what the Calculus 1 Assignment 7 upload taught** (3504546, 1,054 works and grades,
2027-01-01; don't re-solve). `website/upload-window.js` is the one window of both interfaces: one click prepares in
the background (`POST /api/upload/prepare/start`, `GET /api/upload/preparing`: percent and seconds left), one button
copies the script and opens Moodle, and then a bar with the time left. Its state is all on the server, so a refresh, a
second click and another tab lose and start nothing (`uploadWindow` in `/api/health`).
- **Only changed works are packed again** and a file is hashed only when its size or time changed: packing 1,054
  works took over 3 minutes and looked stuck; 597 took 25 seconds.
- **A lost answer does not stop an upload.** On a busy computer the answer that handed over ZIP 15 never reached the
  script, and both sides waited for good. The script now has an id, and the same script gets the same ZIP again as
  long as it never came for the file. Run no tests or other heavy work on a computer that is uploading.
- **A file Moodle dropped goes up again in the same paste, also when another work does not match**
  (`actions._missing_again`): 14 waited for a second paste because one other file looked different. Only a file that
  sits with another student stops it. The later checks of the run skip the submissions (half the time).
- **The check reads from Moodle, never from Chrome's cache** (`cache: "no-store"`). A damaged cached copy of 0209 was
  reported as a corrupted file in Moodle, and Moodle's file was fine. Read fresh before saying a file is bad.
- **Zeros nobody approved are named in the window before the yes** (`zeros` of `prepare_send`): 1013 was real work
  and was about to get 0 with no person having looked.
- **One person, two names.** A task taken as "אורי" locked out "אורי (אוניברסיטה)" (`claims.same_person`).
The skill `.claude/skills/moodle-manual` runs it, the
guide for people is `docs/Protocol - manual pull and return.md` (a copy in the data folder). The Claude-in-Chrome
paths below (`send`, `send-grades`, the site's pull, the night pull) stay in the code and are not used.

**Real Moodle only (Noa's decision, 2026-10-26).** There is no demo or simulated mode: no fake data folder, no
simulated driver, no `MOODLE_DRIVER=simulate` / `MOODLE_READY=simulate`, no `send --simulate`. Every pull and every upload
first runs `actions.require_moodle`: the Claude extension in Chrome must be connected and Chrome logged in to Moodle (a
passing check from the last 30 minutes counts, otherwise a short Claude check runs now, opening a closed Chrome first).
If not, nothing is pulled or uploaded and the site says what to fix. A pull always downloads fresh from Moodle: a ZIP
already waiting in Downloads is not taken. Fakes live only in `tests/` (`tests/fakes.py`, the dashboard tests' conftest).

Never upload without the user's yes for that batch, never to a different assignment than the ZIPs were built for,
and never change assignment settings. Grades go up with the files, after the same yes, through Moodle's grading
worksheet, confirmed only when Moodle's preview matches (step 5 above); that needs "Offline grading worksheet" on in the assignment.

## Problems already solved (don't re-solve)

| Problem | Fix |
|---|---|
| OneDrive refused to sync files whose names had invisible RTL marks (U+200E/2068/2069), a broken char (U+FFFD) or emoji, which phones add | Extracted originals stay in the local work folder; the shared folder only has clean names. `status` checks it |
| Students name files anything ("Untitled (7).pdf", their own name, ...) | Ignore filenames. Only the folder's participant id matters |
| A name with words after the extension ("x.pdf דיסקרטית מתוקן") or none at all became "0044.pdf דיסקרטית מתוקן" / "0474", which grading can't open as a PDF (2026-11-03) | `anonymize.extension`: a real extension stays; otherwise the file's first bytes decide (PDF, JPEG, PNG). The next pull of such a student writes `0044.pdf` and moves the old name to `Earlier versions` |
| `claude update` in `start.bat` hung for over 5 minutes (2026-11-03): nothing after it ran, so the site and the night pull stayed down until someone killed it | `start.bat` runs the update through PowerShell and stops it (with its children) after `CLAUDE_UPDATE_WAIT_S` seconds (default 120), says so, and starts the version already on the computer |
| A test through the site ran old code (2026-11-02: the server was 69 commits behind `main`), and every merge reached a teammate only when their computer restarted | `dashboard/updater.py` (2026-11-03): the server asks GitHub every `UPDATE_CHECK_MINUTES` (default 60; first check 10 minutes after it starts). When `main` moved forward, the checkout is on `main` with no edits to tracked files, nothing runs (`actions.running_jobs`, no night pull in `scheduler.in_night_window`) and it serves port 8765 under `dashboard/keeper.py`, it moves to it (how: the next row). `AUTO_UPDATE=off` in `.env` turns it off. A server from before this change still needs one restart. A checkout pulled by hand while its server ran also restarts it (the running version, not only the files, is compared with `main`; until 2026-11-10 such a server stayed on old code) Before a real test now: wait for it, or stop the server's python process (the watchdog brings it back within a minute) |
| Every update cut the site for about two minutes and signed everyone out of Google, a few times a day (Matan, 2026-12-31: "אין חיבור למערכת"): the server stopped first, and only then the watchdog's next minute, `git pull`, `claude update`, pip and the full read of the folder by the new code | Everything slow happens while the old server still works (`updater.prepare`): `claude update`, then the new commit runs from a temp folder (`git archive`, `python -m dashboard rehearse`), which proves it starts and reads the whole folder into the view cache. A version that does not start is not taken (`Self update.json`), so a broken `main` no longer takes the team down. Then `git merge --ff-only` to that very commit, the sessions are handed over (`auth.Sessions.hand_over`, hashes only, a local file deleted when read), the server ends with `keeper.RESTART` and `keeper.py`, its small parent process, starts it again: 4 seconds, measured. pip runs there only when `requirements.txt` changed. The new interface keeps an open page as it is meanwhile and says "אין חיבור" only after a minute (`website/new/model/connection.js`). **Whatever `serve` keeps only in memory and people would miss goes into that handover** |
| After a pull cut to N students ("כמה?"), the next pull (also the night pulls) asked Moodle for everyone (2026-11-03) | By design: `_since` counts only complete pulls. Release the pull task after a cut pull unless the rest is wanted |
| Stopping the headless `claude -p --chrome` of a pull did not stop the download | `download_parts.js` keeps running in its Moodle tab and parts keep landing in Downloads until the tab is closed. Close it, and move those parts aside before the next pull |
| Chrome left the ZIP as "Unconfirmed *.crdownload" | Chrome was asking where to save. Turn off "Ask where to save each file" in Chrome settings |
| Re-running ingest failed deleting folders 7-Zip extracted as read-only | `ingest.remove_tree` clears read-only and retries |
| A pull that failed halfway could leave an empty key (the next pull renumbered everyone) or lose the files of students not in the next download; two pulls in one minute overwrote the kept download | `anonymize.prepare` updates "1 - Submissions to grade" in place, only what changed, each file and the key via `.tmp` + `os.replace`; `check_key` refuses to pull (before Chrome opens) when the key is empty or broken but submissions exist; kept downloads are named to the second, with " (2)" when taken. `tests/moodle/test_repeated_pulls.py` pulls 8 times in a row with changing submissions |
| A grading call hung for an hour although its limit is 15 minutes (2026-11-18): `subprocess.run` kills only `claude` itself and on Windows then waits with no limit for its output to close, so a process it started (or a run that does not die) stopped the whole grading run | `grading/claude_cli.run_bounded`: when the time is up it kills the run with everything it started (`taskkill /T /F`, a process group elsewhere), waits at most `KILL_WAIT_S` (30 s) more, then fails that work with "לא סיים תוך 15 דקות" and goes on |
| A submission PDF that opens but holds a broken object failed with "אין בהגשה קובץ שאפשר לבדוק" and went to the manual queue (LA1 0562, 2026-11-29: an iPhone markup stamp with `/AP <</N 0 0 R>>`; `insert_pdf` raised "source object number out of range") | `grade._insert_repaired`: when the copy fails, the PDF is saved again with its broken objects dropped (`tobytes(garbage=4, clean=True)`) and copied from that; a file that isn't a PDF at all is still skipped |
| The assignment skills (`grade-linear-N`) were never installed on a computer that only syncs OneDrive (found 2026-12-10): at its start the server found the synced folder for the site but left `ASSIGNMENT_DATA` unset until the first pull, so its background jobs read the default `~/Exercise Checking System`, found no package and said nothing. The same mistake as the commands' before 2026-11-03 | `web_server.serve` sets `ASSIGNMENT_DATA` to the folder it found before it starts anything, and `skills.assignment_skills` looks for the shared folder itself and reports when there is none. `tests/integration/test_cli_finds_shared_folder.py` starts the server as such a computer and checks that every job it starts sees the synced folder: **a new job started by `serve` goes into that test**. Never read `paths.data_dir()` in code that can run before a pull without one of these |
| The manual review screen took 30-50 seconds after every "אשר" and every page of a work loaded again each time (2026-12-15). Measured: `/api/state` was 44 MB and 53,000 questions to OneDrive about one file each (23 of 40 s), and the site waited for it, then for `/api/stats` (35 s) and `/api/integrity` (32 s); every `/api/page` listed the submissions folder, opened the PDF and drew the page, with `no-store` | `POST /api/review` answers with the work's row (`actions.sub_view`) and the site replaces only it and moves on. A drawn page is kept as JPEG in the local work folder (`paths.PAGE_CACHE`, never OneDrive; `page_info` gives `v`, a page asked with it may be kept by the browser; the rest of the work is drawn in the background, `_warm`), and the site warms the next 3 works and the previous one (`warmAround`). `state` reads each folder once (`dir_stats`), rebuilds only an assignment whose folders changed (`_view_sig`, `VIEW_TTL_S`; "סנכרון" forgets all) and with `?have=` sends only those; stats and integrity are remembered the same way (`_memo`) and the page does not wait for them. An unchanged reload: 1.4 s and 8 KB |
| After an update the site stayed on "מתחבר למערכת במחשב הזה" for minutes (Noa, 2026-12-29): new code makes the views kept on disk stale, and the full read (11,700 files opened, most of the time spent waiting for OneDrive) began only when someone opened the site | `actions.warm_state_soon` reads the folder when the server starts, and a page that opens meanwhile waits for that read (`_state_lock`: a refresh never starts another); `_read_ahead` reads the notes and hashes of an assignment 8 files at once; the new interface says it is reading the folder and that there is no need to refresh (`S.reading`) |
| Moodle skips a feedback file identical in name/content to the submission | Feedback files are named `feedback.pdf` inside each student's folder |
| Folders the web upload never saw (empty ones) | `guide` puts a `README.txt` in "2 - Graded with comments" and "3 - Ready to upload to Moodle" so they exist from day one |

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

**The team's own words about one assignment** (Matan, 2026-12-30): "במילים שלך" on the rubric page of the new interface, free text and how flexible to be
with the points. Saved in the details as `guidance`, it goes to the committee that builds the rubric, first in every grading request (it wins over the
rubric and the course settings, never changes a section's points) and into the assignment's skill, which a save builds again. Nothing written = graded
exactly as before.

**Manual review: only what really needs a person** (Ori, 2026-11-29). The site's "בדיקה ידנית" queue (`#/review`) gets
a work with a part that cannot be read even after zooming (`needs_review`, `review_kind` "unreadable", `review_reason`
saying which part, page and line), a work with files that were not graded, and a work whose grading failed. Every doubt in
the points, however big, and points above the rubric (cut to it) are decided by the rubric and the decision order
(`grade.parse_answer` drops any other request). There a TA picks ready-made
comments (the rubric's `deductions`, the assignment's common mistakes, Claude's own), the points follow, and "approve" calls
`grading.save_review`: it writes `approved = "<user> (<PC>) <time>"` in `Grades.csv` and redraws the marked PDF's summary page.

**Editing a grade** ("ערוך ציון", Matan 2026-11-07): the same page, with an optional "סיבה לשינוי" (required until
2026-12-16; Ori: "אל תעשה חובה"), logged when written. A mark's note can be rewritten or deleted there (`marks` with `text` / `remove`), and in an assignment whose Moodle grade
is by submission the reviewer sets what was handed in (`submitted`; all off = 0, "הגשה לא תקינה"), since the points do not change that grade (Noa, 2026-12-20). Next to every page of the work, on its right, each mark's note
(section, points, why) at the mark's height, so the mistakes are found by scrolling down. Every save goes through one function,
`grading/grade_edit.edit_grade`, which updates each place in `TARGETS` in order (the event ledger, the marked PDF's summary
page, `Grading notes`, the editor's `Grades by <name>.csv` as an approved row, which wins the merge and is what goes to
Moodle, and last the statistics database in the Drive, `Statistics/`) and logs who, when, from, to and why to `activity_log/` (`<assignment>/Activity log/<who>.jsonl`, one file per
writer; any other action may write there too). A new place to update is one more target, not a change to the function.
The database is connected (2026-11-10): `DatabaseTarget` gets `datastore/ledger.LedgerStore` at dashboard start, and
`StatsTarget` rebuilds `Statistics/<year>/<semester>/<course>/Assignment N.json`. A target with `optional = True` (the statistics: derived,
rebuilt by the next reader) does not stop an edit when it fails; it is logged as `not_updated`.

**A course with no grade at all** (Calculus 1 and Discrete Mathematics; Noa, 2026-12-28): the course setting "רק הערות, בלי ציון"
(mode `none`; `feedbackOnly` in `/api/state`). No screen, report or log shows a grade, an average or points; each section is ✓, ✓✗
or ✗ (`noGrade` in `website/app.js`, `website/new/model/levels.js`). Its rubric needs no points, only comments and the list of
questions; the 10 / 5 / 0 behind the sign are internal (`course_rules.LEVELS`). A new screen or number must check `noGrade` first.
**Moodle still gets 100 or 0 in Calculus 1, assignment 7** (Noa, 2026-12-31; its rubric, part ג): `grades.hand_in_grade` decides it, both for the line on
the work's first page and for Moodle, so they are always the same number. A 0 goes up only after a person approved the work. Assignments: `grades.HAND_IN`, the ids of `calculus_rules.SHEETS`.
**No grade is computed there** (Noa, 2026-12-29): the `grade` column holds `schema.NO_GRADE` ("ללא ציון", not a number: the work is checked).
Its notes (Noa, 2026-12-29): `course_rules.COMMENTS_ONLY` goes after `SYSTEM`, and the answer has `right_lines`: ✗ by a wrong line, ✓ by the right
answer of the same part. Calculus notation in notes is drawn in every course by `grading/mathbox.py`; an equality is never cut between lines, and a note
stays on the page while it has room. In assignment 7 of Calculus 1 (Noa, 2026-12-30; `grading/calculus.py`) every page is as wide as A4, a note stands
on the page when there is clean paper near its box (with a number where boxes stand close together), and in a margin where it is too crowded.

`python -m moodle upload` takes it from there.

## Working in git

Work on a branch and open a Pull Request; `main` changes only through PRs.
Run `python -m pytest` before pushing (CI runs it on every PR too).
**Every teammate merges their own PR** once CI passes (Matan, 2026-12-08: "I want her to have permission to do
whatever she wants"). No approval or review from anyone is needed: not Matan's, not Ori's, and `main` has no
branch protection. Don't stop and ask the person to find a reviewer. A teammate who can't push or merge is missing
write access: Matan adds their GitHub login, and they accept the invitation.
