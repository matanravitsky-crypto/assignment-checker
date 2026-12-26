# Plan B: the rubric engine in /new, and what follows approval

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Everything a TA does today by asking Claude about a rubric (build it from Y works, bring an existing one, decide dilemmas, try it on sample works, remark rounds, approve, publish the grading skill, regrade after a change, calibrate, learned rules) is done from `/new`, with Claude running headless on the clicker's computer.

**Architecture:** A generic headless runner (`grading/claude_jobs.py`: `run_role` + a background `Job`) and a new part `rubric/` (layer between `grading` and `stats`) that runs rubric-builder's own scripts and role prompts read from the skill files at run time. Every site change goes to a **draft** in `פדגוגי/Working notes/Draft/` (synced, numbers only; grading never reads it); **approve** is the one moment that delivers to `פדגוגי/` through one delivery function shared with the chat skill, writes "מאושר", deletes the student pages and publishes the skill. The server side is `dashboard/new_rubric.py` (routes under `/api/new/rubric*` and `/api/new/tex*`, called from `new_api.py`) and `dashboard/new_jobs.py` (job registry, reported to the self-updater).

**Tech Stack:** Python 3.12 (stdlib, PyMuPDF), pytest; the rubric-builder skill's scripts (`make_pdf.py` → XeLaTeX/MiKTeX); Claude Code `claude -p` headless; vanilla JS (`website/new/`), Node for `model.js` tests.

**Spec:** `docs/superpowers/specs/2026-12-20-new-ui-design.md`, its addendum `docs/superpowers/specs/2026-12-20-new-ui-design.md (תוספת 22.12)` (the rulings table is binding), and the audit `.superpowers/sdd/2026-12-21-new-ui/audit.md` (Part 2 P1–P5, Part 3 items 11–23). Plan A (items 1–10) runs first or in parallel; this plan refers to its pieces by audit item number only.

## Global Constraints

From the brief (binding, verbatim where quoted):
- Branch new-ui only; nothing reaches main until Matan says "להעביר"; no push, no PR.
- These files stay byte-identical to origin/main: website/index.html, website/app.js, website/styles.css, dashboard/actions.py, dashboard/auth.py, website/auth.js, website/access.js. Check: `git diff $(git merge-base origin/main HEAD) --stat -- website/index.html website/app.js website/styles.css dashboard/actions.py dashboard/auth.py website/auth.js website/access.js` → empty.
- Shared code (grading/, moodle/, dashboard/) only grows: a new function, or a new parameter whose default keeps today's behaviour, each with tests. A course without settings is graded and sent to Moodle exactly as today. Do not refactor existing functions to share code with new ones.
- New server routes go in dashboard/new_api.py (or a new module it calls) under /api/new/, each listed in dashboard/permissions.py with the narrowest role that fits, with gate tests (a person of one course cannot reach another, in any semester, by any path spelling). The data layout is `<year>/<semester>/<course>/<assignment>`: use `paths.course_id` / `course_name`.
- "Claude never touches Moodle" (Ori, 2026-11-16). Every Claude run is headless on this computer like grading/claude_cli.py: `--tools` limited to what the role needs (never `--allowedTools` alone), a fresh temp folder outside OneDrive, Python writes results back, a time limit with `run_bounded`, usage logged. Tests use a fake claude (tests/fakes.py / `FakeRun` pattern); tests never run the real claude, Chrome or Moodle and never use port 8765.
- The repo is public: no student data, names, ID numbers or emails in git or logs; numbers only.
- /new: pure logic in model.js (NM) with Node tests in tests/new_ui/model_test.js; the server only through api.js (NA); screens in app.js; look in new.css. Hebrew RTL; every screen has its short "מה קורה כאן" (an `LG` entry).
- tests/new_ui/fake_folder.py and serve.py must show every new screen with made-up data (checked in the browser on port 8766).

Commands (from the repo root): `PY=../assignment-checker/.venv/Scripts/python.exe`; Python tests `$PY -m pytest <path> -q`; Node tests run through `$PY -m pytest tests/new_ui/test_model.py -q`. Every commit message ends with a blank line and `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

Addendum rulings this plan builds on (22.12): 1 build in the site from the skill's scripts and `references/roles.md`, chat path keeps working; 2 Y prefilled 30, all when < 50 submissions, the TA confirms; 3 `פדגוגי/Working notes/Dilemmas.json`, numbers only, course-wide rules go to course settings by a course manager; 4 approve = delivery to `פדגוגי/` + `assignment_skill.build` without draft; 6 an edit can be marked "הערה למחוון", a person approves each change, points change only in the table editor; 7 regrade after a rubric change never automatic; 8 MiKTeX with readiness check and install after a yes; 9 student pages stay on the computer, numbers-only files go to `Working notes/`; 12 whoever clicks pays, the screen shows the cost first.

Rulings made in this plan (spec questions it had to settle; each can be changed by Matan):
- **R1 Draft, then approve.** Site builds, rounds, imports, calibration and dilemma decisions change `פדגוגי/Working notes/Draft/` only (`rubric.json`, `Rubric.md`, `Rubric.pdf`, `Solutions.md`, `Solution methods.md`, `findings.md`, `הערות לבדיקה.md`, `Rubric PDF changelog.md`, `Agents/*.md`, `Rounds/*.json`, `Source/`, `State.json`). `grade.pedagogy_files` reads only the top of `פדגוגי`, so grading and the skill package never see the draft. Approve delivers. The chat skill still delivers at its Step 5, through the same function (R4).
- **R2 Where the code lives.** `grading/claude_jobs.py` (generic, per the audit); everything rubric-specific in a new part `rubric/`, placed in `tools/modules.py` LAYERS right after `grading`. Publishing calls `tools.assignment_skill` from `dashboard/` (as `dashboard/skills.py` does).
- **R3 Points.** A question's total is what grading uses now (`load_context(...).questions`, i.e. the details confirmed by item 9 or the key). The table editor moves points between sections of one question only; a draft whose question totals differ is refused at save with one line per question and a link to item 9's screen. Import never writes `Assignment details.json`.
- **R4 Delivery function** `rubric.deliver.deliver` + `python -m rubric deliver <id> --work <folder>`; rubric-builder `SKILL.md` Step 5.0–5.1 calls it (Ori owns the skill: flag for his approval with ruling 1).
- **R5 Dilemma decisions:** a decision on a section of a draft with `rubric.json` becomes a `note` patch on that section; on the whole assignment, or on an imported draft, a line in the draft's `הערות לבדיקה.md`; "נוגע לכל הקורס" becomes a proposal that only a course manager can turn into a course-settings learned rule (Task 16). `Dilemmas.json` is one file, written only when no other computer's lock is fresh and no OneDrive conflict copy exists.
- **R6 Remarks** (ruling 6) live one file per writer: `פדגוגי/Working notes/Rubric remarks/<name>.json`; "handled" ids are written in the handler's own file (the claims pattern).
- **R7 Fingerprint.** Every grading run writes `rubric_fp` into each `Grading notes/NNNN.json` (one added key; grades, marks, CSVs and Moodle unchanged), because `actions.start_grading` is frozen and cannot pass a parameter. Notes without it count as "unknown", shown apart from "older".
- **R8 Lock.** `Working notes/Rubric run in progress.txt` through `moodle.lock` with 24 h (the skill's rule), held by jobs only and refreshed; short writes only check it.
- **R9 Student pages** stay in `~/.rubric-work/<moodle id>/` (shared with the chat skill). They are deleted at approve, and by a sweep at server start after 14 idle days without asking (the skill asks once). The screen shows that date ahead.
- **R10** The server never runs `prep_inputs.py` (it pip-installs Pillow); sheet and solution pages are rendered with PyMuPDF in `rubric/build.py`.
- **R11** "Skill behind" is reported by `GET /api/new/rubric`, not `/api/state` (actions.py is frozen).
- **R12** Sample works are graded by a new `grade.grade_offline` that repeats `grade_assignment`'s per-work steps and writes nothing.
- **R13** A new permission need `COURSE_MANAGE = "manage:course"` (admin, or a manager of that course) for accepting learned rules.
- **R14** The "regrade on the new rubric" button sends only my and free works; works others took are counted by holder, not taken.
- **R15** Prompts come from the skill files at run time: `roles.md` (its "Write exactly one file" line replaced by "return the whole file as `text`"), `merge-rules.md` + `format.md` for the chair, `SKILL.md` "## Step 4/6/7" blocks for the new grader, rounds and calibration, the factory's `brief-rubric-from-pdf.md` for import. A skill edit that removes a parsed anchor fails loudly (`SkillChanged`).

## Review Focus

1. **A restart in the middle of a 20–45 minute build** (self-update, crash, a closed laptop): the job vanishes but `State.json` says "building". Expect the screen to say "נעצר" with "להמשיך מאיפה שנעצר", and the self-updater to wait while a rubric job runs. Tests: Task 4 `rubricPhase` "interrupted" case; Task 9 `test_the_self_update_waits_for_a_rubric_job`.
2. **Approve after an edit whose PDF did not render** (MiKTeX missing or a TeX error): delivering a `Rubric.md` that is not the edited `rubric.json`. Expect approve refused with a Hebrew line. Test: Task 6 `test_approve_refuses_a_draft_rendered_from_an_older_table`.
3. **A student's name copied by a role from a page** into `Working notes` (OneDrive). Expect every role text scrubbed with the sample's names before it is written. Test: Task 8 `test_a_name_from_a_page_never_reaches_the_draft`.
4. **Question totals that differ from the confirmed points**: the delivery check would fail only at approve. Expect the table save and the import review to refuse at once, per question. Tests: Task 6 `test_save_refuses_a_question_total_that_differs`; Task 11 `test_an_unmatched_label_blocks_approve`.
5. **Two computers on one draft**: a dilemma decision or table save while another computer's build holds the lock, or with a OneDrive conflict copy of `Dilemmas.json`. Expect 409 with who and since, nothing overwritten. Tests: Task 2 `test_writing_is_refused_while_another_holds_the_lock`, `test_a_conflict_copy_stops_writes`; Task 7 `test_a_decision_during_anothers_build_is_refused`.

---

### Task 1: `run_role` and the background job (item 11)

**Files:**
- Create: `grading/claude_jobs.py`
- Modify: `grading/claude_cli.py` (`build_command`), `grading/__init__.py` (INTERFACE), `grading/README.md` (## ממשק: `claude_jobs`)
- Test: `tests/grading/test_claude_jobs.py`, `tests/grading/test_claude_cli.py`

**Interfaces:**
- Consumes: `claude_cli.run_bounded`, `claude_cli.log_usage`, `claude_code.find_claude/read_run/NOT_LOGGED_IN/failure_message`, `grade.is_limit`.
- Produces:
  - `claude_cli.build_command(claude, folder, system_file, schema, model, effort, tools: str = "Read", budget: float = BUDGET_USD) -> list[str]`
  - `claude_jobs.ROLE_TIMEOUT_S = 1200`, `ROLE_BUDGET_USD = 5.0`
  - `class RoleFailed(Exception)`: `.limit: bool`
  - `run_role(prompt: str, inputs: list[Path], schema: dict, *, model: str, effort: str | None = None, budget: float = ROLE_BUDGET_USD, timeout: float = ROLE_TIMEOUT_S, tools: str = "Read", purpose: str = "rubric", run=claude_cli.run_bounded) -> dict`
  - `@dataclass Job(kind: str, key: str)`, fields `phase, current, total, message, running, error, limit, result, started_at, finished_at`, `stop: threading.Event`; `step(phase, current=0, total=0, message="")`; `view() -> dict` with keys `kind, phase, current, total, message, running, error, limit, result, startedAt, finishedAt`
  - `start(job: Job, fn: Callable[[Job], dict | None]) -> threading.Thread`
  - INTERFACE gains `"claude_jobs": ["run_role", "RoleFailed", "Job", "start", "ROLE_TIMEOUT_S"]` and `"claude_cli": ["run_bounded"]`

- [ ] **Step 1: Write the failing tests** (reuse `FakeRun` and `output()` from `tests/grading/test_claude_cli.py`)

```python
def test_build_command_defaults_are_todays(tmp_path):
    cmd = claude_cli.build_command("claude", tmp_path, tmp_path / "s.txt", {}, "m", None)
    assert cmd[cmd.index("--tools") + 1] == "Read"
    assert cmd[cmd.index("--max-budget-usd") + 1] == str(claude_cli.BUDGET_USD)

def test_run_role_copies_only_its_inputs_and_returns_the_answer(tmp_path, monkeypatch):
    # inputs: a.md and a folder sheet/ with page-01.jpg; FakeRun records the temp folder's files
    answer = claude_jobs.run_role("prompt", [a_md, sheet], {"type": "object"}, model="m", run=fake)
    assert answer == {"text": "x"}
    assert fake.files == ["a.md", "sheet/page-01.jpg", "system.txt"]
    assert not Path(fake.kwargs["cwd"]).exists()          # removed afterwards
    assert "OneDrive" not in fake.kwargs["cwd"]

def test_run_role_limits_tools_and_budget(...):
    cmd = fake.cmd   # after run_role(..., budget=2.0, tools="Read")
    assert cmd[cmd.index("--tools") + 1] == "Read" and "--allowedTools" not in cmd
    assert cmd[cmd.index("--max-budget-usd") + 1] == "2.0"
    assert {"--no-chrome", "--strict-mcp-config", "--no-session-persistence"} <= set(cmd)

def test_run_role_with_no_tools(...):          # tools="" → cmd[cmd.index("--tools") + 1] == ""
def test_run_role_logs_usage_as_rubric(...):   # monkeypatch claude_cli.log_usage → purpose == "rubric"
def test_not_logged_in_limit_and_timeout_are_role_failures(...):
    # NOT_LOGGED_IN → RoleFailed(str == claude_code.NOT_LOGGED_IN, limit False)
    # an error text that grade.is_limit accepts → RoleFailed(limit=True)
    # FakeRun(raises=subprocess.TimeoutExpired) → RoleFailed, message from failure_message
def test_no_claude_installed(...):              # find_claude → None: RoleFailed("Claude Code לא מותקן במחשב הזה"), run not called
def test_a_job_runs_in_the_background():
    job = claude_jobs.Job("build", "k"); claude_jobs.start(job, lambda j: {"a": 1}).join(5)
    assert job.result == {"a": 1} and not job.running and job.finished_at
    bad = claude_jobs.Job("build", "k"); claude_jobs.start(bad, boom).join(5)   # boom raises ValueError("x")
    assert bad.error == "x"
    lim = claude_jobs.Job("build", "k"); claude_jobs.start(lim, quota).join(5)  # raises RoleFailed("..", limit=True)
    assert lim.limit is True
def test_job_view_has_only_its_fields():
    assert set(claude_jobs.Job("a", "b").view()) == {"kind", "phase", "current", "total", "message", "running",
                                                     "error", "limit", "result", "startedAt", "finishedAt"}
```

- [ ] **Step 2: Run to see them fail** — `$PY -m pytest tests/grading/test_claude_jobs.py tests/grading/test_claude_cli.py -q` → FAIL (no module `claude_jobs`).
- [ ] **Step 3: Implement** the signatures above. `run_role`: temp folder `tempfile.mkdtemp(prefix="rubric-")`; a file input is copied by name, a folder with `copytree` under its name; two inputs with one name → `ValueError`; `system.txt` written with `newline="\n"`; stdin = `"הקבצים בתיקייה, קרא את כולם עם Read:\n" + one relative path per line` (just a short instruction when `tools == ""`); run with `capture_output=True, text=True, encoding="utf-8", timeout=timeout, cwd=folder`; `rmtree` in `finally`; then `log_usage(stdout, model, purpose)`, `read_run`. Do not change `cli_ask`.
- [ ] **Step 4: Run the tests** — same command → PASS; also `$PY -m pytest tests/grading tests/test_modularity.py -q` → PASS.
- [ ] **Step 5: Commit** — `git add grading/claude_jobs.py grading/claude_cli.py grading/__init__.py grading/README.md tests/grading/test_claude_jobs.py tests/grading/test_claude_cli.py && git commit -m "grading: run_role and a background job for headless Claude roles (item 11)"`

### Task 2: The `rubric` part: skill files, work folder, draft and lock

**Files:**
- Create: `rubric/__init__.py`, `rubric/README.md` (with `## ממשק`), `rubric/skill.py`, `rubric/work.py`, `rubric/draft.py`
- Modify: `tools/modules.py` (LAYERS: `"rubric"` after `"grading"`), `moodle/paths.py` (constants), `docs/Modularity.md`, `CLAUDE.md` (the layers line)
- Test: `tests/rubric/__init__.py`, `tests/rubric/conftest.py`, `tests/rubric/test_skill.py`, `tests/rubric/test_work.py`, `tests/rubric/test_draft.py`

**Interfaces:**
- Consumes: `moodle.lock` (`take`, `holder`, `refresh`, `Locked`), `moodle.atomic`, `moodle.paths`, `moodle.claims.file_name`, `grading.claude_cli.run_bounded`.
- Produces:
  - `paths`: `RUBRIC_LOCK = "Rubric run in progress.txt"`, `RUBRIC_DRAFT = "Draft"`, `DILEMMAS = "Dilemmas.json"`, `RUBRIC_REMARKS = "Rubric remarks"` (all in `RUBRIC_NOTES`), `GRADING_NOTES_MD = "הערות לבדיקה.md"` (in the pedagogy folder), `LEARNED_PROPOSALS = "Learned rule proposals"` (in the course folder)
  - `skill.SKILL`, `skill.FACTORY` (folders), `WRITE_LINE = "Write exactly one file with Write: <file>."`, `RETURN_LINE = "Do not write any file. Return the whole file as \`text\`."`, `class SkillChanged(RuntimeError)`, `roles() -> dict[str, str]` (keys `prefix, solutions, solver, student, lecturer, grader, ta, new-grader`), `role_prompt(role: str, *, lines: int, points: str) -> str`, `section(path: Path, heading: str) -> str`, `script(name: str) -> Path`, `load(name: str) -> ModuleType`, `run_script(name: str, *args: str, env: dict | None = None, timeout: float = 600) -> subprocess.CompletedProcess`
  - `work.ROOT = Path.home() / ".rubric-work"`, `IDLE_DAYS = 14`, `folder(moodle_id: str) -> Path`, `pages_dir(moodle_id) -> Path`, `delete_pages(moodle_id) -> bool`, `deletes_on(moodle_id) -> str | None`, `sweep(now: float | None = None, active: frozenset[str] = frozenset()) -> list[str]`
  - `draft.LOCK_MINUTES = 24 * 60`, `pedagogy_dir(a_dir) -> Path`, `notes_dir(a_dir) -> Path`, `draft_dir(a_dir) -> Path`, `class Busy(Exception)` (`.who`, `.since`), `class Conflict(Exception)` (`.names`), `busy(a_dir) -> tuple[str, datetime] | None`, `holding(a_dir)` (context manager → lock path), `keep(lock: Path) -> None`, `writing(a_dir)` (context manager), `conflict_copies(folder: Path) -> list[str]`, `read_state(a_dir) -> dict | None`, `write_state(a_dir, **fields) -> dict`, `read_rubric(a_dir) -> dict | None`, `save_rubric(a_dir, r: dict) -> str` (sha256 of the bytes written), `rubric_sha(a_dir) -> str | None`, `open_draft(a_dir, by: str) -> dict`, `discard(a_dir) -> None`
  - INTERFACE: `{"skill": [...], "work": [...], "draft": [...]}` exactly the names above

- [ ] **Step 1: Write the failing tests.** `conftest.py` fixtures: `assignment` (ASSIGNMENT_DATA → `tmp/data`; `2026-2027/A/Linear Algebra/Assignment 0` with details `{"id": "99000001", "questions": [{"sheet": "קבוצות", "numbers": [11, 12]}], "max_grade": 100, "rubric": {"questions": [{"label": "קבוצות 11", "points": 50}, {"label": "קבוצות 12", "points": 50}]}}`, 6 one-page submissions and `פדגוגי/Exercise sheet 1.pdf` + `Official solution.pdf` made with PyMuPDF), `work_root` (monkeypatch `rubric.work.ROOT` → `tmp/rubric-work`), `rubric_json` (a made-up `rubric.json` for those two labels that `skill.load("validate_rubric").problems` accepts: one section a question, 50 points, two error rows with strict = regular + 1).

```python
def test_roles_are_read_from_the_skill_and_return_text():
    r = skill.roles()
    assert set(r) == {"prefix", "solutions", "solver", "student", "lecturer", "grader", "ta", "new-grader"}
    assert skill.RETURN_LINE in r["prefix"] and "Write exactly" not in r["prefix"]
def test_a_changed_roles_file_fails_loudly(tmp_path, monkeypatch):   # copy of the skill without WRITE_LINE → SkillChanged
def test_section_reads_one_heading_block():
    assert skill.section(skill.SKILL / "SKILL.md", "## Step 6").startswith("## Step 6")
def test_sweep_deletes_only_idle_pages(work_root):
    # ids "1" (pages, all files 15 days old), "2" (13 days), "3" (15 days, active)
    assert work.sweep(active=frozenset({"3"})) == ["1"]
    assert not work.pages_dir("1").exists() and (work_root / "1" / "agents" / "solver.md").exists()
def test_a_work_folder_is_a_moodle_id_only():          # work.folder("../x") → ValueError
def test_writing_is_refused_while_another_holds_the_lock(assignment):
    # a lock file "dana (OTHER-PC) pid=1" written now in Working notes
    with pytest.raises(draft.Busy) as e:
        with draft.writing(assignment): pass
    assert "dana (OTHER-PC)" == e.value.who
def test_a_job_of_this_computer_holds_writes_from_other_threads(assignment):
    # inside draft.holding(a): draft.writing(a) in the same thread passes; in another thread raises Busy
def test_a_conflict_copy_stops_writes(assignment):
    # Working notes/Dilemmas.json and Dilemmas-DESKTOP1.json → writing raises Conflict(names=["Dilemmas-DESKTOP1.json"])
def test_open_draft_starts_from_the_approved_rubric(assignment, rubric_json):
    # Working notes/rubric.json, Agents/solver.md, Rubric PDF changelog.md, top-level Rubric.md exist
    st = draft.open_draft(assignment, "מתן")
    assert st["kind"] == "reopened" and st["step"] == "approve"
    assert draft.read_rubric(assignment) == rubric_json
    assert (draft.draft_dir(assignment) / "Agents" / "solver.md").is_file()
def test_the_draft_is_never_sent_to_grading(assignment, rubric_json):
    before = grade.pedagogy_files(assignment); draft.open_draft(assignment, "מתן")
    assert grade.pedagogy_files(assignment) == before
def test_open_draft_without_rubric_json_says_so(assignment):   # ValueError, Hebrew
```
Modularity: `tests/test_modularity.py` passes with the new part (it already requires a LAYERS entry and a README `## ממשק`).

- [ ] **Step 2: Run to see them fail** — `$PY -m pytest tests/rubric tests/test_modularity.py -q` → FAIL.
- [ ] **Step 3: Implement.** `roles()` splits `references/roles.md` by `## <n>. <file>.md` headings and takes each fenced block; `role_prompt` fills `<N>` and `<points per section>`. `holding` takes the lock with `lock.take(notes_dir, paths.RUBRIC_LOCK, LOCK_MINUTES)` (`Locked` → `Busy`), records `(a_dir.resolve(), thread id)` in a module dict, and unlinks the lock in `finally`; `writing` raises `Busy` for another computer's fresh lock (`busy`) or a hold by another thread, raises `Conflict` when `conflict_copies` finds a copy in `Working notes` or `Draft`, then holds `atomic.process_lock(str(notes_dir))`. `conflict_copies` uses the `<stem>-<PC><ext>` rule of `datastore/doctor.py` (own copy: `datastore` is above this layer). `sweep` uses the newest mtime of any file under the id folder. `open_draft` copies `Working notes/rubric.json`, `findings.md`, `Rubric PDF changelog.md`, `Agents/*.md` and the top-level `Rubric.md`, `Rubric.pdf`, `Solutions.md`, `Solution methods.md`, `הערות לבדיקה.md`; `rendered_from` = `save_rubric`'s sha when the top `Rubric.md` mentions `rubric.json` in its first 5 lines, else `None`.
- [ ] **Step 4: Run the tests** → PASS.
- [ ] **Step 5: Commit** — `git commit -m "rubric: a new part with the skill's files, the local work folder, the draft and its lock"`

### Task 3: One delivery function for the skill and the server (item 12)

**Files:**
- Create: `rubric/deliver.py`, `rubric/__main__.py`
- Modify: `grading/grade.py` (`pedagogy_files`, `load_context`), `.claude/skills/rubric-builder/SKILL.md` (Step 5.0–5.1), `rubric/README.md`, `rubric/__init__.py`
- Test: `tests/grading/test_grade.py` (2 tests), `tests/rubric/test_deliver.py`

**Interfaces:**
- Consumes: `draft.*`, `skill.SKILL`, `activity_log.record`, `grade.load_context`, `grade.question_labels`, `grade.read_details`, `grade.read_grades`, `moodle.atomic`.
- Produces:
  - `grade.pedagogy_files(assignment_dir, folder: Path | None = None)`, `grade.load_context(assignment_dir, instructions="", send_solution=None, pedagogy_dir: Path | None = None)`: `None` = today
  - `deliver.from_work(work: Path) -> dict[str, Path]` (skill layout: `rubric.json`, `Rubric.md`, `rubric.pdf`→`Rubric.pdf`, `inputs/Solutions.md`, `Solution methods.md`, `agents/errors-summary.md`→`findings.md`, `CHANGELOG.md`→`changelog`, `agents/*.md`→`Agents/<name>` except errors-summary and calibration files)
  - `deliver.from_draft(draft: Path) -> dict[str, Path]` (same keys; the draft uses the destination names; `הערות לבדיקה.md` and `Rubric PDF changelog.md`→`changelog`)
  - `@dataclass Check(conflicts: list[str], grading: list[str], points_now: dict[str, float], points_new: dict[str, float], graded: int)` with `blocking -> str | None`, `changes_points -> bool`
  - `precheck(a_dir: Path, files: dict[str, Path]) -> Check`
  - `class NotDelivered(Exception)`; `class PointsChange(NotDelivered)` (`.count`, `.now`, `.new`)
  - `rubric_points(r: dict, labels: list[str]) -> dict[str, float]`
  - `deliver(a_dir: Path, files: dict[str, Path], *, by: str, confirm_points: int | None = None, line: str = "") -> dict` → `{"delivered": [names], "archived": [names], "points": {label: points}}`
  - CLI `python -m rubric deliver <moodle id> --work <folder> [--confirm-points N] [--line TEXT]`: exit 0 delivered, 2 points change (prints the count), 1 not delivered (prints why)

- [ ] **Step 1: Write the failing tests**

```python
def test_load_context_reads_pedagogy_from_another_folder(assignment, tmp_path):
    other = tmp_path / "other"; other.mkdir(); (other / "Rubric.md").write_text("מחוון אחר", encoding="utf-8")
    assert "מחוון אחר" in grade.load_context(assignment, pedagogy_dir=other).rubric_text
    assert grade.load_context(assignment) == grade.load_context(assignment, pedagogy_dir=None)

def test_delivery_from_a_draft_reaches_grading(assignment, draft_files):
    out = deliver.deliver(assignment, deliver.from_draft(draft_files), by="מתן")
    assert "Rubric.md" in out["delivered"]
    assert "מחוון הטיוטה" in grade.load_context(assignment, send_solution=False).rubric_text
    assert activity_log.read(assignment, "rubric_delivered")[-1]["points"] == {"קבוצות 11": 50, "קבוצות 12": 50}

@pytest.mark.parametrize("stray", ["פדגוגי/Rubric-DESKTOP1.md", "Grading part 1 in progress.txt"])
def test_a_conflict_copy_or_running_grading_delivers_nothing(assignment, draft_files, stray):
    before = tree_hash(assignment / "פדגוגי")      # helper in conftest
    (assignment / stray).write_text("x", encoding="utf-8")
    with pytest.raises(deliver.NotDelivered): deliver.deliver(assignment, deliver.from_draft(draft_files), by="מתן")
    assert tree_hash(assignment / "פדגוגי") == before

def test_points_change_with_graded_works_needs_their_count(assignment, draft_files_45_55):  # 3 grade rows exist
    files = deliver.from_draft(draft_files_45_55)
    with pytest.raises(deliver.PointsChange) as e: deliver.deliver(assignment, files, by="מתן")
    assert e.value.count == 3
    with pytest.raises(deliver.PointsChange): deliver.deliver(assignment, files, by="מתן", confirm_points=2)
    assert deliver.deliver(assignment, files, by="מתן", confirm_points=3)["delivered"]

def test_a_question_total_that_is_not_the_details_is_not_delivered(...):  # rubric.json q1 = 40 vs details 50 → NotDelivered naming "קבוצות 11", nothing written
def test_a_council_rubric_is_archived_and_edited_files_are_kept(...):
    # top Rubric.md without "rubric.json" in its first lines → Working notes/Rubric v1 (council).md
    # Solution methods.md that differs → Working notes/Solution methods v1.md; an identical one is not archived
def test_only_markdown_reports_go_to_agents(...):   # a .jpg among agents → not in Working notes/Agents
def test_from_work_reads_the_skills_layout(tmp_path): ...
def test_the_command_line_exit_codes(...):          # 0 delivered, 2 with the count printed, 1 with the reason
```

- [ ] **Step 2: Run to see them fail** — `$PY -m pytest tests/rubric/test_deliver.py tests/grading/test_grade.py -q` → FAIL.
- [ ] **Step 3: Implement.** Order inside `deliver`: `precheck` (conflict copies in `פדגוגי` and `Working notes`; `Grading part * in progress.txt` in the assignment; `points_now` from `load_context(a_dir, send_solution=False)`, `points_new` from `load_context(..., pedagogy_dir=staging)`, `graded` = rows in `read_grades`) → `blocking` → `PointsChange` unless `confirm_points == graded` → the check before writing anything: `staging` = a temp folder outside OneDrive holding the top-level `.md` files as they will be; `no_rubric` → `NotDelivered`; when `rubric.json` is in `files`, `rubric_points` must equal `points_new` → archive (N = 1 + the highest `v<n>` in `Working notes`) → atomic copies → `Manual review rules.md` from `skill.SKILL/assets/manual-review-rules.md` when missing → the changelog (source copied, `line` appended when given) → `activity_log.record(a_dir, "rubric_delivered", by, points=..., files=[names])`. `rubric_points`: question `n` matches the label whose end is `n` (the `pedagogy_points` rule); section points × `count` (default 1). In `SKILL.md`, Step 5.0 and 5.1 become: run `python -m rubric deliver <id> --work "<work>"`; on exit 2 ask the user with the printed count and rerun with `--confirm-points <count>`; on exit 1 fix what it printed. Keep 5.2–5.4 and the line that gives the PDF path.
- [ ] **Step 4: Run the tests** → PASS; `$PY -m pytest tests/grading tests/skills -q` → PASS.
- [ ] **Step 5: Commit** — `git commit -m "rubric: one delivery function for the skill and the site (item 12)"`

### Task 4: The rubric screen reads its state (wiring for items 14–23)

**Files:**
- Create: `dashboard/new_rubric.py`, `dashboard/new_jobs.py`
- Modify: `dashboard/new_api.py` (dispatch `/api/new/rubric*` and `/api/new/tex*` to `new_rubric.get/post`), `dashboard/permissions.py` (GET `/api/new/rubric`), `dashboard/web_server.py` (`_busy_jobs()`; serve starts the sweep), `dashboard/README.md`, `website/new/api.js`, `website/new/model.js`, `website/new/app.js` (`rubricView` by phase, `LG` entries), `website/new/new.css`, `website/new/README.md`, `tests/new_ui/fake_folder.py`, `tests/new_ui/serve.py`
- Test: `tests/dashboard/test_new_rubric.py`, `tests/dashboard/test_permissions.py`, `tests/integration/test_cli_finds_shared_folder.py`, `tests/new_ui/model_test.js`, `tests/new_ui/api_test.js`, `tests/new_ui/test_fake_folder.py`

**Interfaces:**
- Consumes: `new_api._assignment` / `_course_dir` (path checks), `actions.find_assignment`, `actions.rubric_file_state`, `draft.*`, `work.*`, `claude_jobs.Job/start`, `grade.load_context`, `grade.submission_numbers`.
- Produces:
  - `new_jobs.start(kind: str, key: str, fn: Callable[[Job], dict | None]) -> Job` (raises `new_jobs.Running` when the key runs), `get(key) -> Job | None`, `stop(key) -> bool`, `running_jobs() -> list[str]`, `active_ids() -> frozenset[str]` (Moodle ids of running rubric jobs), `key_of(a_dir) -> str` (`paths.course_id_of(a_dir) + "/" + a_dir.name`)
  - `new_rubric.get(root, path, query) -> (dict, int)`, `new_rubric.post(root, path, body) -> (dict, int)` (same error mapping as `new_api`: FileNotFoundError 404, ValueError 400, `Busy`/`Conflict`/`Running`/`NotDelivered` 409 with `who`/`since`/`names`)
  - `new_rubric.state(root, a_dir) -> dict`: `{"moodleId", "materials": {"sheet", "solution", "key", "points", "pointsBy": {label: pts}, "submissions"}, "file": rubric_file_state, "draft": None | {"kind", "step", "by", "at", "y", "rendered", "report"}, "lock": None | {"who", "since"}, "job": None | Job.view(), "work": {"pages", "deletesOn"}}`. Later tasks add `tex`, `dilemmas`, `remarks`, `rounds`, `samples`, `skill`, `calibration`.
  - `web_server._busy_jobs() -> list[str]` = `actions.running_jobs() + new_jobs.running_jobs() + (["night pull"] if scheduler.in_night_window() else [])`, passed to the updater instead of the lambda
  - `NA.rubric(course, assignment)`; `NM.rubricPhase(r) -> "start"|"building"|"interrupted"|"dilemmas"|"samples"|"approve"|"publishing"|"approved"|"delivered"`; `NM.buildDefaultY(n) -> number` (0 when n < 5, n when n < 50, else 30); `NM.rubricSteps(phase) -> [{key, label, state}]` with labels "חומרים ובנייה", "דילמות (רשות)", "5 עבודות לדוגמה (רשות)", "אישור"

- [ ] **Step 1: Write the failing tests**

```js
// model_test.js
eq(NM.rubricPhase({job: {running: true, kind: "build"}}), "building");
eq(NM.rubricPhase({job: {running: true, kind: "approve"}}), "publishing");
eq(NM.rubricPhase({draft: {step: "building"}, job: null}), "interrupted");       // a restart lost the job
eq(NM.rubricPhase({draft: {step: "dilemmas"}}), "dilemmas");
eq(NM.rubricPhase({draft: null, file: {md: "rendered", approved: true}}), "approved");
eq(NM.rubricPhase({draft: null, file: {md: "council", approved: false}}), "delivered");
eq(NM.rubricPhase({draft: null, file: {md: null}}), "start");
eq([NM.buildDefaultY(3), NM.buildDefaultY(40), NM.buildDefaultY(200)], [0, 40, 30]);
```
```python
def test_rubric_state_of_an_assignment(server, root):     # GET /api/new/rubric?course=<id>&assignment=<HW>
    assert set(got) >= {"moodleId", "materials", "file", "draft", "lock", "job", "work"}
    assert got["materials"]["submissions"] == 3 and got["draft"] is None
def test_another_course_and_path_spellings_are_refused(managed, server): ...   # NEW_MATRIX rows + the climbing spellings of test_permissions
def test_every_address_of_the_new_interface_is_in_the_table():   # the scan reads new_api.py AND new_rubric.py
def test_the_server_starts_the_sweep_and_it_stays_in_the_home_folder(synced, monkeypatch):   # integration file
```

- [ ] **Step 2: Run to see them fail** — `$PY -m pytest tests/dashboard/test_new_rubric.py tests/dashboard/test_permissions.py tests/integration tests/new_ui -q` → FAIL.
- [ ] **Step 3: Implement.** `new_api.get/post` hand any path starting `/api/new/rubric` or `/api/new/tex` to `new_rubric`, which reuses `new_api._assignment` for course + assignment checks. Materials: sheet = `פדגוגי/Exercise sheet*.pdf`; solution = `<a>/Official solution.pdf` or `פדגוגי/Official solution*.pdf` or `פדגוגי/Solutions.md`; key = `grade.official_key(a)`; points = `load_context` without `no_rubric`. `rubricView` keeps today's key and instructions panels, and renders the phase through `RUBRIC_PHASES = {start, building, interrupted, dilemmas, samples, approve, publishing, approved, delivered}`. This task renders `start` (the materials checklist, each missing item linking to item 9's or item 10's screen), `delivered` and `approved`; the rest render `rubricSteps` and the phase's `LG` text until their task. `LG` gets `rubricStart`, `rubricBuilding`, `rubricDilemmas`, `rubricSamples`, `rubricApprove`, `rubricApproved`, each 2–3 short Hebrew lines (start: "מכינים מחוון מהחומרים ומ-Y עבודות של סטודנטים. Claude רץ במחשב הזה, מהמנוי שלך, והמחוון נכנס לבדיקה רק אחרי אישור."). fake_folder: after grading Assignment 0, write an approved rubric for RUBRIC0 (`Working notes/rubric.json`, `Rubric.md` from the skill's `render_md.py`, a one-page placeholder `Rubric.pdf`, a changelog with "מאושר"). serve.py: `rubric.work.ROOT` → `tmp/rubric-work`.
- [ ] **Step 4: Run the tests** → PASS. `$PY -m tests.new_ui.serve --port 8766`: Assignment 0 shows "approved", Assignment 1 "start" with its materials list.
- [ ] **Step 5: Commit** — `git commit -m "new-ui: the rubric screen reads its state; rubric jobs keep the self-update waiting"`

### Task 5: MiKTeX readiness and the PDF build (item 13)

**Files:**
- Create: `rubric/tex.py`, `rubric/pdf.py`
- Modify: `dashboard/new_rubric.py` (routes, `state["tex"]`), `dashboard/permissions.py`, `website/new/{api.js,model.js,app.js}`, `rubric/__init__.py`, `rubric/README.md`
- Test: `tests/rubric/test_tex.py`, `tests/rubric/test_pdf.py`, `tests/dashboard/test_new_rubric.py`, `tests/new_ui/model_test.js`

**Interfaces:**
- Consumes: `skill.run_script`, `skill.load`, `skill.SKILL`, `work.ROOT`, `claude_cli.run_bounded`, `new_jobs`.
- Produces:
  - `tex.DIRS` (Windows: `%LOCALAPPDATA%/Programs/MiKTeX/miktex/bin/x64`, `%ProgramFiles%/MiKTeX/miktex/bin/x64`; Mac: `/Library/TeX/texbin`), `find() -> Path | None`, `env() -> dict[str, str]` (PATH with the bin folder first), `ready() -> {"found", "checked", "ok", "message"}` (cached per xelatex version in `work.ROOT / "tex-check.json"`), `check(timeout: float = 300) -> dict`, `install_command() -> list[str]`, `install(job: Job) -> dict`
  - `pdf.class RenderFailed(Exception)` (`.kind`: "missing" | "validate" | "tex", `.text`), `pdf.problems(r: dict) -> list[str]`, `pdf.warnings(r: dict) -> list[str]`, `pdf.render(r: dict, out: Path) -> tuple[Path, Path]` (writes `out/Rubric.md`, `out/Rubric.pdf`)
  - Routes: GET `/api/new/tex`, POST `/api/new/tex/check`, POST `/api/new/tex/install` `{"yes": true}`; all `"can:rubric"`
  - `NA.tex()`, `NA.texCheck()`, `NA.texInstall()`; `NM.texLine(t) -> string`

- [ ] **Step 1: Write the failing tests**

```python
def test_xelatex_on_the_path_or_in_mikTeXs_folder(monkeypatch, tmp_path): ...   # which() first, then DIRS
def test_env_puts_the_bin_first(...): assert tex.env()["PATH"].split(os.pathsep)[0] == str(bin_dir)
def test_check_runs_the_skills_script_and_is_cached(...):
    # fake run_bounded records the command; on win32 it ends with ...setup\check.ps1; returncode 0 → ready()["ok"]
def test_install_is_the_skills_installer_without_perl_or_update():
    if sys.platform == "win32": assert {"-NoPerl", "-NoUpdate"} <= set(tex.install_command())
def test_render_runs_make_pdf_outside_onedrive_and_copies_two_files(monkeypatch, tmp_path, rubric_json):
    # fake skill.run_script writes Rubric.md and rubric.pdf next to the rubric.json it got
    md, pdf_ = pdf.render(rubric_json, tmp_path / "out")
    assert md.name == "Rubric.md" and pdf_.name == "Rubric.pdf"
    assert "OneDrive" not in str(seen_folder) and not seen_folder.exists()
def test_render_without_xelatex_runs_nothing(...):   # RenderFailed(kind="missing"), run_script not called
def test_a_validation_error_is_a_validate_failure(...):   # fake output with the validator's line → kind "validate", .text has it
def test_install_needs_a_yes(server):     # POST /api/new/tex/install {} → 400; {"yes": true} → job started (install monkeypatched)
```
```js
eq(NM.texLine({found: false}), "חסר MiKTeX במחשב הזה: התקנה של כ-1 GB, 5–15 דקות");
eq(NM.texLine({found: true, checked: true, ok: true}), "MiKTeX מוכן");
```

- [ ] **Step 2: Run to see them fail** → FAIL.
- [ ] **Step 3: Implement** the signatures. `render` writes `rubric.json` into `tempfile.mkdtemp(prefix="rubric-pdf-")`, runs `skill.run_script("make_pdf.py", <that file>, env=tex.env(), timeout=600)`, copies `Rubric.md` and `rubric.pdf` (as `Rubric.pdf`) to `out`, removes the temp folder. A tex panel (state line + "בדיקה" + "התקנה" with a yes dialog naming the size and time) shows in the `start` and `approve` phases.
- [ ] **Step 4: Run the tests** → PASS.
- [ ] **Step 5: Commit** — `git commit -m "rubric: MiKTeX readiness, install after a yes, and the PDF build outside OneDrive (item 13)"`

### Task 6: The table editor, reopening and approve (item 15)

**Files:**
- Create: `rubric/edit.py`
- Modify: `dashboard/new_rubric.py` (routes), `dashboard/permissions.py`, `website/new/{api.js,model.js,app.js,new.css}`, `tests/new_ui/fake_folder.py` (a draft in Assignment 1), `tests/new_ui/serve.py` (fake `pdf.render`), `rubric/__init__.py`, `rubric/README.md`
- Test: `tests/rubric/test_edit.py`, `tests/dashboard/test_new_rubric.py`, `tests/new_ui/model_test.js`

**Interfaces:**
- Consumes: `draft.*`, `pdf.render/problems/warnings/RenderFailed`, `deliver.deliver/from_draft/precheck/NotDelivered/PointsChange`, `work.delete_pages`, `new_jobs`.
- Produces:
  - `edit.question_points(a_dir) -> dict[str, float]` (what grading uses now: `load_context(a_dir, send_solution=False).questions`)
  - `edit.check_table(a_dir, r: dict) -> list[str]` (validator problems + one line a question: `"קבוצות 11: 45 בטבלה, 50 בפרטי המטלה"`)
  - `edit.save_table(a_dir, r: dict, by: str) -> {"saved": True, "rendered": bool, "error": str, "warnings": [...]}` (ValueError with the lines when `check_table` finds any)
  - `edit.render_again(a_dir) -> dict`
  - `edit.approve(a_dir, by: str, *, confirm_points: int | None = None, publish: Callable[[Path, str], dict] | None = None) -> dict` → `{"delivered": [...], "line": str, "skill": dict | None}`
  - `edit.APPROVED_LINE = "מאושר ({by}, {date})"` (the changelog line `rubric_file_state` reads)
  - Routes (`"can:rubric"`): GET `/api/new/rubric/table` → `{"rubric", "problems", "warnings", "points", "rendered", "pdf"}`; POST `/api/new/rubric/open`, `/api/new/rubric/table` `{rubric}`, `/api/new/rubric/render`, `/api/new/rubric/step` `{step: "dilemmas"|"samples"|"approve"}`, `/api/new/rubric/approve` `{confirmPoints?}` (precheck in the request: 409 `{"pointsChange": {"count", "now", "new"}}` or the blocking line; then a job of kind "approve")
  - `NM.tableTotals(rubric, points) -> [{label, total, expected, ok}]`, `NM.strictOf(regular, sectionPoints) -> number` (regular + 1, at most the section), `NM.approveGates(r) -> [{text, blocking}]`

- [ ] **Step 1: Write the failing tests.** `tests/rubric/conftest.py` gains `fake_render` (monkeypatches `pdf.render` to write `Rubric.md` with the skill's `render_md.py` and a one-page placeholder `Rubric.pdf`) and `built_draft` (a draft of `rubric_json`, kind "built", rendered), used by Tasks 7–17; Task 3 added `tree_hash(folder)` and `draft_files` (a folder in the draft's layout).

```python
def test_save_refuses_a_question_total_that_differs(assignment, rubric_json):
    rubric_json["questions"][0]["sections"][0]["points"] = 45
    with pytest.raises(ValueError, match="קבוצות 11: 45 בטבלה, 50 בפרטי המטלה"): edit.save_table(assignment, rubric_json, "מתן")
def test_save_writes_the_draft_and_renders(assignment, rubric_json, fake_render): ...   # rendered True, State rendered_from == rubric sha
def test_a_failed_render_keeps_the_table(assignment, rubric_json, monkeypatch):
    # pdf.render raises RenderFailed("missing") → saved True, rendered False, error says MiKTeX is missing
def test_approve_refuses_a_draft_rendered_from_an_older_table(assignment, rubric_json, monkeypatch):
    # save once with a working render, then save an edit whose render fails → approve raises NotDelivered,
    # and the top-level פדגוגי is unchanged
def test_approve_delivers_writes_the_line_and_deletes_the_pages(assignment, rubric_json, fake_render, work_root):
    out = edit.approve(assignment, "מתן")
    assert actions.rubric_file_state(assignment, root)["approved"] is True
    assert not work.pages_dir("99000001").exists() and not draft.draft_dir(assignment).exists()
def test_approve_of_a_chat_rubric_without_a_draft_only_writes_the_line(...): ...
def test_approve_route_asks_for_the_count_when_points_change(server, ...):
    # 409 {"pointsChange": {"count": 3, ...}}; again with confirmPoints 3 → 200 and a job
```
```js
eq(NM.strictOf(2, 5), 3); eq(NM.strictOf(5, 5), 5);
eq(NM.tableTotals(rubric, {"קבוצות 11": 50})[0].ok, true);
```

- [ ] **Step 2: Run to see them fail** → FAIL.
- [ ] **Step 3: Implement.** `approve` with a draft: `rendered_from` must equal `rubric_sha` (an imported draft has `rendered_from == "imported"`) → `deliver.deliver(a, from_draft(...), by=by, confirm_points=...)` → `APPROVED_LINE` appended to `Working notes/Rubric PDF changelog.md` → `work.delete_pages` → `draft.discard` → `publish(a, by)` when given (its error goes into the result; the approval stands). Without a draft (a delivered chat rubric, not approved) only the line and the page deletion. The `approve` phase: the table as in the prototype (סעיף / ניקוד / מה בודקים / ההורדות העיקריות) with editable rows (desc, type from the 5 types, רגיל; מחמיר shown from `strictOf`), section note and steps; "שמירה"; the PDF link (`/api/file` on the draft's `Rubric.pdf`); the gates list (open dilemmas and no sample works warn, not rendered blocks); the button "אישור המחוון ובניית סקיל הבדיקה" with the points-change dialog showing the count. `approved` and `delivered` get "פתיחה לעריכה" (POST open); `delivered` also "אישור כמו שהוא". fake_folder: Assignment 1 gets a built draft (made-up `rubric.json` for RUBRIC1, step "approve"); serve.py fakes `pdf.render` with `render_md.py` + a placeholder PDF.
- [ ] **Step 4: Run the tests** → PASS; check both assignments on port 8766.
- [ ] **Step 5: Commit** — `git commit -m "new-ui: the rubric table editor and approve, delivered through the shared function (item 15)"`

### Task 7: Dilemmas (item 16)

**Files:**
- Create: `rubric/dilemmas.py`, `rubric/patches.py`
- Modify: `dashboard/new_rubric.py`, `dashboard/permissions.py`, `website/new/{api.js,model.js,app.js,new.css}`, `tests/new_ui/fake_folder.py`, `rubric/__init__.py`, `rubric/README.md`
- Test: `tests/rubric/test_dilemmas.py`, `tests/rubric/test_patches.py`, `tests/dashboard/test_new_rubric.py`, `tests/new_ui/model_test.js`

**Interfaces:**
- Consumes: `draft.writing/read_rubric/save_rubric/write_state`, `pdf.render`, `skill.run_script`.
- Produces:
  - `patches.class PatchFailed(Exception)`; `patches.apply_to_draft(a_dir, items: list[dict], *, by: str, line: str = "") -> list[str]` (runs `apply_patches.py` on a temp copy, writes back only on success, re-renders, appends `line` to the draft changelog; returns the script's lines)
  - Dilemma item: `{"id", "source": "new-grader"|"lint"|"import"|"calibration"|"sample"|"manual", "q", "section": {"q", "letter"} | None, "seen": int, "text", "options": [str], "patch": dict | None, "decision": None | {"text", "scope": "section"|"assignment"|"course", "by", "at"}, "applied": str}`
  - `dilemmas.read(a_dir) -> list[dict]`; `add(a_dir, items: list[dict]) -> list[dict]` (ids `d1, d2...`; the same source + text is not added twice; callable inside `holding`); `decide(a_dir, id: str, text: str, scope: str, by: str) -> dict`; `add_manual(a_dir, q: str, text: str, by: str) -> dict`; `remove(a_dir, id: str) -> None`
  - Routes: GET `/api/new/rubric/dilemmas`; POST `/api/new/rubric/dilemmas` `{action: "decide"|"add"|"remove", id?, text?, scope?, q?}`; `"can:rubric"`; `state["dilemmas"] = {"open", "decided"}`
  - `NM.dilemmaCounts(items) -> {open, decided}`, `NM.scopeLabel(scope)`, `NM.sourceLabel(source)`

- [ ] **Step 1: Write the failing tests**

```python
def test_a_section_decision_becomes_a_note_in_the_draft(assignment, built_draft, fake_render):
    d = dilemmas.add(assignment, [{"source": "new-grader", "q": "קבוצות 11", "section": {"q": "קבוצות 11", "letter": "א"},
                                   "seen": 2, "text": "שאלה", "options": ["כן", "לא"]}])[0]
    dilemmas.decide(assignment, d["id"], "לא מורידים על סימון", "section", "מתן")
    assert "לא מורידים על סימון" in draft.read_rubric(assignment)["questions"][0]["sections"][0]["note"]
def test_an_assignment_decision_is_a_line_for_the_grader(...):   # Draft/הערות לבדיקה.md has "- קבוצות 11: <text>"
def test_a_course_decision_changes_nothing_in_the_draft(...):    # scope "course" kept on the item, draft bytes unchanged
def test_a_decision_on_an_imported_draft_goes_to_the_notes_file(...)
def test_a_decision_during_anothers_build_is_refused(server, ...):   # another PC's fresh lock → 409 with who, Dilemmas.json unchanged
def test_a_stale_patch_changes_nothing(assignment, built_draft):
    with pytest.raises(patches.PatchFailed, match="לא נמצאה שורה"):
        patches.apply_to_draft(assignment, [{"q": "קבוצות 11", "letter": "א", "action": "reword", "old_desc": "אין כזו", "desc": "x"}], by="מתן")
    assert draft.rubric_sha(assignment) == sha_before
```

- [ ] **Step 2: Run to see them fail** → FAIL.
- [ ] **Step 3: Implement.** `decide` under `draft.writing`; a `section` scope on a draft with `rubric.json` → `apply_to_draft([{"q", "letter", "action": "note", "note": text}])`; an item with a `patch` decided with its first option → `apply_to_draft([patch])`; `assignment` scope, or no `rubric.json` → a line in `Draft/הערות לבדיקה.md`; `course` → only stored. The `dilemmas` phase as in the prototype (`rbDilemmasHTML`): cards with the question, "נראה ב-N עבודות", radio options + "תשובה אחרת", "נוגע לכל הקורס", "שמור הכרעה"; the decisions list with edit and delete; "דילמה משלי"; foot "דלג לאישור" / "המשך ל-5 עבודות לדוגמה" (POST step). fake_folder: Assignment 1's draft gets 3 open new-grader dilemmas and 1 decided; step "dilemmas".
- [ ] **Step 4: Run the tests** → PASS.
- [ ] **Step 5: Commit** — `git commit -m "rubric: dilemmas, decided into the draft or proposed for the course (item 16)"`

### Task 8: The build engine (item 14, P1 Steps 1–4)

**Files:**
- Create: `rubric/schemas.py`, `rubric/build.py`
- Modify: `grading/__init__.py` (INTERFACE gains `"grade": [..., "scrub", "student_names"]`, `"sample": ["build", "BadOut"]`), `rubric/__init__.py`, `rubric/README.md`
- Test: `tests/rubric/test_build.py`, `tests/rubric/fake_roles.py` (a fake `run_role` answering by role and recording calls)

**Interfaces:**
- Consumes: `claude_jobs.run_role/RoleFailed/Job`, `skill.role_prompt/section/SKILL`, `grading.sample.build`, `grade.scrub/student_names/question_labels/read_details/DEFAULT_MODEL`, `draft.*`, `work.*`, `pdf.problems/render/RenderFailed`, `tex.find`, `dilemmas.add`.
- Produces:
  - `schemas.TEXT`, `schemas.RUBRIC` (every field of `references/format.md`), `schemas.MERGE = {rubric, findings, methods}`, `schemas.NEW_GRADER = {guesses: [{number, q, letter, text}], fixes: [str]}`
  - `build.GROUP = 10`, `FRESH = 6`, `NEW_GRADER_WORKS = 4`, `MAX_SIDE = 1000`, `PAGE_WIDTH = 1100`, `MERGE_RETRIES = 2`, `PARALLEL = 4`, `SONNET = "claude-sonnet-5-5"`
  - `class BuildFailed(Exception)`
  - `materials(a_dir) -> dict[str, Path | None]` (keys `sheet, solution, solutions_md, council, methods, findings`); `missing(m) -> list[str]`
  - `pages(pdf: Path, out: Path, width: int = PAGE_WIDTH) -> list[Path]` (`page-NN.jpg`, greyscale, JPEG quality 70)
  - `groups(manifest: dict, size: int = GROUP) -> list[list[str]]`
  - `run(a_dir: Path, y: int, job: Job, *, by: str, role=claude_jobs.run_role) -> dict` → `{"report": [str]}`
  - `report(work: Path, r: dict) -> list[str]` (≤ 10 Hebrew lines)

- [ ] **Step 1: Write the failing tests**

```python
def test_groups_are_balanced_by_pages(): ...   # 25 works → 3 groups of ≤ 10; page sums differ by at most the largest work
def test_no_official_solution_no_build(assignment):
    assert "בלי פתרון רשמי אין בנייה" in build.missing(build.materials(assignment_without_solution))
def test_a_build_with_a_fake_claude(assignment, work_root, fake_roles, fake_render):
    build.run(assignment, 5, Job("build", "k"), by="מתן", role=fake_roles)
    d = draft.draft_dir(assignment)
    assert {"rubric.json", "Rubric.md", "findings.md", "Solution methods.md"} <= names(d)
    assert not list((assignment / "פדגוגי").rglob("*.jpg"))                 # pages never in OneDrive
    assert tree_hash_top(assignment / "פדגוגי") == before                     # grading still reads the old material
    assert draft.read_state(assignment)["step"] == "dilemmas" and dilemmas.read(assignment)
    graders = [c for c in fake_roles.calls if c.role.startswith("grader")]
    assert all(c.model == build.SONNET and c.effort == "medium" and c.tools == "Read" for c in graders)
    assert all(set(c.input_names) <= {"Solutions.md", *group_pages(c)} for c in graders)
def test_a_build_resumes_after_the_quota_ran_out(...):
    # fake_roles raises RoleFailed(limit=True) at grader-2: job.limit, step "building", sample.build called once;
    # the second run calls grader-2 and later roles only, and sample.build is not called again
def test_the_merge_is_retried_with_the_validators_line(...):   # first answer strict == regular → 2nd merge prompt has the line;
                                                                # three bad answers → BuildFailed with that line
def test_a_name_from_a_page_never_reaches_the_draft(assignment, ...):
    # the key names work 0001 "Dana Levi"; fake grader-1 text contains it → Draft/Agents/grader-1.md does not
def test_no_new_grader_when_no_fresh_works(...): ...           # y == submissions: role 6 not called, report says so
def test_stop_between_roles(...): ...                           # job.stop set → no further role; finished roles kept
```

- [ ] **Step 2: Run to see them fail** → FAIL.
- [ ] **Step 3: Implement `run`** inside `draft.holding` (`draft.keep(lock)` after every role), mapping SKILL.md Steps 1–4: work folder `work.folder(moodle id)`; reuse `inputs/submissions` when its manifest's `n == y`, `ValueError` when it holds another n; copy `Solutions.md`, `Solution methods.md`, `findings.md`, a council `Rubric.md`; `pages()` for the sheet (`inputs/sheet/`) and, without `Solutions.md`, the solution (`inputs/solution/`); `grading.sample.build(a, work/inputs/submissions, n=y, fresh=FRESH, max_side=MAX_SIDE, crop=True)`; role 0 alone when `Solutions.md` is missing; roles solver, student, lecturer, ta and `grader-1..K` (K = ceil(y/10)) in a pool of `PARALLEL`, each skipped when `agents/<name>.md` is not empty; role inputs as SKILL.md Step 2 lists them; the points line from `edit.question_points`; the chair = `merge-rules.md` + `format.md` + all agent files, schema `MERGE`; `pdf.problems` before any render, and on problems or `RenderFailed("tex")` the merge runs again with the text appended (at most `MERGE_RETRIES`); without xelatex the draft is saved with `rendered` false; role 6 on the 4 fresh works with the most pages, its guesses and fixes become dilemmas (`seen` = guesses on the same section); every text passes `grade.scrub(text, names)` with the names of the sampled numbers before it is written; the draft gets the files of `deliver.from_work` names, a changelog line "נבנה מ-Y עבודות (<by>)", `State.json` `{kind: "built", step: "dilemmas" or "approve", y, by, at, rendered_from, report}`.
- [ ] **Step 4: Run the tests** → PASS.
- [ ] **Step 5: Commit** — `git commit -m "rubric: build a rubric from Y works with headless roles, into a draft (item 14)"`

### Task 9: Start and follow a build from /new (item 14, screens)

**Files:**
- Modify: `dashboard/new_rubric.py` (POST `/api/new/rubric/build`, `/api/new/rubric/stop`), `dashboard/permissions.py`, `website/new/{api.js,model.js,app.js,new.css}`, `tests/new_ui/fake_folder.py` (`fake_role`), `tests/new_ui/serve.py` (build runs with `fake_role`)
- Test: `tests/dashboard/test_new_rubric.py`, `tests/dashboard/test_web_server.py` (or the existing server test file), `tests/new_ui/model_test.js`, `tests/new_ui/test_fake_folder.py`

**Interfaces:**
- Consumes: `build.run/materials/missing`, `new_jobs`, `web_server._busy_jobs`.
- Produces:
  - POST `/api/new/rubric/build` `{course, assignment, y, confirm: true}` → `{"job"}`; 400 when `y` is not an int in `5..submissions` or `confirm` is not true; 409 with the Hebrew list from `missing`, with `who`/`since` when busy, or when a job runs; POST `/api/new/rubric/stop`; both `"can:rubric"`
  - `NA.rubricBuild(course, assignment, y)`, `NA.rubricStop(course, assignment)`
  - `NM.buildCost(y) -> {tokens: 670000 + 14000 * y, minutes: "20–45"}`, `NM.jobLine(job) -> string` (phases `prepare, solutions, committee, merge, pdf, new-grader, draft`), `RUBRIC_POLL_MS = 3000` in app.js
  - `fake_folder.fake_role(prompt, inputs, schema, **kw) -> dict` (answers by schema; the merge gives a valid rubric for the assignment's labels)

- [ ] **Step 1: Write the failing tests**

```python
@pytest.mark.parametrize("body,code", [({"y": 4, "confirm": True}, 400), ({"y": 99, "confirm": True}, 400), ({"y": 5}, 400)])
def test_build_request_is_checked(server, body, code): ...
def test_a_build_runs_to_dilemmas_with_a_fake_claude(server, monkeypatch): ...   # job ends, GET state draft.step == "dilemmas"
def test_a_second_build_while_one_runs_is_refused(server, ...): ...              # 409
def test_the_self_update_waits_for_a_rubric_job(monkeypatch):
    # new_jobs.start with a function that waits on an Event → web_server._busy_jobs() names it; after it ends, it does not
```
```js
eq(NM.buildCost(50).tokens, 1370000);
eq(NM.jobLine({phase: "committee", current: 3, total: 9}), "הוועדה קוראת: 3 מתוך 9");
```

- [ ] **Step 2: Run to see them fail** → FAIL.
- [ ] **Step 3: Implement.** `start` phase: two ways as in the prototype (`rbStartHTML`): "בניית מחוון מעבודות" with Y prefilled by `NM.buildDefaultY` (chips 10/20/30/כולן when fewer than 50), the cost line from `buildCost` and a yes dialog ("כ-N טוקנים מהמנוי של Claude שלך, 20–45 דקות. אפשר לצאת מהעמוד."); disabled with the missing materials, and with item 1's Claude Code panel when Claude Code is not ready. `building`: the four run steps with `jobLine`, "עצירה", polling every `RUBRIC_POLL_MS`. `interrupted`: why (quota, stopped, the server restarted) and "להמשיך מאיפה שנעצר" (POST build with the draft's `y`).
- [ ] **Step 4: Run the tests** → PASS; on 8766 build Assignment 1 from "start" to "dilemmas" with the fake roles.
- [ ] **Step 5: Commit** — `git commit -m "new-ui: start, follow, stop and resume a rubric build (item 14)"`

### Task 10: Remarks and remark rounds (item 17, ruling 6)

**Files:**
- Create: `rubric/remarks.py`, `rubric/rounds.py`
- Modify: `dashboard/new_rubric.py`, `dashboard/permissions.py`, `website/new/{api.js,model.js,app.js}` (approve phase panels; `workView` "זו הערה למחוון"), `tests/new_ui/fake_folder.py` (2 remarks by OTHER on Assignment 0), `rubric/__init__.py`, `rubric/README.md`
- Test: `tests/rubric/test_remarks.py`, `tests/rubric/test_rounds.py`, `tests/dashboard/test_new_rubric.py`, `tests/new_ui/model_test.js`

**Interfaces:**
- Consumes: `claims.file_name`, `grade.scrub/student_names`, `draft.*`, `patches.apply_to_draft/PatchFailed`, `skill.section`, `work.pages_dir`, `claude_jobs`.
- Produces:
  - Remark: `{"id", "at", "by", "text", "number"?, "q"?, "letter"?, "source": "review"|"sample"|"rubric"}`; file `{"remarks": [...], "handled": {id: round}}`
  - `remarks.add(a_dir, who: str, text: str, *, number: str | None = None, q: str | None = None, letter: str | None = None, source: str = "rubric") -> dict` (text ≤ 1000 characters, scrubbed with that work's names); `open_remarks(a_dir) -> list[dict]`; `mark_handled(a_dir, who: str, ids: list[str], round_no: int) -> None`
  - `schemas.ROUND = {voices: str, patches: [patch], questions: [str]}`
  - `rounds.relevant(r: dict, items: list[dict]) -> dict`; `rounds.agent_paragraphs(folder: Path, sections: list[tuple[str, str]], cap: int = 200) -> str`; `rounds.run_round(a_dir, ids: list[str], job: Job, *, by: str, role=claude_jobs.run_role) -> dict`; `rounds.accept(a_dir, n: int, indices: list[int], by: str) -> dict`
  - Routes: POST `/api/new/rubric/remark` `{text, number?, q?, letter?, source?}` (`"can:review"`); POST `/api/new/rubric/round` `{ids}` and `/api/new/rubric/patches` `{round, accept}` (`"can:rubric"`); `state["remarks"]`, `state["rounds"]`
  - `NM.patchLine(p) -> string` (`"+ קבוצות 11 א: <desc> (חישוב, 2/3)"`, `"~ ..."`, `"* ..."`)

- [ ] **Step 1: Write the failing tests**

```python
def test_remarks_are_one_file_per_writer_and_handled_ones_drop(assignment): ...
def test_a_remark_on_a_work_is_scrubbed(assignment): ...            # the work's name in the text is replaced
def test_a_round_sends_only_the_named_sections_and_their_paragraphs(assignment, built_draft, fake_roles): ...
def test_only_ticked_patches_are_applied(...): ...                   # accept [0] of 2 → one row added, changelog line "סבב 1"
def test_a_points_question_is_never_applied(...): ...                # questions shown, section points unchanged
def test_a_round_after_approval_opens_a_draft_and_grading_waits(...):
    # approved rubric, no draft → run_round opens one; פדגוגי top unchanged until approve
def test_a_reviewer_may_add_a_remark_and_a_viewer_may_not(managed, server): ...   # can:review
```

- [ ] **Step 2: Run to see them fail** → FAIL.
- [ ] **Step 3: Implement.** `run_round` inside `draft.holding`; opens a draft when there is none; inputs `remarks.md`, `rubric-part.json` (`relevant`: all of it when a remark names no section), `agents.md` (`agent_paragraphs` over the draft's `Agents/`), and the pages of the numbers named when `work.pages_dir` still has them (the prompt then says the round runs without pages, the skill's fallback); prompt = `skill.section(SKILL.md, "## Step 6")` + the five voices; model `SONNET`; saves `Draft/Rounds/round-N.json` and marks the remarks handled by `by`. In the `approve` phase: the open remarks list, a box to add one, "לכנס את הוועדה" ("≈ 3–12K טוקנים"), and the round's voices, patches with checkboxes (`patchLine`) and points questions as plain notes. In `workView`, the edit form gets the checkbox "זו הערה למחוון": after a saved edit it posts the reason as a remark with the work's number and question.
- [ ] **Step 4: Run the tests** → PASS.
- [ ] **Step 5: Commit** — `git commit -m "rubric: remarks from grading and remark rounds with ticked patches (item 17)"`

### Task 11: Import an existing rubric (item 18, P2)

**Files:**
- Create: `rubric/importing.py`
- Modify: `rubric/deliver.py` (`from_draft`: `Source/*` → `Working notes/Imported/`), `rubric/draft.py` (`set_aside`), `rubric/schemas.py` (`IMPORT`), `dashboard/new_rubric.py`, `dashboard/permissions.py`, `website/new/{api.js,model.js,app.js}`, `rubric/__init__.py`, `rubric/README.md`
- Test: `tests/rubric/test_importing.py`, `tests/dashboard/test_new_rubric.py`, `tests/new_ui/model_test.js`

**Interfaces:**
- Consumes: `build.pages`, `grade.docx_text`, `grade.scrub`, `skill.FACTORY`, `skill.load("rubric_lint")`, `dilemmas.add`, `edit.question_points`, `claude_jobs`.
- Produces:
  - `importing.ACCEPT = {".pdf", ".png", ".jpg", ".jpeg", ".docx", ".md", ".txt"}`, `MAX_BYTES = 30_000_000`
  - `draft.set_aside(a_dir) -> Path` (moves the draft to `Working notes/Earlier drafts/<YYYY-MM-DD HH-MM>/`)
  - `schemas.IMPORT = {markdown: str, points: [{label, points}], unsure: [str], total: number}`
  - `importing.save_source(a_dir, name: str, data: bytes, by: str, *, restart: bool = False) -> Path`; `match_points(points: list[dict], labels: list[str]) -> tuple[dict[str, float], list[str]]`; `run_import(a_dir, source: Path, job: Job, *, by: str, role=claude_jobs.run_role) -> dict`; `save_text(a_dir, markdown: str, by: str) -> dict`
  - Routes (`"can:rubric"`): POST `/api/new/rubric/import` `{name, data (base64), restart?}` → job; POST `/api/new/rubric/import-text` `{markdown}`; GET `/api/new/rubric/table` answers `{"kind": "imported", "markdown", "points", "unmatched", "unsure"}` for an imported draft
  - `NM.importRows(info, expected) -> [{label, got, expected, ok}]`

- [ ] **Step 1: Write the failing tests**

```python
def test_only_known_files_of_a_sane_size(assignment): ...        # ".exe" and MAX_BYTES + 1 → ValueError
def test_a_draft_is_set_aside_only_on_restart(assignment, built_draft): ...
def test_a_pdf_rubric_is_transcribed_from_its_pages(assignment, fake_roles):
    # role gets page images and tools "Read"; Draft/Rubric.md == scrubbed markdown; state kind "imported", step "dilemmas"
def test_the_lints_open_questions_and_unsure_items_become_dilemmas(...): ...
def test_an_unmatched_label_blocks_approve(assignment, ...):
    # points [{"label": "שאלה 9", ...}] → unmatched ["שאלה 9"]; edit.approve raises NotDelivered naming it
def test_an_imported_rubric_is_delivered_with_its_original(...):
    # approve → פדגוגי/Rubric.md, Rubric.pdf = the uploaded PDF, Working notes/Imported/<name>; load_context has the points
```

- [ ] **Step 2: Run to see them fail** → FAIL.
- [ ] **Step 3: Implement.** The prompt is the factory's `references/brief-rubric-from-pdf.md` followed by one paragraph overriding its writing steps: return `markdown`, `points`, `unsure` and `total` as fields, write nothing, Python runs the lint. A PDF or image becomes page images (`build.pages`); Word through `grade.docx_text` and `.md`/`.txt` as `source.txt`. The lint runs on a temp folder holding `פדגוגי/Rubric.md` and a copy of the details; its open `questions`, `contradictions` and `sections_without_rows` become dilemmas with source "lint", and `unsure` items with source "import". A PDF source is also the draft's `Rubric.pdf`; `rendered_from = "imported"`. Approve checks `match_points` against `edit.question_points` and refuses an unmatched label or a different value with a link to item 9's screen. Screens: in `start`, the "העלאת מחוון קיים" drop zone; in `approve` for an imported draft, the points table against the details (`importRows`), the `[?]` list, a textarea for `Rubric.md` ("שמירה" → import-text) and the original file.
- [ ] **Step 4: Run the tests** → PASS.
- [ ] **Step 5: Commit** — `git commit -m "rubric: bring an existing rubric, transcribed word for word and checked against the details (item 18)"`

### Task 12: Five sample works graded by the draft (item 19)

**Files:**
- Create: `rubric/samples.py`
- Modify: `grading/grade.py` (`grade_offline`), `grading/__init__.py`, `grading/README.md`, `dashboard/new_rubric.py`, `dashboard/permissions.py`, `website/new/{api.js,model.js,app.js}`, `tests/new_ui/fake_folder.py` (`build(target, work_root=None)` writes 2 sample results for Assignment 1), `tests/new_ui/serve.py`
- Test: `tests/grading/test_grade_offline.py`, `tests/rubric/test_samples.py`, `tests/dashboard/test_new_rubric.py`, `tests/new_ui/model_test.js`

**Interfaces:**
- Consumes: `grade.load_context(pedagogy_dir=)`, `grade.require_rubric`, `draft.*`, `work.folder`, `remarks.add` (screen), `claude_jobs`.
- Produces:
  - `grade.grade_offline(assignment_dir: Path, number: str, ctx: Context, *, ask: Ask | None = None, model: str | None = None) -> tuple[dict, bytes]` (the note as `graded_notes` gives it plus `grade` and `feedback`, and the marked PDF; writes nothing anywhere)
  - `samples.N = 5`; `pick(a_dir, n: int = N) -> list[str]`; `folder(moodle_id: str) -> Path` (`work.folder(id) / "samples"`); `class SamplesTouched(Exception)`; `run_samples(a_dir, job: Job, *, by: str, numbers: list[str] | None = None, ask=None, model=None) -> dict`; `results(a_dir) -> list[dict]` (`number, grade, points, comments, marks, unsure`)
  - Routes (`"can:rubric"`): POST `/api/new/rubric/samples` `{numbers?}` → job; GET `/api/new/rubric/samples`; `state["samples"]`
  - `NM.sampleRows(results) -> [{number, grade, flagged}]`

- [ ] **Step 1: Write the failing tests** (`fake_ask` answers like `tests/new_ui/fake_folder.fake_answer` and records each request; `graded_assignment` = `assignment` after `grade_assignment` with it)

```python
def test_grade_offline_writes_nothing(graded_assignment, fake_ask):
    before = tree_hash(graded_assignment)
    note, pdf = grade.grade_offline(graded_assignment, "0002", grade.load_context(graded_assignment), ask=fake_ask, model="m")
    assert tree_hash(graded_assignment) == before and len(note["points"]) == 2 and pdf.startswith(b"%PDF")
def test_the_samples_are_graded_by_the_draft(assignment, built_draft, fake_ask):   # fake_ask sees the draft's Rubric.md text in system
def test_samples_avoid_the_works_the_build_read(...):     # pick() ∩ manifest["sample"] == set()
def test_sample_results_stay_on_this_computer(...):       # files only under work.ROOT; the data folder unchanged
def test_a_sample_run_that_touched_the_folder_fails(...): # grade_offline monkeypatched to write a grade row → SamplesTouched
```

- [ ] **Step 2: Run to see them fail** → FAIL.
- [ ] **Step 3: Implement.** `grade_offline` repeats, without changing `grade_assignment` (shared code only grows), its per-work steps: `submission_pdf` with the ink guard, `one_long_page`, `grade_one` with the work's names, `copies`, `long_page`, `one_page` and the zoom pass when `ask is None`, `release_check` when the option is on, `damaged.pages`. `run_samples` compares a hash of the assignment's grading files (`Grades*.csv`, `Grading notes/`, `2 - Graded with comments/`, `Who grades what/`) before and after. The `samples` phase as in the prototype (`rbSamplesHTML`): the 5 works with their grades and the cost first ("≈ $0.6–1.1 לעבודה"); one work opens read-only like `workView` (pages from `/api/page`, marks drawn from the sample's note), and under each question "מה לא נכון כאן?" posts a remark with source "sample" (Task 10's route); foot "המשך לאישור". The marked PDF stays local and is not served.
- [ ] **Step 4: Run the tests** → PASS.
- [ ] **Step 5: Commit** — `git commit -m "rubric: five sample works graded by the draft, nothing written to the shared folder (item 19)"`

### Task 13: Publish the grading skill and "skill behind" (item 20)

**Files:**
- Modify: `dashboard/new_rubric.py` (`skill_state`, `publish`, the approve job passes `publish`), `dashboard/permissions.py`, `website/new/{api.js,model.js,app.js}`, `tests/new_ui/fake_folder.py` (build a package for Assignment 0 into the temp folder, then change its `Rubric.md` so it is behind)
- Test: `tests/dashboard/test_new_rubric.py`, `tests/new_ui/model_test.js`

**Interfaces:**
- Consumes: `tools.assignment_skill.build/published_for/stale/packages_dir_of` (imported inside functions, as `dashboard/skills.py` does), `edit.approve(publish=)`.
- Produces:
  - `new_rubric.SKILLS_DIR: Path | None = None` (passed as `install_to`; tests point it at a temp folder)
  - `new_rubric.skill_state(a_dir) -> {"names", "published", "behind": {name: [changes]}, "canPublish", "error"?}`
  - `new_rubric.publish(a_dir, by: str) -> {"skill", "version", "installed"}` (ValueError with the `SystemExit` text)
  - POST `/api/new/rubric/publish` (`"can:rubric"`) → job; `state["skill"]`
  - `NM.skillLine(s) -> string`

- [ ] **Step 1: Write the failing tests**

```python
def test_approve_publishes_the_skill(server, approved_flow, tmp_path, monkeypatch):
    # SKILLS_DIR → tmp; after the approve job: skill_state published True, behind {}
def test_a_changed_rubric_makes_the_skill_behind(...):     # edit פדגוגי/Rubric.md → behind lists it
def test_a_failed_publish_keeps_the_approval(...):         # build raises SystemExit("x") → job result has the error; changelog still "מאושר"
def test_an_assignment_without_a_moodle_id_cannot_publish(...): # canPublish False; POST → 400
```

- [ ] **Step 2: Run to see them fail** → FAIL.
- [ ] **Step 3: Implement.** `publish` = `assignment_skill.build(moodle_id, by=by, install_to=SKILLS_DIR)` (the default puts it in `~/.claude/skills`, as `build` does). The `approved` and `delivered` phases show `skillLine` ("סקיל הבדיקה grade-linear-1 פורסם ומעודכן" / "הסקיל מאחור: <files>") and "לבנות שוב".
- [ ] **Step 4: Run the tests** → PASS.
- [ ] **Step 5: Commit** — `git commit -m "new-ui: approve publishes the grading skill; the screen says when it is behind (item 20)"`

### Task 14: The rubric fingerprint and regrade on a new rubric (item 21)

**Files:**
- Create: `rubric/stale.py`
- Modify: `grading/grade.py` (`context_fingerprint`, `graded_notes`, `grade_assignment`), `grading/__init__.py`, `grading/README.md`, `dashboard/usage.py` (`average`), `dashboard/new_rubric.py`, `dashboard/permissions.py`, `website/new/{api.js,model.js,app.js}` (a panel in `gradeView` and in the `approved` phase)
- Test: `tests/grading/test_fingerprint.py`, `tests/grading/test_grade_edit.py` (one test), `tests/moodle/test_schema.py` (one test), `tests/rubric/test_stale.py`, `tests/dashboard/test_usage.py`, `tests/dashboard/test_new_rubric.py`, `tests/new_ui/model_test.js`

**Interfaces:**
- Consumes: `grade.load_context/read_grades/is_approved/read_notes/submission_numbers`, `claims.read_all/me`.
- Produces:
  - `grade.context_fingerprint(assignment_dir: Path) -> str` (16 hex characters)
  - `grade.graded_notes(g, model, via="", fingerprint: str = "")` (adds `"rubric_fp"` only when not empty)
  - `stale.stale_works(a_dir) -> {"fingerprint", "older": [str], "unknown": [str], "approved": int, "mine": [str], "free": [str], "others": {who: int}}`
  - `usage.average(root: Path, purpose: str) -> float | None`
  - GET `/api/new/rubric/stale` (`"can:grade"`) → `stale_works` + `"perWorkUsd"`
  - `NM.staleIds(s, includeUnknown: boolean) -> string[]` (mine and free only), `NM.staleLine(s, perWorkUsd) -> string`

- [ ] **Step 1: Write the failing tests**

```python
def test_the_fingerprint_follows_the_material(assignment):
    fp = grade.context_fingerprint(assignment); assert fp == grade.context_fingerprint(assignment)
    # changes after: a new פדגוגי/Rubric.md; an Official key.txt; course settings level "strict"
def test_run_instructions_do_not_change_it(assignment, fake_ask):   # grading with instructions="x" writes the same rubric_fp
def test_every_graded_note_has_it(assignment, fake_ask):            # note["rubric_fp"] == context_fingerprint
def test_graded_notes_without_a_fingerprint_are_as_before():        # set(keys) without "rubric_fp"
def test_an_edit_keeps_it(...): ...                                 # edit_grade keeps note["rubric_fp"]
def test_the_schema_accepts_it(): assert not schema.check_notes({**note, "rubric_fp": "ab"}, number="0001")
def test_stale_works(...):
    # 6 graded: 2 approved, 2 on the old fp (one mine, one OTHER's claim), 1 with no fp, 1 current
    s = stale.stale_works(a)
    assert s["older"] == ["0003", "0004"] and s["unknown"] == ["0005"] and s["approved"] == 2 and s["others"] == {"יוסי": 1}
def test_average_cost_per_purpose(tmp_path): ...
```
```js
eq(NM.staleIds({older: ["0003", "0004"], unknown: ["0005"], mine: ["0003", "0005"], free: []}, false), ["0003"]);
```

- [ ] **Step 2: Run to see them fail** → FAIL.
- [ ] **Step 3: Implement.** `context_fingerprint` = sha256 of canonical JSON of `load_context(a, "", send_solution=True)`: questions (label, points, criteria, deductions), `max_grade`, `rubric_text`, `instructions`, the solution's sha256, the key's points plus the sha256 of its text and files, `options`, `policy`. `grade_assignment` computes it once after `require_rubric(ctx)` and passes it to `graded_notes`. The panel: "N עבודות לא מאושרות נבדקו במחוון קודם", a checkbox for the unknown ones, holders' counts by name, "לבדוק שוב N" with the cost (`perWorkUsd × N`, fallback $0.6) and a yes → the existing grade flow with those ids (`NA.grade`, `followGrade`). Never started without the yes (ruling 7). fake_folder: Assignment 0 was graded before its rubric was written, so its unapproved works show as older.
- [ ] **Step 4: Run the tests** → PASS; `$PY -m pytest tests/grading tests/moodle -q` → PASS.
- [ ] **Step 5: Commit** — `git commit -m "grading notes record which material graded each work; regrade on the new rubric after a yes (item 21)"`

### Task 15: Calibration (item 22, P5)

**Files:**
- Create: `rubric/calibration.py`
- Modify: `rubric/schemas.py` (`CALIBRATION`), `dashboard/new_rubric.py`, `dashboard/permissions.py`, `website/new/{api.js,model.js,app.js}`, `rubric/__init__.py`, `rubric/README.md`
- Test: `tests/rubric/test_calibration.py`, `tests/dashboard/test_new_rubric.py`

**Interfaces:**
- Consumes: `skill.load("calibrate").build`, `skill.section(SKILL.md, "## Step 7")`, `rounds.agent_paragraphs`, `grade.context_fingerprint/read_notes`, `activity_log.read(a, "rubric_delivered")`, `dilemmas.add/decide`, `draft.open_draft`.
- Produces:
  - `calibration.MIN_GRADED = 50`; `eligible(a_dir) -> {"graded", "needed", "ok"}` (ok when graded ≥ 50 or every submission is graded); `notes_for(a_dir) -> list[dict]`; `run_calibration(a_dir, job: Job, *, by: str, role=claude_jobs.run_role) -> dict`
  - `schemas.CALIBRATION = {voices: str, patches: [patch], questions: [str]}`
  - POST `/api/new/rubric/calibrate` (`"can:rubric"`) → job; `state["calibration"] = eligible(...)`

- [ ] **Step 1: Write the failing tests**

```python
def test_not_before_fifty_graded_works(...): ...
def test_only_notes_of_the_current_rubric_count(...): ...     # rubric_fp match; with no fp at all, graded_at ≥ the last delivery
def test_patches_become_dilemmas_and_apply_on_yes(assignment, fake_roles, fake_render):
    # one "add" patch → a dilemma with options ["להוסיף למחוון", "לא"]; decide with the first → the row is in the draft
def test_a_points_question_changes_no_points(...): ...       # a dilemma without a patch; section points unchanged
def test_an_imported_rubric_cannot_be_calibrated(...): ...   # ValueError "כיול צריך מחוון שנבנה מ-rubric.json"
```

- [ ] **Step 2: Run to see them fail** → FAIL.
- [ ] **Step 3: Implement** inside `draft.holding`; the draft is opened from the approved rubric when there is none; `calibrate.build(notes, rubric, labels)` gives the input; paragraphs of `grader-*.md` and `findings.md` for the questions with most uncovered mistakes; model `SONNET`; `Draft/Rounds/calibration-N.json`; step "dilemmas"; the changelog line "כיול מ-N דוחות: +a שורות, k ניסוחים" when its dilemmas are decided. The `approved` phase gets the prototype's calibration panel ("כיול מ-N עבודות שנבדקו", "לכיול ←", "≈ 15–25K טוקנים"), disabled with "עוד N עבודות" before 50.
- [ ] **Step 4: Run the tests** → PASS.
- [ ] **Step 5: Commit** — `git commit -m "rubric: calibration from graded works, through the dilemma screen (item 22)"`

### Task 16: Learned-rule proposals for the course (item 23)

**Files:**
- Create: `rubric/learned.py`
- Modify: `dashboard/permissions.py` (`COURSE_MANAGE`), `dashboard/new_rubric.py`, `website/new/{api.js,model.js,app.js}` (a panel in `courseSettingsView`), `tests/new_ui/fake_folder.py` (3 `grade_edit` events lowering one question in Assignment 0 and a course-wide decision in Assignment 1), `rubric/__init__.py`, `rubric/README.md`
- Test: `tests/rubric/test_learned.py`, `tests/dashboard/test_permissions.py`, `tests/dashboard/test_new_rubric.py`, `tests/new_ui/model_test.js`

**Interfaces:**
- Consumes: `dilemmas.read`, `activity_log.read(a, "grade_edit")`, `course_settings.read/save`, `claims.file_name`, `access.manages`.
- Produces:
  - `permissions.COURSE_MANAGE = "manage:course"`: `allowed` returns `access.manages(person, course)` when the course is known, False otherwise
  - Proposal: `{"id", "kind": "dilemma"|"edits", "text", "from": assignment name, "count"?, "label"?, "direction"?, "reasons"?: [str]}`
  - `learned.REPEATS = 3`; `proposals(course_dir) -> list[dict]`; `accept(course_dir, id: str, text: str, who: str) -> dict` (the new course settings); `dismiss(course_dir, id: str, who: str) -> None`
  - GET `/api/new/rubric/learned?course=` (`"can:rubric"`); POST `/api/new/rubric/learned` `{course, id, action: "accept"|"dismiss", text?}` (`COURSE_MANAGE`); both refuse an `assignment` key (400), like `/api/new/course-settings`
  - `NM.proposalLine(p) -> string`

- [ ] **Step 1: Write the failing tests**

```python
def test_a_course_decision_is_a_proposal(course_dir, ...): ...
def test_three_edits_of_one_question_in_one_direction_are_a_proposal(...): ...  # two are not
def test_accept_adds_a_learned_rule_and_it_is_not_proposed_again(...):
    learned.accept(course_dir, pid, "לא מורידים על סימון וקטור", "מנהלת")
    assert course_settings.read(course_dir)["learned"][-1]["text"] == "לא מורידים על סימון וקטור"
    assert pid not in [p["id"] for p in learned.proposals(course_dir)]
def test_dismissed_is_gone_for_everyone(...): ...
def test_only_a_manager_of_that_course_accepts(managed, server):
    # manager of Linear Algebra: 200 for LA in 2026-2027/A and 2025-2026/B; 403 for Discrete Mathematics and for
    # "2026-2027/A/Discrete Mathematics/../Linear Algebra"-style spellings; an editor with can:rubric: 403
def test_the_new_need_is_known(): ...    # test_every_need_in_the_table_is_a_known_one passes with COURSE_MANAGE
```

- [ ] **Step 2: Run to see them fail** → FAIL.
- [ ] **Step 3: Implement.** Proposals: (a) dilemmas decided with scope "course" in every assignment of the course; (b) `grade_edit` events grouped by the question whose points changed and the direction, `REPEATS` or more, with up to 5 distinct reasons (already scrubbed by `edit_grade`); without the ids in any `<course>/Learned rule proposals/<name>.json` `{"done": [...]}` and without texts already in `learned`. `accept` saves the whole current settings plus the new learned item `{text, at, by}` through `course_settings.save` and adds the id to the accepter's own file. In `courseSettingsView`: "הצעות לכללים", each with its source and reasons, an editable text, "להוסיף לכללים" / "לא עכשיו" for a course manager, and "מחכה למנהל הקורס" for everyone else.
- [ ] **Step 4: Run the tests** → PASS.
- [ ] **Step 5: Commit** — `git commit -m "new-ui: learned-rule proposals from decisions and repeated edits, accepted by a course manager (item 23)"`

### Task 17: The whole flow, the docs and the final checks

**Files:**
- Create: `tests/integration/test_rubric_flow.py`
- Modify: `rubric/README.md`, `grading/README.md`, `dashboard/README.md`, `website/new/README.md` (routes, phases, permissions, the fake server's new screens), `.claude/skills/rubric-builder/README.md` ("the site builds too, the same way"), `CLAUDE.md` (a repo-layout row for `rubric/`, the rubric-builder row's delivery line)

**Interfaces:**
- Consumes: everything above. Produces: nothing new.

- [ ] **Step 1: Write the failing test** `test_a_rubric_from_build_to_calibration_with_a_fake_claude`: on a temp data folder of 60 works (`MIN_GRADED` kept at 50): `build.run` (fake roles) → decide one dilemma → `run_samples` (fake ask) → `edit.approve` (fake render, `publish` into a temp skills folder) → `grade_assignment` with a fake ask → `stale_works` empty → a remark round with one patch accepted → approve again → `stale_works["older"]` lists the unapproved works → `run_calibration` → a calibration dilemma decided → the row is in the draft. Throughout: no `.jpg` under the data folder, and `paths.data_dir() / USAGE_LOG` has only `purpose` "rubric" and "grade" lines.
- [ ] **Step 2: Run it** — `$PY -m pytest tests/integration/test_rubric_flow.py -q` → FAIL until the pieces connect; fix only wiring.
- [ ] **Step 3: Update the docs listed above.** Each README's `## ממשק` lists the new files it reads and writes.
- [ ] **Step 4: Run everything** — `$PY -m pytest -q` → all pass; the byte-identical check in Global Constraints → empty; `$PY -m tests.new_ui.serve --port 8766` with `--access manager`, `--access editor --can grade,review` and `--access viewer`: every phase (start, building, interrupted, dilemmas, samples, approve, approved, delivered), the tex panel, the remarks and round panels, the stale panel in grading and the proposals in course settings show with made-up data, and the refused actions are hidden or refused.
- [ ] **Step 5: Commit** — `git commit -m "rubric: the whole flow with a fake Claude, and the docs"`

---

## Self-review

- **Spec coverage:** items 11 (Task 1), 12 (3), 13 (5), 14 (8, 9), 15 (6), 16 (7), 17 (10), 18 (11), 19 (12), 20 (13; publish also on approve), 21 (14), 22 (15), 23 (16). Rulings 1–4, 6–9 and 12 are in R1–R15 and the tasks; 2 → `buildDefaultY` + confirm; 3 → Dilemmas path and R5/R13; 7 → Task 14 never automatic; 9 → R9 and the Agents copy; 12 → every Claude action shows its cost first. Outside this plan: items 1–10 (Plan A), 24–27 (Phase 4).
- **Types:** `run_role` signature is used the same way in Tasks 8, 10, 11, 15; `draft.writing/holding` in 6, 7, 10, 11; `deliver.from_draft` + `deliver.deliver` in 6 and 11; `edit.approve(publish=)` in 6 and 13; `new_jobs.start(kind, key, fn)` everywhere.
- **Approved:** the engine, the `SKILL.md` Step 5 change (ruling 1) and the rest of this plan: Ori approved everything (Matan, 2026-12-26). R7's always-on `rubric_fp` and R9's silent 14-day deletion therefore stay as built.
