// Node tests for website/new/model.js (run: node tests/new_ui/model_test.js). Fake data only.
const assert = require("assert");
const path = require("path");
const NM = require(path.join(__dirname, "..", "..", "website", "new", "model.js"));

let failed = 0;
function test(name, fn) {
  try { fn(); console.log("ok  " + name); } catch (e) { failed++; console.log("FAIL " + name + "\n" + e.stack); }
}

const sub = (id, status, extra = {}) => ({ id, status, q: [], score: null, approved: false, reviewKind: "", marks: [], ...extra });
const state = {
  courses: [{ id: "la", name: "אלגברה לינארית", folder: "Linear Algebra" }],
  assignments: [
    { id: "la0", courseId: "la", empty: true, subs: [] },
    { id: "la1", courseId: "la", noRubric: true, rubric: [], subs: [sub("0001", "pulled")] },
    { id: "la2", courseId: "la", noRubric: false, rubric: [{ label: "1", points: 50 }], subs: [
      sub("0001", "pulled"), sub("0002", "graded", { score: 80, approved: true }),
      sub("0003", "returned", { score: 90 }), sub("0004", "graded", { score: 70, reviewKind: "unreadable" })] },
  ],
};

test("coursesOf groups assignments in state order, empty slots included", () => {
  const c = NM.coursesOf(state);
  assert.strictEqual(c.length, 1);
  assert.deepStrictEqual(c[0].assignments.map((a) => a.id), ["la0", "la1", "la2"]);
  assert.strictEqual(c[0].name, "אלגברה לינארית");
});

test("countsOf", () => {
  assert.deepStrictEqual(NM.countsOf(state.assignments[2]), { pulled: 4, graded: 3, review: 1, approved: 1, returned: 1 });
  assert.deepStrictEqual(NM.countsOf(state.assignments[0]), { pulled: 0, graded: 0, review: 0, approved: 0, returned: 0 });
});

test("stageOf: empty slot, no rubric, working assignment", () => {
  assert.deepStrictEqual(NM.stageOf(state.assignments[0]), { pull: "now", rubric: "wait", grade: "wait", review: "wait" });
  assert.deepStrictEqual(NM.stageOf(state.assignments[1]), { pull: "done", rubric: "now", grade: "wait", review: "wait" });
  const s = NM.stageOf(state.assignments[2]);
  assert.strictEqual(s.pull, "done"); assert.strictEqual(s.rubric, "done");
  assert.strictEqual(s.grade, "now"); assert.strictEqual(s.review, "now");
});

test("stageOf: everything graded and returned", () => {
  const a = { subs: [sub("1", "returned", { score: 1 })], rubric: [{ label: "1", points: 1 }] };
  assert.deepStrictEqual(NM.stageOf(a), { pull: "done", rubric: "done", grade: "done", review: "done" });
});

test("stageOf: a failed, never-graded work keeps review open", () => {
  const a = { noRubric: "", subs: [sub("0001", "pulled", { reviewKind: "failed" })] };
  assert.deepStrictEqual(NM.stageOf(a), { pull: "done", rubric: "done", grade: "now", review: "now" });
});

test("stageOf: rubric before the first pull", () => {
  assert.strictEqual(NM.stageOf({ noRubric: "", subs: [] }).rubric, "done");
  assert.strictEqual(NM.stageOf({ noRubric: "במחוון אין ניקוד...", subs: [] }).rubric, "now");
  assert.strictEqual(NM.stageOf({ noRubric: "", subs: [] }).grade, "wait");
});

test("stageOf: hand-entered grades without a rubric", () => {
  const a = { noRubric: "x", subs: [sub("1", "graded", { score: 5 }), sub("2", "pulled")] };
  assert.strictEqual(NM.stageOf(a).grade, "now");
  assert.strictEqual(NM.stageOf({ noRubric: "x", subs: [sub("1", "graded", { score: 5 })] }).grade, "done");
});

test("mean and median", () => {
  assert.strictEqual(NM.mean([80, 90, 95]), 88.3);
  assert.strictEqual(NM.median([80, 90, 95, 100]), 92.5);
  assert.strictEqual(NM.median([3, 1, 2]), 2);
  assert.strictEqual(NM.mean([]), null);
  assert.strictEqual(NM.median([]), null);
});

test("gradesOf reads numeric scores of graded subs only", () => {
  const a = { subs: [sub("1", "graded", { score: 80 }), sub("2", "returned", { score: "90" }),
    sub("3", "graded", { score: null }), sub("4", "pulled", { score: 50 }), sub("5", "graded", { score: "x" })] };
  assert.deepStrictEqual(NM.gradesOf(a), [80, 90]);
});

const subs = [sub("0001", "pulled"), sub("0002", "graded", { approved: true }), sub("0003", "graded", { reviewKind: "failed" }),
  sub("0014", "graded"), sub("0015", "returned")];
const nums = (xs) => xs.map((s) => s.id);
const F = (o) => nums(NM.filterWorks(subs, { filter: "all", query: "", seen: new Set(), sel: new Set(), ...o }));

test("FILTERS", () => assert.deepStrictEqual(NM.FILTERS, ["all", "todo", "seen", "person", "edited", "sel"]));
test("filter all / query", () => {
  assert.strictEqual(F({}).length, 5);
  assert.deepStrictEqual(F({ query: " 001 " }), ["0001", "0014", "0015"]);
  assert.deepStrictEqual(F({ query: "0014" }), ["0014"]);
});
test("filter todo / seen", () => {
  assert.deepStrictEqual(F({ filter: "todo", seen: new Set(["0002"]) }), ["0003", "0014", "0015"]);
  assert.deepStrictEqual(F({ filter: "seen", seen: new Set(["0002", "0001"]) }), ["0001", "0002"]);
});
test("filter person / edited / sel", () => {
  assert.deepStrictEqual(F({ filter: "person" }), ["0003"]);
  assert.deepStrictEqual(F({ filter: "edited" }), ["0002"]);
  assert.deepStrictEqual(F({ filter: "sel", sel: new Set(["0014"]) }), ["0014"]);
});

const asg = { rubric: [{ label: "1", points: 10 }, { label: "2", points: 20 }] };
const withMarks = { q: [8, 15], marks: [{ part: "1", deduct: 2 }, { part: "2", deduct: 5 }, { part: "zz", deduct: 3 }] };
test("pointsAfterEdits: no edits keeps q", () => assert.deepStrictEqual(NM.pointsAfterEdits(asg, withMarks, []), [8, 15]));
test("pointsAfterEdits: remove", () => assert.deepStrictEqual(NM.pointsAfterEdits(asg, withMarks, [{ i: 0, remove: true }]), [10, 15]));
test("pointsAfterEdits: change", () => assert.deepStrictEqual(NM.pointsAfterEdits(asg, withMarks, [{ i: 1, deduct: 1.5 }]), [8, 18.5]));
test("pointsAfterEdits: add", () => assert.deepStrictEqual(NM.pointsAfterEdits(asg, withMarks, [{ add: true, part: "1", deduct: 3 }]), [5, 15]));
test("pointsAfterEdits: mark with no question changes nothing", () => {
  assert.deepStrictEqual(NM.pointsAfterEdits(asg, withMarks, [{ i: 2, remove: true }, { i: 2, deduct: 0 }]), [8, 15]);
});
test("pointsAfterEdits: clamp at 0 and at the question's points", () => {
  assert.deepStrictEqual(NM.pointsAfterEdits(asg, withMarks, [{ add: true, part: "1", deduct: 50 }]), [0, 15]);
  assert.deepStrictEqual(NM.pointsAfterEdits(asg, withMarks, [{ i: 0, deduct: -5 }]), [10, 15]);
});
test("pointsAfterEdits: missing q entries count as 0, length of the rubric", () => {
  assert.deepStrictEqual(NM.pointsAfterEdits(asg, { q: [], marks: [] }, [{ add: true, part: "2", deduct: 1 }]), [0, 0]);
  assert.strictEqual(NM.pointsAfterEdits(asg, { q: [1], marks: [] }, []).length, 2);
});

const up = [sub("0001", "pulled"), sub("0002", "graded"), sub("0003", "graded"), sub("0004", "returned"), sub("0005", "graded")];
test("uploadNumbers: all / seen / sel, never returned or ungraded", () => {
  const seen = new Set(["0001", "0003", "0004"]), sel = new Set(["0002", "0004", "0001"]);
  assert.deepStrictEqual(NM.uploadNumbers(up, "all", seen, sel), ["0002", "0003", "0005"]);
  assert.deepStrictEqual(NM.uploadNumbers(up, "seen", seen, sel), ["0003"]);
  assert.deepStrictEqual(NM.uploadNumbers(up, "sel", seen, sel), ["0002"]);
});

test("greeting", () => {
  assert.strictEqual(NM.greeting("דנה"), "ברוך הבא, דנה");
  NM.FEMALE.add("דנה");
  assert.strictEqual(NM.greeting("דנה"), "ברוכה הבאה, דנה");
  NM.FEMALE.delete("דנה");
  assert.strictEqual(NM.greeting(""), "");
});

test("freeLines on the prototype's sample lines", () => {
  const r = NM.freeLines("מי שכתב את ההסבר במילים במקום בסימונים לא מאבד נקודות.\nבהגשות 0 ו-1 לא להוריד על סדר השורות.\n- מקבלים גם סימון [v]B\nמה עושים עם מי שהגיש את הדף הלא נכון?");
  assert.deepStrictEqual(r.map((x) => x.kind), ["rule", "rule", "rule", "question"]);
  assert.strictEqual(r[0].scope, "כל ההגשות");
  assert.strictEqual(r[1].scope, "רק הגשות 0 ו-1");
  assert.strictEqual(r[2].text, "מקבלים גם סימון [v]B");
  assert.strictEqual(NM.freeLines("בהגשה 3 לא להוריד")[0].scope, "רק הגשה 3");
  assert.deepStrictEqual(NM.freeLines(""), []);
});

test("moodleGrade in each mode", () => {
  const s = (moodle) => ({ moodle });
  assert.strictEqual(NM.moodleGrade(s({ mode: "grade" }), 73, 100), 73);
  assert.strictEqual(NM.moodleGrade(s({ mode: "fixed", fixed: 100 }), 5, 100), 100);
  assert.strictEqual(NM.moodleGrade(s({ mode: "fixed", fixed: 100 }), 0, 100), 0);
  assert.strictEqual(NM.moodleGrade(s({ mode: "share" }), 73, 100), null);
  const t = s({ mode: "table", table: [{ from: 0, to: 0 }, { from: 60, to: 100 }, { from: 30, to: 50 }] });
  assert.strictEqual(NM.moodleGrade(t, 29, 100), 0);
  assert.strictEqual(NM.moodleGrade(t, 30, 100), 50);
  assert.strictEqual(NM.moodleGrade(t, 59.9, 100), 50);
  assert.strictEqual(NM.moodleGrade(t, 95, 100), 100);
  assert.strictEqual(NM.moodleGrade(s({ mode: "table", table: [{ from: 50, to: 80 }] }), 10, 100), 10);
});

if (failed) { console.log(failed + " failed"); process.exit(1); }
console.log("all passed");
