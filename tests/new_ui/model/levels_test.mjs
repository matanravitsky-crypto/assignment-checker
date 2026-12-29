// website/new/model/levels.js: a course of comments only. Run: node tests/new_ui/model/levels_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";

test("noGrade follows the server's word on the assignment", () => {
  assert.strictEqual(NM.noGrade({ feedbackOnly: true }), true);
  assert.strictEqual(NM.noGrade({ feedbackOnly: false }), false);
  assert.strictEqual(NM.noGrade({}), false);              // an older system does not send it
  assert.strictEqual(NM.noGrade(null), false);
});
test("levelOf is the sign drawn on the work: all the points, none of them, or some", () => {
  assert.deepStrictEqual([10, 5, 0.5, 0].map((p) => NM.levelOf(p, 10)), ["full", "half", "half", "zero"]);
  assert.deepStrictEqual([null, "", undefined, "x"].map((p) => NM.levelOf(p, 10)), ["", "", "", ""]);
});
test("levelPoints: what a picked level saves, and a section that is partly right keeps its points", () => {
  assert.deepStrictEqual(["full", "half", "zero"].map((l) => NM.levelPoints(l, 10, null)), [10, 5, 0]);
  assert.strictEqual(NM.levelPoints("half", 10, 7), 7);
  assert.strictEqual(NM.levelPoints("half", 10, 10), 5);
  assert.strictEqual(NM.levelPoints("half", 5, 0), 2.5);
  for (const max of [0.5, 1, 3, 7.5]) assert.strictEqual(NM.levelPoints("half", max, 0) * 2 % 1, 0, `${max}: half points only`);
});
test("noteLevel: a note only, something to fix, or the whole section", () => {
  assert.deepStrictEqual([0, 5, 2, 10, 12].map((d) => NM.noteLevel(d, 10)), ["full", "half", "half", "zero", "zero"]);
});
test("okSections counts the sections that are right", () => {
  const a = { rubric: [{ points: 10 }, { points: 10 }, { points: 5 }] };
  assert.deepStrictEqual(NM.okSections(a, { q: [10, 5, 5] }), [2, 3]);
  assert.deepStrictEqual(NM.okSections(a, {}), [0, 0]);
});
test("the statistics have no average, median or pass rate", () => {
  const S = { counts: { graded: 2, submitted: 4, approved: 1 }, grade: { mean: 80, median: 80, pass_pct: 100 }, max_grade: 100 };
  assert.deepStrictEqual(NM.statsTiles(S, true).map((t) => t.label), ["נבדקו", "לבדיקה ידנית", "אושרו"]);
  assert.strictEqual(NM.statsTiles(S).length, 6);
});
test("a rubric of comments may be the text of Rubric.md alone", () => {
  const a = { feedbackOnly: true, noRubric: "", rubric: [{ points: 10 }], rubricFile: { md: "council" } };
  assert.strictEqual(NM.pointsOnly(a), false);
  assert.strictEqual(NM.pointsOnly({ ...a, feedbackOnly: false }), true);
  assert.strictEqual(NM.pointsOnly({ ...a, rubricFile: {} }), true);
});
run();
