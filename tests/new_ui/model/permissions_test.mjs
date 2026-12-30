// website/new/model/permissions.js. Run: node tests/new_ui/model/permissions_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { SCREENS, act, read, run, test } from "../page.mjs";
import { IA0, IA1, ME, STUCK, SYNC_A0, doctor } from "./data.mjs";

test("regrade acts are the grading ones: the same permission and the same line when it is missing", () => {
  assert.strictEqual(NM.ACT_THING["regrade-one"], "grade");
  assert.strictEqual(NM.ACT_THING["regrade-queue"], "grade");
});
test("verify: the three buttons are in ACT_THING, written in the screens, and the check is the upload's thing (can:return)", () => {
  assert.strictEqual(NM.ACT_THING["verify-go"], "upload");
  assert.strictEqual(NM.ACT_THING["pull-take"], "pull");
  assert.strictEqual(NM.ACT_THING["pull-release"], "pull");
  for (const a of ["verify-go", "pull-take", "pull-release"]) assert.ok(SCREENS.includes(`data-act="${a}"`), a);
});

const THINGS = ["pull", "grade", "upload", "key", "settings", "review", "reports", "material", "build"];

test("denied: no permissions list on the system (me null) hides nothing, as before", () => {
  THINGS.forEach((t) => assert.strictEqual(NM.denied(null, t), "", t));
});
test("denied: the admin, a course manager and a grader with every action may do everything", () => {
  for (const who of ["admin", "manager", "grader"]) THINGS.forEach((t) => assert.strictEqual(NM.denied(ME[who], t), "", `${who} ${t}`));
  assert.strictEqual(NM.denied({ role: "admin", can: [] }, "settings"), "");  // the admin, whatever the list says
});
test("denied: a grader who grades and reviews only may not pull, upload, change the key or save the course settings", () => {
  const m = ME.gradeReview;
  assert.strictEqual(NM.denied(m, "grade"), "");
  assert.strictEqual(NM.denied(m, "review"), "");
  for (const t of ["pull", "upload", "key", "settings"]) assert.ok(/^אין לך הרשאה/.test(NM.denied(m, t)), t);
  assert.ok(NM.denied(m, "settings").includes("הגדרות הקורס"));
  assert.ok(NM.denied(m, "key").includes("מכוון המרצה"));
});
test("denied: a read-only viewer may do nothing that writes, and each refusal is one line that says whom to ask", () => {
  THINGS.forEach((t) => {
    const why = NM.denied(ME.viewer, t);
    assert.ok(why && !why.includes("\n") && why.includes("האדמין"), `${t}: ${why}`);
  });
  assert.strictEqual(NM.denied({ role: "viewer" }, "settings"), NM.denied(ME.viewer, "settings"));  // no can list at all
});
test("actDenied: the buttons of each thing, and only them", () => {
  const m = ME.gradeReview;
  assert.strictEqual(NM.actDenied(m, "cs-save"), NM.denied(m, "settings"));
  assert.strictEqual(NM.actDenied(m, "cs-force"), NM.denied(m, "settings"));
  assert.strictEqual(NM.actDenied(m, "key-save"), NM.denied(m, "key"));
  assert.strictEqual(NM.actDenied(m, "pull-pick"), NM.denied(m, "pull"));
  assert.strictEqual(NM.actDenied(m, "send-confirm"), NM.denied(m, "upload"));
  for (const a of ["grade-picked", "claim-next", "note-save", "wk-done", "cs-undo", "cs-retry", "wk-back", "retry", "rename"]) {
    assert.strictEqual(NM.actDenied(m, a), "", a);
  }
  assert.ok(NM.actDenied(ME.viewer, "wk-done") && NM.actDenied(ME.viewer, "note-save") && NM.actDenied(ME.viewer, "grade-go"));
  Object.keys(NM.ACT_THING).forEach((a) => assert.strictEqual(NM.actDenied(null, a), "", a));
});
test("actDenied: every button it names is a button of the screens (a renamed one would stay enabled)", () => {
  const missing = Object.keys(NM.ACT_THING).filter((a) => !SCREENS.includes(`data-act="${a}"`));
  assert.deepStrictEqual(missing, []);
  assert.deepStrictEqual([...new Set(Object.values(NM.ACT_THING))].sort(), [...THINGS, "admin"].sort());  // "admin": the integrity fix, the admin only (no one else, whatever they may do)
});
test("sees: no list and the admin see all; nobody sees outside their courses; then the server's own `sees`", () => {
  const LA = "Linear Algebra", DM = "Discrete Mathematics";
  assert.strictEqual(NM.sees(null, "works", LA), true);
  assert.strictEqual(NM.sees({ role: "admin", courses: null, sees: [] }, "works", DM), true);
  const viewer = { role: "viewer", courses: [LA], can: [], sees: ["progress"] };
  assert.strictEqual(NM.sees(viewer, "works", LA), false);
  assert.strictEqual(NM.sees(viewer, "progress", LA), true);
  assert.strictEqual(NM.sees(viewer, "progress", DM), false);
  const opened = { ...viewer, sees: ["progress", "works"] };  // the admin opened the works to this viewer
  assert.strictEqual(NM.sees(opened, "works", LA), true);
  assert.strictEqual(NM.sees(opened, "works", DM), false);
  const editor = { role: "editor", courses: [LA], can: ["grade"], sees: ["progress", "works", "stats", "reports"] };
  assert.strictEqual(NM.sees(editor, "works", LA), true);
  assert.strictEqual(NM.sees(editor, "works", DM), false);
  assert.strictEqual(NM.sees({ role: "manager", courses: [LA] }, "works", LA), true);  // an older answer with no `sees`
  assert.strictEqual(NM.sees({ role: "viewer", courses: [LA] }, "works", LA), false);
  assert.strictEqual(NM.sees(viewer, "works"), false);  // no course given: only the role and `sees`
});
test("sees: a course id of any semester is its course name, as the permissions list holds it (#201)", () => {
  const LA = "Linear Algebra";
  const editor = { role: "editor", courses: [LA], can: ["grade"], sees: ["progress", "works"] };
  assert.strictEqual(NM.sees(editor, "works", "2026-2027/A/Linear Algebra"), true);
  assert.strictEqual(NM.sees(editor, "works", "2025-2026/B/Linear Algebra"), true);
  assert.strictEqual(NM.sees(editor, "works", "2026-2027/A/Discrete Mathematics"), false);
  assert.strictEqual(NM.sees(editor, "works", "2026-2027/A/linear algebra"), false);  // the server compares exactly too
  assert.strictEqual(NM.sees({ role: "viewer", courses: [LA], sees: ["progress"] }, "progress", "2030-2031/C/Linear Algebra"), true);
});
test("the four readiness buttons are the grading's: a person with no grading role cannot press them", () => {
  for (const a of ["ready-install", "ready-install-yes", "ready-login", "ready-login-again"]) assert.strictEqual(NM.ACT_THING[a], "grade");
  const viewer = { role: "viewer", can: [] };
  assert.notStrictEqual(NM.actDenied(viewer, "ready-install-yes"), "");
});
test("copying-go is the grade thing: a person who may not grade sees it disabled with the reason", () => {
  assert.strictEqual(NM.ACT_THING["copying-go"], "grade");
  assert.strictEqual(NM.actDenied(ME.viewer, "copying-go"), NM.denied(ME.viewer, "grade"));
  assert.ok(NM.actDenied(ME.viewer, "copying-go"));
});
test("integrityOf picks this assignment's report (integrityBannerHTML reads: no info lines, 'שלמות הנתונים: ...'); admin is the admin or no list", () => {
  const list = [doctor(SYNC_A0, [STUCK], ["stale_lock"]), doctor("Assignment 1 - Vectors", [])];
  const r = NM.integrityOf(list, IA0);
  assert.strictEqual(r.problems.length, 1);
  assert.strictEqual(r.text, "שלמות הנתונים: 1 אזהרות");
  assert.strictEqual(r.fixable, 1);
  assert.strictEqual(r.checkedAt, "2026-12-23T10:00:00");
  assert.strictEqual(NM.integrityOf(list, IA1).problems.length, 0);
  assert.strictEqual(NM.integrityOf(list, IA1).text, "");
  assert.strictEqual(NM.admin(null), true);
  assert.strictEqual(NM.admin({ role: "admin" }), true);
  assert.strictEqual(NM.admin({ role: "manager" }), false);
  assert.strictEqual(NM.admin({ role: "editor", can: ["grade"] }), false);
});
test("verify-go and the pull's take/release are disabled with a reason for a viewer, open for staff who may", () => {
  for (const a of ["verify-go", "pull-take", "pull-release"]) {
    assert.ok(NM.actDenied(ME.viewer, a), "viewer " + a);
    assert.strictEqual(NM.actDenied(ME.manager, a), "", "manager " + a);
    assert.strictEqual(NM.actDenied(null, a), "", "no list " + a);
  }
});
test("the fix is the admin's: its buttons are disabled, with the reason, for everyone else; the folder buttons are staff's", () => {
  for (const a of ["integrity-fix", "integrity-fix-yes"]) {
    assert.strictEqual(NM.ACT_THING[a], "admin");
    assert.strictEqual(NM.actDenied(ME.admin, a), "");
    assert.strictEqual(NM.actDenied(null, a), "");
    for (const who of ["manager", "grader", "viewer"]) assert.ok(NM.actDenied(ME[who], a).includes("אדמין"), who + " " + a);
  }
  for (const a of ["open-folder-assignment", "open-folder-inbox", "open-folder-upload"]) {
    assert.strictEqual(NM.ACT_THING[a], "grade");
    assert.strictEqual(NM.actDenied(ME.manager, a), "");
    assert.ok(NM.actDenied(ME.viewer, a));
  }
});
test("reports: report-open is gated by can:reports, with the reason, and is literal in the screens", () => {
  assert.deepStrictEqual(NM.MAY.reports, ["reports", "אין לך הרשאה להפיק דוח."]);
  assert.strictEqual(NM.ACT_THING["report-open"], "reports");
  const editor = { role: "editor", can: ["grade"] };
  assert.strictEqual(NM.actDenied(editor, "report-open"), "אין לך הרשאה להפיק דוח. אפשר לבקש אותה מהאדמין או ממנהל הקורס.");
  assert.strictEqual(NM.actDenied({ role: "editor", can: ["reports"] }, "report-open"), "");
  assert.strictEqual(NM.actDenied(null, "report-open"), "");
  assert.ok(SCREENS.includes('data-act="report-open"'));
  assert.ok((SCREENS.match(/reportBtn\(A\)/g) || []).length >= 2);   // the statistics screen and the home page
  assert.ok(SCREENS.includes("window.ReportDialog.open(NA.reportCtx("));
  const html = read("website", "new", "index.html");
  const at = (f) => html.indexOf(`<script src="${f}"></script>`);
  assert.ok(at("/plain-math.js") > 0 && at("/report.js") > at("/plain-math.js") && html.indexOf('<script type="module" src="/new/main.js"') > at("/report.js"));
});
test("the buttons of the wording are the key's: a person without can:rubric gets them disabled with the reason", () => {
  ["ref-edit", "ref-save", "ref-restore"].forEach((a) => {
    assert.strictEqual(NM.ACT_THING[a], "key", a);
    assert.strictEqual(NM.actDenied({ role: "grader", can: ["grade", "review"] }, a), `${NM.MAY.key[1]} ${"אפשר לבקש אותה מהאדמין או ממנהל הקורס."}`, a);
    assert.strictEqual(NM.actDenied({ role: "manager", can: ["rubric"] }, a), "", a);
    assert.strictEqual(NM.actDenied(null, a), "", a);
  });
});
test("course editing is the admin's: the three acts are disabled with the reason for a viewer and an editor, open for the admin; written in the screens", () => {
  for (const a of ["courses-edit", "course-edit-open", "course-edit-go"]) {
    assert.strictEqual(NM.ACT_THING[a], "admin", a);
    assert.strictEqual(NM.actDenied(ME.admin, a), "", a);
    assert.strictEqual(NM.actDenied(null, a), "", a);
    for (const who of ["viewer", "grader", "manager"]) assert.ok(NM.actDenied(ME[who], a), who + " " + a);
    assert.strictEqual(NM.actDenied(ME.viewer, a), "רק אדמין פותח קורסים ומטלות.");
    assert.ok(SCREENS.includes(`data-act="${a}"`), a);
  }
  assert.ok(!SCREENS.includes('data-act="add-open"'), "the old button is replaced");
});
test("Claude reading the free text: its two buttons are the settings' (can:rubric), written in the screens", () => {
  for (const a of ["free-understand", "free-apply"]) {
    assert.strictEqual(NM.ACT_THING[a], "settings", a);
    assert.ok(SCREENS.includes(`data-act="${a}"`), a);
    assert.strictEqual(NM.actDenied(ME.viewer, a), NM.denied(ME.viewer, "settings"));
    assert.strictEqual(NM.actDenied(ME.gradeReview, a), NM.denied(ME.gradeReview, "settings"));
    assert.strictEqual(NM.actDenied(ME.manager, a), "");
  }
  assert.ok(SCREENS.includes("Claude, מה הבנת?") && SCREENS.includes("רק הערות, בלי ציון") && SCREENS.includes("להחיל"));
});
test("the material permission and its buttons are the rubric action's", () => {
  assert.deepStrictEqual(NM.MAY.material, ["rubric", "אין לך הרשאה לשנות את פרטי המטלה או את החומרים שלה."]);
  const viewer = { role: "viewer", can: ["review"] };
  for (const act of ["details-save", "material-sheet", "material-solution"]) assert.ok(NM.actDenied(viewer, act), act);
  assert.strictEqual(NM.actDenied({ role: "editor", can: ["rubric"] }, "details-save"), "");
});
test("the readiness buttons of the rubric page are pressable by a person who may build but not grade; a viewer still not", () => {
  const builder = { role: "editor", can: ["rubric"] }, grader = { role: "editor", can: ["grade"] }, viewer = { role: "viewer", can: [] };
  for (const a of ["ready-install", "ready-install-yes", "ready-login", "ready-login-again"]) {
    assert.strictEqual(NM.actDenied(builder, a), "", a);                 // may build: allowed
    assert.strictEqual(NM.actDenied(grader, a), "", a);                  // the grading page as it was
    assert.ok(NM.actDenied(viewer, a).length > 0, a);                    // neither: denied
    assert.strictEqual(NM.actDenied(null, a), "", a);
  }
  assert.ok(NM.actDenied(builder, "grade-go").length > 0);               // nothing else of grading opens up
  assert.ok(NM.actDenied(grader, "rb-build").length > 0);                // and building still needs "rubric"
});

const RUBRIC_BUILD_ACTS = ["rb-approve", "rb-approve-asis", "rb-build", "rb-calibrate", "rb-discard", "rb-import", "rb-open", "rb-publish",
  "rb-resume", "rb-step", "rb-stop", "tb-save", "tb-render", "dl-add", "dl-save", "dl-more", "dl-edit", "dl-remove", "imp-save", "rm-apply",
  "rm-del", "rm-round", "sm-run", "sm-stop", "tex-check", "tex-install"];
const RUBRIC_REVIEW_ACTS = ["rm-add", "sm-remark", "rm-flush"];      // a remark is POST api/new/rubric/remark: can:review on the server

test("actDenied: every action button of the rubric screen is gated by what its route needs (Ruling F-minors c)", () => {
  for (const a of RUBRIC_BUILD_ACTS) assert.strictEqual(NM.ACT_THING[a], "build", a);
  for (const a of RUBRIC_REVIEW_ACTS) assert.strictEqual(NM.ACT_THING[a], "review", a);
  const grader = { role: "editor", can: ["grade", "review"] }, builder = { role: "editor", can: ["rubric"] };
  for (const a of RUBRIC_BUILD_ACTS) {
    assert.ok(NM.actDenied(grader, a).includes("אין לך הרשאה לבנות מכוון"), a);
    assert.strictEqual(NM.actDenied(builder, a), "", a);
  }
  for (const a of RUBRIC_REVIEW_ACTS) {
    assert.strictEqual(NM.actDenied(grader, a), "", a);
    assert.ok(NM.actDenied(builder, a).includes("אין לך הרשאה לשנות ציונים"), a);
  }
  for (const a of ["sm-open", "sm-back", "dl-cancel", "dl-mine-on", "dl-mine-off", "rb-y"]) assert.strictEqual(NM.ACT_THING[a], undefined, a);   // moving around the screen
});

await run();
