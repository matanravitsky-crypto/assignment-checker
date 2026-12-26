# /new Phases 0–1 (Plan A) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Everything the server can already do is reachable from `/new` (Phase 0, audit build-order items 1–8), and an assignment's details and materials (questions, rules, max grade, points, exercise sheet, official solution) are filled from `/new` instead of by hand or by Claude (Phase 1, items 9–10).

**Architecture:** Phase 0 is wiring: each existing route gets an `NA.*` method (website/new/api.js), its pure logic an `NM.*` function (model.js, Node-tested), and a panel or screen in app.js with its "מה קורה כאן" (`LG`). The one Phase 0 behaviour the existing routes lack (regrading works others took) is a new route, `/api/new/regrade`. Phase 1 adds two routes, `/api/new/details` and `/api/new/material`, in two new modules that `dashboard/new_api.py` calls, then one screen, `#details`, that uses both. The made-up folder (`tests/new_ui/fake_folder.py`) and test server (`serve.py`) grow so every new panel shows with made-up data on port 8766.

**Tech Stack:** Python 3.12 (http.server, pymupdf, pytest), plain browser JS (no build), Node for the JS tests.

**Spec:** `docs/superpowers/specs/2026-12-20-new-ui-design.md`, its addendum `docs/superpowers/specs/2026-12-20-new-ui-design.md (תוספת 22.12)` (the rulings table is binding), and the audit `.superpowers/sdd/2026-12-21-new-ui/audit.md` (Part 1 rows named below by their ids, Part 3 build order items 1–10).

## Global Constraints

- Branch `new-ui` only. Nothing reaches `main` until Matan says "להעביר". No push, no PR.
- These files stay byte-identical to `origin/main`: `website/index.html`, `website/app.js`, `website/styles.css`, `dashboard/actions.py`, `dashboard/auth.py`, `website/auth.js`, `website/access.js`. Check before every commit: `git diff $(git merge-base origin/main HEAD) --stat -- website/index.html website/app.js website/styles.css dashboard/actions.py dashboard/auth.py website/auth.js website/access.js` prints nothing.
- Shared code (`grading/`, `moodle/`, `dashboard/`) only grows: a new function, constant or module, or a new parameter whose default keeps today's behaviour, each with tests. A course without settings is graded and sent to Moodle exactly as today. Existing endpoints keep their behaviour; new ones only under `/api/new/`.
- New server routes go in `dashboard/new_api.py` (or a new module it calls) under `/api/new/`, each listed in `dashboard/permissions.py` GET **and** POST tables with the narrowest role that fits, with gate tests: a person of one course cannot reach another, in any semester, by any path spelling. Courses are named by their id `<year>/<semester>/<course>` (`paths.course_id`), resolved only through `new_api._course_dir` / `_assignment`.
- "Claude never touches Moodle" (Ori, 2026-11-16). This plan adds no new Claude run. The ones it wires (grading, the report suggestion) already run headless like `grading/claude_cli.py`. `/new` never calls `api/ready/check`, because that runs Claude in Chrome. Tests use fakes (`tests/fakes.py` pattern, monkeypatch). Tests never run the real claude, Chrome or Moodle and never use port 8765.
- The repo is public: no student data, names, ID numbers or emails in git or logs; numbers only. Fake people are `fake_folder.ME` / `OTHER`.
- `/new`: pure logic in `model.js` (`NM`) with Node tests in `tests/new_ui/model_test.js`; the server only through `api.js` (`NA`, tests in `api_test.js`); screens in `app.js`; look in `new.css`. Hebrew RTL. Every new panel or screen has its short "מה קורה כאן" (`LG` entry, ≤ 4 lines). A button a person may not use is disabled and shows the reason (`NM.MAY`, `NM.ACT_THING`), as today.
- `tests/new_ui/fake_folder.py` and `serve.py` show every new panel with made-up data (`python -m tests.new_ui.serve --port 8766`, never 8765).
- Commands, from the repo root (`PY` = `../assignment-checker/.venv/Scripts/python.exe`): `PY -m pytest <path> -q`; `node tests/new_ui/model_test.js`; `node tests/new_ui/api_test.js` (both also run by `tests/new_ui/test_model.py`). Every existing test passes unchanged, with one exception: each route task edits the expected set in `tests/dashboard/test_permissions.py::test_every_address_of_the_new_interface_is_in_the_table`, which that test itself asks for.
- Commit messages end with a blank line and `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Each task updates `website/new/README.md` (its route or screen, one line) in its own commit.

## Review Focus

1. **Two runs at once** (a second click, or "בדוק שוב" while a grading run of that assignment is going on this computer): the second is refused with 409 and nothing starts or is written; the running job is untouched. Tests: Task 2 `test_regrade_refuses_while_grading_runs`, Task 11 `test_details_are_refused_while_grading_runs`, Task 12 `test_a_solution_is_refused_while_grading_runs`.
2. **Questions or points changed after works were graded**: once any work has a grade, the questions (labels) cannot change. Points or the max grade change only after the person acknowledges the exact count of works graded on the old ones. Nothing is regraded by itself. Test: Task 11 `test_points_after_grading_need_the_count_acknowledged`.
3. **A wrong material file** (a `.md`/`.txt`, a non-PDF named `.pdf`, empty, over 30 MB, a page beyond the end): refused before anything is written, and the file already there stays as it was. Test: Task 12 `test_a_bad_file_is_refused_and_nothing_changes`.
4. **Working in an earlier semester's folder of the same course**: every write lands in the semester asked for, never the current one. Tests: Task 11 `test_details_land_in_the_semester_asked`, Task 12 `test_material_lands_in_the_semester_asked`.
5. **A teammate's server older than this branch** (it answers 404 on `/api/new/*` until its hourly self-update): every new `NA` call to `/api/new/` turns 404 into "צריך עדכון של המערכת במחשב הזה". The panel shows that line, not a blank or an exception. Test: Task 2 `new /api/new routes: 404 says the system needs an update` in `api_test.js`, extended by Task 13.

## Audit items → tasks (Plan B refers to these)

| Audit | Task | What Plan B may use |
|---|---|---|
| L1, L2 (item 1) | 1 | `NA.ready`, `NA.claudeInstall`, `NA.claudeLogin`, `NM.readyStep` |
| F4, F6 (item 2) | 2 | `POST /api/new/regrade`, `NA.regrade`, `NM.regradable`, `NM.regradeBody` |
| G5 (item 3) | 3 | `NM.reviewHanded`, `NM.reviewBody` (sends `submitted` when changed) |
| H1 (item 4) | 4 | `NA.copyingStart`, `NM.copyingView` |
| J9, J10, I1, I2 (item 5) | 5 | `NA.refresh`, `NA.openFolder`, `NA.integrity`, `NA.integrityFix`, `NM.admin` |
| A1–A3 (item 6) | 6 | `NA.courseOptions`, `NA.addCourse`, `NM.addCheck`, `NM.addBody` |
| J7, J3 (item 7) | 7 | `NA.verifyStart`, `NM.pullOwner` |
| F8, G6, H4 (item 7) | 8 | `NM.usageLine`, `NM.readyComments`, `NM.activity` |
| H2, H3 (item 8) | 9 | `#stats`, `NA.stats`, `NA.reportCtx` |
| B6 (item 8) | 10 | `NA.reference`, `NA.saveReference`, `NM.REF_FIELDS` |
| A5, B4 (item 9) | 11, 13 | `GET/POST /api/new/details`, `NA.details`, `NA.saveDetails`, `NM.detailsBody` |
| B1, B2 (item 10) | 12, 13 | `GET/POST /api/new/material`, `NA.material`, `NA.uploadMaterial`, `NM.materialsReady` |

## Rulings made here (spec questions)

- **F6** goes through a new `/api/new/regrade`, not an `others` flag on `/api/grade` (the audit's suggestion), because existing endpoints keep their behaviour. `others=True` is passed only when **every** asked number is in `grading.review_queue` (the CLI's `--review` meaning). Approved works are refused.
- **L1/L2** cover install and sign-in only. Pull and return are by pasted script (rulings), so `/new` never calls the Chrome/Moodle check (`/api/ready/check`).
- **H1** is a button (ruling #5). In a course whose Moodle grade is by submission (identical work = 0), if the check never ran or is stale, the panel says that no work is zeroed for copying until it runs.
- **A5** writes only `questions`, `submission_rules`, `max_grade`, the rubric points and `points_confirmed`. It never writes `id`, `name`, `title`, `due`, `moodle_grade`, `grading_options` or the key's points; the pull and the rubric skills own those. **B4** writes the points as `rubric.questions[].points` (rubric-builder Step 5.1's override), and a string `rubric` moves to `rubric.notes`. When there is an official key, the points come from the key and are not written here.
- **B1/B2** take PDF only. The sheet is `<פדגוגי or Pedagogy>/Exercise sheet N - <topic>.pdf`. The solution is `<assignment>/Official solution.pdf`, cut to the asked pages in Python (pymupdf). A replaced file moves to `<assignment>/Earlier material/<YYYY-MM-DD HH-MM-SS>/` (new constant `paths.EARLIER_MATERIAL`); nothing is deleted. Reading the page from Moodle (audit C0) stays out (ruling #13).
- **H3** loads the existing `website/report.js` dialog unchanged in `/new` instead of porting it. No site calls `/api/report/edits`, so it stays unwired.
- **Permissions:** `/api/new/regrade` GET and POST `can:grade`; `/api/new/details` and `/api/new/material` GET `SIGNED`, POST `can:rubric`.
- **G5's made-up data** is a new `Assignment 3` with a Moodle-by-submission policy in the current semester, so no existing fake-folder test changes.

## Files

| File | Change |
|---|---|
| `dashboard/new_api.py` | routes `/api/new/regrade` (T2), `/api/new/details` (T11), `/api/new/material` (T12); `_grading_here` (T11) |
| `dashboard/new_details.py` | new (T11): view and save of an assignment's details |
| `dashboard/new_material.py` | new (T12): view and save of the sheet and the official solution, `cut_pages` |
| `dashboard/permissions.py` | the three routes, GET and POST |
| `grading/__init__.py` | `INTERFACE["grade"]` + `"review_queue"` (T2) |
| `moodle/paths.py` | `EARLIER_MATERIAL = "Earlier material"` (T12) |
| `website/new/{api.js,model.js,app.js,new.css,index.html,README.md}` | per task |
| `tests/dashboard/{test_new_api.py,test_permissions.py}` | route and gate tests |
| `tests/new_ui/{model_test.js,api_test.js,fake_folder.py,serve.py,test_fake_folder.py}` | per task |
| `tests/new_ui/test_screens.py` | new (T1): every `LG` key a screen uses is written |

---

### Task 1: This computer's Claude readiness (L1, L2)

**Files:**
- Modify: `website/new/api.js`, `website/new/model.js`, `website/new/app.js`, `website/new/new.css`, `tests/new_ui/serve.py`
- Create: `tests/new_ui/test_screens.py`
- Test: `tests/new_ui/model_test.js`, `tests/new_ui/api_test.js`, `tests/new_ui/test_fake_folder.py`

**Interfaces:**
- Consumes: `GET /api/ready?course&assignment` (STAFF; `actions.readiness`: `{installed, logged_in, login_running, installing, message, ...}`), `POST /api/claude/install` `{}`, `POST /api/claude/login` `{restart}` (both STAFF; `{started, running, message}`).
- Produces: `NA.ready(A) → Promise<dict>`, `NA.claudeInstall() → Promise<dict>`, `NA.claudeLogin(restart: boolean)`; `NM.READY_POLL_MS = 3000`, `NM.READY_GIVE_UP_MS = 600000` (actions `LOGIN_MINUTES`), `NM.readyStep(d) → {step: "unknown"|"installing"|"install"|"logging"|"login"|"ok", text: string, busy: boolean}`; `serve.py --claude none|out|in` (default `none`, today's behaviour); `tests/new_ui/test_screens.py::NEW_KEYS`.

- [ ] **Step 1: Write the failing tests**

`model_test.js`:
```js
test("readyStep: install, then sign-in, then ready; a running one is busy", () => {
  const s = (d) => NM.readyStep(d).step;
  assert.strictEqual(s(null), "unknown");
  assert.strictEqual(s({ installed: false, installing: true }), "installing");
  assert.strictEqual(s({ installed: false }), "install");
  assert.strictEqual(s({ installed: true, logged_in: false, login_running: true }), "logging");
  assert.strictEqual(s({ installed: true, logged_in: false }), "login");
  assert.strictEqual(s({ installed: true, logged_in: true }), "ok");
  assert.strictEqual(NM.readyStep({ installed: true, logged_in: false, login_running: true }).busy, true);
  assert.strictEqual(NM.readyStep({ installed: true, logged_in: true }).busy, false);
  assert.ok(NM.readyStep({ installed: false }).text.includes("Claude Code"));
});
```
`api_test.js` (fetch replaced, as the file's `asked` helper does):
```js
test("readiness: GET api/ready for the assignment, install and sign-in by POST; never the Chrome check", async () => {
  // NA.ready(A) → GET "api/ready?course=2026-2027%2FA%2FLinear%20Algebra&assignment=Assignment%200"
  // NA.claudeInstall() → POST "api/claude/install" body {}
  // NA.claudeLogin(true) → POST "api/claude/login" body {restart: true}
  assert.ok(!fs.readFileSync(API_JS, "utf8").includes("ready/check"));
});
```
`test_screens.py`:
```python
NEW_KEYS = {"ready"}

def test_every_what_happens_here_key_is_written():
    src = (ROOT / "website" / "new" / "app.js").read_text(encoding="utf-8")
    defined, used = lg_keys(src)   # the keys of `const LG = {...}`; those passed to lgBtn/lgBox or `lg:`
    assert used - defined == set()
    assert NEW_KEYS <= defined
```
`test_fake_folder.py`: `test_the_test_server_fakes_claude_install_and_sign_in`. A child process like `_SERVER_CHECK` (a new `_CLAUDE_CHECK` script) runs `serve` with `--claude none` and checks, in order:
1. `GET /api/ready` (course `LA_ID`, assignment `GRADED`) → `installed is False`.
2. `POST /api/claude/install` → 200, then `installed is True and logged_in is False`.
3. `POST /api/claude/login` → 200, then `logged_in is True`.
4. `actions.subprocess.Popen` was never called (serve's `refuse` raised nothing).

- [ ] **Step 2: Run them and see them fail**

Run: `node tests/new_ui/model_test.js; node tests/new_ui/api_test.js; PY -m pytest tests/new_ui/test_screens.py tests/new_ui/test_fake_folder.py -q -k "claude or what_happens"`
Expected: FAIL (`NM.readyStep is not a function`, `NA.ready` undefined, `ready` not in LG, `--claude` unknown).

- [ ] **Step 3: Implement**

- `api.js`: the three methods (same bodies as `website/app.js` `readyUrl`, `startReadyInstall`, `startReadyLogin`).
- `model.js`: `readyStep` with the order of the test. Texts:
  - install: "Claude Code לא מותקן במחשב הזה."
  - installing: "מתקין את Claude Code… (כדקה)"
  - login: "Claude Code מותקן, אבל לא מחובר לחשבון שלך."
  - logging: "נפתח דף התחברות בדפדפן. אחרי ההתחברות זה יתעדכן לבד."
  - ok: "Claude Code מחובר. אפשר לבדוק עבודות מהמחשב הזה."
- `app.js`:
  - A panel "המחשב הזה מוכן לבדיקה" (`lg: "ready"`) at the top of `gradeView`, shown when `NM.readyStep(d).step !== "ok"`.
  - Buttons by `data-act`: `ready-install` opens an in-place yes ("להתקין את Claude Code במחשב הזה? ההתקנה הרשמית של Anthropic, כדקה.") with `ready-install-yes`; `ready-login`; `ready-login-again` (`claudeLogin(true)`).
  - While `busy`, poll `NA.ready` every `READY_POLL_MS`. Stop when the route leaves `#grade`, after `READY_GIVE_UP_MS`, or when it is no longer busy.
  - The nav's Claude dot links to `#grade` (not `../`).
  - The four acts go in `NM.ACT_THING.grade`.
  - The panel is hidden from a person with no staff role (`/api/ready` is STAFF): if `NM.denied(me, "grade")` is non-empty, no panel.
- `LG.ready`: install, sign-in to your own account, why (grading here runs through this computer's Claude Code), and that Moodle and Chrome are not needed for this.
- `serve.py`: `--claude {none,out,in}` sets a module-level `CLAUDE = {"installed", "logged_in"}`. In `patch`:
  - `claude_code.find_claude` / `claude_driver.find_claude` return a fake path only when installed.
  - `auth_status` reads `CLAUDE`.
  - `actions.start_claude_install` / `start_claude_login` are replaced with fakes that flip `CLAUDE`, call `actions._drop_status_cache()` and return `{"started": True, "running": False, "message": "שרת בדיקה: ..."}`. Nothing is run.

- [ ] **Step 4: Run the tests and see them pass**

Run: the Step 2 command, then `PY -m pytest tests/new_ui -q`
Expected: PASS.

- [ ] **Step 5: Look at it on 8766**

Run: `PY -m tests.new_ui.serve --port 8766 --claude none` → `http://127.0.0.1:8766/new/#grade`: the panel, install yes, then sign-in, then it disappears. Same with `--claude in`: no panel.

- [ ] **Step 6: Commit** (after the byte-identity check)

```bash
git add website/new/api.js website/new/model.js website/new/app.js website/new/new.css website/new/README.md tests/new_ui/serve.py tests/new_ui/test_screens.py tests/new_ui/model_test.js tests/new_ui/api_test.js tests/new_ui/test_fake_folder.py
git commit -m "new-ui: install and sign in Claude Code from /new (L1, L2)"
```

---

### Task 2: Regrade one work and the manual queue (F4, F6)

**Files:**
- Modify: `dashboard/new_api.py`, `dashboard/permissions.py`, `grading/__init__.py`, `website/new/{api.js,model.js,app.js}`
- Test: `tests/dashboard/test_new_api.py`, `tests/dashboard/test_permissions.py`, `tests/new_ui/model_test.js`, `tests/new_ui/api_test.js`

**Interfaces:**
- Consumes: `actions.start_grading(root, course, assignment, numbers, **opts)` (raises `grading.NoApiKey`, `grading.NoRubric`, and `RuntimeError` when a run is going); `grading.review_queue(a_dir) -> list[str]`, `grading.read_grades`, `grading.is_approved`, `grading.submission_numbers`; `NM.gradeBody(a, ids, saved)`.
- Produces:
  - `GET /api/new/regrade?course&assignment` → `{"queue": [numbers]}`.
  - `POST /api/new/regrade` body `{course, assignment, ids, model, parallel, sendSolution, instructions}` → `actions.grade_status()` with 202. Errors: 400 for bad ids, approved works or a bad model (`{"error", "noKey": true}` for `NoApiKey`); 404 for an unknown number; 409 when a run is going.
  - `permissions.GET/POST["/api/new/regrade"] = "can:grade"`.
  - `NA.regrade(body)`, `NA.regradeQueue(A)`.
  - `NM.regradable(sub) -> boolean` (`!sub.approved && sub.status !== "grading" && (sub.score != null || !!sub.failed)`), `NM.regradeBody(a, ids, saved)` (= `gradeBody`).
  - In `test_permissions.py`: `NEW_ROUTES` (list of `(method, path, extra_body)`) and `NEW_MATRIX_2`, which Tasks 11 and 12 extend.

- [ ] **Step 1: Write the failing server tests** (`tests/dashboard/test_new_api.py`; `actions.start_grading` monkeypatched to a recorder returning `{"running": True}`; the queue made with `grading.write_notes` and `moodle.grades.update_own`)

```python
def test_regrade_passes_others_only_for_the_manual_queue(server, root, monkeypatch):
    # 0002: graded with a review note; 0003: failed (note "error", no grade) → the queue is ["0002", "0003"]
    st, got = call(server, "GET", f"/api/new/regrade?course={quote(COURSE)}&assignment={quote(HW)}")
    assert st == 200 and got == {"queue": ["0002", "0003"]}
    assert post_regrade(["0002", "0003"]) == 202 and calls[-1]["others"] is True
    assert post_regrade(["0001", "0002"]) == 202 and calls[-1]["others"] is False
    assert calls[-1]["numbers"] == ["0001", "0002"] and calls[-1]["model"].startswith("claude-")

def test_regrade_refuses_approved_works_and_unknown_numbers(server, root, monkeypatch):
    # 0001 approved by "יוסי (PC) ..." → 400, its number in the error; "0099" → 404; [] / ["1a"] / "0001" → 400
    assert calls == []

def test_regrade_refuses_while_grading_runs(server, root, monkeypatch):
    # start_grading raises RuntimeError("בדיקה אחרת כבר רצה...") → 409 with that text; nothing written under the assignment
```

- [ ] **Step 2: Write the failing gate tests** (`tests/dashboard/test_permissions.py`)

- Change the expected set of `test_every_address_of_the_new_interface_is_in_the_table` to `{"/api/new/reviewed", "/api/new/course-settings", "/api/new/regrade"}`.
- `NEW_MATRIX_2 = [("GET", nq("/api/new/regrade", assignment=HW), YES, YES, NO, YES), ("POST", "/api/new/regrade", YES, YES, NO, YES)]` and `test_each_role_reaches_only_what_it_may_in_the_new_routes`. It works like the existing matrix test, with `start_grading` monkeypatched and POST body `{"course": COURSE, "assignment": HW, "ids": ["0001"]}`.
- `NEW_ROUTES = [("GET", "/api/new/regrade", None), ("POST", "/api/new/regrade", {"ids": ["0001"]})]` and `test_new_routes_keep_to_the_course_in_every_semester`, parametrized over `NEW_ROUTES`, with fixture `semesters`, as `MANAGER`:
  - For `target in (DMID, OTHER_DMID)` and every `spelled in _spellings(target, root)`: status `== (404 if permissions.course_of(path, {"course": spelled}) == LA else 403)`.
  - The assignment climbs: `(COURSE, f"{UP}/{target}/{HW}") → 403` and `(target, f"{UP}/{COURSE}/{HW}") → 404`.
  - A snapshot of every file under `root` (relative path → size, mtime) is the same afterwards, and `start_grading` was never called.

- [ ] **Step 3: Write the failing JS tests**

```js
test("regradable: a failed or graded work that is not approved and not being graded", () => {
  assert.strictEqual(NM.regradable({ status: "graded", score: 70, approved: false }), true);
  assert.strictEqual(NM.regradable({ status: "pulled", score: null, failed: "Claude לא ענה" }), true);
  assert.strictEqual(NM.regradable({ status: "graded", score: 70, approved: true }), false);
  assert.strictEqual(NM.regradable({ status: "grading", score: 70 }), false);
  assert.strictEqual(NM.regradable({ status: "pulled", score: null }), false);
});
test("regradeBody is the grade body: the same model, parallel, solution and instructions", () => {
  assert.deepStrictEqual(NM.regradeBody(A, ["0002"], null), NM.gradeBody(A, ["0002"], null));
});
```
`api_test.js`: `NA.regrade(b)` → POST `api/new/regrade` with `b`; `NA.regradeQueue(A)` → GET `api/new/regrade?course=…&assignment=…`; and
```js
test("new /api/new routes: 404 says the system needs an update", async () => {
  // fetch answers 404 {} for each NEW_API_CALLS entry ([NA.regrade, b], [NA.regradeQueue, A] here; Task 13 adds its four)
  // → NA.describeError(e) === "צריך עדכון של המערכת במחשב הזה"
});
```

- [ ] **Step 4: Run and see them fail**

Run: `PY -m pytest tests/dashboard/test_new_api.py tests/dashboard/test_permissions.py -q -k "regrade or new_routes or new_interface"; node tests/new_ui/model_test.js; node tests/new_ui/api_test.js`
Expected: FAIL (404 "הכתובת לא נמצאה", missing table entries, missing NM/NA functions).

- [ ] **Step 5: Implement**

- `grading/__init__.py`: add `"review_queue"` to `INTERFACE["grade"]` (one name; `tests/test_modularity.py` passes).
- `new_api.py`:
  - In `get`, `/api/new/regrade` → `{"queue": grading.review_queue(a_dir)}`.
  - In `post`, `_regrade(root, body) -> tuple[dict, HTTPStatus]`:
    1. `_assignment` first.
    2. `ids` must be a non-empty list of ≤ `MAX_NUMBERS` digit strings, each in `submission_numbers`.
    3. Approved ones are refused ("עבודה שאושרה לא נבדקת שוב: 0001").
    4. `model`, `parallel` (1–20), `instructions` (≤ 5000) and `sendSolution` (default true) are validated exactly as `web_server.py`'s `/api/grade` does.
    5. `others = set(ids) <= set(review_queue)`.
    6. Call `actions.start_grading(root, course, assignment, ids, model=..., parallel=..., instructions=..., send_solution=..., others=others)` → 202.
  - Import grading the way `dashboard/actions.py` does.
- `permissions.py`: both tables, `"can:grade"`.
- `api.js`, `model.js`: as Interfaces.
- `app.js`:
  - In `workView`: a "לבדוק שוב עם Claude" button (`data-act="regrade-one"`) when `NM.regradable(sub)`, with the line "הציון וההערות של העבודה יוחלפו בבדיקה החדשה".
  - In `reviewView`: "בדוק שוב את כל התור (N)" (`regrade-queue`, N from `NA.regradeQueue`), asking for a yes first ("גם עבודות שבודקים אחרים לקחו; הן נשארות רשומות עליהם").
  - Both follow the run with the existing `NA.gradeStatus` loop, and both acts go in `NM.ACT_THING.grade`.

- [ ] **Step 6: Run and see them pass**

Run: `PY -m pytest tests/dashboard tests/test_modularity.py tests/new_ui -q; node tests/new_ui/model_test.js; node tests/new_ui/api_test.js`
Expected: PASS.

- [ ] **Step 7: Look at it on 8766**: `#review` of Assignment 0 shows "בדוק שוב את כל התור" (the unreadable works, some taken by יוסי). A graded, unapproved work shows "לבדוק שוב עם Claude", and serve's fake Claude regrades it.

- [ ] **Step 8: Commit** (after the byte-identity check)

```bash
git add dashboard/new_api.py dashboard/permissions.py grading/__init__.py website/new tests/dashboard/test_new_api.py tests/dashboard/test_permissions.py tests/new_ui/model_test.js tests/new_ui/api_test.js
git commit -m "new-ui: regrade a work or the whole manual queue from /new (F4, F6)"
```

---

### Task 3: "מה הוגש" on graded works (G5)

**Files:**
- Modify: `website/new/model.js`, `website/new/app.js`, `website/new/new.css`, `tests/new_ui/fake_folder.py`
- Test: `tests/new_ui/model_test.js`, `tests/new_ui/test_fake_folder.py`

**Interfaces:**
- Consumes: `NM.handedOf`, `NM.handedSet`, `NM.courseOf`, `NM.courseGroups`; `/api/review` `submitted` (existing); state `coursePolicy`, `courseGrade`, `submitted`.
- Produces:
  - `NM.reviewHanded(a, sub, d, which) -> draft`: seeds `d.handed` from `handedOf` when absent, then applies `handedSet`.
  - `NM.reviewBody` sends `submitted: d.handed` whenever `d.handedChanged`; otherwise it is exactly as today.
  - `NM.isChanged(sub, d)` is also true when `d.handedChanged`.
  - `fake_folder`: `POLICY = "Assignment 3 - Linear Equations"`, `N_POLICY = 8`, `PART_HANDED = {"0003", "0006"}`; `fake_answer(..., not_handed: tuple[int, ...] = ())`.

- [ ] **Step 1: Write the failing tests**

```js
test("a graded work under a course policy: the toggles change the Moodle grade and are sent", () => {
  const a = { ...policyA }, sub = { id: "0004", status: "graded", score: 80, courseGrade: 100, submitted: [true, true, true, true] };
  const d = NM.reviewHanded(a, sub, {}, "1");            // the second question off
  assert.strictEqual(d.handedChanged, true);
  assert.ok(NM.courseOf(a, sub, d) < 100);
  assert.deepStrictEqual(NM.reviewBody(a, sub, d).submitted, d.handed);
  assert.strictEqual(NM.isChanged(sub, d), true);
});
test("nobody touched the toggles: the body is today's (no submitted when the work has a course grade)", () => {
  assert.strictEqual("submitted" in NM.reviewBody(policyA, gradedWithCourseGrade, {}), false);
});
```
`test_fake_folder.py`:
```python
def test_slot_3_grades_moodle_by_what_was_handed_in(state):
    a = _course(state, fake_folder.LA_ID)[3]
    assert a["folder"] == fake_folder.POLICY and a["coursePolicy"]["perQuestion"] == "any"
    assert len(a["subs"]) == fake_folder.N_POLICY and all(s["courseGrade"] is not None for s in a["subs"])
    assert {s["id"] for s in a["subs"] if not all(s["submitted"])} == fake_folder.PART_HANDED
```

- [ ] **Step 2: Run and see them fail** — `node tests/new_ui/model_test.js; PY -m pytest tests/new_ui/test_fake_folder.py -q -k slot_3` → FAIL.

- [ ] **Step 3: Implement**
- `model.js` as Interfaces.
- `app.js`: in `workView` of a graded work when `A.coursePolicy`:
  - The same "מה הוגש" chips as `firstGradeHTML`'s `fg-handed` (`data-act="rv-handed"`, `data-which="all"|<group>`).
  - The line "הציון שיעלה למודל: N" from `NM.courseOf`.
  - Saved by the existing save.
- `fake_folder.py`: build `POLICY` like Assignment 0:
  - seed 17, pulled `"2026-11-28T00:10:00"`, due `"2026-11-27T23:59:00"`, RUBRIC0;
  - its details add `"moodle_grade": {"basis": "submission", "per_question": "any"}`;
  - all works are graded by ME;
  - the works in `PART_HANDED` answer their last question with `"submitted": False`.

- [ ] **Step 4: Run and see them pass** — `node tests/new_ui/model_test.js; PY -m pytest tests/new_ui -q` → PASS (all existing fake-folder tests unchanged).

- [ ] **Step 5: Look at it on 8766**: Assignment 3, a work, the chips. Turning one off changes "הציון שיעלה למודל".

- [ ] **Step 6: Commit**

```bash
git add website/new tests/new_ui/fake_folder.py tests/new_ui/model_test.js tests/new_ui/test_fake_folder.py
git commit -m "new-ui: what was handed in, on graded works of a course graded by submission (G5)"
```

---

### Task 4: Copying check (H1)

**Files:**
- Modify: `website/new/{api.js,model.js,app.js,new.css}`, `tests/new_ui/fake_folder.py`
- Test: `tests/new_ui/model_test.js`, `tests/new_ui/api_test.js`, `tests/new_ui/test_fake_folder.py`, `tests/new_ui/test_screens.py`

**Interfaces:**
- Consumes:
  - `POST /api/copying {course, assignment}` (can:grade, 202 or 409).
  - `GET /api/copying` (STAFF: `{running, done, total, summary, error, course, assignment}`).
  - State `a.copying`: `{checkedAt, by, summary, checked, pairs: [{a, b, level, reasons: [{kind, pages}]}], stale}` or null.
  - `a.coursePolicy`.
- Produces:
  - `NA.copyingStart(A)`, `NA.copyingStatus()`.
  - `NM.COPY_KIND`: kind → Hebrew, with the keys of `copying/check.py` `KIND_TEXT`.
  - `NM.copyingView(a, job) -> {state: "never"|"running"|"stale"|"done", text, pairs: [{a, b, strong, why}], warnPolicy: boolean}`.
  - `fake_folder.COPIED = ("0011", "0012")`.

- [ ] **Step 1: Write the failing tests**

```js
test("copyingView: never ran, running, stale, done; the policy warning", () => {
  assert.strictEqual(NM.copyingView({ copying: null }, null).state, "never");
  assert.strictEqual(NM.copyingView(A0, { running: true, course: A0.courseFolder, assignment: A0.folder, done: 3, total: 24 }).state, "running");
  assert.strictEqual(NM.copyingView({ copying: { ...rep, stale: true } }, null).state, "stale");
  const v = NM.copyingView({ copying: rep }, null);
  assert.deepStrictEqual(v.pairs.map((p) => [p.a, p.b, p.strong]), [["0011", "0012", true]]);
  assert.strictEqual(NM.copyingView({ coursePolicy: { perQuestion: "any" }, copying: null }, null).warnPolicy, true);
  assert.strictEqual(NM.copyingView({ coursePolicy: null, copying: null }, null).warnPolicy, false);
});
```
`api_test.js`: `copyingStart(A)` → POST `api/copying` `{course, assignment}`; `copyingStatus()` → GET `api/copying`.
`test_fake_folder.py`:
- `test_slot_0_has_a_copying_pair`: `a0["copying"]["pairs"]` has `{"a": "0011", "b": "0012", "level": "strong"}`.
- `test_copy_kinds_are_the_checks_kinds`: `node -e` prints `Object.keys(NM.COPY_KIND)`, which equals the `copying.check.KIND_TEXT` keys.

`test_screens.py`: `NEW_KEYS |= {"copying"}`.

- [ ] **Step 2: Run and see them fail** → FAIL.

- [ ] **Step 3: Implement**
- `app.js`: a panel "העתקות" (`lg: "copying"`) on `homeView`:
  - "בדוק העתקות" (`data-act="copying-go"`, in `ACT_THING.grade`). No automatic run (ruling #5).
  - While running, "נבדקו done מתוך total…", polling `NA.copyingStatus` every 2 s.
  - The pairs, strong first, each number a link to its work; the summary, and when and by whom.
  - The `warnPolicy` line: "במטלה הזו עבודה זהה לאחרת מקבלת 0 במודל, ובדיקת ההעתקות {לא רצה | לא כוללת הגשות שהגיעו מאז}: אף עבודה לא מאופסת בגלל העתקה עד שבודקים."
- `LG.copying`: what it compares (same file, same document, same page, typed text); no Claude and no tokens; numbers only; a pair is a suspicion for a person to check.
- `fake_folder.py`: right after Assignment 0's works are written, `0012.pdf` gets the bytes of `0011.pdf`. At the end of `build`, `with _as(ME): copying.check_assignment(a0)`.

- [ ] **Step 4: Run and see them pass** — `node tests/new_ui/model_test.js; node tests/new_ui/api_test.js; PY -m pytest tests/new_ui -q` → PASS.

- [ ] **Step 5: Look at it on 8766**: Assignment 0's home shows the pair. Assignment 3 shows the policy warning. "בדוק העתקות" runs (no Claude).

- [ ] **Step 6: Commit**

```bash
git add website/new tests/new_ui
git commit -m "new-ui: the copying check button and its pairs (H1)"
```

---

### Task 5: Sync, open folder, integrity (J9, J10, I1, I2)

**Files:**
- Modify: `website/new/{api.js,model.js,app.js,new.css}`, `tests/new_ui/fake_folder.py`
- Test: `tests/new_ui/model_test.js`, `tests/new_ui/api_test.js`, `tests/new_ui/test_fake_folder.py`, `tests/new_ui/test_screens.py`

**Interfaces:**
- Consumes:
  - `POST /api/refresh {}` (SIGNED: `{state, sig, onedrive, at}`).
  - `POST /api/open {course, assignment, which: "assignment"|"inbox"|"upload"}` (STAFF).
  - `GET /api/integrity` (STAFF: a list of `datastore.doctor` reports, one per assignment).
  - `POST /api/integrity/fix {course, assignment, dryRun}` (ADMIN: `{done, dryRun, report}`).
  - `NA.mergeState`.
- Produces:
  - `NA.refresh()`, `NA.openFolder(A, which)`, `NA.integrity()`, `NA.integrityFix(A, dryRun: boolean)`.
  - `NM.admin(me) -> boolean`: true when there is no list or the role is admin.
  - `NM.syncLines(prev, next, rep) -> string[]`: per assignment, what changed (pulled, graded, returned counts), worded as `website/app.js` `syncNow` does, then one OneDrive line from `rep.onedrive`.
  - `NM.integrityOf(list, a) -> {problems: [...], text}`: the report of this assignment, read the way `integrityBannerHTML` reads it.
  - `fake_folder.STUCK_LOCK`: a pull lock of OTHER in Assignment 0, two hours old.

- [ ] **Step 1: Write the failing tests**

```js
test("syncLines: what each assignment gained since the state we held, and OneDrive's word", () => {
  const lines = NM.syncLines(prevState, nextState, { onedrive: { ok: true, pending: 0 } });
  assert.ok(lines.some((l) => l.includes("נבדקו 3")));
  assert.ok(lines[lines.length - 1].includes("OneDrive"));
  assert.deepStrictEqual(NM.syncLines(prevState, prevState, { onedrive: { ok: true } }).length, 1);
});
test("integrityOf picks this assignment's report; admin is the admin or no list", () => {
  assert.strictEqual(NM.integrityOf(list, A0).problems.length, 1);
  assert.strictEqual(NM.integrityOf(list, A1).problems.length, 0);
  assert.strictEqual(NM.admin(null), true);
  assert.strictEqual(NM.admin({ role: "manager" }), false);
});
```
`api_test.js`: the four paths and bodies; `integrityFix(A, true)` sends `dryRun: true`.
`test_fake_folder.py`: `test_slot_0_has_a_stuck_lock_for_the_integrity_banner`: `datastore.doctor.check(a0).as_dict()` reports at least one problem, of a lock kind.
`test_screens.py`: `NEW_KEYS |= {"sync", "integrity"}`.

- [ ] **Step 2: Run and see them fail** → FAIL.

- [ ] **Step 3: Implement**
- `app.js`:
  - **Sync:** a "סנכרון" button in the top bar, for everyone signed in. It replaces the state with `NA.mergeState(S.state, rep.state)` and shows `syncLines` in a dismissible box (`lg: "sync"`).
  - **Open folder:** on `homeView`, "פתיחת התיקייה" with three choices: the assignment, "1 - Submissions to grade", "3 - Ready to upload to Moodle". Staff only: `NM.denied(me, "grade")` is empty, or the role is manager/admin.
  - **Integrity banner:** on `homeView` (and a ⚠ in the course table) when `integrityOf(...).problems.length` (`lg: "integrity"`). Integrity is fetched after the state and never blocks it (as `website/app.js` does).
  - **Admin fix:** for `NM.admin(me)`, "תיקון" → `integrityFix(A, true)` → the list of what would change → "לתקן" → `integrityFix(A, false)` → reload `NA.integrity()` and the state.
- `fake_folder.py`: `STUCK_LOCK` written in the format `moodle/lock.py` writes, with `os.utime` two hours back.

- [ ] **Step 4: Run and see them pass** → PASS.

- [ ] **Step 5: Look at it on 8766** (also with `--access admin`): the sync box; the banner on Assignment 0, where a dry run and then a fix clear it; "פתיחת התיקייה" answers and opens nothing (serve's no-op).

- [ ] **Step 6: Commit**

```bash
git add website/new tests/new_ui
git commit -m "new-ui: sync, open the folder, the integrity banner and the admin's fix (J9, J10, I1, I2)"
```

---

### Task 6: The "הוספה" dialog and the period of a new course (A1–A3)

**Files:**
- Modify: `website/new/{api.js,model.js,app.js,new.css}`
- Test: `tests/new_ui/model_test.js`, `tests/new_ui/api_test.js`, `tests/new_ui/test_screens.py`

**Interfaces:**
- Consumes:
  - `GET /api/course/options` (ADMIN: `{years, nextYear, semesters: [{id, title}], courses: [{name, title, counts: {period: n}}], maxAssignments}`).
  - `POST /api/course {year, semester, name, title, count, start?}` (ADMIN: `{course, created, createdCourse, count}`).
  - `POST /api/courses` (ADMIN; accepts `year`, `semester`).
- Produces:
  - `NA.courseOptions()`, `NA.addCourse(body)`.
  - `NM.addInit(opts, here) -> form`: `{year, semester, course: "", name: "", title: "", count: "", start: null}`. The year is `here.year` when it is in `opts.years`, else `opts.nextYear`; the semester is `here.semester`.
  - `NM.addCheck(opts, form) -> {ok, have, counts, preview}` and `NM.addBody(opts, form) -> body`, both exactly as `website/app.js` `openAddDialog`'s `read`/`refresh`/submit.
  - `NM.accCourseBody(..., period)` adds `year` and `semester` of the viewed period.

- [ ] **Step 1: Write the failing tests**

```js
test("addCheck: a new course needs both names, a count and a start; an existing one only grows", () => {
  const f = { ...NM.addInit(opts, { year: "2026-2027", semester: "A" }), course: "__new", name: "Calculus 1", title: "חדוא 1", count: "3" };
  assert.strictEqual(NM.addCheck(opts, f).ok, false);                       // no start yet
  assert.strictEqual(NM.addCheck(opts, { ...f, start: "1" }).ok, true);
  assert.ok(NM.addCheck(opts, { ...f, start: "1" }).preview.includes("Assignment 1–3"));
  const la = { ...f, course: "Linear Algebra", count: "4" };               // has 4 in 2026-2027/A
  assert.strictEqual(NM.addCheck(opts, la).ok, false);
  assert.strictEqual(NM.addCheck(opts, { ...la, count: "6" }).ok, true);
  assert.deepStrictEqual(NM.addBody(opts, { ...f, start: "1" }),
    { year: "2026-2027", semester: "A", name: "Calculus 1", title: "חדוא 1", count: 3, start: 1 });
  assert.strictEqual("start" in NM.addBody(opts, { ...la, count: "6" }), false);
});
test("a new course from the permissions page opens in the period being viewed", () => {
  const b = NM.accCourseBody(/* the existing arguments */, { year: "2025-2026", semester: "B" });
  assert.strictEqual(b.year, "2025-2026"); assert.strictEqual(b.semester, "B");
});
```
`api_test.js`: `courseOptions()` → GET `api/course/options`; `addCourse(b)` → POST `api/course` with `b`. `test_screens.py`: `NEW_KEYS |= {"add"}`.

- [ ] **Step 2: Run and see them fail** → FAIL.

- [ ] **Step 3: Implement** — in `app.js`:
  - A "הוספה" button on `coursesView` for `NM.admin(me)`. The empty-list text changes from "קורס נפתח באתר הנוכחי…" to point at this button.
  - A dialog with the same fields as the current site's:
    - year, with "(שנה חדשה)" for a year that does not exist yet;
    - semester;
    - course, or "קורס חדש…" with Hebrew and English names and the existing names as suggestions;
    - count;
    - start 0/1, for a course that is new in that period;
    - the preview line.
  - After success: reload the state and go to the course's first created assignment. Toast "הקורס נפתח, עם N מטלות" / "נוספו N מטלות".
  - `lg: "add"`: a new year opens with A, B and C; assignments only grow; nothing is deleted.

- [ ] **Step 4: Run and see them pass** → PASS.

- [ ] **Step 5: Look at it on 8766** (`--access admin`): add "Calculus 1" in 2026-2027/A with 3 assignments starting from 1. It appears with Assignment 1–3.

- [ ] **Step 6: Commit**

```bash
git add website/new tests/new_ui
git commit -m "new-ui: the add dialog (year, course, assignments) and the period of a new course (A1-A3)"
```

---

### Task 7: Verify against Moodle alone, take over the pull (J7, J3)

**Files:**
- Modify: `website/new/{api.js,model.js,app.js}`, `tests/new_ui/fake_folder.py`, `tests/new_ui/test_fake_folder.py` (`_SERVER_CHECK` gains "verify")
- Test: `tests/new_ui/model_test.js`, `tests/new_ui/api_test.js`

**Interfaces:**
- Consumes:
  - `POST /api/upload/verify/start {course, assignment}` (can:return; 202 `{url, script, ...status}`, as `uploadStart` with `byScript`).
  - `GET /api/upload` (phase `"verify"`, `verify` result).
  - The existing script relay (`NA.scriptRelay`, `NM.relayAsk`), `NA.task`, state `a.owners.pull`.
- Produces:
  - `NA.verifyStart(A)`.
  - `NM.pullOwner(a, me)`: like `returnOwner`, for `owners.pull`.
  - `fake_folder`: OTHER holds Assignment 1's pull (a take event written by the function that `actions.set_task` calls).

- [ ] **Step 1: Write the failing tests**
- `NM.pullOwner`: someone else → `{who}`; me or nobody → null.
- `api_test`: `verifyStart(A)` → POST `api/upload/verify/start` `{course, assignment}`.
- `_SERVER_CHECK`: `POST /api/upload/verify/start` on the test server → 422 with "שרת בדיקה" (serve's `NoScriptDriver`).
- `test_slot_1_pull_is_held_by_other`: `a1["owners"]["pull"]["who"] == fake_folder.OTHER`.

- [ ] **Step 2: Run and see them fail** → FAIL.

- [ ] **Step 3: Implement**
- Return page: "בדיקה מול מודל" (`data-act="verify-go"`, in `ACT_THING.upload`). It is disabled with `NM.runBlock("upload", runs)` while an upload runs. It runs the same copy-the-script / open-Moodle / relay flow as the upload by script, then shows the existing verify result. A result of "N מתוך M" tells the person to clear Moodle's filter and run again.
- `pullView`: "המשיכה של המטלה הזו אצל X", with "העבר אליי" / "שחרר" (`pull-take`, `pull-release`, in `ACT_THING.pull`) → `NA.task({course, assignment, stage: "pull", take})`, as `takeReturn` does.

- [ ] **Step 4: Run and see them pass** → PASS.

- [ ] **Step 5: Look at it on 8766**: Assignment 1's pull says "אצל יוסי", and take-over moves it. "בדיקה מול מודל" says the test server cannot reach Moodle.

- [ ] **Step 6: Commit**

```bash
git add website/new tests/new_ui
git commit -m "new-ui: verify against Moodle on its own, and take over the pull (J7, J3)"
```

---

### Task 8: Usage line, ready-made comments, activity log (F8, G6, H4)

**Files:**
- Modify: `website/new/{model.js,app.js,new.css}`, `tests/new_ui/fake_folder.py`
- Test: `tests/new_ui/model_test.js`, `tests/new_ui/test_fake_folder.py`, `tests/new_ui/test_screens.py`

**Interfaces:**
- Consumes: state `usage` (`dashboard/usage.summary`: `{costUsd, runs, avgUsd, cacheReadShare, models}` or null), `a.rubric[i].deductions`, `a.subs[].mistakes`, `a.log` (`[{at, kind, text, actor?}]`).
- Produces:
  - `NM.usageLine(u) -> string`: "" when null; else "עלות הבדיקה עד עכשיו: $X · N ריצות · שווה ערך ל-API, לא חיוב".
  - `NM.commonMistakes(a, qi, limit = 8) -> [{text, count}]`, sorted by count, then text.
  - `NM.readyComments(a, qi, sub) -> [{text, pts, src: "rubric"|"common"|"claude", n}]`: at most 6, rubric deductions first, as `website/app.js` `readyComments`.
  - `NM.activity(a, limit) -> [{at, kind, text, actor}]`, newest first.
  - `fake_folder` writes made-up lines to `root / paths.USAGE_LOG`, in the shape `grading/claude_cli.py` appends.

- [ ] **Step 1: Write the failing tests**

```js
test("readyComments: the rubric's deductions, then common mistakes, then Claude's own; at most six", () => {
  const r = NM.readyComments(A, 0, sub);
  assert.deepStrictEqual(r.map((x) => x.src), ["rubric", "rubric", "common", "common", "claude"]);
  assert.strictEqual(r.find((x) => x.text === "חסר נימוק").n, 5);
  assert.ok(NM.readyComments(bigA, 0, sub).length <= 6);
});
test("usageLine and activity", () => {
  assert.strictEqual(NM.usageLine(null), "");
  assert.ok(NM.usageLine({ costUsd: 12.3, runs: 120 }).includes("120 ריצות"));
  assert.deepStrictEqual(NM.activity({ log: [{ at: "2026-12-01T10:00" }, { at: "2026-12-02T09:00" }] }, 1).map((x) => x.at), ["2026-12-02T09:00"]);
});
```
`test_fake_folder.py`: `test_the_state_has_usage`: `state["usage"]["runs"] > 0`. `test_screens.py`: `NEW_KEYS |= {"activity"}`.

- [ ] **Step 2: Run and see them fail** → FAIL.
- [ ] **Step 3: Implement**
  - `gradeView` and `homeView` show `usageLine` when it is not empty.
  - `workView`'s add-note form shows the `readyComments` chips for the note's question. A click fills the text and the deduction.
  - `homeView` gets an "יומן פעילות" panel (`lg: "activity"`): the last 10 entries, with "הכול".
- [ ] **Step 4: Run and see them pass** → PASS.
- [ ] **Step 5: Look at it on 8766**: the cost line, chips in a work's note form, the log on Assignment 0's home.
- [ ] **Step 6: Commit**

```bash
git add website/new tests/new_ui
git commit -m "new-ui: the cost line, ready-made comments and the activity log (F8, G6, H4)"
```

---

### Task 9: Statistics screen and the lecturers' report (H2, H3)

**Files:**
- Modify: `website/new/{index.html,api.js,model.js,app.js,new.css}`, `tests/new_ui/serve.py`, `tests/new_ui/test_fake_folder.py` (`_SERVER_CHECK` gains "suggest")
- Test: `tests/new_ui/model_test.js`, `tests/new_ui/api_test.js`, `tests/new_ui/test_screens.py`

**Interfaces:**
- Consumes:
  - `GET /api/stats` (sees:stats): a list of `stats.read` entries `{key, course, folder, slot, title, max_grade, counts, grade: {mean, median, sd, pass_pct, histogram: {bins, counts}, ...}, per_question: [...], graders, computed_at}`, or `{..., error}`.
  - `window.ReportDialog.open({api, base, course, assignment, title})` from `website/report.js` (unchanged).
  - `/api/report*` (sees/can:reports).
- Produces:
  - Route `#stats` in `VIEWS` and in the nav ("סטטיסטיקה", shown when `NM.sees(me, "stats", course)`).
  - `NA.stats()`, `NA.reportCtx(A) -> {api: (path) => Promise, base, course, assignment, title}`.
  - `NM.statsOf(list, a)`: the entry with `course === a.courseFolder && folder === a.folder`, or null.
  - `NM.statsTiles(S) -> [{label, value, sub, warn}]`.
  - `NM.histBars(S) -> [{from, to, count, low}]`, where `low` is `to <= 0.6 * max_grade`.
  - `NM.topMistakes(S, n) -> [{text, q, count, pct}]`.
  - `NM.MAY.reports = ["reports", "אין לך הרשאה להפיק דוח."]`.

- [ ] **Step 1: Write the failing tests**
  - `statsOf` picks by course id and folder: the same folder name in two semesters gives two entries, and the viewed one wins.
  - `statsTiles(S)` labels are `["נבדקו", "ממוצע", "חציון", "עוברים", "לבדיקה ידנית", "אושרו"]`, and "לבדיקה ידנית" is `warn` when `counts.needs_review > 0`.
  - `histBars` marks bins up to 60 out of 100 as `low`.
  - `topMistakes` is sorted by count, then question.
  - `api_test`: `stats()` → GET `api/stats`; `reportCtx(A).api("api/report?x")` → GET that path; `reportCtx(A).course === A.courseFolder`.
  - `_SERVER_CHECK`: `POST /api/report/summary/suggest` on the test server fails with "שרת בדיקה".
  - `test_screens.py`: `NEW_KEYS |= {"stats"}`.
- [ ] **Step 2: Run and see them fail** → FAIL.
- [ ] **Step 3: Implement**
  - `index.html` loads `/plain-math.js` and `/report.js` before `/new/app.js`.
  - `#stats` shows the viewed assignment: tiles, histogram, per question, the top 15 mistakes, and the usage line. Its `lg: "stats"` says: numbers only, recomputed after grading and approvals, and the report is the lecturers' PDF.
  - "הפקת דוח לסגל" (`data-act="report-open"`, `ACT_THING.reports`) on `#stats` and `homeView` → `window.ReportDialog.open(NA.reportCtx(A))`.
  - `serve.py` replaces the report suggestion's call into the claude CLI (`report/suggest.py`) with `not_connected`.
- [ ] **Step 4: Run and see them pass** → PASS.
- [ ] **Step 5: Look at it on 8766**: `#stats` of Assignment 0. The report dialog opens and says it cannot print on the test server.
- [ ] **Step 6: Commit**

```bash
git add website/new tests/new_ui
git commit -m "new-ui: the statistics screen and the lecturers' report dialog (H2, H3)"
```

---

### Task 10: The team's wording of questions and solutions (B6)

**Files:**
- Modify: `website/new/{api.js,model.js,app.js,new.css}`
- Test: `tests/new_ui/model_test.js`, `tests/new_ui/api_test.js`, `tests/new_ui/test_fake_folder.py`, `tests/new_ui/test_screens.py`

**Interfaces:**
- Consumes: `GET /api/reference?course&assignment` (sees:works: `{questions: [{label, question, final, solution, ...}]}`), `POST /api/reference {course, assignment, label, field, text}` (can:rubric; `text: ""` restores the lecturer's wording).
- Produces:
  - `NA.reference(A)`, `NA.saveReference(A, label, field, text)`.
  - `NM.REF_FIELDS = ["question", "final", "solution"]`, `NM.REF_TITLES = {question: "השאלה", final: "התשובה הסופית", solution: "הפתרון"}`.
  - `NM.refRows(a, questions) -> [{label, ref | null}]`: one per rubric question, matched with `NM.normLabel`.

- [ ] **Step 1: Write the failing tests**
  - `refRows` matches "דף קבוצות 11" to "דף קבוצות  11" and leaves an unmatched question with `ref: null`.
  - `api_test`: the two paths and the body.
  - `test_fake_folder.py::test_reference_fields_are_reports`: `node -e` prints `NM.REF_FIELDS`, which equals `list(report.REFERENCE_FIELDS)`.
  - `test_screens.py`: `NEW_KEYS |= {"reference"}`.
- [ ] **Step 2: Run and see them fail** → FAIL.
- [ ] **Step 3: Implement** — a panel "נוסח השאלות והפתרונות" on `rubricView`, folded by default:
  - `lg: "reference"`: the report and the manual review print this wording; edits are the team's and everyone sees them; "חזרה לנוסח המרצה" undoes one.
  - Per question, the three fields, with "עריכה" (`ref-edit`, `ref-save`, `ref-restore`, in `ACT_THING.key`) opening a textarea.
- [ ] **Step 4: Run and see them pass** → PASS.
- [ ] **Step 5: Look at it on 8766**: on Assignment 0's rubric page, edit a question's wording. It stays after a reload.
- [ ] **Step 6: Commit**

```bash
git add website/new tests/new_ui
git commit -m "new-ui: edit the wording of a question or solution from /new (B6)"
```

---

### Task 11: `/api/new/details` — questions, rules, max grade, points (A5, B4)

**Files:**
- Create: `dashboard/new_details.py`
- Modify: `dashboard/new_api.py`, `dashboard/permissions.py`
- Test: `tests/dashboard/test_new_api.py`, `tests/dashboard/test_permissions.py`

**Interfaces:**
- Consumes: `new_api._assignment`, `actions.grade_status()` (`{running, course, assignment, ...}`), `actions.me()`, `grading.read_details`, `grading.question_labels`, `grading.load_context(a_dir, send_solution=False)` (`.questions[].label/.points`, `.official_key.points`), `grading.read_grades`, `moodle.atomic.write_json_atomic`, `moodle.schema.check_details` / `require`.
- Produces:
  - `new_api._grading_here(course: str, assignment: str) -> bool` (Task 12 uses it).
  - `new_details.view(a_dir: Path) -> dict`: `{questions: [{sheet, numbers}], labels: [str], rules: [str], maxGrade: number, points: [{label, points, from: "key"|"rubric"|"table"|""}], key: bool, pointsConfirmed: {by, at} | null, graded: int}`.
  - `new_details.save(a_dir: Path, body: dict, by: str, grading_now: bool) -> dict` (the new `view`), raising `new_details.Refused(text: str, status: HTTPStatus, extra: dict = {})`.
  - `GET /api/new/details?course&assignment` (SIGNED) → `view`.
  - `POST /api/new/details` (can:rubric), body `{course, assignment, questions?, rules?, maxGrade?, points?, confirm?: bool, ack?: int}` → `view`. `Refused` → `{"error": text, **extra}` with its status.

**Rules of `save`** (each one has a test below):
- Fields left out stay as they are. Never written: `id`, `name`, `course`, `title`, `due`, `moodle_grade`, `grading_options`, `official_key_points`, `notes`.
- `questions`: 1–40 items. Each is `{sheet: str of 1–60 chars after strip, no newline; numbers: 1–40 distinct ints 1–999 (not bool)}`. The labels (`grading.question_labels`) must be distinct, else 400 "סעיף כפול: <label>".
- `rules`: ≤ 30 strings, each 1–500 chars after strip.
- `maxGrade`: a number 1–1000, not bool.
- `points`: one number per label (after the change), each a multiple of 0.5 in 0.5–1000.
  - They are written as `rubric.questions[]` by label, keeping each question's other keys (`criteria`, `deductions`) and the rubric's other keys. A string `rubric` moves to `rubric.notes`.
  - With an official key → 400 "למטלה יש מכוון: הניקוד נלקח ממנו".
  - When the questions change and `rubric` has questions, `points` is required (400).
- `confirm: true` writes `points_confirmed = {"by": by, "at": <now, seconds>}`. A change of labels or points without `confirm` removes it. Every write sets `details_by` / `details_at`.
- `grading_now` → 409 "בדיקה של המטלה הזאת רצה עכשיו…", checked before anything else.
- When `graded` (works with a grade in `read_grades`) > 0:
  - a change of labels → always 409 "כבר נבדקו N עבודות לפי הסעיפים האלה…";
  - a change of points or `maxGrade` → 409 with `{"needsAck": N}` unless `body.ack == N`.
  - Nothing is regraded.
- The new details must pass `schema.require(schema.check_details(new))` (a failure → 400). Then one `write_json_atomic(a_dir / paths.INFO, new, indent=2)`.

- [ ] **Step 1: Write the failing tests** (`tests/dashboard/test_new_api.py`; the `root` fixture's assignment has five labels, no rubric and no grades)

```python
def test_details_round_trip(server):
    st, got = get_details()
    assert st == 200 and got["labels"] == ["דף קבוצות 11", "דף קבוצות 12", "דף מספרים מרוכבים 6", "דף מספרים מרוכבים 7", "דף מספרים מרוכבים 8"]
    assert got["graded"] == 0 and got["pointsConfirmed"] is None and {p["from"] for p in got["points"]} == {""}
    st, got = post_details(points=[20, 20, 20, 20, 20], rules=["PDF אחד"], maxGrade=100, confirm=True)
    assert st == 200 and [p["points"] for p in got["points"]] == [20] * 5 and got["pointsConfirmed"]["by"]
    d = read_info()
    assert d["rubric"]["questions"][0] == {"label": "דף קבוצות 11", "points": 20} and d["submission_rules"] == ["PDF אחד"]
    assert d["id"] == MID and d["due"] == "2026-10-26T23:59:00+02:00"           # untouched

def test_details_refuse_bad_input_and_write_nothing(server):
    # duplicate label, 0 numbers, number 1000, True as a number, points 0.3, points of the wrong length,
    # maxGrade 0, 31 rules, a rule of 501 chars → 400 each; the file's bytes are the same after
    ...

def test_points_after_grading_need_the_count_acknowledged(server, root):
    # two works with a grade (grades.update_own); points change → 409 needsAck == 2, file unchanged;
    # ack 1 → 409; ack 2 → 200; a change of questions → 409 whatever the ack
    ...

def test_details_are_refused_while_grading_runs(server, monkeypatch):
    # actions.grade_status → {"running": True, "course": COURSE, "assignment": HW, ...} → 409, file unchanged;
    # running on another assignment → 200
    ...

def test_points_come_from_the_key_when_there_is_one(server, root):
    # an Official key.txt + official_key_points → points[i]["from"] == "key"; POST points → 400; confirm alone → 200
    ...

def test_a_string_rubric_moves_to_notes(server, root):
    # details "rubric": "טקסט" → after POST points: rubric == {"notes": "טקסט", "questions": [...]}
    ...
```
`tests/dashboard/test_permissions.py`:
- The expected set gains `"/api/new/details"`.
- `NEW_MATRIX_2` gains `("GET", nq("/api/new/details", assignment=HW), YES, YES, YES, YES)` and `("POST", "/api/new/details", YES, NO, NO, YES)` (POST body `{"rules": ["x"]}`).
- `NEW_ROUTES` gains `("GET", "/api/new/details", None)` and `("POST", "/api/new/details", {"rules": ["x"]})`.
- A new test:
```python
def test_details_land_in_the_semester_asked(semesters, server):
    # MANAGER POSTs rules to OTHER_LAID/HW → 200; only OTHER_LAID/HW/Assignment details.json changed (file snapshot)
```

- [ ] **Step 2: Run and see them fail** — `PY -m pytest tests/dashboard/test_new_api.py tests/dashboard/test_permissions.py -q -k "details or new_routes or new_interface"` → FAIL.
- [ ] **Step 3: Implement** `dashboard/new_details.py` (`view`, `save`, `Refused`) by the rules above, then the `new_api.py` routes and `_grading_here`, then `permissions.py`.
- [ ] **Step 4: Run and see them pass** — `PY -m pytest tests/dashboard tests/test_modularity.py -q` → PASS.
- [ ] **Step 5: Commit**

```bash
git add dashboard/new_details.py dashboard/new_api.py dashboard/permissions.py tests/dashboard/test_new_api.py tests/dashboard/test_permissions.py website/new/README.md
git commit -m "new-ui: /api/new/details writes an assignment's questions, rules, max grade and points (A5, B4)"
```

---

### Task 12: `/api/new/material` — the exercise sheet and the official solution (B1, B2)

**Files:**
- Create: `dashboard/new_material.py`
- Modify: `dashboard/new_api.py`, `dashboard/permissions.py`, `moodle/paths.py`
- Test: `tests/dashboard/test_new_api.py`, `tests/dashboard/test_permissions.py`

**Interfaces:**
- Consumes: `new_api._assignment`, `new_api._grading_here`, `paths.PEDAGOGY`, `grading.SOLUTION`, `moodle.atomic.write_atomic`, `pymupdf`.
- Produces:
  - `paths.EARLIER_MATERIAL = "Earlier material"`.
  - `new_material.MAX_MATERIAL_BYTES = 30_000_000`.
  - `new_material.cut_pages(pdf: bytes, pages: list[int]) -> bytes`: 1-based, ascending; the PDF of those pages only.
  - `new_material.view(a_dir) -> {sheets: [{file, sheet: int, topic}], solution: {file, size, at, pages} | null, earlier: int}`.
  - `new_material.save(a_dir, body, grading_now: bool) -> dict` (the new `view`), raising `new_material.Refused(text, status)`.
  - `GET /api/new/material?course&assignment` (SIGNED) → `view`.
  - `POST /api/new/material` (can:rubric), body `{course, assignment, kind: "sheet"|"solution", fileName, data: <base64>, sheet?: int, topic?: str, pages?: [int]}` → `view`.

**Rules of `save`:**
- `fileName` ending in `.md` or `.txt` (any case) → 400 "קובץ טקסט בתיקיית פדגוגי נשלח ל-Claude עם כל עבודה, ולכן לא מעלים אותו מכאן". Any other non-`.pdf` → 400 "הקובץ צריך להיות PDF".
- `data` must be strict base64 (`validate=True`), from 1 byte to `MAX_MATERIAL_BYTES`, start with `%PDF-`, and open in pymupdf with ≥ 1 page; else 400.
- `kind: "sheet"`:
  - `sheet` is an int 0–99; `topic` is 1–80 chars after strip, with none of `/\:*?"<>|` and no control characters.
  - Target folder: the first existing folder of `paths.PEDAGOGY` in the assignment, else `paths.PEDAGOGY[1]` (created). File name: `Exercise sheet {sheet} - {topic}.pdf`.
  - Earlier files `Exercise sheet {sheet} - *.pdf` in that folder move to the archive first.
- `kind: "solution"`:
  - optional `pages`: ≤ 200 distinct ints within the PDF's page count (else 400 naming the bad page);
  - the file is `cut_pages(data, sorted(pages))`, or `data` whole when there are no pages;
  - target `a_dir / grading.SOLUTION`; the earlier one moves to the archive;
  - `grading_now` → 409. A sheet is allowed while grading runs, because grading never reads it.
- Archive: `a_dir / paths.EARLIER_MATERIAL / <YYYY-MM-DD HH-MM-SS>/<file name>`. Nothing is ever deleted. Then `write_atomic`.

- [ ] **Step 1: Write the failing tests** (`tests/dashboard/test_new_api.py`; PDFs made with pymupdf in the test, numbered pages)

```python
def test_a_sheet_and_a_cut_solution_round_trip(server, root):
    st, got = post_material(kind="sheet", fileName="sheet9.pdf", data=b64(pdf(3)), sheet=9, topic="Vector spaces")
    assert st == 200 and got["sheets"] == [{"file": "Exercise sheet 9 - Vector spaces.pdf", "sheet": 9, "topic": "Vector spaces"}]
    st, got = post_material(kind="solution", fileName="sol.pdf", data=b64(pdf(10)), pages=[7, 3, 4])
    assert st == 200 and got["solution"]["pages"] == 3
    assert page_texts(a_dir / "Official solution.pdf") == ["page 3", "page 4", "page 7"]

def test_a_replaced_file_is_archived_not_deleted(server, root):
    # the same sheet number twice, the solution twice → each earlier one in Earlier material/<stamp>/, same bytes
    ...

def test_a_bad_file_is_refused_and_nothing_changes(server, root):
    # "notes.md", "rules.txt", a .docx, b"hello" named x.pdf, b"" , MAX+1 bytes, bad base64, pages [0], [11] of 10,
    # topic "a/b", sheet 100 → 400 each; the file snapshot of the assignment folder is the same after
    ...

def test_a_solution_is_refused_while_grading_runs(server, monkeypatch):
    # grade_status running on this assignment → solution 409, nothing written; a sheet → 200
    ...

def test_no_text_file_ever_lands_in_pedagogy(server, root):
    # after every request above: grading.pedagogy_files(a_dir) == []
    ...
```
`tests/dashboard/test_permissions.py`:
- The expected set gains `"/api/new/material"`.
- `NEW_MATRIX_2` gains GET `(YES, YES, YES, YES)` and POST `(YES, NO, NO, YES)` (POST body: a one-page sheet).
- `NEW_ROUTES` gains both.
- New test `test_material_lands_in_the_semester_asked`: MANAGER, `OTHER_LAID` → only files under `OTHER_LAID/HW` changed.

- [ ] **Step 2: Run and see them fail** — `PY -m pytest tests/dashboard/test_new_api.py tests/dashboard/test_permissions.py -q -k "material or sheet or solution or new_routes or new_interface"` → FAIL.
- [ ] **Step 3: Implement** the `moodle/paths.py` constant, `dashboard/new_material.py`, the routes and the permissions.
- [ ] **Step 4: Run and see them pass** — `PY -m pytest tests/dashboard tests/moodle tests/test_modularity.py -q` → PASS.
- [ ] **Step 5: Commit**

```bash
git add dashboard/new_material.py dashboard/new_api.py dashboard/permissions.py moodle/paths.py tests/dashboard/test_new_api.py tests/dashboard/test_permissions.py website/new/README.md
git commit -m "new-ui: /api/new/material files the exercise sheet and the cut official solution (B1, B2)"
```

---

### Task 13: The "פרטי המטלה" screen (`#details`)

**Files:**
- Modify: `website/new/{api.js,model.js,app.js,new.css,README.md}`, `tests/new_ui/fake_folder.py`, `CLAUDE.md` (the `website/new/` row: the new `/api/new/*` routes)
- Test: `tests/new_ui/model_test.js`, `tests/new_ui/api_test.js`, `tests/new_ui/test_fake_folder.py`, `tests/new_ui/test_screens.py`

**Interfaces:**
- Consumes: the Task 11 and 12 routes and their `view`s; `NM.b64`; `NM.normLabel`.
- Produces:
  - `NA.details(A)`, `NA.saveDetails(body)`, `NA.material(A)`, `NA.uploadMaterial(body)`.
  - `NM.labelsOf(questions) -> string[]`, as `grading.question_labels`.
  - `NM.detailsDraft(view)`.
  - `NM.detailsCheck(draft) -> string`: "" or the first problem, by the server's rules.
  - `NM.detailsBody(draft, view, ack?) -> body`: only what changed, plus `confirm` / `ack`.
  - `NM.parsePages(text) -> number[] | null`: "1-3, 7" → `[1, 2, 3, 7]`; "", "0", "3-1", "x" → null.
  - `NM.materialsReady(view, mat) -> {sheet, solution, points, missing: string[]}`, where `points` means every label has points > 0 and they are confirmed.
  - `NM.MAY.material = ["rubric", "אין לך הרשאה לשנות את פרטי המטלה או את החומרים שלה."]`.
  - Route `#details` in `VIEWS`, linked from `homeView` and `rubricView`. Plan B's rubric flow shows `materialsReady` and links here.

- [ ] **Step 1: Write the failing tests**

```js
test("detailsBody sends only what changed, with the acknowledgement when given", () => {
  const v = view5, d = NM.detailsDraft(v);
  assert.deepStrictEqual(NM.detailsBody(d, v), { course: v.course, assignment: v.assignment });
  const p = { ...d, points: [20, 20, 20, 20, 20], confirm: true };
  assert.deepStrictEqual(Object.keys(NM.detailsBody(p, v, 2)).sort(), ["ack", "assignment", "confirm", "course", "points"]);
});
test("detailsCheck: the server's rules, in Hebrew", () => {
  assert.ok(NM.detailsCheck({ ...d, questions: [{ sheet: "דף", numbers: [1, 1] }] }).includes("כפול"));
  assert.ok(NM.detailsCheck({ ...d, points: [0.3, 20, 20, 20, 20] }));
  assert.strictEqual(NM.detailsCheck(d), "");
});
test("parsePages and materialsReady", () => {
  assert.deepStrictEqual(NM.parsePages("1-3, 7"), [1, 2, 3, 7]);
  assert.strictEqual(NM.parsePages("3-1"), null);
  assert.deepStrictEqual(NM.materialsReady(view5, { sheets: [], solution: null }).missing.length, 3);
});
```
`api_test.js`: the four paths and bodies; `NEW_API_CALLS` (from Task 2) gains these four.
`test_fake_folder.py`: `test_slot_0_has_a_sheet_and_a_solution`: state `a0["solution"] is True` and `new_material.view(a0)["sheets"][0]["sheet"] == 1`.
`test_screens.py`: `NEW_KEYS |= {"details"}`.

- [ ] **Step 2: Run and see them fail** → FAIL.
- [ ] **Step 3: Implement**
- `app.js` `#details`. Its `lg: "details"` says: what grading reads from here; that questions lock once works are graded; that the solution is cut to the asked pages and grading sends it to Claude; that replaced files are kept. Panels:
  - "הסעיפים": rows of sheet + numbers ("11, 12").
  - "כללי ההגשה": one per line.
  - "ציון מרבי".
  - "הניקוד לכל סעיף": from the key / rubric / table, with "הניקוד נכון" → `confirm`.
  - "דף התרגיל": file, number, topic.
  - "הפתרון הרשמי": file, pages, the current file and its page count.
- A 409 with `needsAck` opens "N עבודות נבדקו לפי הניקוד הקודם. הן לא נבדקות מחדש מעצמן. לשמור?" and resends with `ack: N`. The buttons go in `ACT_THING.material`.
- `fake_folder.py`: at the end of `build`, Assignment 0 gets `פדגוגי/Exercise sheet 1 - Sets.pdf` (3 made-up pages) and `Official solution.pdf` (2 made-up pages). The empty slot (Assignment 2) stays empty, so the screen shows a details form starting from nothing.
- `README.md` and `CLAUDE.md`: name the routes `/api/new/regrade`, `/api/new/details`, `/api/new/material` next to the two already listed.

- [ ] **Step 4: Run and see them pass** — `node tests/new_ui/model_test.js; node tests/new_ui/api_test.js; PY -m pytest -q` (the whole suite) → PASS.
- [ ] **Step 5: Look at it on 8766**:
  - Assignment 2 → `#details`: add questions, rules and points, then confirm. Upload a sheet, and a solution with pages "1-2".
  - Assignment 0: changing points asks about the 24 graded works.
- [ ] **Step 6: Commit** (after the byte-identity check)

```bash
git add website/new tests/new_ui CLAUDE.md
git commit -m "new-ui: the assignment details and materials screen (A5, B1, B2, B4)"
```
