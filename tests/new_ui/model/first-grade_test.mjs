// website/new/model/first-grade.js. Run: node tests/new_ui/model/first-grade_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";
import { A8, S8, gradedWithCourseGrade, policyA, sub } from "./data.mjs";

const FAILED = { id: "0009", status: "pulled", score: null, q: [], approved: false, feedback: "", comments: [], marks: [],
  reviewKind: "failed", failed: "Claude לא ענה" };
const POL = { ...A8, rubric: [{ label: "1א", points: 25 }, { label: "1ב", points: 25 }, { label: "2", points: 50 }],
  coursePolicy: { perQuestion: "share", groups: ["1", "1", "2"] } };

test("firstGrade: the form shows for a work with no points per question, and only where a grade can be saved", () => {
  assert.strictEqual(NM.firstGrade(A8, FAILED), true);
  assert.strictEqual(NM.firstGrade(A8, { ...S8, q: [20, 25] }), true);  // points that do not fit the rubric
  assert.strictEqual(NM.firstGrade(A8, { ...S8, q: [20, "x", 35] }), true);
  assert.strictEqual(NM.firstGrade(A8, S8), false);  // graded: notes are edited, as before
  assert.strictEqual(NM.firstGrade({ ...A8, noRubric: "אין מחוון" }, FAILED), false);
  assert.strictEqual(NM.firstGrade({ ...A8, rubric: [] }, FAILED), false);
  assert.strictEqual(NM.firstGrade(A8, { ...FAILED, status: "grading" }), false);
  assert.strictEqual(NM.firstGrade(null, FAILED), false);
});
test("firstDraft: as website/app.js draft() starts it (no grade: the rubric's points; a grade: its own points, else 0)", () => {
  const d = NM.firstDraft(A8, FAILED);
  assert.deepStrictEqual(d.points, [25, 25, 50]);
  assert.deepStrictEqual(d.comments, ["", "", ""]);
  assert.deepStrictEqual(d.mistakes, [[], [], []]);
  assert.strictEqual(d.feedback, "");
  assert.strictEqual(d.handed, null);  // no course policy
  assert.strictEqual(d.base, NM.subSig(FAILED));
  const half = NM.firstDraft(A8, { ...S8, q: [20, 25], comments: ["x"], mistakes: [["m"]] });
  assert.deepStrictEqual(half.points, [20, 25, 0]);
  assert.deepStrictEqual(half.comments, ["x", "", ""]);
  assert.deepStrictEqual(half.mistakes, [["m"], [], []]);
  assert.strictEqual(half.feedback, "עבודה טובה.");
  assert.deepStrictEqual(NM.firstDraft(POL, FAILED).handed, [true, true, true]);
  assert.deepStrictEqual(NM.firstDraft(POL, { ...FAILED, submitted: [true, false, true] }).handed, [true, false, true]);
});
test("halfPoint and firstCheck: half points from 0 to the question's points; a question with no number stops the save", () => {
  assert.strictEqual(NM.halfPoint("7.3", 10), 7.5);
  assert.strictEqual(NM.halfPoint("7.2", 10), 7);
  assert.strictEqual(NM.halfPoint("12", 10), 10);
  assert.strictEqual(NM.halfPoint("-1", 10), 0);
  assert.strictEqual(NM.halfPoint("", 10), null);
  assert.strictEqual(NM.halfPoint("abc", 10), null);
  const d = NM.firstDraft(A8, FAILED);
  assert.strictEqual(NM.firstCheck(A8, d), "");
  assert.match(NM.firstCheck(A8, { ...d, points: [25, null, 50] }), /חסר ניקוד ל12/);
  assert.match(NM.firstCheck(A8, { ...d, points: [26, 25, 50] }), /11.*בין 0 ל-25/);
  assert.match(NM.firstCheck(A8, { ...d, points: [-1, 25, 50] }), /בין 0/);
});
test("firstBody: the body website/app.js saveReview sends; `submitted` when changed or when the work has no course grade", () => {
  const d = { ...NM.firstDraft(A8, FAILED), points: [20, 25, 40], comments: ["חסר נימוק", "", ""], feedback: "טוב." };
  assert.deepStrictEqual(NM.firstBody(A8, FAILED, d), {
    course: "Linear Algebra", assignment: "Assignment 0", number: "0009", points: [20, 25, 40],
    comments: ["חסר נימוק", "", ""], feedback: "טוב.", mistakes: [[], [], []], reason: "", marks: [] });
  // by submission: a failed work has no course grade, so what was handed in is sent
  const p = NM.firstDraft(POL, FAILED);
  assert.deepStrictEqual(NM.firstBody(POL, FAILED, p).submitted, [true, true, true]);
  // a work that has a course grade: only when the person changed what was handed in
  const graded = { ...FAILED, courseGrade: 50, submitted: [true, true, false] };
  assert.strictEqual("submitted" in NM.firstBody(POL, graded, NM.firstDraft(POL, graded)), false);
  const changed = NM.handedSet(POL, NM.firstDraft(POL, graded), "1");
  assert.deepStrictEqual(NM.firstBody(POL, graded, changed).submitted, [true, true, true]);
  // the body is a copy: changing it does not change the form
  const b = NM.firstBody(A8, FAILED, d); b.points[0] = 0; b.comments[0] = "";
  assert.strictEqual(d.points[0], 20); assert.strictEqual(d.comments[0], "חסר נימוק");
});
test("firstZero, handedSet and courseOf: as website/app.js (zero-all, the chips, moodle/grades.course_grade)", () => {
  const p = NM.firstDraft(POL, FAILED);
  const z = NM.firstZero(p);
  assert.deepStrictEqual(z.points, [0, 0, 0]);
  assert.deepStrictEqual(z.handed, [false, false, false]);
  assert.strictEqual(z.handedChanged, true);
  assert.deepStrictEqual(NM.firstZero(NM.firstDraft(A8, FAILED)).handed, null);
  assert.deepStrictEqual(NM.courseGroups(POL), [{ name: "1", at: [0, 1] }, { name: "2", at: [2] }]);
  const off1 = NM.handedSet(POL, p, "0");  // question 1 (both parts) off
  assert.deepStrictEqual(off1.handed, [false, false, true]);
  assert.deepStrictEqual(NM.handedSet(POL, off1, "0").handed, [true, true, true]);
  assert.deepStrictEqual(NM.handedSet(POL, z, "all").handed, [true, true, true]);
  assert.strictEqual(NM.courseOf(POL, FAILED, p), 100);
  assert.strictEqual(NM.courseOf(POL, FAILED, off1), 50);
  assert.strictEqual(NM.courseOf(POL, FAILED, { ...p, handed: [true, false, false], handedChanged: true }), 25);  // share
  const any = { ...POL, coursePolicy: { perQuestion: "any", groups: ["1", "1", "2"] } };
  assert.strictEqual(NM.courseOf(any, FAILED, { ...p, handed: [true, false, false], handedChanged: true }), 50);
  assert.strictEqual(NM.courseOf(POL, { ...FAILED, courseGrade: 70 }, p), 70);  // as saved, until changed
  assert.strictEqual(NM.courseOf(POL, { ...FAILED, courseWhy: "העבודה מוקלדת" }, p), 0);
  assert.strictEqual(NM.courseOf(A8, FAILED, NM.firstDraft(A8, FAILED)), null);
});
test("firstDirty: the form differs from how it started on this work", () => {
  const d = NM.firstDraft(A8, FAILED);
  assert.strictEqual(NM.firstDirty(A8, FAILED, d), false);
  assert.strictEqual(NM.firstDirty(A8, FAILED, { ...d, feedback: "x" }), true);
  assert.strictEqual(NM.firstDirty(A8, FAILED, { ...d, points: [25, 25, 49] }), true);
  assert.strictEqual(NM.firstDirty(A8, FAILED, null), false);
});
test("a graded work under a course policy: the toggles change the Moodle grade and are sent", () => {
  const a = { ...policyA }, sub = gradedWithCourseGrade;
  const d = NM.reviewHanded(a, sub, {}, "1");            // the second question off
  assert.deepStrictEqual(d.handed, [true, false, true, true]);
  assert.strictEqual(d.handedChanged, true);
  assert.strictEqual(NM.courseOf(a, sub, d), 75);
  assert.ok(NM.courseOf(a, sub, d) < 100);
  assert.deepStrictEqual(NM.reviewBody(a, sub, d).submitted, d.handed);
  assert.strictEqual(NM.isChanged(sub, d), true);
});
test("reviewHanded: turning the same question on again hands it in, and an assignment with no policy keeps the draft as it was", () => {
  const off = NM.reviewHanded(policyA, gradedWithCourseGrade, {}, "1");
  assert.deepStrictEqual(NM.reviewHanded(policyA, gradedWithCourseGrade, off, "1").handed, [true, true, true, true]);
  assert.deepStrictEqual(NM.reviewHanded(policyA, gradedWithCourseGrade, off, "all").handed, [true, true, true, true]);
  const plain = { ...policyA, coursePolicy: undefined };
  assert.deepStrictEqual(NM.reviewHanded(plain, gradedWithCourseGrade, {}, "1"), {});
});

await run();
