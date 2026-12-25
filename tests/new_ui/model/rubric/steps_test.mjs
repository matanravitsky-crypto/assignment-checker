// website/new/model/rubric/steps.js. Run: node tests/new_ui/model/rubric/steps_test.mjs
import assert from "node:assert";
import * as NM from "../../../../website/new/model/index.js";
import { run, test } from "../../page.mjs";
import { labels } from "../data.mjs";

test("rubricPhase: a rebuild of the skill shows as the publishing phase", () => {
  assert.strictEqual(NM.rubricPhase({ job: { running: true, kind: "publish" }, file: { md: "x", approved: true } }), "publishing");
});
test("rubricPhase: the job here, the draft's step, and the files when there is no draft", () => {
  assert.strictEqual(NM.rubricPhase({ job: { running: true, kind: "build" } }), "building");
  assert.strictEqual(NM.rubricPhase({ job: { running: true, kind: "approve" } }), "publishing");
  assert.strictEqual(NM.rubricPhase({ draft: { step: "building" }, job: null }), "interrupted");       // a restart lost the job
  assert.strictEqual(NM.rubricPhase({ draft: { step: "building" }, job: { running: false, kind: "build" } }), "interrupted");
  assert.strictEqual(NM.rubricPhase({ draft: { step: "dilemmas" } }), "dilemmas");
  assert.strictEqual(NM.rubricPhase({ draft: { step: "samples" } }), "samples");
  assert.strictEqual(NM.rubricPhase({ draft: { step: "approve" } }), "approve");
  assert.strictEqual(NM.rubricPhase({ draft: null, file: { md: "rendered", approved: true } }), "approved");
  assert.strictEqual(NM.rubricPhase({ draft: null, file: { md: "council", approved: false } }), "delivered");
  assert.strictEqual(NM.rubricPhase({ draft: null, file: { md: "rendered", approved: false } }), "delivered");
  assert.strictEqual(NM.rubricPhase({ draft: null, file: { md: null } }), "start");
  assert.strictEqual(NM.rubricPhase({ draft: null, file: { md: null, pdf: true, approved: false } }), "delivered");
  assert.strictEqual(NM.rubricPhase({}), "start");
});
test("rubricPhase: a draft that cannot be read does not decide; the files do", () => {
  assert.strictEqual(NM.rubricPhase({ draft: { error: "State.json לא נקרא" }, file: { md: "rendered", approved: true } }), "approved");
  assert.strictEqual(NM.rubricPhase({ draft: { error: "x" }, file: { md: null } }), "start");
});
test("rubricPhase: another computer's fresh lock with no job here is elsewhere, in front of the draft's step", () => {
  const lock = { who: "נועה (PC-2)", since: "2026-12-23T10:00:00" };
  assert.strictEqual(NM.rubricPhase({ lock, job: null, draft: { step: "building" } }), "elsewhere");
  assert.strictEqual(NM.rubricPhase({ lock, draft: null, file: { md: null } }), "elsewhere");
  assert.strictEqual(NM.rubricPhase({ lock, draft: { step: "approve" }, file: { md: "rendered" } }), "elsewhere");
  // my own running job wins over a lock (it is mine), and without the lock the same draft is interrupted
  assert.strictEqual(NM.rubricPhase({ lock, job: { running: true, kind: "build" } }), "building");
  assert.strictEqual(NM.rubricPhase({ lock: null, job: null, draft: { step: "building" } }), "interrupted");
});
test("lockLine: who, since when and how long ago", () => {
  const lock = { who: "נועה (PC-2)", since: "2026-12-23T10:00:00" };
  const now = new Date("2026-12-23T10:12:00").getTime();
  assert.strictEqual(NM.lockAgeMinutes(lock, now), 12);
  assert.strictEqual(NM.lockAgeMinutes({ since: "garbage" }, now), null);
  assert.strictEqual(NM.lockAgeMinutes(null, now), null);
  const line = NM.lockLine(lock, now);
  assert.ok(line.includes("נועה (PC-2)") && line.includes("10:00") && line.includes("12 דקות"), line);
  assert.ok(NM.lockLine({ who: "נועה", since: "2026-12-23T07:00:00" }, now).includes("3 שעות"));
});
test("rubricSteps: four steps with their labels, and which one is now", () => {
  const labels = ["חומרים ובנייה", "דילמות (רשות)", "5 עבודות לדוגמה (רשות)", "אישור"];
  const states = (phase) => NM.rubricSteps(phase).map((s) => s.state);
  assert.deepStrictEqual(NM.rubricSteps("start").map((s) => s.label), labels);
  assert.deepStrictEqual(NM.rubricSteps("start").map((s) => s.key), ["build", "dilemmas", "samples", "approve"]);
  assert.deepStrictEqual(states("start"), ["now", "wait", "wait", "wait"]);
  for (const p of ["building", "interrupted", "elsewhere"]) assert.deepStrictEqual(states(p), ["now", "wait", "wait", "wait"], p);
  assert.deepStrictEqual(states("dilemmas"), ["done", "now", "wait", "wait"]);
  assert.deepStrictEqual(states("samples"), ["done", "done", "now", "wait"]);
  for (const p of ["approve", "publishing", "delivered"]) assert.deepStrictEqual(states(p), ["done", "done", "done", "now"], p);
  assert.deepStrictEqual(states("approved"), ["done", "done", "done", "done"]);
});
test("rubricSteps with the state: a step that was passed over has no check mark, and a draft's steps can be opened", () => {
  const r = { draft: { step: "approve" }, dilemmas: { open: 0, decided: 0 }, samples: { count: 0 } };
  const s = NM.rubricSteps("approve", r);
  assert.deepStrictEqual(s.map((x) => x.state), ["done", "passed", "passed", "now"]);
  assert.deepStrictEqual(s.map((x) => !!x.go), [false, true, true, false]);
  assert.strictEqual(s[2].note, "לא נבדקו");
  assert.deepStrictEqual(NM.rubricSteps("approve", { ...r, dilemmas: { open: 2, decided: 1 }, samples: { count: 5 } }).map((x) => [x.state, x.note || ""]),
    [["done", ""], ["passed", "2 פתוחות"], ["done", ""], ["now", ""]]);
  assert.strictEqual(NM.rubricSteps("approve", { ...r, dilemmas: { open: 0, decided: 3 } })[1].state, "done");
  assert.ok(NM.rubricSteps("samples", { ...r, job: { running: true, kind: "samples" } }).every((x) => !x.go));    // nothing is opened over a run
  assert.ok(NM.rubricSteps("approved", { samples: { count: 0 } }).every((x) => x.state === "done" && !x.go));
});
test("startItems: what the start screen lists, and where each missing one is fixed", () => {
  const ok = { sheet: ["Exercise sheet 1 - Sets.pdf"], solution: "Official solution.pdf", key: false, points: true, pointsBy: { a: 10 }, pointsConfirmed: { by: "x" }, submissions: 40 };
  let s = NM.startItems(ok);
  assert.deepStrictEqual(s.items.map((i) => i.key), ["sheet", "solution", "points", "confirmed", "submissions"]);
  assert.deepStrictEqual([s.ready, s.missing], [true, []]);
  assert.ok(s.items.every((i) => i.ok));
  s = NM.startItems({ sheet: [], solution: null, key: false, points: false, pointsBy: {}, pointsConfirmed: null, submissions: 0 });
  assert.strictEqual(s.ready, false);
  assert.deepStrictEqual(s.missing, ["דף התרגיל", "הפתרון הרשמי", "ניקוד לכל סעיף", "אישור הניקוד", "עבודות שנמשכו"]);
  assert.deepStrictEqual(s.items.map((i) => i.link), ["#details", "#details", "#details", "#details", "#pull"]);
  s = NM.startItems({ ...ok, points: false, pointsConfirmed: true });         // confirmed by the key or a delivered rubric
  assert.deepStrictEqual(s.missing, ["ניקוד לכל סעיף"]);
  assert.strictEqual(NM.startItems(null).ready, false);
});
test("pointsAsk names the count of works, and a draft that is an orphan decides nothing", () => {
  const text = NM.pointsAsk({ count: 3, now: { "קבוצות 11": 50 }, new: { "קבוצות 11": 45 } });
  assert.ok(text.includes("3") && text.includes("קבוצות 11") && text.includes("50") && text.includes("45"));
  assert.strictEqual(NM.rubricPhase({ draft: { orphan: true }, file: { md: "rendered", approved: true } }), "approved");
  assert.strictEqual(NM.rubricPhase({ draft: { orphan: true }, file: {} }), "start");
  assert.strictEqual(NM.rubricPhase({ draft: { error: "x" }, file: { md: "rendered", approved: false } }), "delivered");
});
test("an interrupted draft resumes only where no other computer holds the run (rubricPhase)", () => {
  assert.strictEqual(NM.rubricPhase({ draft: { step: "building" }, job: null, lock: null }), "interrupted");
  assert.strictEqual(NM.rubricPhase({ draft: { step: "building" }, job: null, lock: { who: "x", since: "2026-12-23T10:00:00" } }), "elsewhere");
});
test("a running round is the approve phase, and no other phase is misread", () => {
  assert.strictEqual(NM.rubricPhase({ job: { running: true, kind: "round" }, draft: { step: "approve" } }), "approve");
  assert.strictEqual(NM.rubricPhase({ job: { running: true, kind: "round" }, draft: null, file: { md: "rendered", approved: true } }), "approve");   // opening the draft
  assert.strictEqual(NM.rubricPhase({ job: { running: true, kind: "round" }, draft: { step: "dilemmas" } }), "approve");
  assert.strictEqual(NM.rubricPhase({ job: { running: false, kind: "round", error: "x" }, draft: { step: "approve" } }), "approve");
  assert.strictEqual(NM.rubricPhase({ job: { running: false, kind: "round" }, draft: null, file: { md: "rendered", approved: true } }), "approved");
  assert.strictEqual(NM.rubricPhase({ job: { running: true, kind: "build" } }), "building");        // unchanged
});
test("rubricPhase: an import is its own phase, a running one and a stopped one, and never a build, an approve or an approved draft", () => {
  assert.strictEqual(NM.rubricPhase({ job: { running: true, kind: "import" }, draft: { kind: "imported", step: "importing" }, lock: { who: "x" } }), "importing");
  assert.strictEqual(NM.rubricPhase({ job: { running: true, kind: "import" } }), "importing");                      // before the draft is read
  assert.strictEqual(NM.rubricPhase({ job: { running: false, kind: "import", error: "x" }, draft: { kind: "imported", step: "importing" } }), "importing");
  assert.strictEqual(NM.rubricPhase({ job: null, draft: { kind: "imported", step: "importing" } }), "importing");      // a restart lost the job
  assert.strictEqual(NM.rubricPhase({ job: { running: false, kind: "import" }, draft: { kind: "imported", step: "dilemmas" } }), "dilemmas");
  assert.strictEqual(NM.rubricPhase({ job: null, draft: { kind: "imported", step: "approve" }, file: { md: "rendered", approved: true } }), "approve");
  assert.strictEqual(NM.rubricPhase({ job: { running: true, kind: "import" }, file: { md: "rendered", approved: true } }), "importing");
  assert.deepStrictEqual(NM.rubricSteps("importing").map((s) => s.state), ["now", "wait", "wait", "wait"]);
});
test("rubricPhase: another computer's import (a lock, no job here, step importing) is elsewhere, not a stopped local import", () => {
  const draft = { kind: "imported", step: "importing" };
  assert.strictEqual(NM.rubricPhase({ job: null, lock: { who: "נועה (OTHER-PC-9)", since: "2026-12-24T10:00:00" }, draft }), "elsewhere");
  assert.strictEqual(NM.rubricPhase({ job: { running: false, kind: "import", error: "x" }, lock: { who: "נועה (OTHER-PC-9)" }, draft }), "elsewhere");
  assert.strictEqual(NM.rubricPhase({ job: null, lock: null, draft }), "importing");                       // no lock: this computer's, stopped
  assert.strictEqual(NM.rubricPhase({ job: { running: true, kind: "import" }, lock: { who: "me" }, draft }), "importing");   // the run here holds the lock itself
});
test("rubricPhase: a samples run here is the samples phase, whatever the draft's step says", () => {
  assert.strictEqual(NM.rubricPhase({ job: { running: true, kind: "samples" }, draft: { step: "approve" } }), "samples");
  assert.strictEqual(NM.rubricPhase({ job: { running: true, kind: "samples" }, draft: { step: "dilemmas" }, lock: null }), "samples");
  assert.strictEqual(NM.rubricPhase({ job: { running: false, kind: "samples" }, draft: { step: "approve" } }), "approve");   // ended: the step decides
  assert.strictEqual(NM.rubricPhase({ job: { running: false, kind: "samples", error: "x" }, draft: { step: "samples" } }), "samples");
});
test("rubricPhase: a running calibration is the approved phase, and the draft it opens is the dilemmas phase", () => {
  const approved = { md: "rendered", approved: true };
  assert.strictEqual(NM.rubricPhase({ job: { running: true, kind: "calibrate" }, draft: null, file: approved }), "approved");
  assert.strictEqual(NM.rubricPhase({ job: { running: true, kind: "calibrate" }, draft: { step: "approve" }, file: approved }), "approve");
  assert.strictEqual(NM.rubricPhase({ job: { running: false, kind: "calibrate" }, draft: { step: "dilemmas" }, file: approved }), "dilemmas");
  assert.strictEqual(NM.rubricPhase({ job: { running: false, kind: "calibrate", error: "x" }, draft: null, file: approved }), "approved");
  assert.strictEqual(NM.jobLine({ running: true, kind: "calibrate", phase: "calibration", current: 1, total: 3 }), "הוועדה קוראת את דוחות הבדיקה ומציעה שורות וניסוחים");
});
test("deliveredFile: the rubric state knows a newer delivered rubric than the page", () => {
  const f = { pdf: true, pdfAt: "2026-12-25T16:36", md: "rendered", approved: true, rounds: 1, path: "x" };
  assert.strictEqual(NM.deliveredFile(f, { ...f, path: "y" }), "");
  assert.notStrictEqual(NM.deliveredFile(f, { ...f, pdfAt: "2026-12-25T16:53" }), "");
  assert.notStrictEqual(NM.deliveredFile(f, { ...f, approved: false }), "");
  assert.notStrictEqual(NM.deliveredFile(undefined, f), "");
  assert.strictEqual(NM.deliveredFile(f, null), "");
  assert.strictEqual(NM.deliveredFile(f, undefined), "");
});

await run();
