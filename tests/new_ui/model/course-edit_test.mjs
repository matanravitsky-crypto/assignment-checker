// website/new/model/course-edit.js. Run: node tests/new_ui/model/course-edit_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";
import { PERIODS, nums } from "./data.mjs";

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

await run();
