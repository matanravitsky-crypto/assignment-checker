// website/new/model/steps.js. Run: node tests/new_ui/model/steps_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";

const work = (status, more) => ({ status, ...more });
const A = (subs, more) => ({ id: "a", subs, noRubric: "", rubric: [{ label: "1", points: 100, criteria: "x" }], ...more });

test("stepsOf: every step says where it stands", () => {
  const s = NM.stepsOf(A([work("returned"), work("graded"), work("waiting")], { moodle: { submitted: 9, waiting: 6, at: "2026-12-31T10:00" } }));
  assert.deepStrictEqual(Object.keys(s), NM.STEPS);
  assert.deepStrictEqual(s.pull, { state: "done", note: "נמשכו 3 מתוך 9" });
  assert.deepStrictEqual(s.rubric, { state: "done", note: "יש מכוון" });
  assert.deepStrictEqual(s.grade, { state: "now", note: "נבדקו 2 מתוך 3" });
  assert.deepStrictEqual(s.review, { state: "now", note: "הוחזרו 1 מתוך 2" });
});
test("stepsOf: who waits for a person is said at the review, also when nothing was graded", () => {
  const flag = { reviewKind: "unreadable" };
  assert.strictEqual(NM.stepsOf(A([work("graded", flag), work("graded", flag), work("waiting")])).review.note, "הוחזרו 0 מתוך 2 · 2 מחכות לאדם");
  assert.strictEqual(NM.stepsOf(A([work("waiting", flag)])).review.note, "אחת מחכה לאדם");
});
test("stepsOf: an assignment that was not pulled has nothing to count", () => {
  const s = NM.stepsOf({ id: "a", empty: true, subs: [], noRubric: "אין" });
  assert.deepStrictEqual(NM.STEPS.map((k) => s[k].note), ["עוד לא נמשכו", "אין מכוון", "", ""]);
  assert.strictEqual(s.pull.state, "now");
});
test("stepToOpen: where the assignment stands, or the step this person was at while it is not done", () => {
  const none = { id: "a", empty: true, subs: [] }, waiting = A([work("waiting"), work("graded")]), all = A([work("returned")]);
  assert.strictEqual(NM.stepToOpen(none), "pull");
  assert.strictEqual(NM.stepToOpen(A([work("waiting")], { noRubric: "אין" })), "rubric");
  assert.strictEqual(NM.stepToOpen(waiting), "grade");
  assert.strictEqual(NM.stepToOpen(waiting, "review"), "review");
  assert.strictEqual(NM.stepToOpen(waiting, "pull"), "grade");          // the pull is done since: on to the next
  assert.strictEqual(NM.stepToOpen(waiting, "home"), "grade");
  assert.strictEqual(NM.stepToOpen(all), "review");
  assert.strictEqual(NM.stepToOpen(all, "grade"), "review");
});
await run();
