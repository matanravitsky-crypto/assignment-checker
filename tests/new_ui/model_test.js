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
  assert.strictEqual(c[0].folder, "Linear Algebra");  // the course settings are asked by it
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
test("confirmSettled: approved points ask for a tick only after a change", () => {
  const v = { questions: [{ sheet: "דף", numbers: [8, 11] }], rules: [], maxGrade: 100, key: false, pedagogyRubric: false,
    points: [{ label: "דף 8", points: 15, from: "rubric" }, { label: "דף 11", points: 21, from: "rubric" }], pointsConfirmed: { by: "מתן", at: "2026-12-25T10:57:53" } };
  const d = NM.detailsDraft(v);
  assert.strictEqual(NM.confirmSettled(d, v), true);
  assert.strictEqual(NM.confirmSettled({ ...d, points: [15, 20] }, v), false);
  assert.strictEqual(NM.confirmSettled({ ...d, confirm: true }, v), false);
  assert.strictEqual(NM.confirmSettled(d, { ...v, pointsConfirmed: null }), false);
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

// ---------- the review (Task 8) ----------
test("a work a person already saved no longer waits for a person (the current site's queue: !approved && review)", () => {
  const a = { rubric: [{ label: "1", points: 50 }], subs: [sub("0001", "graded", { score: 40, reviewKind: "unreadable" }),
    sub("0002", "graded", { score: 45, reviewKind: "unreadable", approved: true })] };
  assert.strictEqual(NM.countsOf(a).review, 1);
  assert.deepStrictEqual(NM.filterWorks(a.subs, { filter: "person" }).map((s) => s.id), ["0001"]);
  assert.deepStrictEqual(a.subs.map(NM.needsPerson), [true, false]);
  assert.strictEqual(NM.needsPerson(sub("0003", "graded", { reviewKind: "" })), false);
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

const A8 = { courseFolder: "Linear Algebra", folder: "Assignment 0", maxGrade: 100,
  rubric: [{ label: "11", points: 25 }, { label: "12", points: 25 }, { label: "6", points: 50 }] };
const box = (y) => ({ x0: 100, y0: y, x1: 900, y1: y + 60 });
const S8 = { id: "0004", status: "graded", score: 80, approved: false, feedback: "עבודה טובה.", comments: ["a", "b", "c"],
  q: [20, 25, 35], marks: [
    { page: 1, ...box(150), text: "חסר נימוק", part: "11", deduct: 5 },
    { page: 2, ...box(600), text: "טעות חישוב", part: "6", deduct: 10 },
    { page: 2, ...box(800), text: "גם כאן", part: "6", deduct: 5 },
    { page: 1, x0: 10, y0: 10, x1: 12, y1: 70, text: "צר", part: "12", deduct: 0 }] };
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

// ---------- Task 8, fix round 1 ----------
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
test("moodleGrade reads a bad value as course_settings.moodle_grade does", () => {
  const s = (moodle) => ({ moodle });
  // fixed without a number is "grade"; an unknown mode too; no settings at all too
  assert.strictEqual(NM.moodleGrade(s({ mode: "fixed", fixed: null }), 73), 73);
  assert.strictEqual(NM.moodleGrade(s({ mode: "fixed", fixed: "100" }), 73), 73);
  assert.strictEqual(NM.moodleGrade(s({ mode: "fixed", fixed: true }), 73), 73);
  assert.strictEqual(NM.moodleGrade(s({ mode: "harsh" }), 73), 73);
  assert.strictEqual(NM.moodleGrade(null, 73), 73);
  assert.strictEqual(NM.moodleGrade({ moodle: "x" }, 73), 73);
  // the same "from" twice: the larger "to" (the server sorts by (from, to) and takes the last)
  assert.strictEqual(NM.moodleGrade(s({ mode: "table", table: [{ from: 60, to: 90 }, { from: 60, to: 70 }] }), 80), 90);
  assert.strictEqual(NM.moodleGrade(s({ mode: "table", table: [{ from: 60, to: 70 }, { from: 60, to: 90 }] }), 80), 90);
  // a row that is not a dict with a numeric from and to is skipped
  assert.strictEqual(NM.moodleGrade(s({ mode: "table", table: [{ from: 50, to: "x" }, null, { from: 20, to: 30 }] }), 80), 30);
  assert.strictEqual(NM.moodleGrade(s({ mode: "table", table: "x" }), 80), 80);
});

// ---------- the course settings page ----------
const csRead = (over = {}) => ({ level: "normal", ignore: { calc: false, copy: false }, moodle: { mode: "grade", fixed: null, table: [] },
  learned: [], free: { text: "" }, at: null, by: null, ...over });

test("csDraft: the form from GET course-settings, as grading and Moodle read it", () => {
  const d = NM.csDraft(csRead({ level: "strict", ignore: { calc: true, copy: false }, at: "2026-12-21T10:00:00+02:00", by: "דנה",
    moodle: { mode: "table", fixed: 100, table: [{ from: 0, to: 0 }, { from: 60, to: 100 }] },
    learned: [{ text: "כלל", at: "2026-12-20T09:00:00+02:00", by: "אורי" }], free: { text: "שורה" } }));
  assert.deepStrictEqual(d, { level: "strict", ignore: { calc: true, copy: false },
    moodle: { mode: "table", fixed: 100, table: [{ from: 0, to: 0 }, { from: 60, to: 100 }] },
    learned: [{ text: "כלל", at: "2026-12-20T09:00:00+02:00", by: "אורי" }], free: { text: "שורה" } });
  // a copy: editing the form never changes what was read
  const r = csRead({ moodle: { mode: "table", fixed: null, table: [{ from: 1, to: 2 }] } });
  NM.csDraft(r).moodle.table[0].from = 9;
  assert.strictEqual(r.moodle.table[0].from, 1);
});
test("csDraft: a value grading or Moodle doesn't know shows as what is in effect", () => {
  const d = NM.csDraft({ level: "harsh", ignore: { calc: "yes", copy: 1 }, moodle: { mode: "x", fixed: "7", table: [{ from: "1", to: 2 }, null, { from: 5, to: 6 }] },
    learned: [{ text: "  " }, null, { text: "כלל", at: 5 }], free: { text: 9 } });
  assert.deepStrictEqual(d, { level: "normal", ignore: { calc: false, copy: false }, moodle: { mode: "grade", fixed: null, table: [{ from: 5, to: 6 }] },
    learned: [{ text: "כלל", at: "", by: "" }], free: { text: "" } });
  // fixed without a number, or a table without a row, sends the grade itself (moodle_grade): the form says so
  assert.strictEqual(NM.csDraft(csRead({ moodle: { mode: "fixed", fixed: null, table: [] } })).moodle.mode, "grade");
  assert.strictEqual(NM.csDraft(csRead({ moodle: { mode: "table", fixed: null, table: [] } })).moodle.mode, "grade");
  assert.deepStrictEqual(NM.csDraft(null), NM.csDraft(csRead()));
});
test("csBody: exactly the keys save accepts; what is not in effect goes only when save would take it", () => {
  const d = NM.csDraft(csRead());
  assert.deepStrictEqual(NM.csBody(d), { level: "normal", ignore: { calc: false, copy: false }, moodle: { mode: "grade", fixed: null, table: [] },
    learned: [], free: { text: "" } });
  d.moodle = { mode: "fixed", fixed: 150, table: [{ from: 0, to: 0 }, { from: null, to: 5 }, { from: 200, to: 1 }] };
  d.learned = [{ text: "  כלל  ", at: "t", by: "דנה" }];
  const b = NM.csBody(d);
  assert.strictEqual(b.moodle.fixed, 150);  // in effect: sent, and refused below
  assert.deepStrictEqual(b.moodle.table, [{ from: 0, to: 0 }]);  // not in effect: only rows save takes
  assert.deepStrictEqual(b.learned, [{ text: "כלל", at: "t", by: "דנה" }]);
  d.moodle.mode = "table";
  assert.strictEqual(NM.csBody(d).moodle.fixed, null);  // a fixed save would refuse, not in effect
  assert.deepStrictEqual(NM.csBody(d).moodle.table, [{ from: 0, to: 0 }, { from: null, to: 5 }, { from: 200, to: 1 }]);
  d.moodle.fixed = 40;
  assert.strictEqual(NM.csBody(d).moodle.fixed, 40);  // kept for when fixed is chosen again
  d.moodle = { mode: "fixed", fixed: NaN, table: [] };
  assert.strictEqual(NM.csBody(d).moodle.fixed, null);
});
test("csCheck: the refusals of course_settings.save, in Hebrew, before anything is sent", () => {
  const ok = NM.csBody(NM.csDraft(csRead()));
  const with_ = (moodle, rest = {}) => ({ ...ok, moodle: { ...ok.moodle, ...moodle }, ...rest });
  assert.strictEqual(NM.csCheck(ok), "");
  assert.strictEqual(NM.csCheck({ ...ok, level: "harsh" }), "רמת הבדיקה לא תקינה: lenient / normal / strict");
  assert.strictEqual(NM.csCheck({ ...ok, ignore: { calc: 1, copy: false } }), "ההגדרה ״התעלמות״ (calc) צריכה להיות כן או לא");
  assert.strictEqual(NM.csCheck(with_({ mode: "x" })), "מצב ההעלאה למודל לא תקין: grade / fixed / share / table / none");
  assert.strictEqual(NM.csCheck(with_({ mode: "fixed", fixed: 150 })), "הציון הקבוע: צריך להיות מספר בין 0 ל-100");
  assert.strictEqual(NM.csCheck(with_({ mode: "fixed", fixed: -1 })), "הציון הקבוע: צריך להיות מספר בין 0 ל-100");
  assert.strictEqual(NM.csCheck(with_({ mode: "fixed", fixed: 100 })), "");
  assert.strictEqual(NM.csCheck(with_({ mode: "fixed", fixed: 0.5 })), "");
  assert.strictEqual(NM.csCheck(with_({ mode: "table", table: [{ from: 0, to: 0 }, { from: 60, to: 120 }] })),
    "טבלת ההמרה, שורה 2: הציון במודל צריך להיות מספר בין 0 ל-100");
  assert.strictEqual(NM.csCheck(with_({ mode: "table", table: [{ from: null, to: 0 }] })),
    "טבלת ההמרה, שורה 1: הציון בבדיקה צריך להיות מספר בין 0 ל-100");
  // a row "from" above its "to" is a real table (from 50 and up -> 1 in Moodle): save takes it, and so does the page
  assert.strictEqual(NM.csCheck(with_({ mode: "table", table: [{ from: 0, to: 0 }, { from: 50, to: 1 }] })), "");
  assert.strictEqual(NM.csCheck(with_({ mode: "share" })), "");
  assert.strictEqual(NM.csCheck({ ...ok, learned: [{ text: "x".repeat(501), at: "", by: "" }] }), "כלל 1 ארוך מדי: 501 תווים, עד 500.");
  assert.strictEqual(NM.csCheck({ ...ok, learned: Array.from({ length: 201 }, () => ({ text: "x", at: "", by: "" })) }), "יש יותר מדי כללים: 201, עד 200.");
  assert.strictEqual(NM.csCheck({ ...ok, free: { text: "א".repeat(5001) } }), "המלל החופשי ארוך מדי: 5001 תווים, עד 5000.");
  assert.strictEqual(NM.csCheck({ ...ok, free: { text: "א".repeat(5000) } }), "");
  assert.strictEqual(NM.csCheck({ ...ok, free: { text: "😀".repeat(5000) } }), "");  // characters, as Python counts them
});
test("csCheck: what the page refuses besides save, so a saved setting does what it says", () => {
  const ok = NM.csBody(NM.csDraft(csRead()));
  const with_ = (moodle) => ({ ...ok, moodle: { ...ok.moodle, ...moodle } });
  // save takes these and Moodle would get the grade itself, or one of two rows
  assert.strictEqual(NM.csCheck(with_({ mode: "fixed", fixed: null })), "בחרתם ציון קבוע במודל: כתבו אותו, מספר בין 0 ל-100.");
  assert.strictEqual(NM.csCheck(with_({ mode: "table", table: [] })), "בטבלת ההמרה אין אף שורה: מוסיפים שורה, או בוחרים דרך אחרת.");
  assert.strictEqual(NM.csCheck(with_({ mode: "table", table: [{ from: 60, to: 100 }, { from: 60, to: 90 }] })),
    "בטבלת ההמרה יש שתי שורות מציון 60: משאירים אחת.");
  assert.strictEqual(NM.csCheck({ ...ok, learned: [{ text: "  ", at: "", by: "" }] }), "כלל 1 ריק: כותבים אותו או מוחקים אותו.");
});
test("csDirty: the form against what was read", () => {
  const base = csRead({ moodle: { mode: "table", fixed: null, table: [{ from: 0, to: 0 }] }, at: "2026-12-21T10:00:00+02:00", by: "דנה" });
  const d = NM.csDraft(base);
  assert.strictEqual(NM.csDirty(d, base), false);
  d.level = "strict";
  assert.strictEqual(NM.csDirty(d, base), true);
  d.level = "normal";
  d.moodle.table.push({ from: null, to: null });
  assert.strictEqual(NM.csDirty(d, base), true);
  d.moodle.table.pop();
  d.free.text = "x";
  assert.strictEqual(NM.csDirty(d, base), true);
  assert.strictEqual(NM.csDirty(null, base), false);
});
test("tableRanges: the table as ranges, the way Moodle gets it", () => {
  assert.deepStrictEqual(NM.tableRanges([{ from: 60, to: 100 }, { from: 30, to: 50 }, { from: 60, to: 90 }]),
    { under: 30, rows: [{ from: 30, until: 60, to: 50 }, { from: 60, until: null, to: 100 }] });
  assert.deepStrictEqual(NM.tableRanges([{ from: 0, to: 0 }, { from: null, to: 3 }]), { under: null, rows: [{ from: 0, until: null, to: 0 }] });
  assert.deepStrictEqual(NM.tableRanges([]), { under: null, rows: [] });
  assert.deepStrictEqual(NM.tableRanges(null), { under: null, rows: [] });
});
test("moodleSamples: a few grades and what Moodle gets for each; null under share", () => {
  const s = (moodle) => ({ moodle });
  assert.deepStrictEqual(NM.moodleSamples(s({ mode: "fixed", fixed: 1 })), [{ grade: 100, moodle: 1 }, { grade: 85, moodle: 1 }, { grade: 60, moodle: 1 }, { grade: 30, moodle: 1 }, { grade: 0, moodle: 0 }]);
  assert.deepStrictEqual(NM.moodleSamples(s({ mode: "grade" })).map((x) => x.moodle), [100, 85, 60, 30, 0]);
  assert.strictEqual(NM.moodleSamples(s({ mode: "share" })), null);
});
test("localIso: a time as course_settings writes it (local, with its offset)", () => {
  const at = (y, mo, d, h, mi, s, off) => ({ getFullYear: () => y, getMonth: () => mo - 1, getDate: () => d, getHours: () => h,
    getMinutes: () => mi, getSeconds: () => s, getTimezoneOffset: () => off });
  assert.strictEqual(NM.localIso(at(2026, 12, 21, 9, 5, 7, -120)), "2026-12-21T09:05:07+02:00");
  assert.strictEqual(NM.localIso(at(2026, 1, 2, 23, 59, 0, 330)), "2026-01-02T23:59:00-05:30");
  assert.strictEqual(NM.localIso(at(2026, 6, 1, 0, 0, 0, 0)), "2026-06-01T00:00:00+00:00");
});
test("gNum: a grade as the grades files write it (grades._written, f\"{x:g}\": six significant digits)", () => {
  assert.strictEqual(NM.gNum(33.333333), 33.3333);
  assert.strictEqual(NM.gNum(66.6666666), 66.6667);
  assert.strictEqual(NM.gNum(0.1 + 0.2), 0.3);
  assert.strictEqual(NM.gNum(100), 100);
  assert.strictEqual(NM.gNum(0), 0);
  assert.strictEqual(NM.gNum(null), null);
});
test("moodleSamples: what Moodle gets, written as the grades files write it", () => {
  const t = { moodle: { mode: "table", table: [{ from: 0, to: 33.333333 }] } };
  assert.deepStrictEqual(NM.moodleSamples(t).map((x) => x.moodle), [33.3333, 33.3333, 33.3333, 33.3333, 33.3333]);
});
test("moodleTry: a grade typed into the preview; one Moodle would not take does not go up (grades.to_moodle)", () => {
  const s = (moodle) => ({ moodle });
  const grade = s({ mode: "grade" }), table = s({ mode: "table", table: [{ from: 0, to: 0 }, { from: 60, to: 100 }] });
  assert.strictEqual(NM.moodleTry(grade, "73"), 73);
  assert.strictEqual(NM.moodleTry(table, "73"), 100);
  assert.strictEqual(NM.moodleTry(table, "59.5"), 0);
  assert.strictEqual(NM.moodleTry(s({ mode: "fixed", fixed: 1 }), "0"), 0);
  for (const bad of ["120", "100.5", "-1", "", "abc", " "]) assert.strictEqual(NM.moodleTry(grade, bad), null, bad);
  assert.strictEqual(NM.moodleTry(grade, "12", 10), null);  // above the assignment's max
  assert.strictEqual(NM.moodleTry(table, "60", 50), null);  // a converted grade above the max is dropped too
  assert.strictEqual(NM.moodleTry(s({ mode: "share" }), "73"), null);
  assert.strictEqual(NM.moodleTry(s({ mode: "table", table: [{ from: 0, to: 33.333333 }] }), "50"), 33.3333);
});
test("ownMoodlePolicy: the names of the assignments the server lists in ownPolicy (GET course-settings); null without the list", () => {
  assert.deepStrictEqual(NM.ownMoodlePolicy([
    { folder: "Assignment 0 - Sets", slot: 0, title: "הגשה 0 - קבוצות ומרוכבים" },
    { folder: "Assignment 6", slot: 6, title: "הגשה 6" },
    { folder: "Extra work", slot: null, title: "עבודה נוספת - בונוס" },
    { folder: "Other", slot: null, title: "" },
    null, "x",
  ]), ["הגשה 0", "הגשה 6", "עבודה נוספת", "Other"]);
  assert.deepStrictEqual(NM.ownMoodlePolicy([]), []);
  assert.strictEqual(NM.ownMoodlePolicy(undefined), null);  // an older server: no line rather than a guess
  assert.strictEqual(NM.ownMoodlePolicy({}), null);
});
test("csConflict: someone's save since the form was read, mine (another tab, a reply that was lost) or someone else's", () => {
  const base = { at: "2026-12-21T10:00:00+02:00", by: "מתן" };
  assert.strictEqual(NM.csConflict(base, { ...base }, "מתן"), "");
  assert.strictEqual(NM.csConflict({}, {}, "מתן"), "");
  assert.strictEqual(NM.csConflict(base, { at: "2026-12-21T10:05:00+02:00", by: "מתן" }, "מתן"), "mine");
  assert.strictEqual(NM.csConflict(base, { at: "2026-12-21T10:05:00+02:00", by: "נועה" }, "מתן"), "theirs");
  assert.strictEqual(NM.csConflict({}, { at: "2026-12-21T10:05:00+02:00", by: "נועה" }, "מתן"), "theirs");
  assert.strictEqual(NM.csConflict(base, { at: "2026-12-21T10:05:00+02:00", by: "מתן" }, ""), "theirs");  // no name: not provably mine
});


// ---------- the grading page: what the grading reads, the team's split, the run ----------
test("settingsLine: the course settings in one line, as the grading reads them", () => {
  assert.strictEqual(NM.settingsLine({ level: "strict", ignore: { calc: true, copy: false }, learned: [{ text: "א" }, { text: "ב" }, { text: "ג" }], free: { text: "" } }),
    "רמה מחמירה · מתעלמים מטעויות חישוב · 3 כללים");
  assert.strictEqual(NM.settingsLine({ level: "lenient", ignore: { calc: true, copy: true }, learned: [{ text: "x" }], free: { text: "  מקבלים גם סימון אחר\n" } }),
    "רמה מקלה · מתעלמים מטעויות חישוב ומטעויות בהעתקת השאלה · כלל אחד · הגדרות במילים שלך");
  assert.strictEqual(NM.settingsLine({ level: "normal", ignore: { calc: false, copy: false }, learned: [], free: { text: "" } }), "רמה רגילה");
  assert.strictEqual(NM.settingsLine(null), "רמה רגילה");
});
test("settingsLine: a value grading doesn't know counts as its default (grading/course_rules.text)", () => {
  assert.strictEqual(NM.settingsLine({ level: "harsh", ignore: { calc: "yes", copy: 1 }, learned: "x", free: { text: 5 } }), "רמה רגילה");
  assert.strictEqual(NM.settingsLine({ learned: [{ text: "  " }, null, { text: "כלל" }, { at: "x" }] }), "רמה רגילה · כלל אחד");
});

const team = { subs: [
  { id: "0001", status: "graded", claim: { who: "מתן", at: "t" } },
  { id: "0002", status: "pulled", claim: { who: "מתן", at: "t" } },
  { id: "0003", status: "pulled", claim: null },
  { id: "0004", status: "pulled", claim: null },
  { id: "0005", status: "pulled", claim: { who: "יוסי", at: "t" } },
  { id: "0006", status: "graded", claim: { who: "יוסי", at: "t" } },
  { id: "0007", status: "grading", claim: { who: "מתן", at: "t" } },
  { id: "0008", status: "pulled", claim: { who: "דנה", at: "t" } },
] };
test("gradeInfo: mine, free, held by others (website/app.js info())", () => {
  const g = NM.gradeInfo(team, "מתן");
  assert.strictEqual(g.toGrade, 5);
  assert.deepStrictEqual(g.myLeft, ["0002"]);
  assert.strictEqual(g.free, 2);
  assert.strictEqual(g.canTake, 3);
  assert.strictEqual(g.heldByOthers, 2);
  assert.strictEqual(g.grading, 1);
  assert.deepStrictEqual(g.mine, { who: "מתן", all: 3, left: 1 });
  assert.deepStrictEqual(g.others, [{ who: "יוסי", all: 2, left: 1 }, { who: "דנה", all: 1, left: 1 }]);
});
test("gradeInfo: no name, no claims", () => {
  const g = NM.gradeInfo({ subs: [{ id: "1", status: "pulled", claim: null }, { id: "2", status: "pulled", claim: { who: "x", at: "t" } }] }, "");
  assert.deepStrictEqual(g.myLeft, []);
  assert.strictEqual(g.free, 1);
  assert.strictEqual(g.canTake, 1);
  assert.deepStrictEqual(g.mine, { who: "", all: 0, left: 0 });
  assert.strictEqual(NM.gradeInfo(null, "x").toGrade, 0);
});
test("gradeCount and gradeChips (website/app.js gradePickHTML)", () => {
  assert.strictEqual(NM.gradeCount(100, 18), 18);
  assert.strictEqual(NM.gradeCount(5, 18), 5);
  assert.strictEqual(NM.gradeCount(0, 18), 1);
  assert.strictEqual(NM.gradeCount("x", 18), 1);
  assert.deepStrictEqual(NM.gradeChips(18), [18]);
  assert.deepStrictEqual(NM.gradeChips(60), [25, 50, 60]);
  assert.deepStrictEqual(NM.gradeChips(100), [25, 50, 100]);
  assert.deepStrictEqual(NM.gradeChips(0), []);
});
test("gradeBody: the same body the current site sends, from its saved choices on this computer", () => {
  const A = { courseFolder: "Linear Algebra", folder: "Assignment 1 - Vectors" };
  const b = NM.gradeBody(A, ["0003"], {});
  assert.deepStrictEqual(Object.keys(b), ["course", "assignment", "ids", "model", "parallel", "sendSolution", "instructions"]);
  assert.strictEqual(b.model, "claude-opus-5-5");
  assert.strictEqual(b.parallel, 5);
  assert.strictEqual(b.sendSolution, true);
  assert.strictEqual(b.instructions, NM.GRADE_INSTR);
  assert.ok(NM.GRADE_INSTR.startsWith("לבדוק כל שאלה בנפרד, לפי המחוון ולפי הפתרון הרשמי.\n"));
  const mine = NM.gradeBody(A, ["0003"], { claude: { model: "claude-sonnet-5-5", parallel: 2, sendSolution: false }, instr: "רק זה" });
  assert.deepStrictEqual([mine.model, mine.parallel, mine.sendSolution, mine.instructions], ["claude-sonnet-5-5", 2, false, "רק זה"]);
});
test("regradable: a failed or graded work that is not approved and not being graded", () => {
  assert.strictEqual(NM.regradable({ status: "graded", score: 70, approved: false }, "מתן"), true);
  assert.strictEqual(NM.regradable({ status: "pulled", score: null, failed: "Claude לא ענה" }, "מתן"), true);
  assert.strictEqual(NM.regradable({ status: "graded", score: 70, approved: true }, "מתן"), false);
  assert.strictEqual(NM.regradable({ status: "grading", score: 70 }, "מתן"), false);
  assert.strictEqual(NM.regradable({ status: "pulled", score: null }, "מתן"), false);
});
test("regradable: a work another grader holds only when it waits for a person (needs review or failed)", () => {
  const held = { who: "יוסי", at: "t" };
  assert.strictEqual(NM.regradable({ status: "graded", score: 70, claim: held }, "מתן"), false);
  assert.strictEqual(NM.regradable({ status: "graded", score: 70, claim: { who: "מתן", at: "t" } }, "מתן"), true);
  assert.strictEqual(NM.regradable({ status: "graded", score: 70, claim: held, review: "לא קריא", reviewKind: "unreadable" }, "מתן"), true);
  assert.strictEqual(NM.regradable({ status: "pulled", score: null, failed: "x", reviewKind: "failed", claim: held }, "מתן"), true);
  assert.strictEqual(NM.regradable({ status: "graded", score: 70, claim: held, approved: true, reviewKind: "failed" }, "מתן"), false);
});
test("regradeBody is the grade body: the same model, parallel, solution and instructions", () => {
  const A = { courseFolder: "Linear Algebra", folder: "Assignment 1 - Vectors" };
  assert.deepStrictEqual(NM.regradeBody(A, ["0002"], null), NM.gradeBody(A, ["0002"], null));
  assert.deepStrictEqual(NM.regradeBody(A, ["0002"], { claude: { model: "claude-sonnet-5-5", parallel: 2, sendSolution: false }, instr: "x" }),
    NM.gradeBody(A, ["0002"], { claude: { model: "claude-sonnet-5-5", parallel: 2, sendSolution: false }, instr: "x" }));
});
test("regrade acts are the grading ones: the same permission and the same line when it is missing", () => {
  assert.strictEqual(NM.ACT_THING["regrade-one"], "grade");
  assert.strictEqual(NM.ACT_THING["regrade-queue"], "grade");
});
test("gradeProgress and gradeEnd (website/app.js followGrade)", () => {
  assert.deepStrictEqual(NM.gradeProgress({ running: true, done: { "0001": "graded", "0002": "failed" }, total: 8 }),
    { done: 2, total: 8, pct: 25, text: "נבדקו 2 מתוך 8…" });
  assert.strictEqual(NM.gradeProgress({ running: true, stopping: true, done: { 1: "graded" }, total: 8 }).text, "עוצר… (נבדקו 1)");
  assert.strictEqual(NM.gradeProgress({}).pct, 0);
  assert.deepStrictEqual(NM.gradeEnd({ summary: "נבדקו 3", report: { failed: {}, stopped: [] } }), { text: "הבדיקה הסתיימה: נבדקו 3", warn: false });
  assert.deepStrictEqual(NM.gradeEnd({ summary: "נבדקו 1", report: { failed: {}, stopped: ["0004"] } }), { text: "הבדיקה נעצרה: נבדקו 1", warn: true });
  assert.deepStrictEqual(NM.gradeEnd({ summary: "נבדקו 2", report: { failed: { "0003": "x" }, stopped: [] } }), { text: "הבדיקה הסתיימה: נבדקו 2", warn: true });
  assert.deepStrictEqual(NM.gradeEnd({ error: "אין מחוון", summary: "" }), { text: "אין מחוון", warn: true });
});

// ---------- the pull page ----------
test("parseMoodleId: a link to the assignment, or only its number (website/app.js)", () => {
  assert.strictEqual(NM.parseMoodleId("https://moodle.bgu.ac.il/moodle/mod/assign/view.php?id=3438636&action=grading"), "3438636");
  assert.strictEqual(NM.parseMoodleId(" 3438636 "), "3438636");
  assert.strictEqual(NM.parseMoodleId("abc"), null);
  assert.strictEqual(NM.parseMoodleId(""), null);
  assert.strictEqual(NM.parseMoodleId(undefined), null);
});
test("pullBody: the bodies of POST api/pull, as the current site sends them", () => {
  const A = { courseFolder: "Linear Algebra", folder: "Assignment 1 - Vectors" };
  assert.deepStrictEqual(NM.pullBody(A, { script: true }), { course: "Linear Algebra", assignment: "Assignment 1 - Vectors", script: true });
  assert.deepStrictEqual(NM.pullBody(A, { byScript: true, limit: 30 }), { course: "Linear Algebra", assignment: "Assignment 1 - Vectors", limit: 30, byScript: true });
  assert.deepStrictEqual(NM.pullBody(A, { script: true, full: true, limit: 30 }), { course: "Linear Algebra", assignment: "Assignment 1 - Vectors", script: true, full: true });
  assert.deepStrictEqual(NM.pullBody(A, { byScript: true, moodleId: "3438636" }), { course: "Linear Algebra", assignment: "Assignment 1 - Vectors", moodleId: "3438636", byScript: true });
  assert.deepStrictEqual(NM.pullBody(A, { script: true, limit: 0 }), { course: "Linear Algebra", assignment: "Assignment 1 - Vectors", script: true });
});
test("pullProgress: the phases of GET api/pull, in words and percent (website/app.js pullPhase, pullView)", () => {
  const paste = NM.pullProgress({ phase: "paste" });
  assert.strictEqual(paste.step, 0);
  assert.strictEqual(paste.pct, null);
  assert.strictEqual(paste.text, "מחכה שתדביקו את הסקריפט בעמוד ההגשות במודל");
  const parts = NM.pullProgress({ phase: "parts", done: 3, total: 15 });
  assert.strictEqual(parts.pct, 12);
  assert.strictEqual(parts.text, "מוריד ממודל בחלקים: 3 מתוך 15 חלקים הגיעו");
  assert.strictEqual(NM.pullProgress({ phase: "parts", done: 3, total: 0 }).text, "מוריד ממודל בחלקים: 3 חלקים הגיעו עד עכשיו");
  assert.strictEqual(NM.pullProgress({ phase: "check", done: 1, total: 2 }).pct, 65);
  assert.strictEqual(NM.pullProgress({ phase: "extract", done: 1, total: 2 }).pct, 80);
  const n = NM.pullProgress({ phase: "number", done: 10, total: 20 });
  assert.deepStrictEqual([n.step, n.pct, n.text], [3, 95, "ממספר הגשות: 10 מתוך 20"]);
  assert.strictEqual(NM.pullProgress({}).text, "מתחיל משיכה ממודל…");
  assert.strictEqual(NM.pullProgress({ phase: "parts", done: 3, total: 15, eta_s: 30 }).text,
    "מוריד ממודל בחלקים: 3 מתוך 15 חלקים הגיעו · נשארה פחות מדקה להורדה, ואחריה עוד כדקה במחשב");
  assert.strictEqual(NM.pullProgress({ phase: "number", done: 1, total: 20, eta_s: 180 }).text, "ממספר הגשות: 1 מתוך 20 · נשארו בערך 3 דקות");
});
test("pullsOf: the pulls of the assignment's log, newest first", () => {
  const A = { log: [{ at: "2026-12-01T10:00", kind: "pull", text: "נמשכו הגשות ממודל" }, { at: "2026-12-02T10:00", kind: "grade", text: "x" },
    { at: "2026-12-03T09:00", kind: "pull", text: "נמשכו הגשות ממודל" }] };
  assert.deepStrictEqual(NM.pullsOf(A).map((l) => l.at), ["2026-12-03T09:00", "2026-12-01T10:00"]);
  assert.deepStrictEqual(NM.pullsOf({}), []);
});

// ---------- the return ----------
test("uploadScopeOk: the system uploads all that is new or changed; part of the works waits for a decision", () => {
  assert.strictEqual(NM.uploadScopeOk("all"), true);
  assert.strictEqual(NM.uploadScopeOk("seen"), false);
  assert.strictEqual(NM.uploadScopeOk("sel"), false);
});
test("batchNotes: what the confirm panel says under the ZIPs (website/app.js sendPanelHTML)", () => {
  const many = Array.from({ length: 23 }, (_, i) => String(i + 1).padStart(4, "0"));
  assert.deepStrictEqual(NM.batchNotes({ not_approved: ["0001", "0002"], too_big: ["0009"], resubmitted: many }), [
    "לידיעה: 2 מהן עוד לא סומנו כמאושרות בקובצי הציונים.",
    "גדולות מדי ולא ייכללו: 0009",
    `הוגשו מחדש אחרי הבדיקה ולא ייכללו: ${many.slice(0, 20).join(", ")} ועוד 3`,
  ]);
  assert.deepStrictEqual(NM.batchNotes({ zips: [] }), []);
});
test("sendFor, sendText, sendPct and RESUMABLE (website/app.js sendHere, sendProgressText)", () => {
  const A = { courseFolder: "Linear Algebra", folder: "Assignment 0" };
  const job = { course: "Linear Algebra", assignment: "Assignment 0", running: true, done: 1, total: 4 };
  assert.strictEqual(NM.sendFor(job, A), true);
  assert.strictEqual(NM.sendFor({ ...job, assignment: "Assignment 1" }, A), false);
  assert.strictEqual(NM.sendFor(null, A), false);
  assert.strictEqual(NM.sendText(job), "מעלה קובץ 2 מתוך 4…");
  assert.strictEqual(NM.sendText({ ...job, done: 4 }), "מעלה קובץ 4 מתוך 4…");
  assert.strictEqual(NM.sendText({ ...job, phase: "grades" }), "מעלה את הציונים למודל…");
  assert.strictEqual(NM.sendPct(job), 25);
  assert.strictEqual(NM.sendPct({ total: 0 }), 0);
  assert.deepStrictEqual(NM.RESUMABLE, ["needs_login", "user", "error"]);
});

test("settingsLine: a level that is not a string counts as the normal one", () => {
  assert.strictEqual(NM.settingsLine({ level: ["strict"] }), "רמה רגילה");
  assert.strictEqual(NM.settingsLine({ level: "strict" }), "רמה מחמירה");
  assert.strictEqual(NM.settingsLine({ level: "toString" }), "רמה רגילה");
});
test("gradeOff: grading waits for Claude only when the check finished and said no (website/app.js stageButton)", () => {
  assert.strictEqual(NM.gradeOff({ claude: false }, { checking: false }), true);
  assert.strictEqual(NM.gradeOff({ claude: false }, { checking: true }), false);  // still checking: the server decides
  assert.strictEqual(NM.gradeOff({ claude: false }, null), false);                // health not asked yet
  assert.strictEqual(NM.gradeOff({ claude: true }, { checking: false }), false);
  // the page was opened while the system was still starting: its state says no, and the finished check says yes
  assert.strictEqual(NM.gradeOff({ claude: false, claudeVia: null }, { checking: false, claude: true, claudeVia: "code" }), false);
  assert.strictEqual(NM.claudeVia({ claudeVia: null }, { claudeVia: "code" }), "code");
  assert.strictEqual(NM.claudeVia({ claudeVia: "api" }, null), "api");
  assert.strictEqual(NM.claudeVia(null, { claudeVia: null }), null);
  assert.strictEqual(NM.gradeOff(null, { checking: false }), false);
  assert.ok(NM.GRADE_NO_KEY.includes("claude auth login") && NM.GRADE_NO_KEY.includes("\n"));
});
test("gradeIds: my works first, then free ones at random; nothing is claimed before the server takes the run", () => {
  const sub = (id, status, who) => ({ id, status, claim: who ? { who, at: "x" } : null });
  const A = { subs: [sub("0001", "pulled", "מתן"), sub("0002", "pulled"), sub("0003", "pulled", "יוסי"), sub("0004", "pulled"),
    sub("0005", "graded"), sub("0006", "pulled"), sub("0007", "pulled", "מתן")] };
  assert.deepStrictEqual(NM.gradeIds(A, "מתן", 2, () => 0), ["0001", "0007"]);
  const three = NM.gradeIds(A, "מתן", 3, () => 0);
  assert.deepStrictEqual(three.slice(0, 2), ["0001", "0007"]);
  assert.ok(["0002", "0004", "0006"].includes(three[2]));
  assert.deepStrictEqual(NM.gradeIds(A, "מתן", 9, Math.random).sort(), ["0001", "0002", "0004", "0006", "0007"]);
  assert.ok(!NM.gradeIds(A, "מתן", 9).includes("0003"));  // someone else's: never sent
  assert.deepStrictEqual(NM.gradeIds(A, "מתן", 0), ["0001"]);  // at least one
});
test("sendResume: a stopped dry run goes on as a dry run; a real upload needs the confirm panel's yes", () => {
  assert.deepStrictEqual(NM.sendResume({ batch_id: "b1", dry_run: true, stopped: "user" }), { batchId: "b1", dryRun: true, label: "המשך הבדיקה היבשה" });
  assert.deepStrictEqual(NM.sendResume({ batch_id: "b2", dry_run: false, stopped: "error" }), { batchId: "b2", dryRun: false, label: "המשך" });
  assert.strictEqual(NM.sendResume({ batch_id: "b3", stopped: "mismatch" }), null);  // a person checks Moodle first
  assert.strictEqual(NM.sendResume({ batch_id: "b4", stopped: "" }), null);
  assert.strictEqual(NM.sendResume({ stopped: "user" }), null);
  assert.strictEqual(NM.sendResume(null), null);
});
test("runBlock: one run of an assignment at a time (website/app.js stageButton busy)", () => {
  assert.strictEqual(NM.runBlock("grade", { pull: true }), "רצה עכשיו משיכה של המטלה הזו. אפשר להמשיך כשהיא תסתיים.");
  assert.strictEqual(NM.runBlock("pull", { upload: true }), "רצה עכשיו העלאה למודל של המטלה הזו. אפשר להמשיך כשהיא תסתיים.");
  assert.strictEqual(NM.runBlock("upload", { grade: true }), "רצה עכשיו בדיקה של המטלה הזו. אפשר להמשיך כשהיא תסתיים.");
  assert.strictEqual(NM.runBlock("grade", { grade: true }), "");  // its own run: the page shows it
  assert.strictEqual(NM.runBlock("grade", {}), "");
});
test("pullOwner: someone else's pull is theirs to show, mine or nobody's is null (owners.pull, key \"<slot>:pull\")", () => {
  const A = { owners: { pull: { who: "יוסי", at: "2026-12-05T10:00:00" }, return: { who: "דנה" } } };
  assert.deepStrictEqual(NM.pullOwner(A, "מתן"), { who: "יוסי", at: "2026-12-05T10:00:00" });
  assert.strictEqual(NM.pullOwner(A, "יוסי"), null);
  assert.strictEqual(NM.pullOwner({ owners: { return: { who: "דנה" } } }, "מתן"), null);
  assert.strictEqual(NM.pullOwner({}, "מתן"), null);
  assert.strictEqual(NM.pullOwner(null, "מתן"), null);
});
test("verify: the three buttons are in ACT_THING, written in app.js, and the check is the upload's thing (can:return)", () => {
  assert.strictEqual(NM.ACT_THING["verify-go"], "upload");
  assert.strictEqual(NM.ACT_THING["pull-take"], "pull");
  assert.strictEqual(NM.ACT_THING["pull-release"], "pull");
  const app = require("fs").readFileSync(path.join(__dirname, "..", "..", "website", "new", "app.js"), "utf8");
  for (const a of ["verify-go", "pull-take", "pull-release"]) assert.ok(app.includes(`data-act="${a}"`), a);
});
test("verifyAdvice: a table that showed N of M students is not a pass; clear Moodle's filter and run again", () => {
  const partial = { phase: "verify", message: "וידוא מול מודל: 8 מתוך 1000 קובצי משוב נמצאים אצל הסטודנט הנכון. לבדיקה: טבלת ההגשות במודל הציגה רק 8 מתוך 1000 סטודנטים (סינון או תצוגה חלקית: דורשים ציון), ולכן רוב הקבצים לא נבדקו." };
  const adv = NM.verifyAdvice(partial);
  assert.ok(adv.includes("8 מתוך 1000") && adv.includes("הסינון") && adv.includes("שוב"), adv);
  assert.strictEqual(NM.verifyAdvice({ phase: "verify", message: "וידוא מול מודל: 5 מתוך 5. אין חריגות." }), "");
  assert.strictEqual(NM.verifyAdvice(null), "");
});
test("sendText: a run of the check says it reads Moodle, not that it uploads", () => {
  assert.ok(NM.sendText({ phase: "verify", done: 0, total: 1 }).includes("קורא"));
  assert.ok(NM.sendText({ phase: "files", done: 0, total: 3 }).startsWith("מעלה קובץ 1 מתוך 3"));
  assert.strictEqual(NM.sendResume({ phase: "verify", batch_id: "", stopped: "error" }), null);
});
test("returnOwner: someone else's return keeps its button with them (website/app.js ownerOf)", () => {
  const A = { owners: { return: { who: "דנה", at: "2026-12-21T10:00:00" }, pull: { who: "יוסי", at: "x" } } };
  assert.deepStrictEqual(NM.returnOwner(A, "מתן"), { who: "דנה", at: "2026-12-21T10:00:00" });
  assert.strictEqual(NM.returnOwner(A, "דנה"), null);
  assert.strictEqual(NM.returnOwner({ owners: { pull: { who: "יוסי" } } }, "מתן"), null);
  assert.strictEqual(NM.returnOwner({}, "מתן"), null);
});
test("pullManualCmd: an empty slot's first ingest names its folders (CLAUDE.md, a new assignment)", () => {
  assert.strictEqual(NM.pullManualCmd({ moodleId: "3438636", empty: false, courseFolder: "Linear Algebra", folder: "Assignment 1 - Vectors" }),
    "python -m moodle ingest 3438636");
  assert.strictEqual(NM.pullManualCmd({ moodleId: null, empty: true, courseFolder: "Linear Algebra", folder: "Assignment 2", slot: 2 }),
    'python -m moodle ingest <מזהה> --course "Linear Algebra" --name "Assignment 2"');
});

// ---------- the final review's fixes (2026-12-21) ----------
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
test("the official key: its questions, draft, missing points, body (website/app.js keyDraft, officialKeyPanel, saveOfficialKey)", () => {
  const A = { ...A8, officialKey: { files: [], text: "פתרון", points: { 11: 30 } } };
  assert.deepStrictEqual(NM.keyQuestions(A).map((q) => q.label), ["11", "12", "6"]);
  assert.deepStrictEqual(NM.keyQuestions({ rubric: [], questionLabels: ["1", "2"] }), [{ label: "1", points: 0 }, { label: "2", points: 0 }]);
  const d = NM.keyDraft(A);
  assert.deepStrictEqual(d, { file: null, text: "פתרון", points: { 11: 30 } });
  d.points[11] = 31;
  assert.strictEqual(A.officialKey.points[11], 30);  // a copy
  assert.strictEqual(NM.keyHint(A, d), "ריק = הניקוד מהמחוון.");
  const noRubric = { rubric: [], questionLabels: ["1", "2"] }, nd = { file: null, text: "", points: { 1: "10", 2: "" } };
  assert.deepStrictEqual(NM.keyMissing(noRubric, nd).map((q) => q.label), ["2"]);
  assert.strictEqual(NM.keyHint(noRubric, nd), "אין ציונים בלי ניקוד לכל שאלה: חסר ל2.");
  assert.deepStrictEqual(NM.keyBody(A, { text: "t", points: { 11: "30", 12: "", 6: null } }),
    { course: "Linear Algebra", assignment: "Assignment 0", text: "t", points: { 11: 30 } });
  assert.deepStrictEqual(NM.keyBody(A, d, { file: { name: "k.pdf", data: "QUJD" } }),
    { course: "Linear Algebra", assignment: "Assignment 0", fileName: "k.pdf", data: "QUJD", text: "פתרון", points: { 11: 31 } });
  assert.deepStrictEqual(NM.keyBody(A, d, { remove: true }), { course: "Linear Algebra", assignment: "Assignment 0", remove: true });
  assert.match(NM.KEY_REMOVE_CONFIRM, /Earlier official keys/);
});
test("b64: in chunks of 0x8000, the same as one btoa of the whole file", () => {
  const toB64 = (bin) => Buffer.from(bin, "latin1").toString("base64");
  const big = new Uint8Array(0x8000 * 2 + 17).map((_, i) => (i * 7) % 256);
  assert.strictEqual(NM.b64(big, toB64), Buffer.from(big).toString("base64"));
  assert.strictEqual(NM.b64(new Uint8Array([65, 66, 67]), toB64), "QUJD");
  assert.strictEqual(NM.b64(new Uint8Array(0), toB64), "");
});
test("keyDirty: a file chosen, another text or other points; not the same points typed as strings", () => {
  const A = { ...A8, officialKey: { text: "x", points: { 11: 30 } } };
  assert.strictEqual(NM.keyDirty(A, NM.keyDraft(A)), false);
  assert.strictEqual(NM.keyDirty(A, { file: null, text: "x", points: { 11: "30" } }), false);
  assert.strictEqual(NM.keyDirty(A, { file: null, text: "y", points: { 11: 30 } }), true);
  assert.strictEqual(NM.keyDirty(A, { file: null, text: "x", points: { 11: 30, 12: 5 } }), true);
  assert.strictEqual(NM.keyDirty(A, { file: { name: "k.pdf" }, text: "x", points: { 11: 30 } }), true);
  assert.strictEqual(NM.keyDirty(A8, NM.keyDraft(A8)), false);  // no key yet, nothing typed
});
test("the instructions and Claude: the shapes website/app.js keeps (ac:instr.grade a string, ac:claude the whole object)", () => {
  assert.deepStrictEqual(NM.claudeOf(null), { model: "claude-opus-5-5", parallel: 5, sendSolution: true });
  const saved = { model: "claude-sonnet-5-5", parallel: 3, sendSolution: false };
  assert.deepStrictEqual(NM.claudeWith(saved, "parallel", 8), { model: "claude-sonnet-5-5", parallel: 8, sendSolution: false });
  assert.deepStrictEqual(NM.claudeWith(null, "model", "claude-haiku-5-5"), { model: "claude-haiku-5-5", parallel: 5, sendSolution: true });
  assert.deepStrictEqual(NM.claudeWith(saved, "sendSolution", true), { ...saved, sendSolution: true });
  assert.deepStrictEqual(Object.keys(NM.claudeWith(null, "parallel", 2)).sort(), ["model", "parallel", "sendSolution"]);
  assert.strictEqual(NM.parallelOf("7"), 7);
  assert.strictEqual(NM.parallelOf("0"), 1);
  assert.strictEqual(NM.parallelOf("50"), 20);
  assert.deepStrictEqual(NM.GRADE_MODELS, ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"]);
  // what "בדוק" sends from them (gradeBody): the same keys, read the same way
  const b = NM.gradeBody(A8, ["0001"], { claude: NM.claudeWith(null, "parallel", 2), instr: "הנחיה" });
  assert.deepStrictEqual([b.model, b.parallel, b.sendSolution, b.instructions], ["claude-opus-5-5", 2, true, "הנחיה"]);
});
test("ltrParts: the commands and the key of NO_KEY are kept left to right; the text is the same text", () => {
  const parts = NM.ltrParts(NM.GRADE_NO_KEY);
  assert.strictEqual(parts.map((p) => p.t).join(""), NM.GRADE_NO_KEY);
  const ltr = parts.filter((p) => p.ltr).map((p) => p.t);
  assert.ok(ltr.some((t) => t.startsWith("ANTHROPIC_API_KEY=")), ltr.join(" | "));
  assert.ok(ltr.includes("claude auth login"), ltr.join(" | "));
  assert.ok(ltr.includes(".env"), ltr.join(" | "));
  assert.ok(parts.filter((p) => !p.ltr).every((p) => !/ANTHROPIC_API_KEY/.test(p.t)));
  assert.deepStrictEqual(NM.ltrParts("שלום"), [{ t: "שלום", ltr: false }]);
  assert.deepStrictEqual(NM.ltrParts(""), []);
});

// ---------- what the person signed in may do (BodekAuth.me(), as dashboard/permissions.py me gives it) ----------
const EVERY = ["pull", "grade", "review", "rubric", "reports", "return"];  // moodle/access.py EDITOR_CAN
const ME = {
  admin: { role: "admin", can: EVERY }, manager: { role: "manager", can: EVERY }, grader: { role: "editor", can: EVERY },
  gradeReview: { role: "editor", can: ["grade", "review"] }, viewer: { role: "viewer", can: [] },
};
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
  assert.ok(NM.denied(m, "key").includes("המכוון"));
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
  for (const a of ["grade-pick", "claim-next", "note-save", "wk-done", "cs-undo", "cs-retry", "wk-back", "retry", "rename"]) {
    assert.strictEqual(NM.actDenied(m, a), "", a);
  }
  assert.ok(NM.actDenied(ME.viewer, "wk-done") && NM.actDenied(ME.viewer, "note-save") && NM.actDenied(ME.viewer, "grade-go"));
  Object.keys(NM.ACT_THING).forEach((a) => assert.strictEqual(NM.actDenied(null, a), "", a));
});
test("actDenied: every button it names is a button of website/new/app.js (a renamed one would stay enabled)", () => {
  const app = require("fs").readFileSync(path.join(__dirname, "..", "..", "website", "new", "app.js"), "utf8");
  const missing = Object.keys(NM.ACT_THING).filter((a) => !app.includes(`data-act="${a}"`));
  assert.deepStrictEqual(missing, []);
  assert.deepStrictEqual([...new Set(Object.values(NM.ACT_THING))].sort(), [...THINGS, "admin"].sort());  // "admin": the integrity fix, the admin only (no one else, whatever they may do)
});
test("roleName: who is signed in, as the current site names the roles; no list: as before", () => {
  assert.strictEqual(NM.roleName(ME.manager), "מנהל קורס");
  assert.strictEqual(NM.roleName(ME.viewer), "צופה");
  assert.strictEqual(NM.roleName(ME.grader), "בודק תרגילים");
  assert.strictEqual(NM.roleName(null), "בודק/ת תרגילים");
});

test("hello: signed in, a neutral welcome with the first name (the current site has no gendered one); no list: as before", () => {
  assert.strictEqual(NM.hello({ name: "בודקת לדוגמה", role: "editor" }, "מתן"), "שלום, בודקת");
  assert.strictEqual(NM.hello({ name: "  ", email: "a@example.com" }, "מתן"), "שלום");
  assert.strictEqual(NM.hello(null, "מתן"), NM.greeting("מתן"));
  assert.strictEqual(NM.hello(null, ""), "");
});

// ---------- the "הרשאות" page: the pure parts of website/access.js ----------
const ACCESS_JS = require("fs").readFileSync(path.join(__dirname, "..", "..", "website", "access.js"), "utf8");
const inAccessJs = (text) => ACCESS_JS.includes(text.replace(/\n/g, "\\n"));
const P = {
  admin: { email: "lecturer@example.com", name: "מרצה לדוגמה", role: "admin", courses: null, signedIn: true },
  manager: { email: "manager@example.com", name: "מנהלת לדוגמה", role: "manager", courses: ["Linear Algebra"], signedIn: false },
  grader: { email: "grader@example.com", name: "", role: "editor", courses: ["Linear Algebra", "Discrete Mathematics"], signedIn: true },
  everywhere: { email: "all@example.com", name: "בכל הקורסים", role: "editor", courses: null, signedIn: false },
};
const FULL = { full: true, courses: ["Linear Algebra", "Discrete Mathematics"], people: Object.values(P), log: [] };
test("accManages: the page and its menu item only for the admin and a course manager (permissions.MANAGE)", () => {
  assert.strictEqual(NM.accManages({ role: "admin" }), true);
  assert.strictEqual(NM.accManages({ role: "manager", manages: true }), true);
  assert.strictEqual(NM.accManages({ role: "editor", manages: false }), false);
  assert.strictEqual(NM.accManages({ role: "viewer" }), false);
  assert.strictEqual(NM.accManages(null), false);  // no permissions list: no page, as on the current site
});
test("acc texts: the roles, their hints, the log's actions and every question are the current site's, word for word", () => {
  NM.ACC_OFFERED.forEach((r) => assert.ok(ACCESS_JS.includes(`"${r}"`), r));
  assert.ok(ACCESS_JS.includes(`const OFFERED = ${JSON.stringify(NM.ACC_OFFERED).replace(/,/g, ", ")};`));
  Object.values(NM.ACC_ROLE_TEXT).forEach((t) => assert.ok(inAccessJs(t), t));
  Object.entries(NM.ACC_ACTIONS).forEach(([k, v]) => assert.ok(ACCESS_JS.includes(`${k}: "${v}"`), k));
  Object.entries(NM.ROLE_NAMES).forEach(([k, v]) => assert.ok(ACCESS_JS.includes(`${k}: "${v}"`), k));
  Object.values(NM.accAsk).forEach((ask) => assert.ok(inAccessJs(ask("${name}")), ask("${name}")));
  NM.accRoleAsks({ role: "editor", courses: null }, "admin", true, "${name}")
    .concat(NM.accRoleAsks({ role: "editor", courses: null }, "manager", false, "${name}"))
    .forEach((q) => assert.ok(inAccessJs(q), q));
});
test("accPeople: the admin first, then managers, graders and viewers, as the current site orders them", () => {
  assert.deepStrictEqual(NM.accPeople({ people: [P.grader, { ...P.grader, role: "viewer" }, P.manager, P.admin] }).map((p) => p.role),
    ["admin", "manager", "editor", "viewer"]);
  assert.deepStrictEqual(NM.accPeople(null), []);
});
test("accCard: the admin may change everything of anyone but takes the admin role only from someone else", () => {
  const me = P.admin;
  const self = NM.accCard(P.admin, FULL, me);
  assert.deepStrictEqual([self.mine, self.transfer, self.forget, self.out, self.roles], [true, false, true, "remove", true]);
  const g = NM.accCard(P.grader, FULL, me);
  assert.deepStrictEqual([g.name, g.transfer, g.forget, g.rename, g.courses, g.all], ["grader", true, true, true, true, false]);
  const e = NM.accCard(P.everywhere, FULL, me);
  assert.deepStrictEqual([e.all, e.fixed, e.forget, e.out], [true, false, false, "remove"]);
});
test("accCard: a course manager sees roles only as text, a grader of every course as it is, one of another course to leave", () => {
  const view = { full: false, courses: ["Linear Algebra"] }, me = P.manager;
  const fixed = NM.accCard({ ...P.everywhere, allCourses: true, elsewhere: true }, view, me);
  assert.deepStrictEqual([fixed.fixed, fixed.courses, fixed.out, fixed.roles, fixed.transfer, fixed.forget], [true, false, "", false, false, false]);
  const shared = NM.accCard({ ...P.grader, courses: ["Linear Algebra"], elsewhere: true }, view, me);
  assert.deepStrictEqual([shared.out, shared.rename, shared.courses], ["leave", false, true]);
  const own = NM.accCard({ ...P.grader, courses: ["Linear Algebra"] }, view, me);
  assert.deepStrictEqual([own.out, own.rename], ["remove", true]);
});
test("accBody: the bodies of POST api/access are the current site's", () => {
  const e = "grader@example.com";
  assert.deepStrictEqual(NM.accBody.role(e, "manager"), { action: "change", email: e, role: "manager" });
  assert.deepStrictEqual(NM.accBody.courses(e, null), { action: "change", email: e, courses: null });
  assert.deepStrictEqual(NM.accBody.rename(e, "בודקת"), { action: "change", email: e, name: "בודקת" });
  assert.deepStrictEqual(NM.accBody.remove(e), { action: "remove", email: e });
  assert.deepStrictEqual(NM.accBody.forget(e), { action: "forget", email: e });
  assert.deepStrictEqual(NM.accBody.transfer(e), { action: "transfer", email: e });
  assert.deepStrictEqual(NM.accBody.leave(e), { action: "change", email: e, courses: [] });
  ['action: "change", email, role: value', 'action: "change", email, courses: next', 'action: "change", email, name: n.trim()',
    'action: "remove", email', 'action: "forget", email', 'action: "transfer", email', 'action: "change", email: p.email, courses: []']
    .forEach((b) => assert.ok(ACCESS_JS.includes(`{ ${b} }`), b));
});
test("accCourseClick: a chip adds or takes off one course, \"כל הקורסים\" gives them all, the last one is refused", () => {
  assert.deepStrictEqual(NM.accCourseClick(P.grader, "Linear Algebra", true).body.courses, ["Discrete Mathematics"]);
  assert.deepStrictEqual(NM.accCourseClick(P.manager, "Discrete Mathematics", true).body.courses, ["Linear Algebra", "Discrete Mathematics"]);
  assert.deepStrictEqual(NM.accCourseClick(P.everywhere, "Linear Algebra", true).body.courses, ["Linear Algebra"]);  // from all to one
  assert.strictEqual(NM.accCourseClick(P.grader, "", true).body.courses, null);
  assert.match(NM.accCourseClick(P.manager, "Linear Algebra", true).error, /לפחות קורס אחד/);
  assert.match(NM.accCourseClick(P.manager, "Linear Algebra", false).error, /הסר מהמערכת/);
  assert.deepStrictEqual(NM.accCourseClick({ ...P.manager, elsewhere: true }, "Linear Algebra", false), { leave: true });
});
test("accRoleAsks: nothing to ask on the same role; admin, a manager of every course and one's own role are asked first", () => {
  assert.strictEqual(NM.accRoleAsks(P.grader, "editor", false, "x"), null);
  assert.deepStrictEqual(NM.accRoleAsks(P.grader, "manager", false, "x"), []);
  assert.strictEqual(NM.accRoleAsks(P.everywhere, "manager", false, "x").length, 1);
  assert.strictEqual(NM.accRoleAsks(P.grader, "admin", false, "x").length, 1);
  assert.strictEqual(NM.accRoleAsks(P.admin, "editor", true, "x").length, 1);
});
test("accAddBody: the admin adds any role, a course manager only graders of their courses", () => {
  const draft = { email: " new@example.com ", name: " חדשה ", role: "manager", courses: ["Discrete Mathematics"] };
  assert.deepStrictEqual(NM.accAddBody(draft, FULL).body,
    { action: "add", email: "new@example.com", name: "חדשה", role: "manager", courses: ["Discrete Mathematics"] });
  assert.deepStrictEqual(NM.accAddBody({ ...draft, courses: [] }, FULL).body, { action: "add", email: "new@example.com", name: "חדשה", role: "manager" });
  assert.deepStrictEqual(NM.accAddBody({ ...draft, role: "admin" }, FULL).body, { action: "add", email: "new@example.com", name: "חדשה", role: "admin" });
  const mgr = { full: false, courses: ["Linear Algebra"] };
  assert.deepStrictEqual(NM.accAddBody({ ...draft, courses: [] }, mgr).body,
    { action: "add", email: "new@example.com", name: "חדשה", role: "editor", courses: ["Linear Algebra"] });
  assert.match(NM.accAddBody({ ...draft, courses: [] }, { full: false, courses: ["Linear Algebra", "Discrete Mathematics"] }).error, /לפחות קורס אחד/);
  assert.strictEqual(NM.accAddBody({ ...draft, email: "  " }, FULL), null);
});
test("accCourseBody and accLogRole: a new course with its manager only when typed; the log's role change", () => {
  assert.deepStrictEqual(NM.accCourseBody({ name: " Calculus 1 ", title: " חדו\"א ", manager: "" }), { name: "Calculus 1", title: "חדו\"א" });
  assert.deepStrictEqual(NM.accCourseBody({ name: "C", title: "T", manager: " m@example.com " }), { name: "C", title: "T", manager: "m@example.com" });
  assert.strictEqual(NM.accLogRole({ action: "change", from: "editor", to: "manager" }), "בודק תרגילים ← מנהל קורס");
  assert.strictEqual(NM.accLogRole({ action: "add", to: "editor" }), "בודק תרגילים");
  assert.strictEqual(NM.accLogRole({ action: "change", from: "editor", to: "editor" }), "");
});
test("the page calls the server only through NA, at the current site's addresses", () => {
  const app = require("fs").readFileSync(path.join(__dirname, "..", "..", "website", "new", "app.js"), "utf8");
  const api = require("fs").readFileSync(path.join(__dirname, "..", "..", "website", "new", "api.js"), "utf8");
  assert.ok(!/fetch\(/.test(app));
  ['access: () => call("api/access")', 'accessChange: (body) => post("api/access", body)', 'newCourse: (body) => post("api/courses", body)']
    .forEach((l) => assert.ok(api.includes(l), l));
  assert.ok(ACCESS_JS.includes('ctx.api("api/access")') && ACCESS_JS.includes('"api/courses"'));
});

// ---------- the upload script asks through this tab (PR #199): NM.relayAsk, as website/app.js decides it ----------
const MAIN_APP = require("fs").readFileSync(path.join(__dirname, "..", "..", "website", "app.js"), "utf8");
const NEW_APP = require("fs").readFileSync(path.join(__dirname, "..", "..", "website", "new", "app.js"), "utf8");
const MOODLE = "https://moodle.bgu.ac.il";
const askOf = (path, more = {}) => ({ bodekAsk: 7, path, method: "GET", body: null, ...more });
test("relayAsk: a question from Moodle's page for one of the script's four addresses is passed on", () => {
  assert.deepStrictEqual(NM.relayAsk(askOf("next?token=abc"), MOODLE, undefined, true), { id: 7, path: "next?token=abc", post: false, body: undefined });
  assert.deepStrictEqual(NM.relayAsk(askOf("zip?name=Graded%20-%20part%2001.zip&token=abc"), MOODLE, null, true).path, "zip?name=Graded%20-%20part%2001.zip&token=abc");
  assert.deepStrictEqual(NM.relayAsk(askOf("result?token=abc", { method: "POST", body: '{"name":"x"}' }), MOODLE, "", true),
    { id: 7, path: "result?token=abc", post: true, body: '{"name":"x"}' });
  assert.strictEqual(NM.relayAsk(askOf("worksheet?token=abc", { method: "POST", body: "a,b" }), MOODLE, MOODLE, true).post, true);
  // the origin the system names (/api/health moodleOrigin) wins over the default
  assert.ok(NM.relayAsk(askOf("next?token=abc"), "https://moodle.example.com", "https://moodle.example.com", true));
});
test("relayAsk: another origin is not answered at all", () => {
  ["https://example.com", "http://moodle.bgu.ac.il", "https://moodle.bgu.ac.il.example.com", "null", "", undefined]
    .forEach((o) => assert.strictEqual(NM.relayAsk(askOf("next?token=abc"), o, undefined, true), null, String(o)));
  assert.strictEqual(NM.relayAsk(askOf("next?token=abc"), MOODLE, "https://moodle.example.com", true), null);
});
test("relayAsk: any other address, one that climbs (..), and anything that is not the script's question are refused", () => {
  ["state?x=1", "access?", "next", "next/../../api/access?x=1", "../access?x=1", "..%2Faccess?x=1", "next%2F..%2F..%2Faccess?x=1",
    "zip/../../state?x", "next?token=a b", "next?token=a#b", "next?token=a/b", "next?token=<x>", "NEXT?token=abc", " next?token=abc"]
    .forEach((p) => assert.strictEqual(NM.relayAsk(askOf(p), MOODLE, undefined, true), null, p));
  assert.strictEqual(NM.relayAsk(askOf("next?token=abc", { bodekAsk: "7" }), MOODLE, undefined, true), null);  // not a number
  assert.strictEqual(NM.relayAsk(askOf("next?token=abc", { bodekAsk: undefined }), MOODLE, undefined, true), null);
  assert.strictEqual(NM.relayAsk(askOf("next?token=abc", { path: 7 }), MOODLE, undefined, true), null);
  assert.strictEqual(NM.relayAsk(askOf("next?token=abc"), MOODLE, undefined, false), null);  // no window to answer
  [null, undefined, "next?token=abc", 7, { bodekReply: 7 }].forEach((d) => assert.strictEqual(NM.relayAsk(d, MOODLE, undefined, true), null));
});
test("relayAsk: the same addresses and the same origin as the current site's listener", () => {
  assert.ok(MAIN_APP.includes(`if (!${NM.RELAY_PATH.toString()}.test(d.path)) return;`), "website/app.js's path regex");
  assert.ok(MAIN_APP.includes(`LOCAL.health?.moodleOrigin || "${NM.MOODLE_ORIGIN}"`));
  assert.ok(MAIN_APP.includes('typeof d.bodekAsk !== "number" || typeof d.path !== "string" || !e.source'));
});
test("the upload tab opens with an opener (the script answers through it); the pull tab, which asks nothing, keeps noopener", () => {
  assert.ok(NEW_APP.includes('window.open(sc.url, "_blank");'));
  assert.ok(!/window\.open\(sc\.url,[^)]*noopener/.test(NEW_APP));
  assert.ok(NEW_APP.includes('window.open(s.url, "_blank", "noopener");'));
  assert.ok(MAIN_APP.includes('window.open(sc.url, "_blank");') && MAIN_APP.includes('window.open(s.url, "_blank", "noopener");'));
  assert.ok(NEW_APP.includes('window.addEventListener("message"') && NEW_APP.includes("NM.relayAsk(") && NEW_APP.includes("NA.scriptRelay("));
});
test("gradesOnly: a prepared batch with no ZIPs and grades waiting is grades only, in the current site's words", () => {
  assert.strictEqual(NM.gradesOnly({ zips: [], grades: 12 }), 12);
  assert.strictEqual(NM.gradesOnly({ grades: 3 }), 3);
  assert.strictEqual(NM.gradesOnly({ zips: [{ name: "Graded - part 01.zip" }], grades: 12 }), 0);  // the files first, the grades after
  assert.strictEqual(NM.gradesOnly({ zips: [], grades: 0 }), 0);
  assert.strictEqual(NM.gradesOnly(null), 0);
  assert.strictEqual(NM.gradesOnlyText(12), "כל העבודות הבדוקות כבר במודל. 12 ציונים יעלו עכשיו.");
  assert.ok(MAIN_APP.includes("summary: `כל העבודות הבדוקות כבר במודל. ${rep.grades} ציונים יעלו עכשיו.`"));
});
test("grades only: the confirm panel, its hint and the stopped grades say what the current site says", () => {
  ["אישור העלאת ציונים", "אחרי האישור מקבלים סקריפט להדבקה בעמוד ההגשות במודל. הוא מביא ממודל את גיליון הציונים, המערכת ממלאת את הציונים לפי המספרים, והסקריפט מעלה אותו בחיבור שלך.",
    "לפני השמירה מודל מראה רשימה של כל השינויים, והם נשמרים רק אם הרשימה מראה בדיוק את מה שציפינו. אחרת שום ציון לא משתנה.",
    "אין ציונים חדשים להעלאה.", "מעלה את המטלה הזו עכשיו.", "העלאת הציונים נעצרה", "צריך להתחבר שוב למודל בכרום, ואז ללחוץ שוב על כפתור ההעלאה: הוא יעלה את הציונים.",
    "לחיצה נוספת על כפתור ההעלאה תנסה שוב את הציונים.", "הציונים עולים רק בלחיצה הזו, של עבודות שהקבצים הבדוקים שלהן כבר במודל",
    "הסקריפט מעלה רק את מה שאישרת (קובצי ה-ZIP, ואחריהם הציונים), למטלה הזו בלבד, בחיבור שלך למודל. הוא לא משנה שום הגדרה, ו-Claude לא פותח את מודל.",
    'S.phase === "grades" ? "העלאת ציונים למודל"', "batchId: \"\"", "(S.batch_id || \"\")"]
    .forEach((t) => assert.ok(MAIN_APP.includes(t), "website/app.js: " + t));
  ["אישור העלאת ציונים", "אחרי האישור מקבלים סקריפט להדבקה בעמוד ההגשות במודל. הוא מביא ממודל את גיליון הציונים, המערכת ממלאת את הציונים לפי המספרים, והסקריפט מעלה אותו בחיבור שלך.",
    "לפני השמירה מודל מראה רשימה של כל השינויים, והם נשמרים רק אם הרשימה מראה בדיוק את מה שציפינו. אחרת שום ציון לא משתנה.",
    "אין ציונים חדשים להעלאה.", "מעלה את המטלה הזו עכשיו.", "העלאת הציונים נעצרה", "צריך להתחבר שוב למודל בכרום, ואז ללחוץ שוב על כפתור ההעלאה: הוא יעלה את הציונים.",
    "לחיצה נוספת על כפתור ההעלאה תנסה שוב את הציונים.", "הציונים עולים רק בלחיצה הזו, של עבודות שהקבצים הבדוקים שלהן כבר במודל",
    "הסקריפט מעלה רק את מה שאישרת (קובצי ה-ZIP, ואחריהם הציונים), למטלה הזו בלבד, בחיבור שלך למודל. הוא לא משנה שום הגדרה, ו-Claude לא פותח את מודל.",
    'job.phase === "grades" ? "העלאת ציונים למודל"', "batchId: \"\"", "(job.batch_id || \"\")"]
    .forEach((t) => assert.ok(NEW_APP.includes(t), "website/new/app.js: " + t));
  assert.ok(!NEW_APP.includes("לא עולים בדרך הזו"), "no text left that says the grades don't go up by the script");
});

// ---------- what a viewer sees (moodle/access.allows "sees:<what>"), as /api/auth's me gives it ----------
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
test("sees: the same rule as the server's moodle/access.allows and the current site's website/access.js", () => {
  const PY = require("fs").readFileSync(path.join(__dirname, "..", "..", "moodle", "access.py"), "utf8");
  assert.ok(PY.includes("course = paths.course_name(course)"), "access.allows takes a course id by its name");
  assert.ok(PY.includes('return who["role"] in ("manager", "editor") or what == "progress" or what in (who.get("sees") or ())'));
  assert.ok(PY.includes('if course is not None and who.get("courses") is not None and course not in who["courses"]:'));
  assert.ok(require("fs").readFileSync(path.join(__dirname, "..", "..", "website", "access.js"), "utf8")
    .includes("const sees = (what) => { const m = me(); return !m || m.sees.includes(what); };"));
});
test("a viewer who does not see works gets one calm line on review, and /new never asks api/new/reviewed for them", () => {
  assert.ok(NM.NO_WORKS.startsWith("אין לך הרשאה לראות את העבודות והציונים בקורס הזה") && NM.NO_WORKS.endsWith("אפשר לבקש אותה מהאדמין או ממנהל הקורס."));
  const load = NEW_APP.slice(NEW_APP.indexOf("function loadReviewed(A) {"), NEW_APP.indexOf("NA.reviewed({"));
  assert.ok(load.includes('if (!NM.sees(person(), "works", A.courseFolder)) return;'), "loadReviewed returns before NA.reviewed");
  const view = NEW_APP.slice(NEW_APP.indexOf("function reviewView() {"), NEW_APP.indexOf("loadReviewed(A);", NEW_APP.indexOf("function reviewView() {")));
  assert.ok(view.includes('if (!NM.sees(person(), "works", A.courseFolder)) return') && view.includes("denyBanner(NM.NO_WORKS)"),
    "the review page answers with the line before it loads anything");
  assert.strictEqual((NEW_APP.match(/NA\.reviewed\(/g) || []).length, 1, "one call of api/new/reviewed, in loadReviewed");
});

// ---------- years and semesters (#201): the pickers as the current site has them (website/app.js on main) ----------
const PERIODS = ["2025-2026", "2026-2027"].flatMap((year) => ["A", "B", "C"].map((semester) => ({ year, semester, semesterTitle: "x" })));
const SEM = {
  periods: PERIODS,
  courses: [
    { id: "c0", name: "אלגברה לינארית", folder: "2025-2026/B/Linear Algebra", year: "2025-2026", semester: "B" },
    { id: "c1", name: "מתמטיקה בדידה", folder: "2026-2027/A/Discrete Mathematics", year: "2026-2027", semester: "A" },
    { id: "c2", name: "אלגברה לינארית", folder: "2026-2027/A/Linear Algebra", year: "2026-2027", semester: "A" },
  ],
  assignments: [
    { id: "c0a0", courseId: "c0", folder: "Assignment 0 - Sets", title: "הגשה 0 - קבוצות", pulledAt: "2026-03-21T00:05", subs: [sub("0001", "pulled")] },
    { id: "c2a0", courseId: "c2", folder: "Assignment 0 - Sets", title: "הגשה 0 - קבוצות", pulledAt: "2026-11-21T00:12",
      rubric: [{ label: "1", points: 1 }], noRubric: "", subs: [sub("0001", "returned", { score: 1 })] },
    { id: "c2a1", courseId: "c2", folder: "Assignment 1 - Vectors", title: "הגשה 1 - וקטורים", pulledAt: "2026-12-05T00:09", subs: [sub("0001", "pulled")] },
    { id: "c2a2", courseId: "c2", folder: "Assignment 2", title: "הגשה 2", empty: true, pulledAt: null, subs: [] },
  ],
};
const NONE = { courseId: null, assignmentId: null, year: null, semester: null, picking: false, memory: null };
const labels = (pk) => pk.options.map((o) => `${o.selected ? "*" : ""}${o.placeholder ? "?" : ""}${o.label}`);

test("courseName: the last part of a course id, as paths.course_name", () => {
  assert.strictEqual(NM.courseName("2026-2027/A/Linear Algebra"), "Linear Algebra");
  assert.strictEqual(NM.courseName("Linear Algebra"), "Linear Algebra");
  assert.strictEqual(NM.courseName("2026-2027\\A\\Linear Algebra/"), "Linear Algebra");
  assert.strictEqual(NM.courseName(null), "");
  const PY = require("fs").readFileSync(path.join(__dirname, "..", "..", "moodle", "paths.py"), "utf8");
  assert.ok(PY.includes('return str(course).replace("\\\\", "/").rstrip("/").rpartition("/")[2]'));
});
test("coursesOf: each course with its year and semester, from the state or from its id", () => {
  assert.deepStrictEqual(NM.coursesOf(SEM).map((c) => [c.year, c.semester, c.assignments.length]),
    [["2025-2026", "B", 1], ["2026-2027", "A", 0], ["2026-2027", "A", 3]]);
  const bare = NM.coursesOf({ courses: [{ id: "x", name: "n", folder: "2027-2028/C/Calculus 1" }], assignments: [] })[0];
  assert.deepStrictEqual([bare.year, bare.semester], ["2027-2028", "C"]);
});
test("periods and years: every period of the folder, years oldest first; without `periods` from the courses", () => {
  assert.strictEqual(NM.periodsOf(SEM).length, 6);
  assert.deepStrictEqual(NM.yearsOf({ ...SEM, periods: [...PERIODS].reverse() }), ["2025-2026", "2026-2027"]);
  assert.deepStrictEqual(NM.periodsOf({ ...SEM, periods: undefined }), [{ year: "2025-2026", semester: "B" }, { year: "2026-2027", semester: "A" }]);
  assert.deepStrictEqual(NM.coursesIn(SEM, { year: "2026-2027", semester: "A" }).map((c) => c.id), ["c1", "c2"]);
  assert.deepStrictEqual(NM.coursesIn(SEM, { year: "2026-2027", semester: "B" }), []);
});
test("the first load opens on the assignment of the last pull, in whatever semester", () => {
  assert.strictEqual(NM.lastPulled(SEM).id, "c2a1");
  const sel = NM.settle(SEM, NONE);
  assert.deepStrictEqual([sel.courseId, sel.assignmentId, sel.picking], ["c2", "c2a1", false]);
  assert.deepStrictEqual(NM.viewPeriod(SEM, sel), { year: "2026-2027", semester: "A" });
  // the earlier semester pulled last: it opens there
  const later = { ...SEM, assignments: SEM.assignments.map((a) => (a.id === "c0a0" ? { ...a, pulledAt: "2026-12-20T09:00" } : a)) };
  assert.deepStrictEqual(NM.viewPeriod(later, NM.settle(later, NONE)), { year: "2025-2026", semester: "B" });
  // nothing pulled: the first with works, else the first
  const unpulled = { ...SEM, assignments: SEM.assignments.map((a) => ({ ...a, pulledAt: null })) };
  assert.strictEqual(NM.lastPulled(unpulled).id, "c0a0");
  assert.strictEqual(NM.lastPulled({ courses: [], assignments: [] }), null);
  assert.deepStrictEqual(NM.settle({ courses: [], assignments: [] }, NONE), { ...NONE });
});
test("settle keeps what is chosen, and while picking chooses nothing", () => {
  const chosen = { ...NONE, courseId: "c0", assignmentId: "c0a0" };
  assert.deepStrictEqual(NM.settle(SEM, chosen), chosen);
  // gone (renamed on another computer): the course's current assignment, else the last pull
  const gone = NM.settle(SEM, { ...NONE, courseId: "c2", assignmentId: "c9a9" });
  assert.deepStrictEqual([gone.courseId, gone.assignmentId], ["c2", "c2a1"]);
  assert.strictEqual(NM.settle(SEM, { ...NONE, courseId: "c9", assignmentId: "c9a9" }).assignmentId, "c2a1");
  const waiting = { ...NONE, year: "2026-2027", semester: "B", picking: true };
  assert.deepStrictEqual(NM.settle(SEM, waiting), waiting);
  assert.deepStrictEqual(NM.settle(SEM, { ...waiting, courseId: "c9" }), waiting);
  // a course of no assignment at all: chosen, and the assignment is picked later
  const dm = NM.settle(SEM, { ...NONE, courseId: "c1" });
  assert.deepStrictEqual([dm.courseId, dm.assignmentId, dm.picking], ["c1", null, true]);
});
test("chooseCourse and chooseAssignment: the course's current assignment, or a pick", () => {
  const A = { year: "2026-2027", semester: "A" };
  assert.deepStrictEqual(NM.chooseCourse(SEM, NONE, "c2"), { ...NONE, ...A, courseId: "c2", assignmentId: "c2a1", picking: false });
  assert.deepStrictEqual(NM.chooseCourse(SEM, NONE, "c1"), { ...NONE, ...A, courseId: "c1", assignmentId: null, picking: true });
  assert.deepStrictEqual(NM.chooseAssignment(SEM, { ...NONE, picking: true }, "c0a0"),
    { ...NONE, year: "2025-2026", semester: "B", courseId: "c0", assignmentId: "c0a0", picking: false });
  assert.deepStrictEqual(NM.chooseAssignment(SEM, NONE, "nope"), NONE);
  // a course chosen while an older period was picked: the period shown is the course's
  const stale = NM.chooseCourse(SEM, { ...NONE, year: "2025-2026", semester: "B" }, "c1");
  assert.deepStrictEqual(NM.viewPeriod(SEM, { ...stale, year: "2025-2026", semester: "B" }), A);
  assert.deepStrictEqual(labels(NM.pickers(SEM, stale).course), ["*מתמטיקה בדידה", "אלגברה לינארית"]);
});
test("goToPeriod: the same course and assignment number there, else \u05d9\u05e9 \u05dc\u05d1\u05d7\u05d5\u05e8\u2026, and back again", () => {
  const at0 = { ...NONE, courseId: "c2", assignmentId: "c2a0" };
  const b = NM.goToPeriod(SEM, at0, "2025-2026", "B");  // Linear Algebra, Assignment 0 exists there too
  assert.deepStrictEqual([b.courseId, b.assignmentId, b.picking], ["c0", "c0a0", false]);
  const at1 = NM.goToPeriod(SEM, { ...NONE, courseId: "c2", assignmentId: "c2a1" }, "2025-2026", "B");
  assert.deepStrictEqual([at1.courseId, at1.assignmentId, at1.picking], ["c0", null, true]);  // no Assignment 1 there
  assert.deepStrictEqual(NM.viewPeriod(SEM, at1), { year: "2025-2026", semester: "B" });
  // a year: the semester shown stays when the year has it (every year has A, B and C)
  const y = NM.goToPeriod(SEM, at0, "2025-2026", null);
  assert.deepStrictEqual([y.year, y.semester, y.courseId, y.picking], ["2025-2026", "A", null, true]);
  assert.deepStrictEqual(NM.viewPeriod(SEM, y), { year: "2025-2026", semester: "A" });
  // through an empty semester and back: the memory brings back the course and the assignment
  const empty = NM.goToPeriod(SEM, y, "2025-2026", "C");
  const back = NM.goToPeriod(SEM, empty, "2026-2027", "A");
  assert.deepStrictEqual([back.courseId, back.assignmentId, back.picking], ["c2", "c2a0", false]);
  assert.deepStrictEqual(back.memory, { course: "Linear Algebra", number: 0 });
  // Discrete Mathematics exists only in 2026-2027 A
  const dm = NM.goToPeriod(SEM, { ...NONE, courseId: "c1", assignmentId: null, picking: true }, "2025-2026", "B");
  assert.deepStrictEqual([dm.courseId, dm.assignmentId, dm.picking], [null, null, true]);
  assert.strictEqual(NM.slotOf({ folder: "Assignment 12 - x" }), 12);
  assert.strictEqual(NM.slotOf({ folder: "Assignment 12x" }), null);
});
test("pickers: years oldest first, always A/B/C, and \u05d9\u05e9 \u05dc\u05d1\u05d7\u05d5\u05e8\u2026 for what is not in the period", () => {
  const open = NM.pickers(SEM, NM.settle(SEM, NONE));
  assert.deepStrictEqual(labels(open.year), ["2025-2026", "*2026-2027"]);
  assert.deepStrictEqual(labels(open.semester), ["*סמסטר א׳", "סמסטר ב׳", "סמסטר קיץ"]);
  assert.deepStrictEqual(open.semester.options.map((o) => o.value), ["A", "B", "C"]);
  assert.deepStrictEqual(labels(open.course), ["מתמטיקה בדידה", "*אלגברה לינארית"]);
  assert.deepStrictEqual(labels(open.assignment), ["הגשה 0 - קבוצות", "*הגשה 1 - וקטורים", "הגשה 2 (עוד לא נמשכה)"]);
  assert.deepStrictEqual([open.year.disabled, open.semester.disabled, open.course.disabled, open.assignment.disabled], [false, false, false, false]);
  const sel1 = NM.goToPeriod(SEM, NM.settle(SEM, NONE), "2025-2026", "B");
  const p1 = NM.pickers(SEM, sel1);
  assert.deepStrictEqual(labels(p1.course), ["*אלגברה לינארית"]);
  assert.deepStrictEqual(labels(p1.assignment), ["*?יש לבחור מטלה…", "הגשה 0 - קבוצות"]);
  const p2 = NM.pickers(SEM, NM.goToPeriod(SEM, sel1, "2025-2026", "A"));
  assert.deepStrictEqual(labels(p2.semester), ["*סמסטר א׳", "סמסטר ב׳", "סמסטר קיץ"]);
  assert.deepStrictEqual(labels(p2.course), ["*?אין קורסים בסמסטר הזה"]);
  assert.deepStrictEqual(labels(p2.assignment), ["*?יש לבחור קורס קודם"]);
  assert.deepStrictEqual([p2.course.disabled, p2.assignment.disabled], [true, true]);
  const p3 = NM.pickers(SEM, { ...NONE, year: "2026-2027", semester: "A", picking: true });
  assert.deepStrictEqual(labels(p3.course), ["*?יש לבחור קורס…", "מתמטיקה בדידה", "אלגברה לינארית"]);
  const p4 = NM.pickers(SEM, NM.chooseCourse(SEM, NONE, "c1"));
  assert.deepStrictEqual(labels(p4.assignment), ["*?אין מטלות בקורס"]);
  assert.strictEqual(p4.assignment.disabled, true);
  const one = NM.pickers({ ...SEM, periods: PERIODS.slice(3) }, NM.settle(SEM, NONE));
  assert.strictEqual(one.year.disabled, true);  // one year: nothing to switch to
  assert.deepStrictEqual(labels(NM.pickers({ courses: [], assignments: [] }, NONE).year), ["*?אין שנים"]);
});
test("chooseLine: what a page says while no course or assignment is chosen", () => {
  assert.deepStrictEqual(NM.chooseLine(SEM, { ...NONE, year: "2026-2027", semester: "B", picking: true })[0], "אין עדיין קורסים בסמסטר ב׳ 2026-2027");
  assert.strictEqual(NM.chooseLine(SEM, { ...NONE, year: "2026-2027", semester: "A", picking: true })[0], "יש לבחור קורס");
  assert.strictEqual(NM.chooseLine(SEM, { ...NONE, courseId: "c0", picking: true })[0], "יש לבחור מטלה");
  assert.strictEqual(NM.chooseLine(SEM, NM.chooseCourse(SEM, NONE, "c1"))[0], "במתמטיקה בדידה עוד אין מטלות");
});
test("the same picker rules as the current site (website/app.js on main)", () => {
  assert.ok(MAIN_APP.includes("const years = [...new Set(ps.map((p) => p.year))].sort();   // הישנה למעלה, החדשה למטה"));
  assert.ok(MAIN_APP.includes("const semesters = here ? Object.keys(SEM_TITLE) : [];"));
  assert.ok(MAIN_APP.includes('const SEM_TITLE = { A: "סמסטר א׳", B: "סמסטר ב׳", C: "סמסטר קיץ" };'));
  assert.ok(MAIN_APP.includes("const first = D.assignments.filter((a) => a.pulledAt).sort((x, y) => String(y.pulledAt).localeCompare(String(x.pulledAt)))[0]"));
  assert.deepStrictEqual(NM.SEM_TITLE, { A: "סמסטר א׳", B: "סמסטר ב׳", C: "סמסטר קיץ" });
  const HTML = require("fs").readFileSync(path.join(__dirname, "..", "..", "website", "new", "index.html"), "utf8");
  const at = (id) => HTML.indexOf(`id="${id}"`);
  assert.ok(at("year-select") > 0 && at("year-select") < at("semester-select") && at("semester-select") < at("course-select")
    && at("course-select") < at("assignment-select"), "the pickers: year, semester, course, assignment");
  assert.ok(NEW_APP.includes("NM.pickers(S.state || {}, sel())") && NEW_APP.includes("NM.goToPeriod(S.state, sel(), "));
});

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
  assert.strictEqual(NM.readyStep({ installed: false, installing: true }).busy, true);
  assert.strictEqual(NM.readyStep({ installed: false }).busy, false);
  assert.strictEqual(NM.readyStep({ installed: false }).text, "Claude Code לא מותקן במחשב הזה.");
  assert.strictEqual(NM.readyStep({ installed: false, installing: true }).text, "מתקין את Claude Code… (כדקה)");
  assert.strictEqual(NM.readyStep({ installed: true, logged_in: false }).text, "Claude Code מותקן, אבל לא מחובר לחשבון שלך.");
  assert.strictEqual(NM.readyStep({ installed: true, logged_in: false, login_running: true }).text, "נפתח דף התחברות בדפדפן. אחרי ההתחברות זה יתעדכן לבד.");
  assert.strictEqual(NM.readyStep({ installed: true, logged_in: true }).text, "Claude Code מחובר. אפשר לבדוק עבודות מהמחשב הזה.");
  assert.strictEqual(NM.READY_POLL_MS, 3000);
  assert.strictEqual(NM.READY_GIVE_UP_MS, 600000);
});
test("the four readiness buttons are the grading's: a person with no grading role cannot press them", () => {
  for (const a of ["ready-install", "ready-install-yes", "ready-login", "ready-login-again"]) assert.strictEqual(NM.ACT_THING[a], "grade");
  const viewer = { role: "viewer", can: [] };
  assert.notStrictEqual(NM.actDenied(viewer, "ready-install-yes"), "");
});

// a graded work of an assignment whose Moodle grade is by what was handed in (a real /api/state shape: rubric, coursePolicy
// with groups per rubric row, and per work q, score, courseGrade, submitted)
const policyA = { id: "a3", courseFolder: "2026-2027/A/Linear Algebra", folder: "Assignment 3 - Linear Equations", maxGrade: 100,
  rubric: [{ label: "דף 1", points: 25 }, { label: "דף 2", points: 25 }, { label: "דף 3", points: 25 }, { label: "דף 4", points: 25 }],
  coursePolicy: { perQuestion: "any", groups: ["דף 1", "דף 2", "דף 3", "דף 4"] } };
const gradedWithCourseGrade = { id: "0004", status: "graded", score: 80, q: [20, 20, 20, 20], courseGrade: 100, submitted: [true, true, true, true],
  comments: ["", "", "", ""], marks: [], feedback: "", approved: false, reviewKind: "" };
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
test("nobody touched the toggles: the body is today's (no submitted when the work has a course grade)", () => {
  assert.strictEqual("submitted" in NM.reviewBody(policyA, gradedWithCourseGrade, {}), false);
  assert.strictEqual(NM.isChanged(gradedWithCourseGrade, {}), false);
});
test("reviewHanded: turning the same question on again hands it in, and an assignment with no policy keeps the draft as it was", () => {
  const off = NM.reviewHanded(policyA, gradedWithCourseGrade, {}, "1");
  assert.deepStrictEqual(NM.reviewHanded(policyA, gradedWithCourseGrade, off, "1").handed, [true, true, true, true]);
  assert.deepStrictEqual(NM.reviewHanded(policyA, gradedWithCourseGrade, off, "all").handed, [true, true, true, true]);
  const plain = { ...policyA, coursePolicy: undefined };
  assert.deepStrictEqual(NM.reviewHanded(plain, gradedWithCourseGrade, {}, "1"), {});
});

// ---------- the copying check (Task 4, H1) ----------
const A0 = { courseFolder: "2026-2027/A/Linear Algebra", folder: "Assignment 0 - Sets and Complex Numbers" };
// the shape of actions.copying_state: what GET api/state gives an assignment as `copying`
const rep = { checkedAt: "2026-12-23T10:00:00", by: "מתן (PC)", summary: "נבדקו 24 הגשות: 1 זוגות חשודים, מהם 1 חשד חזק.", checked: 24, repeated: [],
  stale: false, pairs: [{ a: "0011", b: "0012", level: "strong", reasons: [{ kind: "file", pages: [] }, { kind: "page", pages: [[1, 1, 0], [2, 2, 0]] }] }] };
test("copyingView: never ran, running, stale, done; the policy warning", () => {
  assert.strictEqual(NM.copyingView({ copying: null }, null).state, "never");
  assert.strictEqual(NM.copyingView(A0, { running: true, course: A0.courseFolder, assignment: A0.folder, done: 3, total: 24 }).state, "running");
  assert.strictEqual(NM.copyingView({ copying: { ...rep, stale: true } }, null).state, "stale");
  const v = NM.copyingView({ copying: rep }, null);
  assert.strictEqual(v.state, "done");
  assert.deepStrictEqual(v.pairs.map((p) => [p.a, p.b, p.strong]), [["0011", "0012", true]]);
  assert.strictEqual(NM.copyingView({ coursePolicy: { perQuestion: "any" }, copying: null }, null).warnPolicy, true);
  assert.strictEqual(NM.copyingView({ coursePolicy: null, copying: null }, null).warnPolicy, false);
});
test("copyingView: the texts say what the person needs, and the warning goes only when the check is fresh", () => {
  const run = { running: true, course: A0.courseFolder, assignment: A0.folder, done: 3, total: 24 };
  assert.strictEqual(NM.copyingView({ ...A0, copying: null }, run).text, "נבדקו 3 מתוך 24…");
  assert.strictEqual(NM.copyingView({ copying: null }, null).text, "בדיקת ההעתקות עוד לא רצה במטלה הזו.");
  assert.strictEqual(NM.copyingView({ copying: rep }, null).text, rep.summary);
  assert.strictEqual(NM.copyingView({ copying: { ...rep, stale: true } }, null).text, "הגיעו הגשות או שינויים מאז הבדיקה האחרונה: " + rep.summary);
  const policy = { perQuestion: "any" };
  assert.strictEqual(NM.copyingView({ coursePolicy: policy, copying: { ...rep, stale: true } }, null).warnPolicy, true);
  assert.strictEqual(NM.copyingView({ coursePolicy: policy, copying: rep }, null).warnPolicy, false);
  assert.strictEqual(NM.copyingView({ coursePolicy: null, copying: { ...rep, stale: true } }, null).warnPolicy, false);
});
test("copyingView: a job of another assignment is not this one's; strong pairs come first, each with its reasons in words", () => {
  const other = { running: true, course: A0.courseFolder, assignment: "Assignment 1 - Vectors", done: 1, total: 2 };
  assert.strictEqual(NM.copyingView({ ...A0, copying: null }, other).state, "never");
  const weak = { a: "0001", b: "0002", level: "weak", reasons: [{ kind: "author", pages: [] }] };
  const v = NM.copyingView({ copying: { ...rep, pairs: [weak, rep.pairs[0]] } }, null);
  assert.deepStrictEqual(v.pairs.map((p) => [p.a, p.b, p.strong]), [["0011", "0012", true], ["0001", "0002", false]]);
  assert.strictEqual(v.pairs[0].why, NM.COPY_KIND.file + ", " + NM.COPY_KIND.page);
  assert.strictEqual(v.pairs[1].why, "אותו מחבר במטא-דאטה של ה-PDF");
});
test("COPY_KIND: the words of copying/check.py KIND_TEXT, for the same kinds", () => {
  assert.deepStrictEqual(Object.keys(NM.COPY_KIND), ["file", "doc_id", "author", "created", "page", "text"]);
  assert.strictEqual(NM.COPY_KIND.file, "אותו קובץ בדיוק");
});
test("copying-go is the grade thing: a person who may not grade sees it disabled with the reason", () => {
  assert.strictEqual(NM.ACT_THING["copying-go"], "grade");
  assert.strictEqual(NM.actDenied(ME.viewer, "copying-go"), NM.denied(ME.viewer, "grade"));
  assert.ok(NM.actDenied(ME.viewer, "copying-go"));
});

// ---------- sync, the integrity banner and the admin (J9, J10, I1, I2) ----------
// the shapes the server really returns: /api/state (an assignment: id, courseId, course, courseFolder, folder, title, subs
// with a status) and datastore.doctor.check(...).as_dict() (course, folder, moodle_id, checked_at, summary, fixable, problems)
const SYNC_COURSE = "2026-2027/A/Linear Algebra", SYNC_A0 = "Assignment 0 - Sets and Complex Numbers";
const syncState = (statuses, extra = []) => ({
  courses: [{ id: "c1", name: "אלגברה לינארית", folder: SYNC_COURSE }],
  assignments: [
    { id: "c1a0", courseId: "c1", course: "אלגברה לינארית", courseFolder: SYNC_COURSE, folder: SYNC_A0, title: "הגשה 0 - קבוצות ומספרים מרוכבים",
      subs: statuses.map((st, i) => sub(String(i + 1).padStart(4, "0"), st)) },
    { id: "c1a2", courseId: "c1", course: "אלגברה לינארית", courseFolder: SYNC_COURSE, folder: "Assignment 2", title: "Assignment 2", empty: true, subs: [] },
    ...extra,
  ],
});
const prevState = syncState(["pulled", "pulled", "pulled", "pulled", "pulled", "pulled"]);
const nextState = syncState(["graded", "graded", "returned", "pulled", "pulled", "pulled"]);
const ODRUN = { synced: null, running: true, started: false, signin: false, pending: null, pendingFiles: [] };  // the test server's answer
test("syncLines: what each assignment gained since the state we held (the words of syncChanges in website/app.js), and OneDrive's word last", () => {
  const lines = NM.syncLines(prevState, nextState, { onedrive: ODRUN });
  assert.strictEqual(lines[0], "הגשה 0 - קבוצות ומספרים מרוכבים, אלגברה לינארית: נבדקו 3 (קודם 0), הוחזרו 1 (קודם 0)");
  assert.ok(lines.some((l) => l.includes("נבדקו 3")));
  assert.strictEqual(lines.length, 2);
  assert.ok(lines[lines.length - 1].includes("OneDrive"));
  assert.strictEqual(NM.syncLines(prevState, prevState, { onedrive: ODRUN }).length, 1);  // nothing changed: OneDrive's line only
});
test("syncLines: an assignment that was not there counts from 0, an empty slot never shows, and the first sync (nothing held) shows no changes", () => {
  const grown = syncState(["pulled", "pulled"], [{ id: "c1a1", courseId: "c1", course: "אלגברה לינארית", courseFolder: SYNC_COURSE, folder: "Assignment 1 - Vectors",
    title: "הגשה 1 - וקטורים", subs: [sub("0001", "pulled"), sub("0002", "pulled"), sub("0003", "pulled")] }]);
  const small = { ...grown, assignments: grown.assignments.filter((a) => a.id !== "c1a1") };
  const lines = NM.syncLines(small, grown, { onedrive: ODRUN });
  assert.deepStrictEqual(lines.slice(0, -1), ["הגשה 1 - וקטורים, אלגברה לינארית: נמשכו 3 (קודם 0)"]);
  assert.strictEqual(NM.syncLines(null, nextState, { onedrive: ODRUN }).length, 1);
});
test("syncLines: the OneDrive line says what oneDriveNotes of website/app.js says, all in one line", () => {
  const last = (od) => { const l = NM.syncLines(prevState, prevState, { onedrive: od }); assert.strictEqual(l.length, 1); return l[0]; };
  assert.strictEqual(last({ ...ODRUN, synced: true, pending: 0 }), "האפליקציה של OneDrive רצה ומחוברת, וכל הקבצים של המחשב הזה כבר בענן.");
  assert.strictEqual(last({ ...ODRUN, synced: true, pending: 2, pendingFiles: ["a/b.csv"] }),
    "2 קבצים מהמחשב הזה עוד לא עלו ל-OneDrive (למשל a/b.csv). שאר הצוות יראה אותם כשיעלו, בדרך כלל תוך דקה.");
  assert.strictEqual(last({ ...ODRUN, synced: true, pending: 1, pendingFiles: ["x.csv"] }),
    "קובץ אחד מהמחשב הזה עוד לא עלה ל-OneDrive (למשל x.csv). שאר הצוות יראה אותם כשיעלו, בדרך כלל תוך דקה.");
  assert.strictEqual(last({ ...ODRUN, synced: false }), "התיקייה במחשב הזה היא עותק מקומי ולא תיקייה של OneDrive: מה שאחרים בצוות עושים לא מגיע אליה לבד.");
  assert.strictEqual(last({ ...ODRUN, running: false }), "OneDrive לא רץ במחשב ולא הצלחתי להפעיל אותו. מפעילים אותו מתפריט התחל ולוחצים שוב על סנכרון.");
  const both = last({ ...ODRUN, signin: true, started: true });
  assert.ok(both.includes("חיבור OneDrive BGU") && both.includes("הפעלתי אותו"));
  assert.strictEqual(last(ODRUN), "מצב OneDrive במחשב הזה לא ידוע.");  // the test server: nothing to say
  assert.strictEqual(NM.syncLines(prevState, prevState, {}).length, 1);  // an answer with no OneDrive part
  assert.strictEqual(NM.syncWarn({ onedrive: { ...ODRUN, synced: false } }), true);
  assert.strictEqual(NM.syncWarn({ onedrive: { ...ODRUN, synced: true, pending: 0 } }), false);
});
const doctor = (folder, problems, fixable = []) => ({ course: SYNC_COURSE, folder, moodle_id: "99000001", checked_at: "2026-12-23T10:00:00",
  summary: { reject: problems.filter((p) => p.level === "reject").length, warn: problems.filter((p) => p.level === "warn").length, info: problems.filter((p) => p.level === "info").length },
  fixable, problems });
const STUCK = { code: "stale_lock", message: "Pull in progress.txt: נעילה של יוסי (PC-2) בלי דופק 120 דקות (תקועה)", level: "warn", where: "Pull in progress.txt", number: null };
const IA0 = { courseFolder: SYNC_COURSE, folder: SYNC_A0 }, IA1 = { courseFolder: SYNC_COURSE, folder: "Assignment 1 - Vectors" };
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
test("integrityOf: errors and warnings both in the text, info lines never shown, no report or no list is no problem", () => {
  const info = { code: "x", message: "ידיעה", level: "info", where: "", number: null };
  const bad = { code: "key_unreadable", message: "המפתח לא נקרא", level: "reject", where: "Key", number: null };
  const r = NM.integrityOf([doctor(SYNC_A0, [bad, STUCK, STUCK, info])], IA0);
  assert.strictEqual(r.problems.length, 3);
  assert.strictEqual(r.text, "שלמות הנתונים: 1 שגיאות, 2 אזהרות");
  assert.strictEqual(NM.integrityOf([doctor(SYNC_A0, [info])], IA0).problems.length, 0);
  assert.strictEqual(NM.integrityOf([], IA0).problems.length, 0);
  assert.strictEqual(NM.integrityOf(null, IA0).problems.length, 0);
  assert.strictEqual(NM.integrityOf([doctor(SYNC_A0, [STUCK])], null).problems.length, 0);
  assert.strictEqual(NM.integrityOf([{ ...doctor(SYNC_A0, [STUCK]), course: "2026-2027/B/Linear Algebra" }], IA0).problems.length, 0);  // the same folder name in another semester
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

// ---- "הוספה" (Task 6): GET api/course/options as moodle/new_folders.options gives it (course names, Hebrew titles, assignments per period)
const OPTS = {
  years: ["2025-2026", "2026-2027"], nextYear: "2027-2028", maxAssignments: 15,
  semesters: [{ id: "A", title: "סמסטר א׳" }, { id: "B", title: "סמסטר ב׳" }, { id: "C", title: "סמסטר קיץ" }],
  courses: [
    { name: "Discrete Mathematics", title: "מתמטיקה בדידה", counts: { "2026-2027/A": 2 } },
    { name: "Linear Algebra", title: "אלגברה לינארית", counts: { "2025-2026/B": 5, "2026-2027/A": 4 } },
  ],
};
const opts = OPTS;
test("addInit: the year being viewed when it exists, else the next year; the semester being viewed", () => {
  assert.deepStrictEqual(NM.addInit(opts, { year: "2026-2027", semester: "B" }),
    { year: "2026-2027", semester: "B", course: "", name: "", title: "", count: "", start: null });
  assert.strictEqual(NM.addInit(opts, { year: "2031-2032", semester: "A" }).year, "2027-2028");
  assert.strictEqual(NM.addInit(opts, null).year, "2027-2028");
  assert.strictEqual(NM.addInit(opts, null).semester, "A");
});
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
test("addCheck: the same answers as website/app.js openAddDialog's read/refresh (have, counts, the preview line)", () => {
  const base = NM.addInit(opts, { year: "2026-2027", semester: "A" });
  const none = NM.addCheck(opts, base);                                     // no course chosen: no preview, nothing to send
  assert.deepStrictEqual([none.ok, none.have, none.preview], [false, null, ""]);
  assert.deepStrictEqual(none.counts, Array.from({ length: 15 }, (_, i) => i + 1));
  const la = NM.addCheck(opts, { ...base, course: "Linear Algebra", count: "6" });
  assert.strictEqual(la.have, 4);
  assert.deepStrictEqual(la.counts, [4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]);   // an existing course only grows: from what it has
  assert.strictEqual(la.preview, "ייווצרו: סמסטר א׳ › Linear Algebra › יתווספו 2 מטלות");
  assert.strictEqual(NM.addCheck(opts, { ...base, course: "Linear Algebra", count: "4" }).preview, "ייווצרו: סמסטר א׳ › Linear Algebra › אין מה להוסיף");
  const dm = { ...base, course: "Discrete Mathematics", semester: "B", count: "2", start: "0" };   // exists, but not in this semester
  assert.strictEqual(NM.addCheck(opts, dm).have, null);
  assert.strictEqual(NM.addCheck(opts, dm).ok, true);
  assert.strictEqual(NM.addCheck(opts, dm).preview, "ייווצרו: סמסטר ב׳ › Discrete Mathematics › Assignment 0–1");
  assert.strictEqual(NM.addCheck(opts, { ...dm, count: "1" }).preview, "ייווצרו: סמסטר ב׳ › Discrete Mathematics › Assignment 0");
  assert.strictEqual(NM.addCheck(opts, { ...dm, start: null }).preview, "ייווצרו: סמסטר ב׳ › Discrete Mathematics › 2 מטלות");
  assert.strictEqual(NM.addCheck(opts, { ...dm, start: null, count: "" }).preview, "ייווצרו: סמסטר ב׳ › Discrete Mathematics › …");
  const fresh = { ...base, year: "2027-2028", course: "__new", count: "2", start: "1" };   // a year that does not exist yet, a name not typed yet
  assert.strictEqual(NM.addCheck(opts, fresh).preview, "ייווצרו: שנה חדשה 2027-2028 עם שלושת הסמסטרים › סמסטר א׳ › … › Assignment 1–2");
  assert.strictEqual(NM.addCheck(opts, fresh).ok, false);   // both names are needed
  assert.strictEqual(NM.addCheck(opts, { ...fresh, name: "Calc", title: "חדוא" }).ok, true);
  assert.strictEqual(NM.addCheck(opts, { ...fresh, name: "Calc", title: "  " }).ok, false);
});
test("addBody: an existing course sends its own name and no title; a new one the trimmed names; start only where the course is new in the period", () => {
  const base = NM.addInit(opts, { year: "2026-2027", semester: "A" });
  assert.deepStrictEqual(NM.addBody(opts, { ...base, course: "Linear Algebra", name: "x", title: "y", count: "6" }),
    { year: "2026-2027", semester: "A", name: "Linear Algebra", title: "", count: 6 });
  assert.deepStrictEqual(NM.addBody(opts, { ...base, course: "__new", name: " Calc ", title: " חדוא ", count: "2", start: "0" }),
    { year: "2026-2027", semester: "A", name: "Calc", title: "חדוא", count: 2, start: 0 });
  assert.deepStrictEqual(NM.addBody(opts, { ...base, semester: "B", course: "Linear Algebra", count: "3", start: "1" }),   // Linear Algebra has nothing in 2026-2027/B: new there
    { year: "2026-2027", semester: "B", name: "Linear Algebra", title: "", count: 3, start: 1 });
});
test("addResolve: a name already used (English, ignoring case, or Hebrew) switches to that course, as the current site's change handler does", () => {
  const f = { ...NM.addInit(opts, null), course: "__new", name: " linear algebra ", title: "" };
  assert.deepStrictEqual(NM.addResolve(opts, f), { ...f, course: "Linear Algebra", name: "", title: "" });
  const h = { ...f, name: "", title: "מתמטיקה בדידה" };
  assert.strictEqual(NM.addResolve(opts, h).course, "Discrete Mathematics");
  const other = { ...f, name: "Calculus 1", title: "חדוא 1" };
  assert.strictEqual(NM.addResolve(opts, other), other);                    // not known: untouched
  const empty = { ...f, name: "", title: "" };
  assert.strictEqual(NM.addResolve(opts, empty), empty);
});
test("addSettle: the count follows the course and period as the current site's refresh does (what an existing course has; else what was chosen if it still can be)", () => {
  const base = { ...NM.addInit(opts, { year: "2026-2027", semester: "A" }), count: "3" };
  const la = { ...base, course: "Linear Algebra" };                                   // has 4 here: the count becomes 4
  assert.strictEqual(NM.addSettle(opts, base, la).count, "4");
  assert.strictEqual(NM.addSettle(opts, la, { ...la, count: "7" }).count, "7");         // the same course and period: what was chosen stays
  assert.strictEqual(NM.addSettle(opts, la, { ...la, semester: "B", count: "4" }).count, "4");   // not in B: from 1, and 4 is still one of them
  assert.strictEqual(NM.addSettle(opts, la, { ...la, course: "__new", count: "40" }).count, "");   // 40 is no count
  const dm = { ...base, course: "Discrete Mathematics", count: "9" };                  // has 2 here: 9 is allowed but the count is set to 2
  assert.strictEqual(NM.addSettle(opts, base, dm).count, "2");
});
test("addLanding: after adding, the pickers go to the first assignment that was created, in its period; the toast says what was made", () => {
  const st = { periods: PERIODS, courses: [{ id: "n1", name: "חדוא 1", folder: "2026-2027/A/Calculus 1", year: "2026-2027", semester: "A" }],
    assignments: [1, 2, 3].map((n) => ({ id: "n1-" + n, courseId: "n1", folder: "Assignment " + n, empty: true, subs: [] })) };
  const got = NM.addLanding(st, { courseId: null, assignmentId: null, year: "2025-2026", semester: "B", picking: false, memory: null },
    { course: "2026-2027/A/Calculus 1", created: ["Assignment 2", "Assignment 3"], createdCourse: true, count: 3 });
  assert.deepStrictEqual([got.courseId, got.assignmentId, got.year, got.semester, got.picking], ["n1", "n1-2", "2026-2027", "A", false]);
  const same = { courseId: "q", assignmentId: "z" };
  assert.strictEqual(NM.addLanding(st, same, { course: "2026-2027/A/Other", created: [] }), same);   // not in the state yet: nothing moves
  assert.strictEqual(NM.addToast({ createdCourse: true, count: 3, created: ["Assignment 1", "Assignment 2", "Assignment 3"] }), "הקורס נפתח, עם 3 מטלות");
  assert.strictEqual(NM.addToast({ createdCourse: false, count: 6, created: ["Assignment 4", "Assignment 5"] }), "נוספו 2 מטלות");
});
test("a new course from the permissions page opens in the period being viewed", () => {
  const b = NM.accCourseBody({ name: " Calculus 1 ", title: " חדו\"א ", manager: "" }, { year: "2025-2026", semester: "B" });
  assert.strictEqual(b.year, "2025-2026"); assert.strictEqual(b.semester, "B");
  assert.deepStrictEqual(b, { name: "Calculus 1", title: "חדו\"א", year: "2025-2026", semester: "B" });
  assert.strictEqual("year" in NM.accCourseBody({ name: "C", title: "T", manager: "" }, null), false);   // no period known: as before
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
test("usageLine: empty without usage, else the cost, the runs and that it is an API equivalent", () => {
  assert.strictEqual(NM.usageLine(null), "");
  assert.strictEqual(NM.usageLine({ costUsd: 12.3, runs: 120, rubric: { runs: 8, costUsd: 3.55 } }), "עלות הבדיקה עד עכשיו: $12.3 · 120 ריצות · בניית מחוונים: $3.55 · שווה ערך ל-API, לא חיוב");
  assert.strictEqual(NM.usageLine({ costUsd: 0, runs: 0, rubric: { runs: 8, costUsd: 3.55 } }), "עלות בניית המחוונים עד עכשיו: $3.55 · שווה ערך ל-API, לא חיוב");   // a rubric was built, nothing graded
  assert.strictEqual(NM.usageLine({ costUsd: 12.3, runs: 120 }), "עלות הבדיקה עד עכשיו: $12.3 · 120 ריצות · שווה ערך ל-API, לא חיוב");
});
test("activity: newest first, at most the limit, every entry has an actor", () => {
  const a = { log: [{ at: "2026-12-01T10:00", kind: "pull", text: "p" }, { at: "2026-12-02T09:00", kind: "grade", text: "g", actor: "מתן" }, { at: "2026-11-30T09:00", kind: "return", text: "r" }] };
  assert.deepStrictEqual(NM.activity({ log: a.log.slice(0, 2) }, 1).map((x) => x.at), ["2026-12-02T09:00"]);
  assert.deepStrictEqual(NM.activity(a).map((x) => x.at), ["2026-12-02T09:00", "2026-12-01T10:00", "2026-11-30T09:00"]);
  assert.deepStrictEqual(NM.activity(a, 10)[1], { at: "2026-12-01T10:00", kind: "pull", text: "p", actor: "" });
  assert.deepStrictEqual(NM.activity({}, 5), []);
  assert.strictEqual(a.log[0].at, "2026-12-01T10:00");   // the state's own list is not reordered
});
test("the usage line, the chips and the activity panel are drawn by the screens", () => {
  for (const frag of ["NM.usageLine(", "NM.readyComments(", "NM.activity(", `lg: "activity"`, `data-act="chip"`, `data-act="activity-all"`]) assert.ok(NEW_APP.includes(frag), frag);
  assert.strictEqual(NM.ACT_THING["chip"], undefined);   // a chip only fills the form: not gated
});

// ---------- the statistics screen and the lecturers' report (H2, H3) ----------
// an entry as GET api/stats gives it (stats/compute.py): numbers only, one per assignment of every semester
const statEntry = (course, folder, over = {}) => ({
  key: `${course}/${folder}`, course, slot: Number(folder.replace(/\D/g, "")), folder, moodle_id: "99000001", title: `מטלה ${folder}`,
  max_grade: 100, computed_at: "2026-12-20T10:00:00", computed_by: "מתן",
  counts: { submitted: 30, graded: 24, pending: 6, approved: 10, needs_review: 3, failed: 1, review_kinds: { unreadable: 3 } },
  grade: { n: 24, mean: 71.5, median: 74, sd: 12.25, min: 30, max: 100, pass_pct: 83, full_marks: 2, out_of_range: 0,
    histogram: { bins: [{ from: 0, to: 20 }, { from: 20, to: 40 }, { from: 40, to: 60 }, { from: 60, to: 80 }, { from: 80, to: 100 }], counts: [0, 2, 3, 11, 8] } },
  per_question: [
    { key: "k/q1", index: 1, label: "1", points: 50, graded: 24, mean: 40, success_pct: 80, full_marks_pct: 50, zero_pct: 0, unsure: 0,
      mistakes: [{ text: "שכחו להוכיח", count: 5, pct: 21 }, { text: "טעות חישוב", count: 9, pct: 38, in_rubric: true, deduction: 2 }] },
    { key: "k/q2", index: 2, label: "2", points: 50, graded: 24, mean: 31, success_pct: 62, full_marks_pct: 20, zero_pct: 4, unsure: 2,
      mistakes: [{ text: "חסר נימוק", count: 9, pct: 38 }] },
  ],
  graders: { count: 1, by: [{ name: "מתן", graded: 24 }] }, ...over,
});
test("statsOf: by course id and folder: the same folder in two semesters is two entries, and the viewed one wins", () => {
  const a = statEntry("2026-2027/A/Linear Algebra", "Assignment 0"), b = statEntry("2026-2027/B/Linear Algebra", "Assignment 0", { title: "שנייה" });
  const c = statEntry("2026-2027/A/Linear Algebra", "Assignment 1");
  assert.strictEqual(NM.statsOf([a, b, c], { courseFolder: "2026-2027/B/Linear Algebra", folder: "Assignment 0" }), b);
  assert.strictEqual(NM.statsOf([a, b, c], { courseFolder: "2026-2027/A/Linear Algebra", folder: "Assignment 0" }), a);
  assert.strictEqual(NM.statsOf([a, b, c], { courseFolder: "2026-2027/A/Linear Algebra", folder: "Assignment 1" }), c);
  assert.strictEqual(NM.statsOf([a, b, c], { courseFolder: "2026-2027/C/Linear Algebra", folder: "Assignment 0" }), null);
  assert.strictEqual(NM.statsOf(null, { courseFolder: "x", folder: "y" }), null);
});
test("statsTiles: the six labels in order, and 'לבדיקה ידנית' warns when some wait", () => {
  const t = NM.statsTiles(statEntry("c", "Assignment 0"));
  assert.deepStrictEqual(t.map((x) => x.label), ["נבדקו", "ממוצע", "חציון", "עוברים", "לבדיקה ידנית", "אושרו"]);
  assert.deepStrictEqual(t.map((x) => x.value), ["24/30", "71.5", "74", "83%", "3", "10/24"]);
  assert.strictEqual(t[0].sub, "80% מההגשות");
  assert.strictEqual(t[1].sub, "מתוך 100");
  assert.strictEqual(t[2].sub, "סטיית תקן 12.25");
  assert.strictEqual(t[3].sub, "ציון 60 ומעלה");
  assert.strictEqual(t[4].sub, "1 נכשלו");
  assert.deepStrictEqual(t.map((x) => !!x.warn), [false, false, false, false, true, false]);
  const none = NM.statsTiles(statEntry("c", "Assignment 0", { counts: { submitted: 30, graded: 24, approved: 24, needs_review: 0, failed: 0 } }));
  assert.strictEqual(none[4].warn, false);
  assert.strictEqual(none[4].sub, "מקרים לאדם");
});
test("histBars: from, to, count; bins up to 60 out of 100 are low", () => {
  const b = NM.histBars(statEntry("c", "Assignment 0"));
  assert.deepStrictEqual(b, [
    { from: 0, to: 20, count: 0, low: true }, { from: 20, to: 40, count: 2, low: true }, { from: 40, to: 60, count: 3, low: true },
    { from: 60, to: 80, count: 11, low: false }, { from: 80, to: 100, count: 8, low: false }]);
  const sixty = NM.histBars(statEntry("c", "Assignment 0", { max_grade: 60 }));   // the line follows the assignment's maximum: 36, so 20-40 is not low
  assert.deepStrictEqual(sixty.map((x) => x.low), [true, false, false, false, false]);
});
test("topMistakes: by count, then question, at most n, with the question and the share", () => {
  const S = statEntry("c", "Assignment 0");
  assert.deepStrictEqual(NM.topMistakes(S, 15), [
    { text: "טעות חישוב", q: 1, count: 9, pct: 38 }, { text: "חסר נימוק", q: 2, count: 9, pct: 38 },
    { text: "שכחו להוכיח", q: 1, count: 5, pct: 21 }]);
  assert.deepStrictEqual(NM.topMistakes(S, 2).map((x) => x.text), ["טעות חישוב", "חסר נימוק"]);
  assert.deepStrictEqual(NM.topMistakes({ per_question: [] }, 15), []);
});
test("reports: report-open is gated by can:reports, with the reason, and is literal in the screens", () => {
  assert.deepStrictEqual(NM.MAY.reports, ["reports", "אין לך הרשאה להפיק דוח."]);
  assert.strictEqual(NM.ACT_THING["report-open"], "reports");
  const editor = { role: "editor", can: ["grade"] };
  assert.strictEqual(NM.actDenied(editor, "report-open"), "אין לך הרשאה להפיק דוח. אפשר לבקש אותה מהאדמין או ממנהל הקורס.");
  assert.strictEqual(NM.actDenied({ role: "editor", can: ["reports"] }, "report-open"), "");
  assert.strictEqual(NM.actDenied(null, "report-open"), "");
  assert.ok(NEW_APP.includes('data-act="report-open"'));
  assert.ok((NEW_APP.match(/reportBtn\(A\)/g) || []).length >= 2);   // the statistics screen and the home page
  assert.ok(NEW_APP.includes("window.ReportDialog.open(NA.reportCtx("));
  const html = require("fs").readFileSync(path.join(__dirname, "..", "..", "website", "new", "index.html"), "utf8");
  const at = (f) => html.indexOf(`<script src="${f}"></script>`);
  assert.ok(at("/plain-math.js") > 0 && at("/report.js") > at("/plain-math.js") && at("/new/app.js") > at("/report.js"));
});
test("the statistics screen: a route, a nav item for whoever sees stats, the usage line and the 'what happens here' text", () => {
  assert.ok(/VIEWS = \{[^}]*\bstats: statsView/.test(NEW_APP));
  assert.ok(NEW_APP.includes(`NM.sees(person(), "stats"`));
  // the help is in the page head, which every state of the screen starts with (loading, error, no permission, empty): exactly once
  const head = NEW_APP.slice(NEW_APP.indexOf("function statsView()"));
  const headCode = head.slice(0, head.indexOf("const head = `") + head.slice(head.indexOf("const head = `")).indexOf("`;") + 2);
  assert.ok(headCode.includes('lgBtn("stats")') && headCode.includes('lgBox("stats", true)'));
  assert.strictEqual((NEW_APP.match(/lg(?:Btn|Box)\("stats"|\blg: "stats"/g) || []).length, 2);   // the head's button and box, nowhere else
  assert.ok(!head.slice(headCode.length).split("function reportOpen")[0].replace(/return `\$\{head\}/g, "").includes("lgBtn"));   // every return starts with ${head}
  assert.strictEqual(((head.split("function reportOpen")[0]).match(/return `\$\{head\}/g) || []).length, 5);   // the five returns: no permission, loading or error, E.error, empty, data
  assert.ok(NEW_APP.includes("NM.statsTiles(") && NEW_APP.includes("NM.histBars(") && NEW_APP.includes("NM.topMistakes("));
  assert.ok(NEW_APP.includes("NA.stats()"));
  assert.ok(!/NM\.sees\(me, "stats"/.test(NEW_APP));
  assert.strictEqual(NM.sees({ role: "viewer", courses: ["Linear Algebra"], sees: ["progress"] }, "stats", "2026-2027/A/Linear Algebra"), false);
  assert.strictEqual(NM.sees({ role: "viewer", courses: ["Linear Algebra"], sees: ["progress", "stats"] }, "stats", "2026-2027/A/Linear Algebra"), true);
});

// ---------- the team's wording of the questions and solutions (B6, GET/POST api/reference) ----------
const REF_A = { rubric: [{ label: "דף קבוצות 11", points: 25 }, { label: "דף קבוצות 12", points: 25 }, { label: "דף וקטורים 3", points: 30 }] };
test("REF_FIELDS and REF_TITLES: the three fields of the report, with their Hebrew names", () => {
  assert.deepStrictEqual(NM.REF_FIELDS, ["question", "final", "solution"]);
  assert.deepStrictEqual(NM.REF_TITLES, { question: "השאלה", final: "התשובה הסופית", solution: "הפתרון" });
});
test("refRows: 'דף קבוצות 11' is matched to 'דף קבוצות  11' and an unmatched question has ref: null", () => {
  const got = { label: "דף קבוצות  11", question: "<p>הוכיחו</p>", final: [], solutions: [], edits: {} };
  const rows = NM.refRows(REF_A, [got, { label: "דף קבוצות 12", question: "x", final: [], solutions: [], edits: {} }]);
  assert.deepStrictEqual(rows.map((r) => r.label), ["דף קבוצות 11", "דף קבוצות 12", "דף וקטורים 3"]);   // one per rubric question, the rubric's order and spelling
  assert.strictEqual(rows[0].ref, got);
  assert.strictEqual(rows[1].ref.question, "x");
  assert.strictEqual(rows[2].ref, null);
  assert.deepStrictEqual(NM.refRows({ rubric: [] }, [got]), []);
  assert.deepStrictEqual(NM.refRows(null, null), []);
});
test("refField: the lecturer's wording as plain text, and the team's edit when there is one", () => {
  const ref = { question: "<p>הוכיחו ש-$A \\cap B$ &lt; 3</p>", final: ["$x=2$", "$y=3$"], solutions: ["<p>שלב א</p>", "<p>שלב ב</p>"], answer: "", outline: "",
    edits: { final: { text: "x = 5", by: "מתן", at: "2026-12-23T10:00:00" } } };
  const q = NM.refField(ref, "question");
  assert.strictEqual(q.lecturer, "הוכיחו ש-$A \\cap B$ < 3");
  assert.strictEqual(q.team, null);
  assert.strictEqual(q.text, q.lecturer);
  const f = NM.refField(ref, "final");
  assert.strictEqual(f.lecturer, "$x=2$\n$y=3$");
  assert.deepStrictEqual(f.team, { text: "x = 5", by: "מתן", at: "2026-12-23T10:00:00" });
  assert.strictEqual(f.text, "x = 5");   // what the textarea opens with
  assert.strictEqual(NM.refField(ref, "solution").lecturer, "שלב א\n\nשלב ב");
  assert.strictEqual(NM.refField({ question: "", final: [], solutions: [], answer: "<p>x=1</p>", outline: "$$a$$", edits: {} }, "final").lecturer, "x=1");   // a rubric without a sheet
  assert.strictEqual(NM.refField({ question: "", final: [], solutions: [], answer: "", outline: "$$a$$", edits: {} }, "solution").lecturer, "$$a$$");
  assert.strictEqual(NM.refField(null, "question").text, "");
});
test("the buttons of the wording are the key's: a person without can:rubric gets them disabled with the reason", () => {
  ["ref-edit", "ref-save", "ref-restore"].forEach((a) => {
    assert.strictEqual(NM.ACT_THING[a], "key", a);
    assert.strictEqual(NM.actDenied({ role: "grader", can: ["grade", "review"] }, a), `${NM.MAY.key[1]} ${"אפשר לבקש אותה מהאדמין או ממנהל הקורס."}`, a);
    assert.strictEqual(NM.actDenied({ role: "manager", can: ["rubric"] }, a), "", a);
    assert.strictEqual(NM.actDenied(null, a), "", a);
  });
});
test("the rubric page carries the wording panel: folded, with 'מה קורה כאן', the three buttons, and a restore that sends text ''", () => {
  assert.ok(NEW_APP.includes('lgBtn("reference")') && NEW_APP.includes('lgBox("reference")'));
  ["ref-edit", "ref-save", "ref-restore"].forEach((a) => assert.ok(NEW_APP.includes(`data-act="${a}"`) && NEW_APP.includes(`case "${a}"`), a));
  assert.ok(NEW_APP.includes("נוסח השאלות והפתרונות") && NEW_APP.includes("חזרה לנוסח המרצה"));
  const panelCode = NEW_APP.split("function refPanel")[1].split("\n  }\n")[0];
  assert.ok(panelCode.includes('class="panel ref-panel"') && panelCode.includes('${S.ref.open ? " open" : ""}'));   // a <details>, open only when the person opened it
  const restoreCase = NEW_APP.split('case "ref-restore":')[1].split("\n")[0];
  assert.ok(restoreCase.includes('refSave(A, btn.dataset.label, btn.dataset.field, "", true)'));   // the restore: an empty text
  const inputListener = NEW_APP.split('document.addEventListener("input"')[1].split("\n  });\n")[0];
  assert.ok(inputListener.includes("S.ref.edit[t.dataset.refDraft] = t.value"));   // typing in the textarea is kept (the "change" listener fires only when it is left)
  assert.ok(NEW_APP.includes("NA.saveReference(A, label, field, text)"));   // and refSave posts the text it is given as it is
  assert.ok(NEW_APP.includes("NA.reference("));
});
test("the wording panel's summary click: open is toggled from the state (not the DOM), the load starts, then the page is drawn, so a closed-then-reopened panel is never blank", () => {
  const h = NEW_APP.split('const rsm = t.closest("details[data-ref-open] > summary");')[1].split("\n    const lg = ")[0];
  const order = ["e.preventDefault()", "S.ref.open = !S.ref.open", "refLoad(A)", "render(); return;"].map((x) => h.indexOf(x));
  assert.ok(order.every((i) => i >= 0), "the handler lost a step: " + order);
  assert.deepStrictEqual(order, order.slice().sort((a, b) => a - b));   // preventDefault, toggle, load, render
  // refPanel draws its body from S.ref.open and from the loading state, which is what the redraw shows on the first open
  const panelCode = NEW_APP.split("function refPanel")[1].split("\n  }\n")[0];
  assert.ok(panelCode.includes("if (!R.open) body = \"\"") && panelCode.includes("טוען את הנוסח…") && panelCode.includes("refLoad(A)"));
});

// ---- Task 6b: edit courses (course-edit-design.md): a course in chosen years and semesters, assignments that only grow ----
const EOPTS = {
  years: ["2025-2026", "2026-2027"], nextYear: "2027-2028", maxAssignments: 15,
  semesters: [{ id: "A", title: "סמסטר א׳" }, { id: "B", title: "סמסטר ב׳" }, { id: "C", title: "סמסטר קיץ" }],
  courses: [
    { name: "Linear Algebra", title: "אלגברה לינארית", counts: { "2026-2027/A": 7, "2025-2026/A": 6 } },
    { name: "Discrete Mathematics", title: "מתמטיקה בדידה", counts: { "2026-2027/A": 2 } },
  ],
};
// /api/state holding a course's assignments by folder number
const stateOf = (period, name, nums) => ({ courses: [{ id: `${period}/${name}`, name, folder: `${period}/${name}` }],
  assignments: nums.map((n) => ({ courseId: `${period}/${name}`, folder: `Assignment ${n}` })) });
const eform = (o) => ({ ...NM.editInit(EOPTS, null), ...o });
test("editRows: every year that exists, then the next one marked new, once", () => {
  assert.deepStrictEqual(NM.editRows(EOPTS), [{ year: "2025-2026", isNew: false }, { year: "2026-2027", isNew: false }, { year: "2027-2028", isNew: true }]);
  assert.strictEqual(NM.editRows({ ...EOPTS, years: [...EOPTS.years, "2027-2028"] }).length, 3);
});
test("editInit: no course, or a course with the period shown ticked", () => {
  assert.deepStrictEqual(NM.editInit(EOPTS, { year: "2026-2027", semester: "A" }),
    { course: "", title: "", name: "", cells: {}, count: "", over: {}, start: null });
  assert.deepStrictEqual(NM.editInit(EOPTS, { year: "2026-2027", semester: "A" }, "Linear Algebra").cells, { "2026-2027/A": true });
  assert.strictEqual(NM.editInit(EOPTS, { year: "2026-2027", semester: "A" }, "Linear Algebra").course, "Linear Algebra");
});
test("editCheck: growing Linear Algebra in 2026-2027/A to 10 is one line and one body with count 10", () => {
  const f = eform({ course: "Linear Algebra", cells: { "2026-2027/A": true }, count: "10" });
  const st = stateOf("2026-2027/A", "Linear Algebra", [0, 1, 2, 3, 4, 5, 6]);
  const c = NM.editCheck(EOPTS, f, st);
  assert.strictEqual(c.ok, true);
  assert.deepStrictEqual(c.errs, []);
  assert.strictEqual(c.lines.length, 1);
  assert.strictEqual(c.lines[0].text, "2026-2027 · סמסטר א׳ — יתווספו Assignment 7–9");
  assert.deepStrictEqual(NM.editBodies(EOPTS, f, st), [{ year: "2026-2027", semester: "A", name: "Linear Algebra", title: "", count: 10 }]);
});
test("editCheck: a course numbered 1-7 (have 7) grown to 10 previews Assignment 8-10, as the server numbers from the highest + 1", () => {
  const f = eform({ course: "Linear Algebra", cells: { "2026-2027/A": true }, count: "10" });
  const c = NM.editCheck(EOPTS, f, stateOf("2026-2027/A", "Linear Algebra", [1, 2, 3, 4, 5, 6, 7]));
  assert.strictEqual(c.lines[0].text, "2026-2027 · סמסטר א׳ — יתווספו Assignment 8–10");
});
test("editCheck: a gap (0, 1, 5: have 3) grown by 2 previews Assignment 6-7; a single new one has no range", () => {
  const st = stateOf("2026-2027/A", "Linear Algebra", [0, 1, 5]);
  const o = { ...EOPTS, courses: [{ name: "Linear Algebra", title: "אלגברה לינארית", counts: { "2026-2027/A": 3 } }] };
  const f = { ...NM.editInit(o, null), course: "Linear Algebra", cells: { "2026-2027/A": true }, count: "5" };
  assert.strictEqual(NM.editCheck(o, f, st).lines[0].text, "2026-2027 · סמסטר א׳ — יתווספו Assignment 6–7");
  assert.strictEqual(NM.editCheck(o, { ...f, count: "4" }, st).lines[0].text, "2026-2027 · סמסטר א׳ — יתווספו Assignment 6");
});
test("editCheck: when the state does not hold the course in that period the label has no numbers", () => {
  const f = eform({ course: "Linear Algebra", cells: { "2026-2027/A": true }, count: "10" });
  assert.strictEqual(NM.editCheck(EOPTS, f).lines[0].text, "2026-2027 · סמסטר א׳ — יתווספו 3 מטלות");
  assert.strictEqual(NM.editCheck(EOPTS, f, stateOf("2026-2027/B", "Linear Algebra", [0])).lines[0].text, "2026-2027 · סמסטר א׳ — יתווספו 3 מטלות");
});
test("editCheck: a count that is not above what the course has in a ticked cell is refused with the exact text; 16 is refused", () => {
  const c7 = NM.editCheck(EOPTS, eform({ course: "Linear Algebra", cells: { "2026-2027/A": true }, count: "7" }));
  assert.strictEqual(c7.ok, false);
  assert.ok(c7.errs.some((e) => e.includes("אפשר רק להגדיל: שום דבר לא נמחק (יש 7)")), c7.errs.join("|"));
  const c16 = NM.editCheck(EOPTS, eform({ course: "Linear Algebra", cells: { "2026-2027/A": true }, count: "16" }));
  assert.strictEqual(c16.ok, false);
  assert.ok(c16.errs.some((e) => e.includes("1") && e.includes("15")), c16.errs.join("|"));
  assert.strictEqual(NM.editCheck(EOPTS, eform({ course: "Linear Algebra", cells: { "2026-2027/A": true }, count: "" })).ok, false);
});
test("editCheck: a new course in two cells, 6 from 1: two lines (the second with the new year) and two bodies; names and start are needed", () => {
  const f = eform({ course: "__new", name: " Calculus 1 ", title: " חדוא 1 ", cells: { "2026-2027/A": true, "2027-2028/A": true }, count: "6", start: "1" });
  const c = NM.editCheck(EOPTS, f);
  assert.strictEqual(c.ok, true, c.errs.join("|"));
  assert.strictEqual(c.lines.length, 2);
  assert.strictEqual(c.lines[0].text, "2026-2027 · סמסטר א׳ — קורס חדש, Assignment 1–6");
  assert.ok(c.lines[1].text.startsWith("2027-2028 · סמסטר א׳ — קורס חדש") && c.lines[1].text.includes("שנה חדשה") && c.lines[1].text.includes("Assignment 1–6"), c.lines[1].text);
  assert.deepStrictEqual(NM.editBodies(EOPTS, f), [
    { year: "2026-2027", semester: "A", name: "Calculus 1", title: "חדוא 1", count: 6, start: 1 },
    { year: "2027-2028", semester: "A", name: "Calculus 1", title: "חדוא 1", count: 6, start: 1 }]);
  assert.strictEqual(NM.editCheck(EOPTS, { ...f, name: "" }).ok, false);
  assert.strictEqual(NM.editCheck(EOPTS, { ...f, title: " " }).ok, false);
  assert.strictEqual(NM.editCheck(EOPTS, { ...f, start: null }).ok, false);
  assert.strictEqual(NM.editCheck(EOPTS, { ...f, cells: {} }).ok, false);
});
test("editCheck: an existing course ticked where it does not exist is a new course there, with its own names", () => {
  const f = eform({ course: "Discrete Mathematics", cells: { "2025-2026/A": true }, count: "3", start: "0" });
  const c = NM.editCheck(EOPTS, f);
  assert.strictEqual(c.ok, true, c.errs.join("|"));
  assert.ok(c.lines[0].text.includes("קורס חדש בתקופה") && c.lines[0].text.includes("Assignment 0–2"), c.lines[0].text);
  assert.strictEqual(NM.editCheck(EOPTS, { ...f, start: null }).ok, false);
  assert.deepStrictEqual(NM.editBodies(EOPTS, f), [{ year: "2025-2026", semester: "A", name: "Discrete Mathematics", title: "", count: 3, start: 0 }]);
});
test("editCheck/editBodies: a cell's own count overrides the common one in that cell only; mixed cells need start only for the new one", () => {
  const f = eform({ course: "Linear Algebra", cells: { "2026-2027/A": true, "2025-2026/A": true, "2026-2027/B": true }, count: "9", over: { "2025-2026/A": "8" }, start: "0" });
  const bodies = NM.editBodies(EOPTS, f);
  assert.deepStrictEqual(bodies.map((b) => [b.year, b.semester, b.count]), [["2025-2026", "A", 8], ["2026-2027", "A", 9], ["2026-2027", "B", 9]]);
  assert.deepStrictEqual(bodies.map((b) => "start" in b), [false, false, true]);
  assert.strictEqual(NM.editCheck(EOPTS, f).ok, true);
  assert.strictEqual(NM.editCheck(EOPTS, { ...f, over: { "2025-2026/A": "6" } }).ok, false);   // 6 = what it has there
});
test("editCheck/editBodies: a course folder with no assignment yet (0) needs the start and sends it", () => {
  const o = { ...EOPTS, courses: [{ name: "Discrete Mathematics", title: "מתמטיקה בדידה", counts: { "2026-2027/A": 0 } }] };
  const f = { ...NM.editInit(o, null, "Discrete Mathematics"), cells: { "2026-2027/A": true }, count: "2" };
  assert.strictEqual(NM.editCheck(o, f).ok, false);
  assert.strictEqual(NM.editCheck(o, { ...f, start: "0" }).ok, true);
  assert.deepStrictEqual(NM.editBodies(o, { ...f, start: "0" }), [{ year: "2026-2027", semester: "A", name: "Discrete Mathematics", title: "", count: 2, start: 0 }]);
});
test("editSummary: a cell that opened and a cell the server refused, each in its own line", () => {
  const s = NM.editSummary([
    { year: "2026-2027", semester: "A", res: { course: "2026-2027/A/Linear Algebra", created: ["Assignment 7", "Assignment 8", "Assignment 9"], count: 10 } },
    { year: "2027-2028", semester: "B", error: "בקורס כבר יש 12 מטלות. אפשר רק להגדיל את המספר." }]);
  assert.deepStrictEqual(s.done, ["2026-2027 · סמסטר א׳ — נפתחו 3 מטלות"]);
  assert.deepStrictEqual(s.failed, ["2027-2028 · סמסטר ב׳ — בקורס כבר יש 12 מטלות. אפשר רק להגדיל את המספר."]);
});
test("course editing is the admin's: the three acts are disabled with the reason for a viewer and an editor, open for the admin; written in app.js", () => {
  const app = require("fs").readFileSync(path.join(__dirname, "..", "..", "website", "new", "app.js"), "utf8");
  for (const a of ["courses-edit", "course-edit-open", "course-edit-go"]) {
    assert.strictEqual(NM.ACT_THING[a], "admin", a);
    assert.strictEqual(NM.actDenied(ME.admin, a), "", a);
    assert.strictEqual(NM.actDenied(null, a), "", a);
    for (const who of ["viewer", "grader", "manager"]) assert.ok(NM.actDenied(ME[who], a), who + " " + a);
    assert.strictEqual(NM.actDenied(ME.viewer, a), "רק אדמין פותח קורסים ומטלות.");
    assert.ok(app.includes(`data-act="${a}"`), a);
  }
  assert.ok(!app.includes('data-act="add-open"'), "the old button is replaced");
});


// ---------- "רק הערות, בלי ציון" and "Claude, מה הבנת?" (Task 6c) ----------
test("mode none: Moodle gets no grade, the form keeps it, save takes it, the samples say nothing", () => {
  const none = { moodle: { mode: "none", fixed: null, table: [] } };
  for (const g of [0, 50, 100]) assert.strictEqual(NM.moodleGrade(none, g, 100), null);
  assert.strictEqual(NM.moodleTry(none, "80"), null);
  assert.strictEqual(NM.moodleSamples(none), null);
  assert.ok(NM.CS_MODES.includes("none") && NM.CS_MODES.indexOf("none") === NM.CS_MODES.length - 1);
  const d = NM.csDraft(csRead(none));
  assert.strictEqual(d.moodle.mode, "none");
  assert.strictEqual(NM.csCheck(NM.csBody(d)), "");
});
test("feedbackOnly: mode none, for an assignment with no Moodle policy of its own", () => {
  const s = (mode) => ({ moodle: { mode } });
  assert.strictEqual(NM.feedbackOnly(s("none"), [], "Assignment 1"), true);
  assert.strictEqual(NM.feedbackOnly(s("none"), [{ folder: "Assignment 0", slot: 0 }], "Assignment 1"), true);
  assert.strictEqual(NM.feedbackOnly(s("none"), [{ folder: "Assignment 0", slot: 0 }], "Assignment 0"), false);
  assert.strictEqual(NM.feedbackOnly(s("none"), null, "Assignment 0"), true);
  for (const m of ["grade", "fixed", "share", "table", "x", undefined]) assert.strictEqual(NM.feedbackOnly(s(m), [], "Assignment 1"), false, m);
  assert.strictEqual(NM.feedbackOnly(null, [], "Assignment 1"), false);
  assert.strictEqual(NM.NO_GRADES_LINE, "הקורס מוגדר 'רק הערות': לא עולים ציונים למודל");
});
test("gradedBefore: the graded works of the course's assignments, without those with a policy of their own", () => {
  const asgs = [{ folder: "Assignment 0", subs: [sub("0001", "graded"), sub("0002", "returned")] },
    { folder: "Assignment 1", subs: [sub("0001", "graded"), sub("0002", "pulled")] }, { folder: "Assignment 2", empty: true, subs: [] }];
  assert.strictEqual(NM.gradedBefore(asgs, []), 3);
  assert.strictEqual(NM.gradedBefore(asgs, [{ folder: "Assignment 0" }]), 1);
  assert.strictEqual(NM.gradedBefore(asgs, null), 3);
  assert.strictEqual(NM.gradedBefore(null, null), 0);
});
const UND = { items: [
  { line: "בהגשה 3 לא להוריד על סדר השורות.", kind: "rule" },
  { line: "לא לתת ציון, רק הערות.", kind: "setting", setting: { key: "moodle.mode", value: "none", label: "מה הסטודנטים מקבלים", valueLabel: "רק הערות, בלי ציון" } },
  { line: "להחמיר.", kind: "setting", setting: { key: "level", value: "strict", label: "רמת הבדיקה", valueLabel: "מחמירה" } },
  { line: "טעות חישוב לא מורידה.", kind: "setting", setting: { key: "ignore.calc", value: true, label: "להתעלם מטעויות חישוב", valueLabel: "כן" } },
  { line: "מה עושים עם דף לא נכון?", kind: "question", note: "לא ברור אם הכוונה לכל המטלות או רק להגשה 3" },
] };
test("understandRows: one row per line, with the three kinds' words", () => {
  const r = NM.understandRows(UND);
  assert.deepStrictEqual(r.map((x) => [x.kind, x.label]), [["rule", "כלל לבדיקה"], ["setting", "הגדרה"], ["setting", "הגדרה"],
    ["setting", "הגדרה"], ["question", "לא ברור"]]);
  assert.strictEqual(r[0].line, "בהגשה 3 לא להוריד על סדר השורות.");
  assert.strictEqual(r[0].setting, null);
  assert.deepStrictEqual(r[1].setting, UND.items[1].setting);
  assert.strictEqual(r[1].text, "מה הסטודנטים מקבלים → רק הערות, בלי ציון");
  assert.strictEqual(r[3].text, "להתעלם מטעויות חישוב → כן");
  assert.strictEqual(r[4].note, "לא ברור אם הכוונה לכל המטלות או רק להגשה 3");
  assert.strictEqual(r[0].note, "");
});
test("understandRows: what the page can't use is unclear, never a setting; a bad answer is no rows", () => {
  const r = NM.understandRows({ items: [
    { line: "a", kind: "setting", setting: { key: "rubric.points", value: 5, label: "x", valueLabel: "y" } },
    { line: "b", kind: "setting", setting: { key: "level", value: "harsh", label: "x", valueLabel: "y" } },
    { line: "c", kind: "setting" }, { line: "d", kind: "weird" }, null, "x", { line: "  ", kind: "rule" }] });
  assert.deepStrictEqual(r.map((x) => [x.line, x.kind, x.setting]), [["a", "question", null], ["b", "question", null], ["c", "question", null], ["d", "question", null]]);
  assert.ok(r.every((x) => x.note));
  assert.deepStrictEqual(NM.understandRows(null), []);
  assert.deepStrictEqual(NM.understandRows({ items: "x" }), []);
});
test("applySetting: a copy with exactly that key set; settingIn says when the form already has it", () => {
  const d = NM.csDraft(csRead({ learned: [{ text: "כלל", at: "", by: "" }], free: { text: "טקסט" } }));
  const before = JSON.stringify(d);
  const rows = NM.understandRows(UND);
  const a = NM.applySetting(d, rows[1].setting);
  assert.strictEqual(JSON.stringify(d), before);  // the draft given is not changed
  assert.deepStrictEqual(a, { ...JSON.parse(before), moodle: { ...JSON.parse(before).moodle, mode: "none" } });
  assert.deepStrictEqual(NM.applySetting(d, rows[2].setting), { ...JSON.parse(before), level: "strict" });
  assert.deepStrictEqual(NM.applySetting(d, rows[3].setting), { ...JSON.parse(before), ignore: { calc: true, copy: false } });
  assert.deepStrictEqual(NM.applySetting(d, { key: "rubric.points", value: 5 }), JSON.parse(before));
  assert.deepStrictEqual(NM.applySetting(d, { key: "level", value: "harsh" }), JSON.parse(before));
  assert.strictEqual(NM.settingIn(d, rows[1].setting), false);
  assert.strictEqual(NM.settingIn(a, rows[1].setting), true);
  assert.strictEqual(NM.settingIn(d, { key: "level", value: "normal" }), true);
  assert.strictEqual(NM.csDirty(a, csRead({ learned: [{ text: "כלל", at: "", by: "" }], free: { text: "טקסט" } })), true);  // "שמור" still saves it
});
test("Claude reading the free text: its two buttons are the settings' (can:rubric), written in app.js", () => {
  const app = require("fs").readFileSync(path.join(__dirname, "..", "..", "website", "new", "app.js"), "utf8");
  for (const a of ["free-understand", "free-apply"]) {
    assert.strictEqual(NM.ACT_THING[a], "settings", a);
    assert.ok(app.includes(`data-act="${a}"`), a);
    assert.strictEqual(NM.actDenied(ME.viewer, a), NM.denied(ME.viewer, "settings"));
    assert.strictEqual(NM.actDenied(ME.gradeReview, a), NM.denied(ME.gradeReview, "settings"));
    assert.strictEqual(NM.actDenied(ME.manager, a), "");
  }
  assert.ok(app.includes("Claude, מה הבנת?") && app.includes("רק הערות, בלי ציון") && app.includes("להחיל"));
});

// ---------- #details (Task 13): the view as GET api/new/details answers for the made-up Assignment 2 (no rubric) ----------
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
test("shortLabels: the sheet's name is left out only when every section is of the same sheet", () => {
  assert.deepStrictEqual(NM.shortLabels(["דף וקטורים 8א", "דף וקטורים 8ב", "דף וקטורים 16"]), ["8א", "8ב", "16"]);
  assert.deepStrictEqual(NM.shortLabels(["קבוצות 11", "מרוכבים 6א"]), ["קבוצות 11", "מרוכבים 6א"]);
  assert.deepStrictEqual(NM.shortLabels(["8א", "דף 9"]), ["8א", "דף 9"]);
  assert.deepStrictEqual([NM.shortLabels(["8א"]), NM.shortLabels([]), NM.shortLabels(undefined)], [["8א"], [], []]);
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
test("the material permission and its buttons are the rubric action's", () => {
  assert.deepStrictEqual(NM.MAY.material, ["rubric", "אין לך הרשאה לשנות את פרטי המטלה או את החומרים שלה."]);
  const viewer = { role: "viewer", can: ["review"] };
  for (const act of ["details-save", "material-sheet", "material-solution"]) assert.ok(NM.actDenied(viewer, act), act);
  assert.strictEqual(NM.actDenied({ role: "editor", can: ["rubric"] }, "details-save"), "");
});
// source-level pin (a UI test is not practical in Node): no stale acknowledgement may survive a change of the questions or points
test("#details: every path that drops the prompt goes through detDrop, which also clears sumTick and ack; the sheet list shows the file", () => {
  const app = require("fs").readFileSync(path.join(__dirname, "..", "..", "website", "new", "app.js"), "utf8");
  const helper = app.match(/function detDrop\(\) \{([^}]*)\}/);
  assert.ok(helper, "detDrop exists");
  for (const f of ["prompt = null", "ack = null", "sumTick = false"]) assert.ok(helper[1].includes(f), f);
  const rest = app.replace(helper[0], "");
  assert.strictEqual(/\.prompt = null/.test(rest), false, "a path sets prompt = null by itself");
  for (const act of ["details-add-q", "details-del-q", "details-reset", "details-ack-no"]) {
    const line = rest.split("\n").find((l) => l.includes(`case "${act}"`));
    assert.ok(line && line.includes("detDrop()"), act);
  }
  assert.ok(app.includes("${esc(s.file)}"), "the sheet's file name is listed");
});

// ---------- the grading skill and "behind" (Plan B, Task 13, item 20) ----------
test("skillLine: published and up to date, behind with the files, none yet, and an unreadable package", () => {
  assert.strictEqual(NM.skillLine({ names: ["grade-linear-1"], published: true, behind: {}, canPublish: true }), "סקיל הבדיקה grade-linear-1 פורסם ומעודכן");
  assert.strictEqual(NM.skillLine({ names: ["grade-linear-1"], published: true, behind: { "grade-linear-1": ["פדגוגי/Rubric.md", "Course settings.json"] }, canPublish: true }),
    "הסקיל מאחור: פדגוגי/Rubric.md, הגדרות הקורס");
  assert.ok(NM.skillLine({ names: [], published: false, behind: {}, canPublish: true }).startsWith("עוד אין סקיל"));
  assert.ok(NM.skillLine({ names: [], published: false, behind: {}, canPublish: false }).includes("מחוון שנמסר"));
  assert.strictEqual(NM.skillLine({ names: [], behind: {}, error: "boom" }), "הסקיל לא נקרא: boom");
  assert.strictEqual(NM.skillLine(null), "");
});
test("skillLine: two packages of one assignment list each changed file once", () => {
  const s = { names: ["a", "b"], published: true, behind: { a: ["x.md"], b: ["x.md", "y.md"] } };
  assert.strictEqual(NM.skillLine(s), "הסקיל מאחור: x.md, y.md");
});
test("publishNote: a first publish says it writes the standard options, a published one says it keeps its rules", () => {
  assert.ok(NM.publishNote({ published: false }).includes("אפשרויות הבדיקה הרגילות") && NM.publishNote(undefined).includes("אפשרויות הבדיקה הרגילות"));
  assert.ok(NM.publishNote({ published: false }).includes("הערות שלמות במקומן"));
  assert.ok(NM.publishNote({ published: true }).includes("בלי לשנות אותם") && !NM.publishNote({ published: true }).includes("אפשרויות הבדיקה הרגילות"));
});
test("skillFailure: a failed publish after an approval is the approval's result; a failed rebuild is the job's error; nothing while it runs", () => {
  assert.strictEqual(NM.skillFailure({ job: { kind: "approve", running: false, error: "", result: { skill: { error: "x" } } } }), "x");
  assert.strictEqual(NM.skillFailure({ job: { kind: "approve", running: false, error: "", result: { skill: { skill: "g", version: 1 } } } }), "");
  assert.strictEqual(NM.skillFailure({ job: { kind: "publish", running: false, error: "no points", result: null } }), "no points");
  assert.strictEqual(NM.skillFailure({ job: { kind: "publish", running: true, error: "" } }), "");
  assert.strictEqual(NM.skillFailure({ job: { kind: "approve", running: false, error: "refused", result: null } }), "");   // the approval's own error is shown by the approve line
  assert.strictEqual(NM.skillFailure({}), "");
});
test("rubricPhase: a rebuild of the skill shows as the publishing phase", () => {
  assert.strictEqual(NM.rubricPhase({ job: { running: true, kind: "publish" }, file: { md: "x", approved: true } }), "publishing");
});
test("skillsBehindLine: one assignment or several", () => {
  assert.ok(NM.skillsBehindLine([{}]).includes("מטלה אחת") && NM.skillsBehindLine([{}, {}, {}]).includes("3 מטלות"));
});
test("proposalLine: where a proposal came from, from counts and names only; the direction, and the course decision", () => {
  const edits = { kind: "edits", count: 3, label: "דף קבוצות 11", direction: "down", from: "Assignment 0" };
  assert.strictEqual(NM.proposalLine(edits), "בשאלה דף קבוצות 11 (הגשה 0) הניקוד הורד בבדיקה ב-3 עבודות");
  assert.ok(NM.proposalLine({ ...edits, direction: "up", count: 5 }).includes("הועלה בבדיקה ב-5 עבודות"));
  assert.strictEqual(NM.proposalLine({ kind: "dilemma", from: "Assignment 1", label: "דף וקטורים 3" }), "בשאלה דף וקטורים 3 (הגשה 1) הוכרע לכל הקורס");
  assert.strictEqual(NM.proposalLine({ kind: "dilemma", from: "Assignment 1" }), "בהגשה 1 הוכרע לכל הקורס");
  assert.ok(!/\d{4}/.test(NM.proposalLine(edits)), "no work number");
});
test("learnedMay: the admin, a manager of THIS course, and everyone when there is no permissions list; nobody else", () => {
  const f = "2026-2027/A/Linear Algebra";
  assert.strictEqual(NM.learnedMay(null, f), true);                                                    // no list on this system
  assert.strictEqual(NM.learnedMay({ role: "admin", courses: null, manages: true }, f), true);
  assert.strictEqual(NM.learnedMay({ role: "manager", courses: ["Linear Algebra"], manages: true }, f), true);
  assert.strictEqual(NM.learnedMay({ role: "manager", courses: ["Linear Algebra"], manages: true }, "2025-2026/B/Linear Algebra"), true);   // every semester
  assert.strictEqual(NM.learnedMay({ role: "manager", courses: ["Discrete Mathematics"], manages: true }, f), false);
  assert.strictEqual(NM.learnedMay({ role: "manager", courses: null, manages: true }, f), true);       // a manager of every course
  assert.strictEqual(NM.learnedMay({ role: "editor", courses: ["Linear Algebra"], manages: false, can: ["rubric"] }, f), false);
  assert.strictEqual(NM.learnedMay({ role: "viewer", courses: ["Linear Algebra"] }, f), false);
  assert.strictEqual(NM.WAITING_FOR_MANAGER, "מחכה למנהל הקורס");
});
test("the course settings page: a panel of proposals, with the manager's two buttons and everyone else's waiting line, saved through the server's accept", () => {
  assert.ok(NEW_APP.includes("${csProposalsHTML()}") && NEW_APP.indexOf("${csProposalsHTML()}") < NEW_APP.indexOf("${csLearnedHTML(E)}"), "above the rules");
  const html = NEW_APP.slice(NEW_APP.indexOf("function csProposalsHTML"), NEW_APP.indexOf("function lrnLoad"));
  for (const t of ["הצעות לכללים", "להוסיף לכללים", "לא עכשיו", "NM.WAITING_FOR_MANAGER", "NM.proposalLine(p)", "NM.learnedMay(person(), folder)", "data-lp-text", 'lg: "csProposals"']) assert.ok(html.includes(t), t);
  const manager = html.slice(html.indexOf("const act = may"), html.indexOf("NM.WAITING_FOR_MANAGER"));
  assert.ok(manager.includes('data-act="lp-accept"') && manager.includes('data-act="lp-dismiss"'), "the buttons are the manager's branch only");
  assert.ok(!html.slice(html.indexOf("NM.WAITING_FOR_MANAGER")).includes('data-act="lp-accept"'), "the waiting line has none");
  assert.ok(NEW_APP.includes("csProposals: [\"הצעות לכללים\""), "its מה קורה כאן");
  const act = NEW_APP.slice(NEW_APP.indexOf("async function lrnAct"), NEW_APP.indexOf("// \"במילים שלי\": the text"));
  assert.ok(act.includes("NA.learnedAct(folder, id, accept ? \"accept\" : \"dismiss\", text)"), "the server decides");
  assert.ok(act.indexOf("csDirtyOf(E)") > -1 && act.indexOf("csDirtyOf(E)") < act.indexOf("NA.learnedAct"), "never over a form with unsaved changes");
  assert.ok(act.includes("r.skillsBehind") && act.includes("csFresh(r.settings)"), "the rules list and the skills-behind line follow an accept");
  assert.ok(NEW_APP.includes('case "lp-accept": case "lp-dismiss":') && NEW_APP.slice(NEW_APP.indexOf('document.addEventListener("input"')).slice(0, 700).includes("t.dataset.lpText") && NEW_APP.includes("p.question ?"));
  const view = NEW_APP.slice(NEW_APP.indexOf("function courseSettingsView()"), NEW_APP.indexOf("function csRefresh"));
  assert.ok(view.includes("if (!S.lrn[folder]) lrnLoad(folder);"), "the proposals are loaded by the view too, not only with a fresh form");
});
test("publishLabel and publishAsk: a first build is 'פרסום הסקיל' with a yes about the standard options; a rebuild asks nothing", () => {
  assert.strictEqual(NM.publishLabel({ published: false }), "פרסום הסקיל");
  assert.strictEqual(NM.publishLabel({ published: true }), "לבנות שוב");
  assert.ok(NM.publishAsk({ published: false }).includes("אפשרויות הבדיקה הרגילות") && NM.publishAsk(undefined).includes("אפשרויות הבדיקה הרגילות"));
  assert.strictEqual(NM.publishAsk({ published: true }), "");
});
test("the rubric screen: the approved phase builds (with the first-publish note and a yes), the delivered phase only says it updates at approval", () => {
  const app = require("fs").readFileSync(path.join(__dirname, "..", "..", "website", "new", "app.js"), "utf8");
  assert.ok(app.includes("${rbSkillHTML(r, true)}") && app.includes("${rbSkillHTML(r, false)}"), "approved builds, delivered does not");
  const fn = app.slice(app.indexOf("function rbSkillHTML(r, approved)"), app.indexOf("const rbPublish"));
  assert.ok(fn.includes("approved\n      ? `<button") || fn.includes("const button = approved"), "the button only in the approved phase");
  assert.ok(fn.includes("approved && !s.published") && fn.includes("NM.publishNote(s)"), "a first publish shows the note in the approved phase");
  assert.ok(fn.includes("NM.SKILL_AT_APPROVAL") && fn.includes("NM.publishLabel(s)"));
  assert.ok(app.includes("NM.publishAsk(") && app.includes("if (ask && !confirm(ask)) return;"), "a yes before a first publish");
  assert.ok(app.includes('data-act="rb-publish"') && app.includes('case "rb-publish": rbPublish()') && app.includes("NA.publish(A)"));
  assert.ok(app.includes("NM.publishNote(r.skill)") && app.includes("data-skill-rubric") && app.includes("NM.skillsBehindLine(E.skillsBehind)"));
});

// ---------- the rubric screen's state (Plan B, Task 4) ----------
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
test("buildDefaultY: none below 5, 30 at most, and 11 works stay for the new grader and the samples", () => {
  assert.deepStrictEqual([NM.buildDefaultY(3), NM.buildDefaultY(40), NM.buildDefaultY(200)], [0, 29, 30]);
  assert.deepStrictEqual([NM.buildDefaultY(0), NM.buildDefaultY(4), NM.buildDefaultY(5), NM.buildDefaultY(49), NM.buildDefaultY(50)], [0, 0, 5, 30, 30]);
  assert.deepStrictEqual([NM.buildDefaultY(12), NM.buildDefaultY(20)], [5, 9]);
  assert.strictEqual(NM.buildLeftLine(30, 200), "");
  assert.strictEqual(NM.buildLeftLine(9, 20), "");
  assert.ok(NM.buildLeftLine(20, 20).includes("לא ירוץ") && NM.buildLeftLine(18, 20).includes("נשארות 2 עבודות") && NM.buildLeftLine(19, 20).includes("נשארת עבודה אחת"));
  assert.strictEqual(NM.samplesSeenLine({ next: ["0001", "0002"], seen: [] }), "");
  assert.ok(NM.samplesSeenLine({ next: ["0001", "0002"], seen: ["0001", "0002"] }).startsWith("כולן שימשו גם לבנייה"));
  assert.ok(NM.samplesSeenLine({ next: ["0001", "0002"], seen: ["0002"] }).startsWith("אחת מהן שימשה גם לבנייה"));
  assert.strictEqual(NM.buildDefaultY(undefined), 0);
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
test("texLine: missing, not checked yet, ready, not ready, installing, checking", () => {
  assert.strictEqual(NM.texLine({ found: false }), "חסר MiKTeX במחשב הזה: התקנה של בערך ג'יגה אחד, 5 עד 15 דקות");
  assert.strictEqual(NM.texLine({ found: true, checked: true, ok: true }), "MiKTeX מוכן");
  assert.strictEqual(NM.texLine({ found: true, checked: false, ok: false }), "MiKTeX נמצא ועוד לא נבדק: כדאי ללחוץ על בדיקה");
  assert.strictEqual(NM.texLine({ found: true, checked: true, ok: false, message: "בניית PDF לא הצליחה: x" }), "MiKTeX לא מוכן: בניית PDF לא הצליחה: x");
  assert.strictEqual(NM.texLine({ found: true, checked: true, ok: false }), "MiKTeX לא מוכן");
  assert.strictEqual(NM.texLine({ found: false, install: { running: true, message: "מתקינים MiKTeX" } }), "מתקינים MiKTeX");
  assert.strictEqual(NM.texLine({ found: false, install: { running: true } }), "מתקינים MiKTeX…");
  assert.strictEqual(NM.texLine({ found: true, check: { running: true } }), "בודקים שה-PDF נבנה…");
  assert.strictEqual(NM.texLine({ found: false, install: { running: false, error: "ההתקנה נכשלה: x" } }), "ההתקנה נכשלה: x");
  assert.strictEqual(NM.texLine(null), "");
});
test("the tex panel shows in the start and approve phases, with its two buttons, a yes dialog before the install and a poll while a job runs", () => {
  assert.ok(NEW_APP.includes('const TEX_PHASES = ["start", "approve"]'));
  assert.ok(NEW_APP.includes('TEX_PHASES.includes(phase) ? rbTexHTML(r)'));
  ["tex-check", "tex-install"].forEach((a) => assert.ok(NEW_APP.includes(`data-act="${a}"`) && NEW_APP.includes(`case "${a}"`), a));
  assert.ok(NEW_APP.includes('kind === "install" && !confirm(NM.TEX_INSTALL_ASK)'));      // the install asks first
  assert.ok(NEW_APP.includes("NM.texBusy(S.rb.data.tex)"));                                // and the page reads again while a job runs
  assert.ok(NEW_APP.includes("NA.texInstall()") && NEW_APP.includes("NA.texCheck()"));
  assert.ok(NEW_APP.split("function rbTexHTML")[1].split("\n  }\n")[0].includes("NM.texLine(t)"));
});
test("texBusy and the install question", () => {
  assert.strictEqual(NM.texBusy({ install: { running: true } }), true);
  assert.strictEqual(NM.texBusy({ check: { running: true } }), true);
  assert.strictEqual(NM.texBusy({ install: { running: false }, check: null }), false);
  assert.strictEqual(NM.texBusy(null), false);
  for (const part of ["ג'יגה אחד", "5 עד 15 דקות", "Python 3.12", "pymupdf", "pillow"]) assert.ok(NM.TEX_INSTALL_ASK.includes(part), part);
});

// ---------- the table editor, reopening and approve (Plan B, Task 6) ----------
const tbl = () => ({ course: "x", max_grade: 100, questions: [
  { n: "קבוצות 11", points: 50, sections: [{ letter: "א", points: 50, count: 1, steps: [{ desc: "a", points: 30 }, { desc: "b", points: 20 }],
    errors: [{ desc: "e", type: "חישוב", regular: "5", strict: "6" }] }] },
  { n: "מרוכבים 6", points: 50, sections: [{ letter: "א, ב", points: 25, count: 2, steps: [{ desc: "a", points: 20 }, { desc: "b", points: 5 }], errors: [] }] }] });
test("strictOf: the regular deduction + 1, at most the section", () => {
  assert.strictEqual(NM.strictOf(2, 5), 3);
  assert.strictEqual(NM.strictOf(5, 5), 5);
  assert.strictEqual(NM.strictOf("4", 5), 5);
  assert.strictEqual(NM.strictOf(0, 5), 1);
  assert.strictEqual(NM.strictOf("עד 3", 5), null);       // a range is not made up here: the file's own strict stays
});
test("tableTotals: a question's total (sections × count) against what grading uses now", () => {
  const rows = NM.tableTotals(tbl(), { "קבוצות 11": 50, "דף מרוכבים 6": 50 });
  assert.deepStrictEqual(rows, [{ label: "קבוצות 11", total: 50, expected: 50, ok: true },
                                { label: "דף מרוכבים 6", total: 50, expected: 50, ok: true }]);
  assert.strictEqual(NM.tableTotals(tbl(), { "קבוצות 11": 50 })[0].ok, true);
  const moved = NM.tableTotals(NM.withPoints({ ...tbl(), questions: [{ ...tbl().questions[0], sections: [{ ...tbl().questions[0].sections[0], steps: [{ desc: "a", points: 25 }, { desc: "b", points: 20 }] }] }, tbl().questions[1]] }), { "קבוצות 11": 50 });
  assert.deepStrictEqual(moved[0], { label: "קבוצות 11", total: 45, expected: 50, ok: false });   // a difference shows; it is not a block
  assert.deepStrictEqual(NM.tableTotals(tbl(), {})[0], { label: "קבוצות 11", total: 50, expected: null, ok: true });
  assert.deepStrictEqual(NM.tableTotals(null, {}), []);
});
test("tableTotals: section-level labels are compared one by one, with the labels the server says a question sets", () => {
  const sec = (letter, points) => ({ letter, points, steps: [{ desc: "a", points }] });
  const r = { questions: [{ n: "9", sections: [sec("א", 6), sec("ב", 8), sec("ג", 6)] }, { n: "10", sections: [{ ...sec("א, ב", 5), count: 2 }] }] };
  const matches = [[{ label: "9א", letter: "א" }, { label: "9ב", letter: "ב" }, { label: "9ג", letter: "ג" }],
                   [{ label: "10א", letter: "א" }, { label: "10ב", letter: "ב" }]];
  const rows = NM.tableTotals(r, { "9א": 6, "9ב": 7, "9ג": 7, "10א": 5, "10ב": 5 }, matches);
  assert.deepStrictEqual(rows[0].parts.map((x) => [x.label, x.total, x.expected, x.ok]), [["9א", 6, 6, true], ["9ב", 8, 7, false], ["9ג", 6, 7, false]]);
  assert.deepStrictEqual([rows[0].label, rows[0].total, rows[0].expected, rows[0].ok], ["9", 20, 20, false]);   // the total alone would hide it
  assert.deepStrictEqual(rows[1].parts.map((x) => [x.label, x.total, x.ok]), [["10א", 5, true], ["10ב", 5, true]]);   // two letters share the section's points × count
  assert.strictEqual(rows[1].ok, true);
  assert.deepStrictEqual(NM.tableTotals(r, { "9א": 6 }, matches)[0].expected, null);                     // a label with no points now: nothing to compare
  assert.deepStrictEqual(NM.tableTotals(tbl(), { "קבוצות 11": 50 }, [[{ label: "קבוצות 11", letter: "" }], []])[0], { label: "קבוצות 11", total: 50, expected: 50, ok: true });   // question-level: as before
});
test("tableTotals: labels without the sheet's name (\"8א\", \"16\" of n \"וקטורים 8\", \"וקטורים 16\") are compared by what the server says", () => {
  const sec = (letter, points) => ({ letter, points, steps: [{ desc: "a", points }] });
  const r = { questions: [{ n: "וקטורים 8", sections: [sec("א", 6), sec("ב", 9)] }, { n: "וקטורים 16", sections: [sec("א", 4), sec("ב", 4)] }] };
  const matches = [[{ label: "8א", letter: "א" }, { label: "8ב", letter: "ב" }], [{ label: "16", letter: "" }]];   // as GET api/new/rubric/table sends them
  const points = { "8א": 7, "8ב": 8, "16": 8 };
  const rows = NM.tableTotals(r, points, matches);
  assert.deepStrictEqual(rows[0].parts.map((x) => [x.label, x.total, x.expected, x.ok]), [["8א", 6, 7, false], ["8ב", 9, 8, false]]);
  assert.deepStrictEqual([rows[0].label, rows[0].total, rows[0].expected, rows[0].ok], ["וקטורים 8", 15, 15, false]);   // the total alone would hide both
  assert.deepStrictEqual(rows[1], { label: "16", total: 8, expected: 8, ok: true });                     // question level: the label the server named
  assert.deepStrictEqual(NM.tableTotals(r, { ...points, "16": 10 }, matches)[1], { label: "16", total: 8, expected: 10, ok: false });
  assert.deepStrictEqual(NM.tableTotals(r, points)[1], { label: "וקטורים 16", total: 8, expected: null, ok: true });   // no word from the server: no guess finds "16"
  // the section is the server's letter, never a cut of the label: a label that does not end with its letter still finds it
  assert.deepStrictEqual(NM.tableTotals(r, { "Q8-1": 7 }, [[{ label: "Q8-1", letter: "א" }], []])[0].parts, [{ label: "Q8-1", total: 6, expected: 7, ok: false }]);
});
test("tableWarnings: the server's coverage lines (Ruling L1c) and the last save's warnings, each once", () => {
  const cover = ["סעיף ד של וקטורים 11 במחוון ואין לו שאלה בפרטי המטלה", "12א בפרטי המטלה ואין לו סעיף במחוון"];
  assert.deepStrictEqual(NM.tableWarnings({ coverage: cover }, null), cover);                             // before any save
  assert.deepStrictEqual(NM.tableWarnings({ coverage: cover }, { error: "", warnings: ["8א: 6 בטבלה, 7 בפרטי המטלה", cover[1]] }),
    [...cover, "8א: 6 בטבלה, 7 בפרטי המטלה"]);
  assert.deepStrictEqual(NM.tableWarnings({}, undefined), []);
  assert.deepStrictEqual(NM.tableWarnings(null, { warnings: ["x"] }), ["x"]);
  assert.ok(NEW_APP.includes("NM.tableWarnings(T.data, T.msg)"));                                         // the approve screen shows them
});
test("withPoints follows the steps: section = sum of steps, question = sum of sections × count (a copy)", () => {
  const r = tbl();
  r.questions[0].sections[0].steps[0].points = 25;
  const out = NM.withPoints(r);
  assert.strictEqual(out.questions[0].sections[0].points, 45);
  assert.strictEqual(out.questions[0].points, 45);
  assert.strictEqual(out.questions[1].points, 50);            // 25 × 2
  assert.strictEqual(r.questions[0].points, 50);               // the argument is untouched
});
test("setRegular writes regular and its strict", () => {
  assert.deepStrictEqual(NM.setRegular({ desc: "e", type: "חישוב", regular: "5", strict: "6" }, "3", 20), { desc: "e", type: "חישוב", regular: "3", strict: "4" });
  assert.deepStrictEqual(NM.setRegular({ desc: "e", type: "חישוב", regular: "5", strict: "6" }, "20", 20), { desc: "e", type: "חישוב", regular: "20", strict: "20" });
  assert.deepStrictEqual(NM.setRegular({ desc: "e", regular: "5", strict: "6" }, "2-3", 20), { desc: "e", regular: "2-3", strict: "6" });
  assert.deepStrictEqual(NM.ERROR_TYPES, ["הבנה", "חוסר", "חישוב", "סימון", "נימוק חסר"]);
});
test("approveGates: not rendered blocks; open dilemmas and no sample works only warn", () => {
  const ok = { draft: { rendered: true }, dilemmas: { open: 0 }, samples: { count: 5 } };
  assert.deepStrictEqual(NM.approveGates(ok), []);
  assert.deepStrictEqual(NM.approveGates({ draft: { rendered: false }, dilemmas: { open: 0 }, samples: { count: 5 } }).map((g) => g.blocking), [true]);
  const warn = NM.approveGates({ draft: { rendered: true }, dilemmas: { open: 2 }, samples: { count: 0 } });
  assert.deepStrictEqual(warn.map((g) => g.blocking), [false, false]);
  assert.ok(warn[0].text.includes("2") && warn[0].text.includes("דילמות"));
  assert.ok(warn[1].text.includes("עבודות לדוגמה"));
  assert.strictEqual(NM.approveGates({ draft: { rendered: true } }).length, 1);              // the state of the later tasks is not there yet: only the samples line
  assert.strictEqual(NM.approveGates({ draft: { rendered: true }, table: { problems: ["x"] } }).filter((g) => g.blocking).length, 1);
  assert.strictEqual(NM.approveGates(null).length >= 1, true);
});
test("pointsAsk names the count of works, and a draft that is an orphan decides nothing", () => {
  const text = NM.pointsAsk({ count: 3, now: { "קבוצות 11": 50 }, new: { "קבוצות 11": 45 } });
  assert.ok(text.includes("3") && text.includes("קבוצות 11") && text.includes("50") && text.includes("45"));
  assert.strictEqual(NM.rubricPhase({ draft: { orphan: true }, file: { md: "rendered", approved: true } }), "approved");
  assert.strictEqual(NM.rubricPhase({ draft: { orphan: true }, file: {} }), "start");
  assert.strictEqual(NM.rubricPhase({ draft: { error: "x" }, file: { md: "rendered", approved: false } }), "delivered");
});
test("the approve screen wires the table, the gates, the points dialog and the discard", () => {
  assert.ok(NEW_APP.includes("NA.saveTable(") && NEW_APP.includes("NA.approve(") && NEW_APP.includes("NA.openDraft(") && NEW_APP.includes("NA.discard("));
  assert.ok(NEW_APP.includes("NM.approveGates(") && NEW_APP.includes("NM.pointsAsk(") && NEW_APP.includes("NM.tableTotals("));
  assert.ok(NEW_APP.includes("אישור המחוון ובניית סקיל הבדיקה") && NEW_APP.includes("זריקת הטיוטה") && NEW_APP.includes("פתיחה לעריכה") && NEW_APP.includes("אישור כמו שהוא"));
  assert.ok(NEW_APP.includes("pc.count") && NEW_APP.includes("e.data.pointsChange"));                       // a 409 with the count is sent again with it
  assert.ok(require("fs").readFileSync(path.join(__dirname, "..", "..", "website", "new", "api.js"), "utf8").includes("confirmPoints"));
});

test("dilemmaCounts, the labels and what a card's answer is", () => {
  assert.deepStrictEqual(NM.dilemmaCounts([{ decision: null }, { decision: { text: "x" } }, {}, null]), { open: 3, decided: 1 });
  assert.deepStrictEqual(NM.dilemmaCounts(undefined), { open: 0, decided: 0 });
  assert.strictEqual(NM.scopeLabel("course"), "הצעה לכל הקורס");
  assert.strictEqual(NM.scopeLabel("section"), "בסעיף");
  assert.strictEqual(NM.scopeLabel("assignment"), "בכל המטלה");
  assert.strictEqual(NM.scopeLabel("x"), "");
  for (const s of ["new-grader", "lint", "import", "calibration", "sample", "manual"]) assert.ok(NM.sourceLabel(s), s);
  assert.strictEqual(NM.sourceLabel("zzz"), "");
  const sec = { section: { q: "קבוצות 11", letter: "א" }, options: ["כן", "לא"] }, free = { section: null, options: [] };
  assert.deepStrictEqual(NM.dilemmaDecision({ pick: "1" }, sec), { text: "לא", scope: "section" });
  assert.deepStrictEqual(NM.dilemmaDecision({ pick: "0", course: true }, sec), { text: "כן", scope: "course" });
  assert.deepStrictEqual(NM.dilemmaDecision({ pick: "other", other: "  אחרת  " }, free), { text: "אחרת", scope: "assignment" });
  assert.strictEqual(NM.dilemmaDecision({ pick: "other", other: "   " }, free), null);      // nothing written
  assert.strictEqual(NM.dilemmaDecision({}, sec), null);                                       // nothing picked
  assert.strictEqual(NM.dilemmaDecision({ pick: "5" }, sec), null);                            // an option that is not there
  assert.strictEqual(NM.dilemmaDecision(null, null), null);
});
test("the dilemmas screen wires the cards, the decisions, my own dilemma and the two foot buttons", () => {
  for (const f of ["NA.dilemmas(", "NA.decideDilemma(", "NA.addDilemma(", "NA.removeDilemma(", "NM.dilemmaDecision(", "NM.dilemmaCounts(", "NM.scopeLabel(", "NM.sourceLabel("]) assert.ok(NEW_APP.includes(f), f);
  for (const t of ["NM.dilemmaSeen(d)", "תשובה אחרת", "נוגע לכל הקורס", "שמור הכרעה", "דילמה משלי", "דלג לאישור", "המשך ל-5 עבודות לדוגמה"]) assert.ok(NEW_APP.includes(t), t);
  assert.ok(NEW_APP.includes('NA.setStep(A, btn.dataset.step)') || NEW_APP.includes("NA.setStep(A, step)"));
  const api = require("fs").readFileSync(path.join(__dirname, "..", "..", "website", "new", "api.js"), "utf8");
  assert.ok(api.includes("api/new/rubric/dilemmas") && api.includes('action: "decide"') && api.includes('action: "add"') && api.includes('action: "remove"'));
});

test("the cost of a build before the click, and the yes dialog that says it first", () => {
  assert.deepStrictEqual(NM.buildCost(50), { tokens: 1370000, minutes: "10–30" });
  assert.strictEqual(NM.buildCost(5).tokens, 740000);
  assert.strictEqual(NM.buildCostLine(30), "כ-1,090,000 טוקנים מהמנוי של Claude שלך, 10–30 דקות.");
  assert.ok(NM.resumeAsk(20).includes("רק את מה שלא הסתיים") && NM.resumeAsk(20).includes("פחות מבנייה שלמה (כ-950,000"));
  const ask = NM.buildAsk(30);
  assert.ok(ask.startsWith("כ-1,090,000 טוקנים מהמנוי של Claude שלך, 10–30 דקות. אפשר לצאת מהעמוד."), ask);   // the cost comes first
  assert.ok(ask.includes("30 עבודות"));
});
test("the line under a running build, by the phase of rubric/build.py", () => {
  assert.strictEqual(NM.jobLine({ phase: "committee", current: 3, total: 9 }), "הוועדה קוראת: 3 מתוך 9");
  assert.strictEqual(NM.jobLine({ phase: "prepare" }), "מכינים את דף התרגיל ואת העבודות");
  assert.strictEqual(NM.jobLine({ phase: "solutions", current: 0, total: 1 }), "כותבים את הפתרון המלא");
  assert.strictEqual(NM.jobLine({ phase: "merge", current: 1, total: 3 }), "היושב ראש מאחד את הדוחות למחוון");
  assert.strictEqual(NM.jobLine({ phase: "merge", current: 2, total: 3 }), "היושב ראש מאחד את הדוחות למחוון (ניסיון 2 מתוך 3)");
  for (const p of ["pdf", "new-grader", "draft"]) assert.ok(NM.jobLine({ phase: p }).length > 0, p);
  assert.strictEqual(NM.jobLine({ phase: "unknown", message: "משהו אחר" }), "משהו אחר");      // a phase it does not know: the server's own words
  assert.strictEqual(NM.jobLine(null), "");
});
test("how many works to build from: the chips below 50 works, and a number that is accepted", () => {
  assert.deepStrictEqual(NM.buildChips(18).map((c) => [c.y, c.label]), [[10, "10"], [18, "כולן"]]);
  assert.deepStrictEqual(NM.buildChips(40).map((c) => c.y), [10, 20, 30, 40]);
  assert.deepStrictEqual(NM.buildChips(8).map((c) => c.y), [8]);
  assert.deepStrictEqual(NM.buildChips(50), []);                                                    // from 50 on the default 30 is typed over
  assert.deepStrictEqual(NM.buildChips(3), []);                                                     // under 5 there is no build from works
  assert.strictEqual(NM.buildY("12", 18), 12);
  assert.strictEqual(NM.buildY(" 5 ", 18), 5);
  for (const bad of ["4", "19", "", "1.5", "abc", "-7", null]) assert.strictEqual(NM.buildY(bad, 18), null, String(bad));
});
test("why a build is interrupted: no job (a restart), the quota, a stop or a failure", () => {
  assert.ok(NM.interruptedWhy({ job: null }).includes("הופעל מחדש"));
  assert.ok(NM.interruptedWhy({ job: { kind: "build", running: false, limit: true, error: "נגמרה המכסה" } }).includes("המכסה"));
  const stopped = "הבנייה נעצרה. מה שהסתיים נשמר";
  assert.strictEqual(NM.interruptedWhy({ job: { kind: "build", running: false, error: stopped } }), stopped);
  assert.strictEqual(NM.interruptedWhy({ job: { kind: "build", running: false, error: "תפקיד נכשל" } }), "הבנייה נעצרה: תפקיד נכשל");
  assert.ok(NM.interruptedWhy({ job: { kind: "approve", running: false } }).includes("הופעל מחדש"));   // not a build's job
});
test("an interrupted draft resumes only where no other computer holds the run (rubricPhase)", () => {
  assert.strictEqual(NM.rubricPhase({ draft: { step: "building" }, job: null, lock: null }), "interrupted");
  assert.strictEqual(NM.rubricPhase({ draft: { step: "building" }, job: null, lock: { who: "x", since: "2026-12-23T10:00:00" } }), "elsewhere");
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
test("resume is gated like start: the materials and Claude Code of this computer (rbRunBlock)", () => {
  const src = NEW_APP;
  const resume = src.slice(src.indexOf('case "rb-resume"'), src.indexOf('case "rb-stop"'));
  assert.ok(resume.includes("rbRunBlock(S.rb.data)"), resume);
  const html = src.slice(src.indexOf("function rbInterruptedHTML"), src.indexOf("const rbElsewhereHTML"));
  assert.ok(html.includes("rbRunBlock(r)") && html.includes('data-act="rb-resume" ${block || !y ? "disabled"'), html);
  const start = src.slice(src.indexOf("function rbBlock(r)"), src.indexOf("// after a key in the number field"));
  assert.ok(start.includes("rbRunBlock(r)"));                            // the one check, shared by start and resume
});
test("the build screens wire the start, the cost, the yes dialog, the follow, the stop and the resume", () => {
  for (const f of ["NA.rubricBuild(", "NA.rubricStop(", "NM.buildCost", "NM.buildAsk(", "NM.jobLine(", "NM.buildChips(", "NM.interruptedWhy(", "RUBRIC_POLL_MS"]) assert.ok(NEW_APP.includes(f), f);
  for (const t of ["בניית מחוון מעבודות", "להמשיך מאיפה שנעצר", "עצירה", "data-act=\"rb-build\"", "data-act=\"rb-resume\"", "data-act=\"rb-stop\""]) assert.ok(NEW_APP.includes(t), t);
  assert.ok(!NEW_APP.includes("כפתור ההתחלה יבוא בהמשך"));
  assert.strictEqual(NM.denied({ role: "editor", can: ["grade"] }, "build").includes("אין לך הרשאה לבנות מחוון"), true);
  assert.strictEqual(NM.denied({ role: "editor", can: ["rubric"] }, "build"), "");
  const api = require("fs").readFileSync(path.join(__dirname, "..", "..", "website", "new", "api.js"), "utf8");
  assert.ok(api.includes("api/new/rubric/build") && api.includes("confirm: true") && api.includes("api/new/rubric/stop"));
});

// ---------- remarks and remark rounds (Task 10, item 17) ----------
test("patchLine: one line per patch, in words", () => {
  assert.strictEqual(NM.patchLine({ q: "קבוצות 11", letter: "א", action: "add", desc: "מחסיר איבר משותף", type: "חישוב", regular: "2", strict: "3" }),
    "שורה חדשה, קבוצות 11 א: מחסיר איבר משותף (חישוב, מורידים 2)");
  assert.strictEqual(NM.patchLine({ q: "קבוצות 11", letter: "א", action: "reword", old_desc: "מחסיר איבר", desc: "מחסיר איבר מהחיתוך" }),
    "ניסוח חדש, קבוצות 11 א: מחסיר איבר ← מחסיר איבר מהחיתוך");
  assert.strictEqual(NM.patchLine({ q: "קבוצות 12", letter: "ב", action: "note", note: "מקבלים גם סימון אחר" }), "הערה לסעיף, קבוצות 12 ב: מקבלים גם סימון אחר");
  assert.strictEqual(NM.patchLine({ q: "קבוצות 11", letter: "א", action: "points", desc: "מחסיר איבר", regular: "0", strict: "1", was: "2" }),
    "שינוי הורדה, קבוצות 11 א: מחסיר איבר: במקום 2 מורידים 0");
  assert.ok(NM.patchLine({ q: "1", letter: "", action: "points" }).startsWith("? 1:"));        // never mistaken for a real patch
});
test("a running round is the approve phase, and no other phase is misread", () => {
  assert.strictEqual(NM.rubricPhase({ job: { running: true, kind: "round" }, draft: { step: "approve" } }), "approve");
  assert.strictEqual(NM.rubricPhase({ job: { running: true, kind: "round" }, draft: null, file: { md: "rendered", approved: true } }), "approve");   // opening the draft
  assert.strictEqual(NM.rubricPhase({ job: { running: true, kind: "round" }, draft: { step: "dilemmas" } }), "approve");
  assert.strictEqual(NM.rubricPhase({ job: { running: false, kind: "round", error: "x" }, draft: { step: "approve" } }), "approve");
  assert.strictEqual(NM.rubricPhase({ job: { running: false, kind: "round" }, draft: null, file: { md: "rendered", approved: true } }), "approved");
  assert.strictEqual(NM.rubricPhase({ job: { running: true, kind: "build" } }), "building");        // unchanged
});
test("remarkCheck and remarkBody: a text from 1 to 1000 characters, the empty fields left out", () => {
  assert.ok(NM.remarkCheck(""));
  assert.ok(NM.remarkCheck("   "));
  assert.strictEqual(NM.remarkCheck("ההורדה גבוהה"), "");
  assert.strictEqual(NM.remarkCheck("א".repeat(1000)), "");
  assert.ok(NM.remarkCheck("א".repeat(1001)).includes("1000"));
  const A = { courseFolder: "2026-2027/A/Linear Algebra", folder: "Assignment 0" };
  assert.deepStrictEqual(NM.remarkBody(A, { text: " הערה ", number: "0003", q: "קבוצות 11", letter: "" }, "review"),
    { course: "2026-2027/A/Linear Algebra", assignment: "Assignment 0", text: "הערה", source: "review", number: "0003", q: "קבוצות 11" });
  assert.strictEqual(NM.remarkBody(A, { text: "x" }).source, "rubric");
  assert.strictEqual(NM.remarkWhere({ number: "0003", q: "קבוצות 11", letter: "א" }), "עבודה 0003 · קבוצות 11 · סעיף א");
  assert.strictEqual(NM.remarkWhere({}), "");
  assert.strictEqual(NM.remarkSource("review"), "מהבדיקה");
});
test("patchesLeft: the patches of a round not yet in the draft; roundAsk shows the cost first", () => {
  assert.deepStrictEqual(NM.patchesLeft({ patches: [{}, {}, {}], accepted: [1] }), [0, 2]);
  assert.deepStrictEqual(NM.patchesLeft({ patches: [{}] }), [0]);
  assert.deepStrictEqual(NM.patchesLeft(null), []);
  const ask = NM.roundAsk(2);
  assert.ok(ask.startsWith("≈ 10–30K טוקנים") && ask.includes("לכנס את הוועדה על 2 הערות?"), ask);
  assert.ok(NM.roundAsk(1).includes("על 1 הערה?"));
  assert.strictEqual(NM.ROUND_COST, "≈ 10–30K טוקנים");
});
test("the screens wire the remarks, the round with its yes dialog, the ticked patches and the work's checkbox", () => {
  for (const f of ["NA.addRemark(", "NA.rubricRound(", "NA.acceptPatches(", "NM.roundAsk(", "NM.patchLine(", "NM.patchesLeft(", "NM.remarkBody(", "rbRemarksHTML(r)"]) assert.ok(NEW_APP.includes(f), f);
  for (const t of ["לכנס את הוועדה", "החלת התיקונים שסומנו", "זו הערה למחוון", "הוספת הערה", "data-rm-tick", "data-rm-pick"]) assert.ok(NEW_APP.includes(t), t);
  const round = NEW_APP.slice(NEW_APP.indexOf("const rmRound = "), NEW_APP.indexOf("const rmApply = "));
  assert.ok(round.indexOf("confirm(NM.roundAsk") > -1 && round.indexOf("confirm(NM.roundAsk") < round.indexOf("NA.rubricRound("), round);     // the yes first
  const save = NEW_APP.slice(NEW_APP.indexOf("function saveNote()"), NEW_APP.indexOf("function deleteNote()"));
  assert.ok(save.includes('"review"') && save.includes("number: s.id") && /\.\", remark\);/.test(save), save);   // handed to saveWork with the work's number and source
  // saveWork queues the remark after a saved edit AND after a partly saved one (EditIncomplete 409), never drops it
  const sw = NEW_APP.slice(NEW_APP.indexOf("async function saveWork("), NEW_APP.indexOf("async function saved("));
  assert.strictEqual((sw.match(/rmQueueAdd\(remark\)/g) || []).length, 2, sw);
  // the queue is durable (localStorage via store), whole bodies (number, source), resent on opening the rubric screen and by a button
  const q = NEW_APP.slice(NEW_APP.indexOf("const rmQueue = "), NEW_APP.indexOf("// an action of this screen that asks the server"));
  assert.ok(q.includes('store.set("pendingRemarks"') && q.includes("NA.addRemark(b)") && q.includes("NM.pendingAfterSend(") && q.includes("NM.pendingAdd("), q);
  assert.ok(NEW_APP.includes("rmFlush(true).then(() => rbRead(A))") && NEW_APP.includes('data-act="rm-flush"') && !NEW_APP.includes("sendEditRemark"));
  const api = require("fs").readFileSync(path.join(__dirname, "..", "..", "website", "new", "api.js"), "utf8");
  assert.ok(api.includes("api/new/rubric/remark") && api.includes("api/new/rubric/round") && api.includes("api/new/rubric/patches") && api.includes("confirm: true"));
  assert.ok(!/RUBRIC\s*\+/.test(api));
});

test("pending remarks: isolated per assignment, added once, kept on anything but success or a content rejection", () => {
  const mk = (o) => ({ course: "2026-2027/A/Linear Algebra", assignment: "Assignment 0", text: "ההורדה גבוהה", source: "review", number: "0003", q: "קבוצות 11", ...o });
  const a = mk(), b = mk({ assignment: "Assignment 1" }), c = mk({ text: "אחרת" });
  let q = NM.pendingAdd([], a);
  q = NM.pendingAdd(q, a);                                                    // no double entry (a double click, a retry of the same save)
  assert.strictEqual(q.length, 1);
  q = NM.pendingAdd(NM.pendingAdd(q, b), c);
  assert.strictEqual(q.length, 3);
  assert.deepStrictEqual(NM.pendingFor(q, a.course, "Assignment 0"), [a, c]);          // per assignment
  assert.deepStrictEqual(NM.pendingFor(q, a.course, "Assignment 1"), [b]);
  assert.deepStrictEqual(NM.pendingFor(q, "other", "Assignment 0"), []);
  assert.strictEqual(NM.pendingAdd(q, { text: "  ", course: "x", assignment: "y" }).length, 3);   // an empty or unaddressed body is never queued
  assert.strictEqual(NM.pendingAdd(null, a).length, 1);
  for (const [status, data] of [[409, { names: ["x.json"] }], [409, { who: "p", since: "t" }], [500, {}], [0, {}], [404, {}], [400, { error: "קובץ ההערות לא נקרא" }], [400, {}], [400, { kind: "other" }]])
    assert.strictEqual(NM.pendingAfterSend(q, a, status, data).length, 3, `${status} ${JSON.stringify(data)}`);        // kept
  assert.deepStrictEqual(NM.pendingAfterSend(q, a, 200, {}), [b, c]);                            // sent: gone, the others stay
  assert.deepStrictEqual(NM.pendingAfterSend(q, c, 400, { kind: "content", error: "x" }), [a, b]);   // the text itself refused: gone
  assert.strictEqual(q.length, 3);                                                              // the input list is never changed
});

// ---------- importing an existing rubric (Task 11, item 18) ----------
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

test("import: which files, and what it costs before the yes", () => {
  assert.deepStrictEqual(NM.IMPORT_ACCEPT, [".pdf", ".png", ".jpg", ".jpeg", ".docx", ".md", ".txt"]);
  assert.strictEqual(NM.IMPORT_MAX, 30000000);
  assert.strictEqual(NM.importCheck("rubric.PDF", 1000), "");
  assert.strictEqual(NM.importCheck("a.b.docx", 1000), "");
  for (const [name, size] of [["rubric.exe", 10], ["rubric", 10], ["rubric.pdf", 0], ["rubric.pdf", 30000001], ["", 5], [".md", 5]])
    assert.notStrictEqual(NM.importCheck(name, size), "", `${name} ${size}`);
  assert.strictEqual(NM.importCheck("rubric.pdf", 30000000), "");
  // tokens from the size: 6,000 for the brief and the answer's shape; a PDF page (about 150 KB) is 3,000 (read as an image, written back),
  // an image is one page, text is read once and written once (about 3 bytes a token); rounded up to a thousand
  assert.strictEqual(NM.importTokens("r.pdf", 300000), 12000);
  assert.strictEqual(NM.importTokens("r.pdf", 10), 9000);
  assert.strictEqual(NM.importTokens("r.png", 4000000), 9000);
  assert.strictEqual(NM.importTokens("r.md", 3000), 8000);
  assert.strictEqual(NM.importTokens("r.txt", 3001), 9000);
  assert.ok(NM.importTokens("r.pdf", 20000000) > NM.importTokens("r.pdf", 3000000));
  const line = NM.importCostLine("r.pdf", 300000);
  assert.ok(line.includes("≈ 12,000 טוקנים") && line.includes("Claude"), line);
  const ask = NM.importAsk("r.pdf", 300000, false);
  assert.ok(ask.startsWith(line) && ask.includes("r.pdf") && ask.trim().endsWith("?"), ask);
  assert.ok(NM.importAsk("r.pdf", 300000, true).includes("הטיוטה הקיימת"));
  assert.ok(!NM.importAsk("r.pdf", 300000, false).includes("הטיוטה הקיימת"));
});

test("importRows: the import's points against what grading uses now", () => {
  const info = { points: [{ label: "קבוצות 11", points: 25, match: "דף קבוצות 11" }, { label: "קבוצות 12", points: 20, match: "דף קבוצות 12" }, { label: "שאלה 9", points: 5, match: null }] };
  const rows = NM.importRows(info, { "דף קבוצות 11": 20, "דף קבוצות 12": 20, "דף מרוכבים 6": 10 });
  assert.deepStrictEqual(rows.map((r) => [r.label, r.got, r.expected, r.ok]), [["קבוצות 11", 25, 20, false], ["קבוצות 12", 20, 20, true],
    ["שאלה 9", 5, null, false], ["דף מרוכבים 6", null, 10, false]]);
  assert.deepStrictEqual(rows.map((r) => r.kind), ["differs", "same", "unmatched", "missing"]);
  assert.deepStrictEqual(NM.importRows({ points: [] }, {}), []);
  assert.deepStrictEqual(NM.importRows(null, null), []);
});

test("approveGates for an imported draft: an unmatched label blocks, a [?] left in the text only warns", () => {
  const ok = { draft: { rendered: true, kind: "imported" }, table: { kind: "imported", problems: [], unmatched: [], markdown: "# x" }, dilemmas: { open: 0 }, samples: { count: 5 } };
  assert.deepStrictEqual(NM.approveGates(ok), []);
  const bad = { ...ok, table: { ...ok.table, problems: ["שאלה 9 לא מתאימה לאף שאלה של המטלה"], unmatched: ["שאלה 9"] } };
  const gates = NM.approveGates(bad);
  assert.deepStrictEqual(gates.map((g) => g.blocking), [true]);
  assert.ok(gates[0].text.includes("שאלה 9"));
  const unsure = NM.approveGates({ ...ok, table: { ...ok.table, markdown: "| 8.1 | [?] בהיטל | −5 |" } });
  assert.deepStrictEqual(unsure.map((g) => g.blocking), [false]);
});

test("jobLine and the api: an import has its own wording and calls", () => {
  assert.ok(NM.jobLine({ phase: "import" }).includes("מתמללים"));
  assert.ok(NM.jobLine({ phase: "lint" }).length > 0);
  const api = require("fs").readFileSync(path.join(__dirname, "..", "..", "website", "new", "api.js"), "utf8");
  assert.ok(api.includes('"api/new/rubric/import"') && api.includes('"api/new/rubric/import-text"') && api.includes("confirm: true"));
});

test("rubricPhase: another computer's import (a lock, no job here, step importing) is elsewhere, not a stopped local import", () => {
  const draft = { kind: "imported", step: "importing" };
  assert.strictEqual(NM.rubricPhase({ job: null, lock: { who: "נועה (OTHER-PC-9)", since: "2026-12-24T10:00:00" }, draft }), "elsewhere");
  assert.strictEqual(NM.rubricPhase({ job: { running: false, kind: "import", error: "x" }, lock: { who: "נועה (OTHER-PC-9)" }, draft }), "elsewhere");
  assert.strictEqual(NM.rubricPhase({ job: null, lock: null, draft }), "importing");                       // no lock: this computer's, stopped
  assert.strictEqual(NM.rubricPhase({ job: { running: true, kind: "import" }, lock: { who: "me" }, draft }), "importing");   // the run here holds the lock itself
});

test("an imported rubric has one line saying it changes by importing again", () => {
  assert.ok(NM.REIMPORT_LINE.includes("ייבוא מחדש"));
});

test("app.js: the import zone is gated on Claude Code, a file and an unsaved text belong to their assignment, and a delivered import offers a new import", () => {
  const app = require("fs").readFileSync(path.join(__dirname, "..", "..", "website", "new", "app.js"), "utf8");
  assert.ok(/const rbImportBlock = \(\) => \(readyStep\(\)\.step !== "ok"/.test(app));
  assert.ok(/rbImportBlock\(\) \|\| !confirm\(/.test(app), "the click is refused before the yes dialog when Claude Code is not ready");
  assert.ok(/S\.rb\.imp && S\.rb\.imp\.aid !== A\.id\) S\.rb\.imp = null/.test(app), "rbLoad drops another assignment's file and text");
  assert.ok(/S\.rb\.imp = null; S\.rb\.stopAsked = false/.test(app), "rbForget drops them");
  assert.ok(/S\.rb\.imp\.aid === S\.rb\.aid/.test(app), "the text is dirty only for its own assignment");
  assert.ok(/r\.imported \? rbReimportHTML\(r, true\) : rbReopenHTML\(r, true\)/.test(app) && /r\.imported \? rbReimportHTML\(r, false\)/.test(app));
});

// ---------- five sample works graded by the draft (rubric/samples.py; Plan B Task 12, item 19) ----------
test("rubricPhase: a samples run here is the samples phase, whatever the draft's step says", () => {
  assert.strictEqual(NM.rubricPhase({ job: { running: true, kind: "samples" }, draft: { step: "approve" } }), "samples");
  assert.strictEqual(NM.rubricPhase({ job: { running: true, kind: "samples" }, draft: { step: "dilemmas" }, lock: null }), "samples");
  assert.strictEqual(NM.rubricPhase({ job: { running: false, kind: "samples" }, draft: { step: "approve" } }), "approve");   // ended: the step decides
  assert.strictEqual(NM.rubricPhase({ job: { running: false, kind: "samples", error: "x" }, draft: { step: "samples" } }), "samples");
});
test("sampleRows: by number, the grade, and flagged when the grading would ask a person", () => {
  const rows = NM.sampleRows([
    { number: "0004", grade: 88, points: [40, 48], unsure: [false, false], review: "", marks: [{}, {}] },
    { number: "0011", grade: 61, points: [20, 41], unsure: [true, false], review: "", marks: [] },
    { number: "0017", grade: 70, points: [30, 40], unsure: [], review: "סעיף לא קריא", marks: [{}] },
    { number: "0020", grade: 0, points: [0, 0], unsure: [], review: "", not_graded: "עמוד אחד ארוך", marks: [] },
  ]);
  assert.deepStrictEqual(rows.map((r) => [r.number, r.grade, r.flagged]), [["0004", 88, false], ["0011", 61, true], ["0017", 70, true], ["0020", 0, true]]);
  assert.deepStrictEqual(rows.map((r) => r.notes), [2, 0, 1, 0]);
  assert.deepStrictEqual(NM.sampleRows(null), []);
  assert.deepStrictEqual(NM.sampleRows([{ grade: 5 }, null, { number: "0003" }]).map((r) => r.number), ["0003"]);   // no number, no row
});
test("samples: the cost comes first and the yes names how many works", () => {
  assert.strictEqual(NM.SAMPLE_COST, "≈ $0.6–1.1 לעבודה");
  const ask = NM.samplesAsk(5);
  assert.ok(ask.indexOf(NM.SAMPLE_COST) === 0 && ask.includes("5 עבודות") && ask.includes("?"), ask);
  assert.ok(NM.samplesAsk(1).includes("עבודה אחת"));
  assert.ok(NM.samplesAsk(3).includes("שום דבר לא נשמר"), "it says nothing is saved");
});
test("sampleMarks: a sample's marks as the work view draws them, numbered by page and from the top", () => {
  const marks = NM.sampleMarks({ marks: [{ page: 2, y0: 100, text: "b" }, { page: 1, y0: 500, text: "a2" }, { page: 1, y0: 50, text: "a1" }] });
  assert.deepStrictEqual(marks.map((x) => [x.n, x.page, x.m.text]), [[1, 1, "a1"], [2, 1, "a2"], [3, 2, "b"]]);
  assert.deepStrictEqual(NM.sampleMarks(null), []);
});
test("sampleRunState: an interrupted run (not finished, no error, not stopped, no job here) says so", () => {
  const S = (sv, job) => NM.sampleRunState(sv, job);
  assert.strictEqual(S(null, null), "none");
  assert.strictEqual(S({ count: 0 }, { kind: "samples", running: false, error: "no draft" }), "error");    // refused before any run file
  assert.strictEqual(S({ count: 0, error: "no Moodle id" }, null), "error");
  assert.strictEqual(S({ at: "t", finished: true }, null), "done");
  assert.strictEqual(S({ at: "t", finished: false }, { kind: "samples", running: true }), "running");
  assert.strictEqual(S({ at: "t", finished: false }, null), "interrupted");                     // a crash or a closed laptop
  assert.strictEqual(S({ at: "t", finished: false }, { kind: "round", running: false }), "interrupted");
  assert.strictEqual(S({ at: "t", finished: false, error: "x" }, null), "error");
  assert.strictEqual(S({ at: "t", finished: false }, { kind: "samples", running: false, error: "quota" }), "error");
  assert.strictEqual(S({ at: "t", finished: false, stopped: true }, null), "stopped");
  assert.strictEqual(S({ at: "t", finished: true, touched: true }, { kind: "samples", running: false, error: "touched" }), "touched");
  const app = require("fs").readFileSync(path.join(__dirname, "..", "..", "website", "new", "app.js"), "utf8");
  assert.ok(/NM\.sampleRunState\(/.test(app) && app.includes("הריצה נקטעה"), "the screen says an interrupted run was cut");
});
test("app.js: the samples phase shows the works, opens one read only, and a remark from it is of source sample", () => {
  const app = require("fs").readFileSync(path.join(__dirname, "..", "..", "website", "new", "app.js"), "utf8");
  assert.ok(/samples: \{ title: "5 עבודות לדוגמה", lg: "rubricSamples", body: \(r\) => rbSamplesHTML\(r\) \}/.test(app));
  assert.ok(/NM\.remarkBody\(A, [^)]*, "sample"\)/.test(app), "a remark from a sample work is sent with source sample");
  assert.ok(/NA\.rubricSamples\(A, /.test(app) && /confirm\(NM\.samplesAsk\(/.test(app), "the run starts only after the yes");
  assert.ok(!/samples\/pdf|samples\/file/.test(app), "the marked PDF of a sample is never asked for");
});


// ---------- Task 14: regrade on a new rubric (item 21) ----------
test("staleIds: mine and free works only, the unknown ones only when asked", () => {
  const s = { older: ["0003", "0004"], unknown: ["0005"], mine: ["0003", "0005"], free: [], others: { "יוסי": 1 } };
  assert.deepStrictEqual(NM.staleIds(s, false), ["0003"]);
  assert.deepStrictEqual(NM.staleIds(s, true), ["0003", "0005"]);
  const t = { older: ["0007", "0003", "0009"], unknown: ["0005"], mine: ["0003"], free: ["0009", "0005", "0007"] };
  assert.deepStrictEqual(NM.staleIds(t, false), ["0003", "0007", "0009"], "sorted, free and mine together");
  assert.deepStrictEqual(NM.staleIds(t, true), ["0003", "0005", "0007", "0009"]);
  assert.deepStrictEqual(NM.staleIds(null, true), []);
  assert.deepStrictEqual(NM.staleIds({ older: [], unknown: [], mine: [], free: [] }, true), []);
});
test("staleLine: how many unapproved works were graded by an older rubric, and who holds the rest", () => {
  const s = { older: ["0003", "0004"], unknown: ["0005"], mine: ["0003"], free: ["0005"], others: { "יוסי": 1 }, approved: 2 };
  const line = NM.staleLine(s, 0.5);
  assert.ok(line.includes("2 עבודות לא מאושרות נבדקו במחוון קודם"), line);
  assert.ok(line.includes("עבודה אחת אצל יוסי"), "a holder is named with the count: " + line);
  assert.ok(NM.staleLine({ older: ["0003", "0004", "0006", "0007"], others: { "יוסי": 3 } }, 0.5).includes("3 עבודות אצל יוסי"));
  assert.strictEqual(NM.staleLine({ older: ["0003"], unknown: [], mine: ["0003"], free: [], others: {} }, null),
    "עבודה אחת לא מאושרת נבדקה במחוון קודם");
  assert.strictEqual(NM.staleLine({ older: [], unknown: [], mine: [], free: [], others: {} }, 0.5), "");
  assert.strictEqual(NM.staleLine(null, 0.5), "");
});
test("staleAsk: the yes says how many works and the cost, $0.6 a work when nothing was measured", () => {
  const ask = NM.staleAsk(4, 0.5);
  assert.ok(ask.includes("4") && ask.includes("$2"), ask);
  assert.ok(NM.staleAsk(3, null).includes("$1.8"), "fallback $0.6 a work");
  assert.strictEqual(NM.staleCost(10, 0.25), 2.5);
  assert.strictEqual(NM.staleCost(3, null), 1.8);
  assert.strictEqual(NM.staleCost(3, 0), 1.8, "a zero average is not a price");
  assert.ok(NM.staleAsk(1, 0.5).includes("עבודה אחת"));
});
test("app.js: the stale panel is in the grade view and in the approved phase, and nothing regrades before the yes", () => {
  const fs = require("fs");
  const app = fs.readFileSync(path.join(__dirname, "..", "..", "website", "new", "app.js"), "utf8");
  const api = fs.readFileSync(path.join(__dirname, "..", "..", "website", "new", "api.js"), "utf8");
  assert.ok(/rubricStale: \(a, model\) => call\(withQ\("api\/new\/rubric\/stale"/.test(api), "NA.rubricStale is a GET of the stale address");
  assert.ok((app.match(/stalePanelHTML\(/g) || []).length >= 3, "defined once, used in the grade view and the approved phase");
  assert.ok(/NA\.rubricStale\(/.test(app));
  assert.ok(/case "stale-yes":/.test(app) && /NA\.regrade\(/.test(app), "the regrade goes through the existing regrade route");
  assert.ok(!/NA\.rubricStale\([^)]*\)\s*\.then\([^)]*NA\.regrade/.test(app), "a fetch of the stale state never starts a regrade");
  const yes = app.slice(app.indexOf('case "stale-yes":'));
  assert.ok(/staleConfirm|S\.stale\.confirm/.test(app) && yes.indexOf("regradeGo") >= 0, "the yes button goes to regradeGo");
});

// ---------- final fix wave (final-review.md): rubric buttons gated, the discard's remarks, a syncing draft, uncounted works ----------
const RUBRIC_BUILD_ACTS = ["rb-approve", "rb-approve-asis", "rb-build", "rb-calibrate", "rb-discard", "rb-import", "rb-open", "rb-publish",
  "rb-resume", "rb-step", "rb-stop", "tb-save", "tb-render", "dl-add", "dl-save", "dl-edit", "dl-remove", "imp-save", "rm-apply",
  "rm-del", "rm-round", "sm-run", "sm-stop", "tex-check", "tex-install"];
const RUBRIC_REVIEW_ACTS = ["rm-add", "sm-remark", "rm-flush"];      // a remark is POST api/new/rubric/remark: can:review on the server
test("actDenied: every action button of the rubric screen is gated by what its route needs (Ruling F-minors c)", () => {
  for (const a of RUBRIC_BUILD_ACTS) assert.strictEqual(NM.ACT_THING[a], "build", a);
  for (const a of RUBRIC_REVIEW_ACTS) assert.strictEqual(NM.ACT_THING[a], "review", a);
  const grader = { role: "editor", can: ["grade", "review"] }, builder = { role: "editor", can: ["rubric"] };
  for (const a of RUBRIC_BUILD_ACTS) {
    assert.ok(NM.actDenied(grader, a).includes("אין לך הרשאה לבנות מחוון"), a);
    assert.strictEqual(NM.actDenied(builder, a), "", a);
  }
  for (const a of RUBRIC_REVIEW_ACTS) {
    assert.strictEqual(NM.actDenied(grader, a), "", a);
    assert.ok(NM.actDenied(builder, a).includes("אין לך הרשאה לשנות ציונים"), a);
  }
  for (const a of ["sm-open", "sm-back", "dl-cancel", "dl-mine-on", "dl-mine-off", "rb-y"]) assert.strictEqual(NM.ACT_THING[a], undefined, a);   // moving around the screen
});
test("a rubric button the page enables again after a key stays off for a person who may not press it", () => {
  const handler = NEW_APP.slice(NEW_APP.indexOf('document.addEventListener("input"'), NEW_APP.indexOf('if (t.dataset && t.dataset.dlOther != null)'));
  for (const a of ["imp-save", "rb-approve", "sm-remark", "rm-add"]) assert.ok(handler.includes(`NM.actDenied(person(), "${a}")`), a);
  const paint = NEW_APP.slice(NEW_APP.indexOf("function rbYPaint()"), NEW_APP.indexOf("const rbBuildError = "));
  assert.ok(paint.includes('NM.actDenied(person(), "rb-build")'), paint);
});
test("discardAsk: the yes before a discard says how many remarks its rounds handled come back open (Ruling F3)", () => {
  const two = NM.discardAsk({ rounds: [{ n: 1, remarks: ["a-1", "b-2"] }, { n: 2, remarks: ["b-2", "c-3"] }], remarks: { open: [{ id: "c-3" }], handled: 2 } });
  assert.ok(two.startsWith("לזרוק את הטיוטה?\nהשינויים שנערכו בה יאבדו, והמחוון שנמסר נשאר כמו שהוא."), two);
  assert.ok(two.includes("2 הערות שטופלו בסבבי הטיוטה יחזרו להיות פתוחות"), two);
  const one = NM.discardAsk({ rounds: [{ n: 1, remarks: ["a-1"] }], remarks: { open: [], handled: 1 } });
  assert.ok(one.includes("הערה אחת שטופלה בסבבי הטיוטה תחזור להיות פתוחה"), one);
  for (const r of [{ rounds: [], remarks: { open: [], handled: 0 } }, { rounds: [{ n: 1, remarks: ["a-1"] }], remarks: { open: [{ id: "a-1" }] } }, {}, null]) {
    const ask = NM.discardAsk(r);
    assert.ok(ask.startsWith("לזרוק את הטיוטה?") && !ask.includes("פתוח"), ask);
  }
  const run = NEW_APP.slice(NEW_APP.indexOf("const rbDiscard = "), NEW_APP.indexOf("const rbDiscard = ") + 600);
  assert.ok(run.includes("confirm(NM.discardAsk(S.rb.data))"), run);
});
test("approveGates: a draft whose files are still syncing from another computer blocks with its own line (Ruling F2)", () => {
  const g = NM.approveGates({ draft: { rendered: false, syncing: true }, dilemmas: { open: 0 }, samples: { count: 5 } });
  assert.deepStrictEqual(g, [{ text: NM.SYNCING_LINE, blocking: true }]);
  assert.ok(NM.SYNCING_LINE.includes("מסתנכרנת ממחשב אחר") && NM.SYNCING_LINE.includes("לחכות"), NM.SYNCING_LINE);
  const stale = NM.approveGates({ draft: { rendered: false, syncing: false }, dilemmas: { open: 0 }, samples: { count: 5 } });
  assert.strictEqual(stale.length, 1);
  assert.ok(stale[0].blocking && stale[0].text.includes("לא נבנו מהטבלה"), stale[0].text);       // unchanged when the files are only stale
});
test("gradeLeft: the time left by the pace, only after 5 works", () => {
  const job = (n, more) => ({ started_at: "2026-12-25T12:00:00", total: 20, done: Object.fromEntries(Array.from({ length: n }, (_, i) => [i, 1])), ...more });
  const at = new Date("2026-12-25T12:10:00").getTime();
  assert.strictEqual(NM.gradeLeft(job(5), at), "נשארו בערך 30 דקות");
  for (const j of [null, job(0), job(4), job(20), job(5, { stopping: true }), job(5, { started_at: "" })]) assert.strictEqual(NM.gradeLeft(j, at), "");
});
test("calibrationUncounted: one line on the works graded before the rubric was delivered from the site (Ruling F-minors b)", () => {
  assert.strictEqual(NM.calibrationUncounted({ uncounted: 12, graded: 3 }), "12 עבודות נבדקו לפני שהמחוון נמסר מהאתר, ולכן אינן נספרות בכיול");
  assert.strictEqual(NM.calibrationUncounted({ uncounted: 1 }), "עבודה אחת נבדקה לפני שהמחוון נמסר מהאתר, ולכן אינה נספרת בכיול");
  for (const c of [{ uncounted: 0 }, {}, null, { uncounted: 4, imported: true }]) assert.strictEqual(NM.calibrationUncounted(c), "", JSON.stringify(c));
  const html = NEW_APP.slice(NEW_APP.indexOf("function rbCalibrationHTML"), NEW_APP.indexOf("const rbCalibrate = "));
  assert.ok(html.includes("NM.calibrationUncounted(c)"), html);
});

if (failed) { console.log(failed + " failed"); process.exit(1); }
console.log("all passed");

// ---------- Task 14 fix round 1: the stale panel does not blink and does not scan during a run ----------
test("staleNeeds: asks once per assignment, sig and model, and never while a run is going", () => {
  const prev = { aid: "c2a0", sig: "s1", model: "claude-opus-5-5", data: { older: ["0003"] } };
  assert.strictEqual(NM.staleNeeds(null, { aid: "c2a0", sig: "s1", model: "m", run: false }), true);
  assert.strictEqual(NM.staleNeeds(prev, { aid: "c2a0", sig: "s1", model: "claude-opus-5-5", run: false }), false, "same answer, no new read");
  assert.strictEqual(NM.staleNeeds(prev, { aid: "c2a0", sig: "s2", model: "claude-opus-5-5", run: false }), true, "the folder changed");
  assert.strictEqual(NM.staleNeeds(prev, { aid: "c2a1", sig: "s1", model: "claude-opus-5-5", run: false }), true, "another assignment");
  assert.strictEqual(NM.staleNeeds(prev, { aid: "c2a0", sig: "s1", model: "claude-sonnet-5-5", run: false }), true, "another model quotes another price");
  assert.strictEqual(NM.staleNeeds(prev, { aid: "c2a0", sig: "s9", model: "claude-opus-5-5", run: true }), false, "a run moves sig every poll: no read");
  assert.strictEqual(NM.staleNeeds(null, { aid: "c2a0", sig: "s1", model: "m", run: true }), false);
});
test("staleKeep: the last answer of the same assignment stays on screen while the next one is read", () => {
  const prev = { aid: "c2a0", sig: "s1", data: { older: ["0003"] } };
  assert.deepStrictEqual(NM.staleKeep(prev, "c2a0"), { older: ["0003"] });
  assert.strictEqual(NM.staleKeep(prev, "c2a1"), null, "never another assignment's");
  assert.strictEqual(NM.staleKeep(null, "c2a0"), null);
  assert.strictEqual(NM.staleKeep({ aid: "c2a0", data: null }, "c2a0"), null);
  const app = require("fs").readFileSync(path.join(__dirname, "..", "..", "website", "new", "app.js"), "utf8");
  assert.ok(/NM\.staleNeeds\(S\.stale/.test(app) && /NM\.staleKeep\(S\.stale/.test(app) && /data: keep, error: NA\.describeError/.test(app), "loadStale uses them");
  assert.ok(/T\.error\) return `<section[^`]*\$\{esc\(T\.error\)\}/.test(app), "a failed read is said in the panel");
  assert.ok(!/T\.loading \|\|/.test(app.slice(app.indexOf("function stalePanelHTML"), app.indexOf("function stalePanelHTML") + 600)), "the panel is not hidden while it loads");
});

// ---------- calibration from graded works (Plan B, Task 15, item 22) ----------
test("calibration: not before the works are there, a yes with the cost first, imported and a running job are told apart", () => {
  const wait = { graded: 38, needed: 12, ok: false, cost: "≈ 15–25K טוקנים", imported: false, last: null };
  const ready = { ...wait, graded: 61, needed: 0, ok: true };
  assert.strictEqual(NM.calibrationState(null, null), "none");
  assert.strictEqual(NM.calibrationState(wait, null), "waiting");
  assert.strictEqual(NM.calibrationState(ready, null), "ready");
  assert.strictEqual(NM.calibrationState({ ...ready, imported: true }, null), "imported");
  assert.strictEqual(NM.calibrationState({ ...wait, error: "קובץ לא נקרא" }, null), "error");
  assert.strictEqual(NM.calibrationState(ready, { running: true, kind: "calibrate" }), "running");
  assert.strictEqual(NM.calibrationState(ready, { running: true, kind: "round" }), "ready");            // another kind of job is not a calibration
  assert.strictEqual(NM.calibrationState(ready, { running: false, kind: "calibrate" }), "ready");
  assert.strictEqual(NM.calibrationLine(wait, null), "כיול המחוון נפתח אחרי 50 עבודות שנבדקו לפיו. עד עכשיו נבדקו 38");
  assert.strictEqual(NM.calibrationLine(ready, null), "כיול מ-61 עבודות שנבדקו");
  assert.ok(NM.calibrationLine({ ...ready, imported: true }, null).includes("אי אפשר לכייל"));
  assert.strictEqual(NM.calibrationLine({ ...wait, error: "קובץ לא נקרא" }, null), "קובץ לא נקרא");
  assert.strictEqual(NM.calibrationLine(null, null), "");
  // Ruling T15-second: open dilemmas of an earlier round keep the button off, and the line says why and what to do
  assert.strictEqual(NM.calibrationState({ ...ready, open: 2 }, null), "open");
  assert.strictEqual(NM.calibrationState({ ...ready, open: 0 }, null), "ready");
  assert.strictEqual(NM.calibrationState({ ...ready, open: 2 }, { running: true, kind: "calibrate" }), "running");
  const open = NM.calibrationLine({ ...ready, open: 2 }, null);
  assert.ok(open.includes("2 דילמות כיול פתוחות") && open.includes("מכריעים בהן") && open.includes("לפני כיול נוסף"), open);
  const ask = NM.calibrateAsk(ready);
  assert.ok(ask.startsWith("≈ 15–25K טוקנים") && ask.includes("61 העבודות") && ask.includes("לכייל את המחוון?") && ask.includes("הניקוד לא משתנה"), ask);
  assert.strictEqual(NM.CALIBRATE_COST, "≈ 15–25K טוקנים");
});
test("rubricPhase: a running calibration is the approved phase, and the draft it opens is the dilemmas phase", () => {
  const approved = { md: "rendered", approved: true };
  assert.strictEqual(NM.rubricPhase({ job: { running: true, kind: "calibrate" }, draft: null, file: approved }), "approved");
  assert.strictEqual(NM.rubricPhase({ job: { running: true, kind: "calibrate" }, draft: { step: "approve" }, file: approved }), "approve");
  assert.strictEqual(NM.rubricPhase({ job: { running: false, kind: "calibrate" }, draft: { step: "dilemmas" }, file: approved }), "dilemmas");
  assert.strictEqual(NM.rubricPhase({ job: { running: false, kind: "calibrate", error: "x" }, draft: null, file: approved }), "approved");
  assert.strictEqual(NM.jobLine({ running: true, kind: "calibrate", phase: "calibration", current: 1, total: 3 }), "הוועדה קוראת את דוחות הבדיקה ומציעה שורות וניסוחים");
});
test("the approved phase wires the calibration panel, its disabled state and the yes before the call", () => {
  const html = NEW_APP.slice(NEW_APP.indexOf("function rbCalibrationHTML"), NEW_APP.indexOf("const rbCalibrate = "));
  assert.ok(html.includes("NM.calibrationState(c, r.job)") && html.includes('data-act="rb-calibrate"') && html.includes("לכיול ←"), html);
  assert.ok(html.includes('st !== "ready"') && html.includes('st === "open"') && html.includes("NM.CALIBRATE_COST") && html.includes("rb-calibration-line"), "disabled until ready, with the cost line");
  const run = NEW_APP.slice(NEW_APP.indexOf("const rbCalibrate = "), NEW_APP.indexOf("const rbPublish = "));
  assert.ok(run.indexOf("confirm(NM.calibrateAsk(c))") > -1 && run.indexOf("confirm(NM.calibrateAsk(c))") < run.indexOf("NA.rubricCalibrate(A)"), run);   // the yes first
  assert.ok(NEW_APP.includes('case "rb-calibrate": rbCalibrate()') && NEW_APP.includes("${rbCalibrationHTML(r)}"));
  const api = require("fs").readFileSync(path.join(__dirname, "..", "..", "website", "new", "api.js"), "utf8");
  assert.ok(/rubricCalibrate: \(A\) => post\("api\/new\/rubric\/calibrate", \{[^}]*confirm: true \}\)/.test(api), "the call always carries the yes");
  assert.ok(NEW_APP.includes("כיול מ-N") === false && NEW_APP.includes("rubricApproved") && NEW_APP.includes("<b>כיול</b>"), "the screen's מה קורה כאן mentions it");
});
test("the rubric page: what is typed and not saved is not lost by leaving, reloading or a redraw", () => {
  for (const f of ["function rbUnsaved()", "|| rbUnsaved() ||", "|| detDirty()", "S.sm.text[smKey(t.dataset.smQ)] = t.value", 'if (picked || to !== "rubric") { const why = rbUnsaved(); if (why) return why; }', "openFirst(to, true)", 'case "tb-revert": tbRevert(); return;', 'data-act="tb-revert"']) assert.ok(NEW_APP.includes(f), f);
  assert.ok(NEW_APP.includes("const cell = ae && ae.dataset && ae.dataset.tb;") && NEW_APP.includes("if (show) tbOpen(show);"));   // an open cell of the table stays open
});
test("mathReady: the shapes Claude writes that plain-math.js does not draw", () => {
  assert.strictEqual(NM.mathReady("$(3,6)=\\frac32(2,4)$"), "$(3,6)=\\frac{3}{2}(2,4)$");
  assert.strictEqual(NM.mathReady("$\\frac{7-z}{4}$ $\\vec{v}$ $\\vec{AB}$"), "$\\frac{7-z}{4}$ $v\u20d7$ $AB$");
  assert.strictEqual(NM.mathReady("$\\begin{pmatrix}1 & 2\\\\3 & 4\\end{pmatrix}$"), "$(1, 2; 3, 4)$");
  assert.strictEqual(NM.mathReady(null), "");
});
test("dilemmaSeen: the work it came up in, else how many", () => {
  assert.strictEqual(NM.dilemmaSeen({ work: "0002", seen: 3 }), "עלתה בעבודה 0002");
  assert.deepStrictEqual([NM.dilemmaSeen({ seen: 1 }), NM.dilemmaSeen({ seen: 4 }), NM.dilemmaSeen({ seen: 0 }), NM.dilemmaSeen(null)], ["נראה בעבודה אחת", "נראה ב-4 עבודות", "", ""]);
});
test("fieldSelector: a field without an id is found again by its data", () => {
  assert.strictEqual(NM.fieldSelector({ tagName: "TEXTAREA", dataset: { dlOther: "d4" } }), 'textarea[data-dl-other="d4"]');
  assert.strictEqual(NM.fieldSelector({ tagName: "INPUT", type: "radio", value: "1", dataset: { dlPick: "d4" } }), 'input[data-dl-pick="d4"][value="1"]');
  assert.strictEqual(NM.fieldSelector({ tagName: "INPUT", dataset: { k: 'a"b\\c' } }), 'input[data-k="a\\"b\\\\c"]');
  assert.deepStrictEqual([NM.fieldSelector({ tagName: "BUTTON", dataset: { act: "x" } }), NM.fieldSelector({ tagName: "INPUT", dataset: {} }), NM.fieldSelector(null)], ["", "", ""]);
});
