// website/new/model/details.js. Run: node tests/new_ui/model/details_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";

test("confirmSettled: approved points ask for a tick only after a change", () => {
  const v = { questions: [{ sheet: "דף", numbers: [8, 11] }], rules: [], maxGrade: 100, key: false, pedagogyRubric: false,
    points: [{ label: "דף 8", points: 15, from: "rubric" }, { label: "דף 11", points: 21, from: "rubric" }], pointsConfirmed: { by: "מתן", at: "2026-12-25T10:57:53" } };
  const d = NM.detailsDraft(v);
  assert.strictEqual(NM.confirmSettled(d, v), true);
  assert.strictEqual(NM.confirmSettled({ ...d, points: [15, 20] }, v), false);
  assert.strictEqual(NM.confirmSettled({ ...d, confirm: true }, v), false);
  assert.strictEqual(NM.confirmSettled(d, { ...v, pointsConfirmed: null }), false);
});

const view5 = { course: "2026-2027/A/Linear Algebra", assignment: "Assignment 2",
  questions: [{ sheet: "דף קבוצות", numbers: [11, 12] }, { sheet: "דף מרוכבים", numbers: [6, 7, 8] }],
  labels: ["דף קבוצות 11", "דף קבוצות 12", "דף מרוכבים 6", "דף מרוכבים 7", "דף מרוכבים 8"],
  rules: ["כתב יד, קובץ PDF אחד"], maxGrade: 100,
  points: ["דף קבוצות 11", "דף קבוצות 12", "דף מרוכבים 6", "דף מרוכבים 7", "דף מרוכבים 8"].map((label) => ({ label, points: null, from: "" })),
  key: false, pedagogyRubric: false, pointsConfirmed: null, graded: 0, approved: 0 };

test("detailsBody sends only what changed, with the acknowledgement when given", () => {
  const v = view5, d = NM.detailsDraft(v);
  assert.deepStrictEqual(NM.detailsBody(d, v), { course: v.course, assignment: v.assignment });
  const p = { ...d, points: [20, 20, 20, 20, 20], confirm: true };
  assert.deepStrictEqual(Object.keys(NM.detailsBody(p, v, 2)).sort(), ["ack", "assignment", "confirm", "course", "points"]);
  assert.strictEqual(NM.detailsBody(p, v, 2).ack, 2);
  assert.strictEqual(NM.detailsBody(p, v, 2, true).sumAck, true);
  assert.strictEqual("sumAck" in NM.detailsBody(p, v, 2), false);   // the tick is the person's, never sent by itself
  assert.deepStrictEqual(NM.detailsBody({ ...d, maxGrade: 80 }, v), { course: v.course, assignment: v.assignment, maxGrade: 80 });
  assert.deepStrictEqual(NM.detailsBody({ ...d, rules: [] }, v).rules, []);
});
test("detailsBody never sends points when a key or a rubric holds them", () => {
  const d = NM.detailsDraft(view5), p = { ...d, points: [20, 20, 20, 20, 20] };
  assert.strictEqual("points" in NM.detailsBody(p, { ...view5, key: true }), false);
  assert.strictEqual("points" in NM.detailsBody(p, { ...view5, pedagogyRubric: true }), false);
  assert.ok(NM.pointsLocked({ ...view5, pedagogyRubric: true }).includes("במטלה יש מחוון"));
  assert.ok(NM.pointsLocked({ ...view5, key: true }).includes("מכוון"));
  assert.strictEqual(NM.pointsLocked(view5), "");
});
test("detailsCheck: the server's rules, in Hebrew", () => {
  const d = NM.detailsDraft(view5);
  assert.ok(NM.detailsCheck({ ...d, questions: [{ sheet: "דף", numbers: [1, 1] }] }).includes("כפול"));
  // the questions of an older rubric have no sheet's name: shown, not sent, so they do not stop the save of the rules
  const old = { questions: [{ sheet: "", numbers: [1, 2] }], rules: [], maxGrade: 100, points: [{ label: "1", points: 50 }, { label: "2", points: 50 }], pedagogyRubric: true };
  assert.strictEqual(NM.detailsCheck({ ...NM.detailsDraft(old), rules: ["PDF אחד"] }, old), "");
  assert.ok(NM.detailsCheck({ ...NM.detailsDraft(old), questions: [{ sheet: "", numbers: [1] }] }, old).includes("שם הדף"));
  assert.ok(NM.detailsCheck({ ...d, points: [0.3, 20, 20, 20, 20] }));
  assert.ok(NM.detailsCheck({ ...d, maxGrade: 0 }));
  assert.ok(NM.detailsCheck({ ...d, questions: [] }));
  assert.ok(NM.detailsCheck({ ...d, questions: [{ sheet: "  ", numbers: [1] }] }));
  assert.ok(NM.detailsCheck({ ...d, points: [20, 20, "", 20, 20] }, view5).includes("חסר"));
  assert.strictEqual(NM.detailsCheck(d), "");
  assert.strictEqual(NM.detailsCheck({ ...d, points: [20, 20, 20, 20, 20] }, view5), "");
});
test("labelsOf is grading.question_labels; relabelling keeps the points of a label that stays", () => {
  assert.deepStrictEqual(NM.labelsOf(view5.questions), view5.labels);
  const d = { ...NM.detailsDraft(view5), points: [10, 20, 30, 40, 50] };
  const n = NM.detailsQuestions(d, [{ sheet: "דף מרוכבים", numbers: [7, 9] }, { sheet: "דף קבוצות", numbers: [11] }]);
  assert.deepStrictEqual(n.points, [40, "", 10]);
});
test("parsePages and materialsReady", () => {
  assert.deepStrictEqual(NM.parsePages("1-3, 7"), [1, 2, 3, 7]);
  for (const bad of ["", "0", "3-1", "x", "1-", "1,,2"]) assert.strictEqual(NM.parsePages(bad), null, bad);
  assert.deepStrictEqual(NM.materialsReady(view5, { sheets: [], solution: null }).missing.length, 3);
  const full = { ...view5, points: view5.points.map((p) => ({ ...p, points: 20 })), pointsConfirmed: { by: "x", at: "t" } };
  const r = NM.materialsReady(full, { sheets: [{ file: "f" }], solution: { file: "s" } });
  assert.deepStrictEqual([r.sheet, r.solution, r.points, r.missing], [true, true, true, []]);
  assert.strictEqual(NM.materialsReady({ ...full, pointsConfirmed: null }, { sheets: [{}], solution: {} }).points, false);
});

await run();
