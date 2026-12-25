// website/new/model/assignments.js. Run: node tests/new_ui/model/assignments_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";
import { state, sub } from "./data.mjs";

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
test("pointsOnly: points typed in the details are not a rubric yet (the trial run of 2026-12-25)", () => {
  const q = [{ label: "דף 8", points: 15, criteria: "", deductions: [] }], sub = (graded) => ({ subs: [graded ? { status: "graded", grade: 80 } : { status: "pending" }] });
  const a = { noRubric: "", officialKey: null, rubricFile: { pdf: false }, rubric: q, ...sub(false) };
  assert.strictEqual(NM.pointsOnly(a), true);
  assert.strictEqual(NM.stageOf(a).rubric, "now");
  assert.strictEqual(NM.pointsOnly({ ...a, rubric: [{ ...q[0], criteria: "שלוש נקודות" }] }), false);
  assert.strictEqual(NM.pointsOnly({ ...a, rubric: [{ ...q[0], deductions: [{ text: "חסר", points: 2 }] }] }), false);
  assert.strictEqual(NM.pointsOnly({ ...a, rubricFile: { pdf: true } }), false);
  assert.strictEqual(NM.pointsOnly({ ...a, officialKey: { files: [] } }), false);
  assert.strictEqual(NM.pointsOnly({ ...a, noRubric: "אין" }), false);
  assert.strictEqual(NM.pointsOnly({ ...a, rubric: [] }), false);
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
test("finished: every stage done, and only then", () => {
  const R = [{ label: "1", points: 1 }];
  const returned = (n) => Array.from({ length: n }, (_, i) => sub(String(i + 1).padStart(4, "0"), "returned", { score: 1 }));
  assert.strictEqual(NM.finished({ noRubric: "", rubric: R, subs: returned(140) }), true);
  // 140 returned and 5 pulled since: the review stage is "done", the grading is not, so the assignment is not finished
  const more = { noRubric: "", rubric: R, subs: returned(140).concat(["0141", "0142", "0143", "0144", "0145"].map((n) => sub(n, "pulled"))) };
  assert.deepStrictEqual(NM.stageOf(more), { pull: "done", rubric: "done", grade: "now", review: "done" });
  assert.strictEqual(NM.finished(more), false);
  assert.strictEqual(NM.finished({ noRubric: "", rubric: R, subs: [sub("1", "returned", { score: 1 }), sub("2", "graded", { score: 1 })] }), false);
  assert.strictEqual(NM.finished({ noRubric: "", rubric: R, subs: [sub("1", "returned", { score: 1, reviewKind: "unreadable" })] }), false);
  assert.strictEqual(NM.finished({ noRubric: "x", rubric: [], subs: [sub("1", "returned", { score: 1 })] }), false);
  assert.strictEqual(NM.finished({ empty: true, subs: [] }), false);
  assert.strictEqual(NM.finished({ noRubric: "", rubric: R, subs: [] }), false);
  assert.strictEqual(NM.finished(null), false);
  state.assignments.forEach((a) => assert.strictEqual(NM.finished(a), false));
});
test("currentOf: the first pulled assignment not finished, else the last pulled, else the first slot", () => {
  const R = [{ label: "1", points: 1 }];
  const done = (id) => ({ id, noRubric: "", rubric: R, subs: [sub("0001", "returned", { score: 1 })] });
  const slot = (id) => ({ id, empty: true, subs: [] });
  const late = { id: "a1", noRubric: "", rubric: R, subs: [sub("0001", "returned", { score: 1 }), sub("0002", "pulled")] };
  assert.strictEqual(NM.currentOf([done("a0"), late, done("a2"), slot("a3")]).id, "a1");
  assert.strictEqual(NM.currentOf([done("a0"), done("a1"), slot("a2")]).id, "a1");
  assert.strictEqual(NM.currentOf([slot("a0"), slot("a1")]).id, "a0");
  assert.strictEqual(NM.currentOf([{ id: "a0", noRubric: "", rubric: R, subs: [] }, slot("a1")]).id, "a0");
  assert.strictEqual(NM.currentOf([]), null);
  assert.strictEqual(NM.currentOf(state.assignments).id, "la1");
  assert.deepStrictEqual(NM.pulledOf(state.assignments).map((a) => a.id), ["la1", "la2"]);
});
test("a work a person already saved no longer waits for a person (the current site's queue: !approved && review)", () => {
  const a = { rubric: [{ label: "1", points: 50 }], subs: [sub("0001", "graded", { score: 40, reviewKind: "unreadable" }),
    sub("0002", "graded", { score: 45, reviewKind: "unreadable", approved: true })] };
  assert.strictEqual(NM.countsOf(a).review, 1);
  assert.deepStrictEqual(NM.filterWorks(a.subs, { filter: "person" }).map((s) => s.id), ["0001"]);
  assert.deepStrictEqual(a.subs.map(NM.needsPerson), [true, false]);
  assert.strictEqual(NM.needsPerson(sub("0003", "graded", { reviewKind: "" })), false);
});

await run();
