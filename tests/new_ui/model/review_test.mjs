// website/new/model/review.js. Run: node tests/new_ui/model/review_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";
import { A8, P, S8, box, gradedWithCourseGrade, policyA, sub } from "./data.mjs";

test("FILTERS", () => assert.deepStrictEqual(NM.FILTERS, ["all", "todo", "seen", "person", "edited", "sel"]));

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
test("pointsAfterEdits: a mark's part matches its question with any spaces, like the current site (normLabel)", () => {
  const a = { rubric: [{ label: "דף קבוצות 11", points: 25 }] };
  const s = { q: [20], marks: [{ part: "דף  קבוצות 11 ", deduct: 5 }] };
  assert.deepStrictEqual(NM.pointsAfterEdits(a, s, [{ i: 0, remove: true }]), [25]);
  assert.deepStrictEqual(NM.pointsAfterEdits(a, s, [{ add: true, part: "דף קבוצות11", deduct: 2 }]), [18]);
});
test("reviewable: graded works and works that need a person, in folder order; not pulled-only or grading ones", () => {
  const a = { subs: [sub("0001", "pulled"), sub("0002", "graded"), sub("0003", "pulled", { reviewKind: "failed" }),
    sub("0004", "returned"), sub("0005", "grading"), sub("0006", "graded", { approved: true, reviewKind: "other" })] };
  assert.deepStrictEqual(NM.reviewable(a).map((s) => s.id), ["0002", "0003", "0004", "0006"]);
  assert.deepStrictEqual(NM.reviewable(null), []);
});
test("sendBox: a mark thinner than 5 is widened around its middle, like grade_edit._move_marks (app.js wide)", () => {
  assert.deepStrictEqual(NM.sendBox({ x0: 100, y0: 200, x1: 300, y1: 260 }), { x0: 100, y0: 200, x1: 300, y1: 260 });
  assert.deepStrictEqual(NM.sendBox({ x0: 100, y0: 200, x1: 102, y1: 260 }), { x0: 98.5, y0: 200, x1: 103.5, y1: 260 });
  assert.deepStrictEqual(NM.sendBox({ x0: 999, y0: 0, x1: 1000, y1: 1 }), { x0: 995, y0: 0, x1: 1000, y1: 5 });
});
test("newBox: a note placed by a click is 220 x 48 around it, inside the page", () => {
  assert.deepStrictEqual(NM.newBox(500, 500), { x0: 390, y0: 476, x1: 610, y1: 524 });
  assert.deepStrictEqual(NM.newBox(10, 990), { x0: 0, y0: 952, x1: 220, y1: 1000 });
  assert.deepStrictEqual(NM.newBox(1000, 0), { x0: 780, y0: 0, x1: 1000, y1: 48 });
  assert.deepStrictEqual(NM.newBox(-50, 2000), { x0: 0, y0: 952, x1: 220, y1: 1000 });
});

const D = (o) => ({ base: NM.subSig(S8), edits: {}, adds: [], ...o });

test("an empty draft sends no marks, keeps the points and the feedback, and is not a change", () => {
  const d = D();
  assert.deepStrictEqual(NM.markItems(S8, d), []);
  assert.deepStrictEqual(NM.draftEdits(S8, d), []);
  assert.strictEqual(NM.isChanged(S8, d), false);
  assert.strictEqual(NM.isChanged(S8, null), false);
  assert.deepStrictEqual(NM.reviewBody(A8, S8, d), { course: "Linear Algebra", assignment: "Assignment 0", number: "0004",
    points: [20, 25, 35], comments: ["a", "b", "c"], feedback: "עבודה טובה.", marks: [] });
});
test("a note's new points: its box and was as shown, the new deduct, and the question's points move by the difference", () => {
  const d = D({ edits: { 1: { deduct: 4 } } });
  assert.deepStrictEqual(NM.markItems(S8, d), [{ i: 1, ...box(600), was: [100, 600, 900, 660], deduct: 4 }]);
  assert.deepStrictEqual(NM.reviewBody(A8, S8, d).points, [20, 25, 41]);
  assert.strictEqual(NM.isChanged(S8, d), true);
});
test("a note's new text: sent trimmed, with its box and was; the same text with other spaces is no change", () => {
  assert.deepStrictEqual(NM.markItems(S8, D({ edits: { 0: { text: "  חסר נימוק להכלה " } } })),
    [{ i: 0, ...box(150), was: [100, 150, 900, 210], text: "חסר נימוק להכלה" }]);
  assert.deepStrictEqual(NM.markItems(S8, D({ edits: { 0: { text: "חסר   נימוק", deduct: 5 } } })), []);
  assert.deepStrictEqual(NM.markItems(S8, D({ edits: { 0: { text: "   " } } })), []);
});
test("text and points together in one item; a thin mark goes with its widened box and its own was", () => {
  assert.deepStrictEqual(NM.markItems(S8, D({ edits: { 3: { text: "רחב", deduct: 2 } } })),
    [{ i: 3, x0: 8.5, y0: 10, x1: 13.5, y1: 70, was: [10, 10, 12, 70], text: "רחב", deduct: 2 }]);
  assert.deepStrictEqual(NM.reviewBody(A8, S8, D({ edits: { 3: { text: "רחב", deduct: 2 } } })).points, [20, 23, 35]);
});
test("a removed note: remove with its box and was, and its points return to its question", () => {
  const d = D({ edits: { 2: { remove: true, text: "לא משנה" } } });
  assert.deepStrictEqual(NM.markItems(S8, d), [{ i: 2, ...box(800), was: [100, 800, 900, 860], remove: true }]);
  assert.deepStrictEqual(NM.reviewBody(A8, S8, d).points, [20, 25, 40]);
});
test("a note of my own: add with page, box, text, part and deduct, after the edits; its points come off its question", () => {
  const add = { page: 2, x0: 390, y0: 476, x1: 610, y1: 524, text: " חסר מקרה ", part: "12", deduct: 3 };
  const d = D({ edits: { 0: { remove: true } }, adds: [add] });
  assert.deepStrictEqual(NM.markItems(S8, d), [{ i: 0, ...box(150), was: [100, 150, 900, 210], remove: true },
    { add: true, page: 2, x0: 390, y0: 476, x1: 610, y1: 524, text: "חסר מקרה", part: "12", deduct: 3 }]);
  assert.deepStrictEqual(NM.reviewBody(A8, S8, d).points, [25, 22, 35]);
});
test("feedback: the draft's when it has one, else the work's; a work with none sends an empty string", () => {
  assert.strictEqual(NM.reviewBody(A8, S8, D({ feedback: "חדש" })).feedback, "חדש");
  assert.strictEqual(NM.isChanged(S8, D({ feedback: "חדש" })), true);
  assert.strictEqual(NM.isChanged(S8, D({ feedback: "עבודה טובה." })), false);
  assert.strictEqual(NM.reviewBody(A8, { ...S8, feedback: null }, D()).feedback, "");
});
test("reviewBody never touches the work or the draft", () => {
  const s = JSON.parse(JSON.stringify(S8)), d = D({ edits: { 1: { deduct: 4 } }, adds: [{ page: 1, ...box(300), text: "x", part: "11", deduct: 1 }] });
  const dd = JSON.parse(JSON.stringify(d));
  NM.reviewBody(A8, s, d);
  assert.deepStrictEqual(s, S8);
  assert.deepStrictEqual(d, dd);
});
test("subSig changes when the marks, the points, the grade, the feedback or the comments change", () => {
  const sig = NM.subSig(S8);
  assert.strictEqual(NM.subSig(JSON.parse(JSON.stringify(S8))), sig);
  assert.notStrictEqual(NM.subSig({ ...S8, marks: S8.marks.slice(1) }), sig);
  assert.notStrictEqual(NM.subSig({ ...S8, q: [20, 25, 36] }), sig);
  assert.notStrictEqual(NM.subSig({ ...S8, score: 81 }), sig);
  assert.notStrictEqual(NM.subSig({ ...S8, feedback: "" }), sig);
  assert.notStrictEqual(NM.subSig({ ...S8, comments: [] }), sig);
  assert.strictEqual(NM.subSig({ ...S8, approved: true }), sig);  // approval alone does not move a mark or a point
});
test("gradeFor: like grading.compute_grade (each point to half a point, sum over the rubric, times max, rounded half up)", () => {
  assert.strictEqual(NM.gradeFor(A8, [20, 25, 35]), 80);
  assert.strictEqual(NM.gradeFor({ ...A8, maxGrade: 10 }, [20, 25, 35]), 8);
  assert.strictEqual(NM.gradeFor({ rubric: [{ label: "1", points: 30 }], maxGrade: 100 }, [24.5]), 82);  // 81.67
  assert.strictEqual(NM.gradeFor({ rubric: [{ label: "1", points: 8 }], maxGrade: 100 }, [7.24]), 88);  // 7.24 -> 7 -> 87.5 -> 88
  assert.strictEqual(NM.gradeFor({ rubric: [], maxGrade: 100 }, []), 0);
});
test("saveBlock: what stops a save before it reaches the server", () => {
  assert.strictEqual(NM.saveBlock(A8, S8, [20, 25, 35]), "");
  assert.match(NM.saveBlock({ ...A8, noRubric: "אין מחוון" }, S8, [20, 25, 35]), /מחוון/);
  assert.match(NM.saveBlock({ ...A8, rubric: [] }, S8, []), /מחוון/);
  // no points per question yet: a note can't change them; the work gets a first grade from the form (NM.firstGrade)
  assert.strictEqual(NM.saveBlock(A8, { ...S8, score: null, q: [] }, [0, 0, 0]), NM.FIRST_FIRST);
  assert.strictEqual(NM.saveBlock(A8, { ...S8, q: [20, 25] }, [20, 25, 0]), NM.FIRST_FIRST);
  assert.doesNotMatch(NM.FIRST_FIRST, /באתר הנוכחי/);
  assert.match(NM.saveBlock(A8, { ...S8, status: "grading" }, [20, 25, 35]), /נבדקת עכשיו/);
  assert.match(NM.saveBlock(A8, S8, [20, 26, 35]), /12.*26.*25/);
});
test("pointsAfterEdits: a question whose notes take more than its points stays at 0 until they take less", () => {
  const a = { rubric: [{ label: "1", points: 10 }] };
  const over = { q: [0], marks: [{ part: "1", deduct: 6 }, { part: "1", deduct: 7 }] };  // 13 of 10
  assert.deepStrictEqual(NM.pointsAfterEdits(a, over, [{ i: 0, deduct: 4 }]), [0]);   // 11: still over
  assert.deepStrictEqual(NM.pointsAfterEdits(a, over, [{ i: 0, remove: true }]), [3]); // 7: 3 left
  assert.deepStrictEqual(NM.pointsAfterEdits(a, over, [{ i: 1, deduct: 2 }]), [2]);   // 8: 2 left
  assert.deepStrictEqual(NM.pointsAfterEdits(a, over, []), [0]);
  // reached in two saves: 8 with a -2, then a note of -9 (0 saved, 11 of 10), then that note removed again: 8
  const one = { q: [8], marks: [{ part: "1", deduct: 2 }] };
  assert.deepStrictEqual(NM.pointsAfterEdits(a, one, [{ add: true, part: "1", deduct: 9 }]), [0]);
  const two = { q: [0], marks: [{ part: "1", deduct: 2 }, { part: "1", deduct: 9 }] };
  assert.deepStrictEqual(NM.pointsAfterEdits(a, two, [{ i: 1, remove: true }]), [8]);
  // points the notes don't explain (8 with a -5 of 10): an edit moves them by its difference, as before
  const odd = { q: [8], marks: [{ part: "1", deduct: 5 }] };
  assert.deepStrictEqual(NM.pointsAfterEdits(a, odd, [{ i: 0, deduct: 4 }]), [9]);
  assert.deepStrictEqual(NM.pointsAfterEdits(a, odd, [{ i: 0, remove: true }]), [10]);
  // a question nobody touched keeps its points, whatever its notes say
  const two2 = { q: [0, 7], marks: [{ part: "1", deduct: 13 }] };
  assert.deepStrictEqual(NM.pointsAfterEdits({ rubric: [{ label: "1", points: 10 }, { label: "2", points: 5 }] }, two2, []), [0, 7]);
});
test("pointAt: a click's place in thousandths of the page, kept inside it", () => {
  const r = { left: 100, top: 50, width: 400, height: 800 };
  assert.deepStrictEqual(NM.pointAt(r, 300, 450), { x: 500, y: 500 });
  assert.deepStrictEqual(NM.pointAt(r, 100, 50), { x: 0, y: 0 });
  assert.deepStrictEqual(NM.pointAt(r, 90, 900), { x: 0, y: 1000 });
  assert.deepStrictEqual(NM.pointAt(r, 201, 51), { x: 252.5, y: 1.3 });
  assert.strictEqual(NM.pointAt({ left: 0, top: 0, width: 0, height: 10 }, 1, 1), null);
});
test("stepDeduct: half points, between 0 and the question's points", () => {
  assert.strictEqual(NM.stepDeduct(2, 0.5, 25), 2.5);
  assert.strictEqual(NM.stepDeduct(0, -0.5, 25), 0);
  assert.strictEqual(NM.stepDeduct(25, 0.5, 25), 25);
  assert.strictEqual(NM.stepDeduct(24.8, 0.5, 25), 25);
  assert.strictEqual(NM.stepDeduct(1.3, 0.5, 25), 2);
  assert.strictEqual(NM.stepDeduct(3, 0.5, 2.5), 2.5);   // a question changed under it: never over its points
});
test("handedOf and reviewBody: a work graded by submission sends `submitted` as website/app.js does", () => {
  const P = { ...A8, coursePolicy: { perQuestion: "share", groups: ["11", "12", "6"] } };
  assert.strictEqual(NM.handedOf(A8, S8), null);
  assert.deepStrictEqual(NM.handedOf(P, S8), [true, true, true]);  // no data: everything was handed in
  assert.deepStrictEqual(NM.handedOf(P, { ...S8, submitted: [true, false, true] }), [true, false, true]);
  assert.deepStrictEqual(NM.handedOf(P, { ...S8, submitted: [false] }), [true, true, true]);  // other length: as no data
  // sent only while the work has no course grade yet (its first grade is a person's); never on a plain assignment
  assert.strictEqual("submitted" in NM.reviewBody(A8, S8, D({})), false);
  assert.strictEqual("submitted" in NM.reviewBody(P, { ...S8, courseGrade: 80 }, D({})), false);
  assert.deepStrictEqual(NM.reviewBody(P, { ...S8, courseGrade: null, submitted: [true, false, true] }, D({})).submitted, [true, false, true]);
});
test("marksShort: the answer saved fewer notes than were sent", () => {
  assert.strictEqual(NM.marksShort(0, {}), "");
  assert.strictEqual(NM.marksShort(2, { grade: 80 }), "old");      // a server that knows no marks_moved
  assert.strictEqual(NM.marksShort(2, { marks_moved: 1 }), "short");
  assert.strictEqual(NM.marksShort(2, { marks_moved: 2 }), "");
});
test("resendBody: after a partial save (409), the body that saves again", () => {
  const d = D({ edits: { 1: { deduct: 4 }, 2: { remove: true } }, adds: [{ page: 1, x0: 400, y0: 300, x1: 620, y1: 348, text: "שלי", part: "12", deduct: 2 }] });
  const sent = NM.reviewBody(A8, S8, d);
  assert.deepStrictEqual(sent.points, [20, 23, 46]);
  // nothing written yet (failed before the notes): the same body
  assert.deepStrictEqual(NM.resendBody(sent, S8, { ...S8 }), sent);
  // the notes were written, the grade not: the same points, comments and feedback, and no marks (sending them again
  // would add the note twice, and the removed note's place now holds another one)
  const saved = { ...S8, marks: [S8.marks[0], { ...S8.marks[1], deduct: 4 }, S8.marks[3],
    { page: 1, x0: 400, y0: 300, x1: 620, y1: 348, text: "שלי", part: "12", deduct: 2, fixed: true }] };
  assert.deepStrictEqual(NM.resendBody(sent, S8, saved), { ...sent, marks: [] });
  // the grade was written too (a later place failed): still the same body without marks
  assert.deepStrictEqual(NM.resendBody(sent, S8, { ...saved, q: [20, 23, 46] }), { ...sent, marks: [] });
  // the thin mark sent wider: written means the wider box
  const thin = D({ edits: { 3: { text: "צר מאוד" } } }), sentThin = NM.reviewBody(A8, S8, thin);
  const savedThin = { ...S8, marks: [S8.marks[0], S8.marks[1], S8.marks[2], { ...S8.marks[3], x0: 8.5, x1: 13.5, text: "צר מאוד" }] };
  assert.deepStrictEqual(NM.resendBody(sentThin, S8, savedThin), { ...sentThin, marks: [] });
  // anything else changed it (regraded, saved elsewhere): nothing is sent again
  assert.strictEqual(NM.resendBody(sent, S8, { ...S8, q: [25, 25, 50] }), null);
  assert.strictEqual(NM.resendBody(sent, S8, { ...S8, marks: S8.marks.slice(1) }), null);
  assert.strictEqual(NM.resendBody(sent, S8, { ...saved, marks: saved.marks.slice(0, 3) }), null);
  assert.strictEqual(NM.resendBody(sent, S8, { ...S8, marks: [{ ...S8.marks[0], deduct: 3 }, ...S8.marks.slice(1)] }), null);
  assert.strictEqual(NM.resendBody(null, S8, S8), null);
  assert.strictEqual(NM.resendBody(sent, S8, null), null);
});
test("a partial save (409): the banner says whether the grade itself was saved, by what `updated` holds", () => {
  assert.strictEqual(NM.partialSaved({ updated: ["database", "marked_pdf", "notes"] }), false);
  assert.strictEqual(NM.partialSaved({ updated: ["database", "marked_pdf", "notes", "grades_csv"] }), true);
  assert.strictEqual(NM.partialSaved({}), false);
  assert.strictEqual(NM.partialSaved(null), false);
  assert.match(NM.partialTitle(false), /הציון עוד לא נשמר/);
  assert.match(NM.partialTitle(true), /הציון נשמר/);
  assert.doesNotMatch(NM.partialTitle(true), /עוד לא נשמר/);
});
test("goneKeys: a retry or a draft of a work no longer in the state is dropped; of a live work it stays", () => {
  const st = { assignments: [{ id: "a1", subs: [{ id: "0001" }, { id: "0002" }] }, { id: "a2", subs: [] }] };
  assert.deepStrictEqual(NM.goneKeys(st, { "a1:0001": 1, "a1:0003": 1, "a9:0001": 1 }).sort(), ["a1:0003", "a9:0001"]);
  assert.deepStrictEqual(NM.goneKeys(st, {}), []);
  assert.deepStrictEqual(NM.goneKeys(null, { "a1:0001": 1 }), ["a1:0001"]);
  assert.deepStrictEqual(NM.goneAssignments(st, { a1: 1, a2: 1, a3: 1 }), ["a3"]);
});
test("nobody touched the toggles: the body is today's (no submitted when the work has a course grade)", () => {
  assert.strictEqual("submitted" in NM.reviewBody(policyA, gradedWithCourseGrade, {}), false);
  assert.strictEqual(NM.isChanged(gradedWithCourseGrade, {}), false);
});

// (the Task 6 test of the "הוספה" button is replaced by the Task 6b test of the three course-edit acts, at the end of this file)
// --- Task 8: the cost line, ready-made comments, the activity log (F8, G6, H4) ---
// shapes as /api/state gives them: a.rubric[i] = {label, points, deductions: [{text, points}]}, a.subs[] = {id, score, q, mistakes: [[text]] per question}
const rcWork = (id, qpts, ms) => ({ id, score: 90, q: qpts, mistakes: ms });
const rcA = {
  rubric: [{ label: "שאלה 1", points: 10, deductions: [{ text: "חסר נימוק", points: 2 }, { text: "טעות סימן", points: 1 }] }, { label: "שאלה 2", points: 10, deductions: [] }],
  subs: [
    ...[1, 2, 3, 4, 5].map((i) => rcWork("a" + i, [8, 10], [["חסר נימוק"], []])),
    ...[1, 2, 3].map((i) => rcWork("b" + i, [7, 10], [["שכחו להוכיח"], []])),
    ...[1, 2].map((i) => rcWork("c" + i, [9, 10], [["שגיאת חישוב"], []])),
    { id: "x", score: 70, q: [8, 10], mistakes: [[], ["רק בשאלה 2"]] },
  ],
};
const rcSub = { id: "z", score: null, q: [6, 10], mistakes: [["ניסוח לא ברור"], []] };   // being reviewed: its own text is Claude's
const rcBig = {
  rubric: [{ label: "שאלה 1", points: 10, deductions: Array.from({ length: 8 }, (_, i) => ({ text: "ד" + i, points: 1 })) }],
  subs: [rcWork("a", [9], [["נפוצה"]])],
};

test("readyComments: the rubric's deductions, then common mistakes, then Claude's own; at most six", () => {
  const r = NM.readyComments(rcA, 0, rcSub);
  assert.deepStrictEqual(r.map((x) => x.src), ["rubric", "rubric", "common", "common", "claude"]);
  assert.strictEqual(r.find((x) => x.text === "חסר נימוק").n, 5);
  // exactly what website/app.js readyComments gives for the same input
  assert.deepStrictEqual(r, [
    { text: "חסר נימוק", pts: 2, src: "rubric", n: 5 },
    { text: "טעות סימן", pts: 1, src: "rubric", n: 0 },
    { text: "שכחו להוכיח", pts: 3, src: "common", n: 3 },
    { text: "שגיאת חישוב", pts: 1, src: "common", n: 2 },
    { text: "ניסוח לא ברור", pts: 4, src: "claude", n: 0 },
  ]);
  assert.strictEqual(NM.readyComments(rcBig, 0, rcSub).length, 6);
  assert.deepStrictEqual(NM.readyComments(rcA, 1, rcSub).map((x) => x.text), ["רק בשאלה 2"]);   // other question's mistakes stay out
});
test("commonMistakes: by count, then text, at most the limit", () => {
  assert.deepStrictEqual(NM.commonMistakes(rcA, 0), [{ text: "חסר נימוק", count: 5 }, { text: "שכחו להוכיח", count: 3 }, { text: "שגיאת חישוב", count: 2 }]);
  assert.deepStrictEqual(NM.commonMistakes(rcA, 0, 2).map((x) => x.text), ["חסר נימוק", "שכחו להוכיח"]);
  const tie = { rubric: [{ label: "q", points: 5 }], subs: [rcWork("1", [4], [["ב"]]), rcWork("2", [4], [["א"]])] };
  assert.deepStrictEqual(NM.commonMistakes(tie, 0), [{ text: "א", count: 1 }, { text: "ב", count: 1 }]);
  assert.deepStrictEqual(NM.commonMistakes({ rubric: [], subs: [] }, 0), []);
});

test("gradedSig: another text when Claude graded a work again, the same after a person's edit", () => {
  const at = (id, t) => ({ id, status: "graded", score: 90, gradedWith: { model: "m", at: t } });
  const a = { subs: [at("0001", "2026-12-25T10:00:00"), at("0002", "2026-12-25T10:05:00"), { id: "0003", status: "pending" }] };
  assert.strictEqual(NM.gradedWhen(a.subs[0]), "2026-12-25T10:00:00");
  assert.strictEqual(NM.gradedWhen(a.subs[2]), "");
  assert.strictEqual(NM.gradedWhen(null), "");
  const again = { subs: [at("0001", "2026-12-25T11:00:00"), ...a.subs.slice(1)] };
  assert.notStrictEqual(NM.gradedSig(again), NM.gradedSig(a));
  const edited = { subs: [{ ...a.subs[0], score: 80, approved: true, reviewedBy: "dana" }, ...a.subs.slice(1)] };
  assert.strictEqual(NM.gradedSig(edited), NM.gradedSig(a));
  assert.strictEqual(NM.gradedSig(null), "");
});

await run();
