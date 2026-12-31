// website/new/model/courses.js. Run: node tests/new_ui/model/courses_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { read, run, test } from "../page.mjs";
import { PERIODS, labels, state, sub } from "./data.mjs";

test("coursesOf groups assignments in state order, empty slots included", () => {
  const c = NM.coursesOf(state);
  assert.strictEqual(c.length, 1);
  assert.deepStrictEqual(c[0].assignments.map((a) => a.id), ["la0", "la1", "la2"]);
  assert.strictEqual(c[0].name, "אלגברה לינארית");
  assert.strictEqual(c[0].folder, "Linear Algebra");  // the course settings are asked by it
});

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
const LA = { ...NONE, year: "2026-2027", semester: "A", courseId: "c2", assignmentId: "c2a1" };   // a course and an assignment the person chose

test("courseName: the last part of a course id, as paths.course_name", () => {
  assert.strictEqual(NM.courseName("2026-2027/A/Linear Algebra"), "Linear Algebra");
  assert.strictEqual(NM.courseName("Linear Algebra"), "Linear Algebra");
  assert.strictEqual(NM.courseName("2026-2027\\A\\Linear Algebra/"), "Linear Algebra");
  assert.strictEqual(NM.courseName(null), "");
  const PY = read("moodle", "paths.py");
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
test("the first load opens no course, in the semester of the last pull", () => {
  assert.strictEqual(NM.lastPulled(SEM).id, "c2a1");
  const sel = NM.settle(SEM, NONE);
  assert.deepStrictEqual([sel.courseId, sel.assignmentId, sel.picking], [null, null, true]);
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
test("no course is open after noCourse: the period stays, and another period does not bring the course back", () => {
  const out = NM.noCourse(SEM, LA);
  assert.deepStrictEqual(out, { ...NONE, year: "2026-2027", semester: "A", picking: true });
  assert.deepStrictEqual(NM.settle(SEM, out), out);                                              // also after the next load
  assert.strictEqual(NM.goToPeriod(SEM, out, "2025-2026", "B").courseId, null);
  assert.strictEqual(NM.chooseLine(SEM, out)[0], "יש לבחור קורס");
  assert.deepStrictEqual(NM.noCourse({}, NONE), { ...NONE, picking: true });
});
test("placeOf and openPlace: what was open opens again by its folders, also when the ids moved", () => {
  const place = NM.placeOf(SEM, LA);
  assert.deepStrictEqual(place, { course: "2026-2027/A/Linear Algebra", assignment: "Assignment 1 - Vectors" });
  const moved = { ...SEM, courses: SEM.courses.map((c) => ({ ...c, id: `n${c.id}` })), assignments: SEM.assignments.map((a) => ({ ...a, id: `n${a.id}`, courseId: `n${a.courseId}` })) };
  assert.deepStrictEqual(NM.openPlace(moved, NONE, place), { ...LA, courseId: "nc2", assignmentId: "nc2a1" });
  // a course with no assignment chosen, and what is not here any more
  const dm = NM.chooseCourse(SEM, NONE, "c1");
  assert.deepStrictEqual(NM.openPlace(SEM, NONE, NM.placeOf(SEM, dm)), dm);
  assert.strictEqual(NM.openPlace(SEM, NONE, { course: "2026-2027/A/Linear Algebra", assignment: "Assignment 9" }).assignmentId, null);
  assert.strictEqual(NM.openPlace(SEM, NONE, { course: "2024-2025/A/x", assignment: null }), NONE);
  assert.strictEqual(NM.placeOf(SEM, NONE), null);
});
test("the first load skips a trial course, also when it was pulled last", () => {
  const trial = { id: "c3", name: "שירה ומתן", folder: "2026-2027/C/Shira and Matan", year: "2026-2027", semester: "C" };
  const work = { id: "c3a1", courseId: "c3", folder: "Assignment 1", title: "עותק לניסיון", pulledAt: "2026-12-30T21:01", subs: [sub("0001", "pulled")] };
  const both = { ...SEM, courses: [...SEM.courses, trial], assignments: [...SEM.assignments, work] };
  assert.strictEqual(NM.lastPulled(both).id, "c2a1");
  assert.strictEqual(NM.settle(both, NONE).semester, "A");
  // chosen by hand it stays, and with no other course it is the one
  assert.strictEqual(NM.settle(both, { ...NONE, courseId: "c3", assignmentId: "c3a1" }).assignmentId, "c3a1");
  assert.strictEqual(NM.lastPulled({ courses: [trial], assignments: [work] }).id, "c3a1");
  // the current site skips the same courses
  const list = (s) => /TRIAL_COURSES = (\[[^\]]*\])/.exec(s)[1];
  assert.strictEqual(list(read("website", "app.js")), list(read("website", "new", "model", "courses.js")));
});
test("settle keeps what is chosen, and while picking chooses nothing", () => {
  const chosen = { ...NONE, courseId: "c0", assignmentId: "c0a0" };
  assert.deepStrictEqual(NM.settle(SEM, chosen), chosen);
  // gone (renamed on another computer): the course's current assignment; the course itself gone: none, in the same semester
  const gone = NM.settle(SEM, { ...NONE, courseId: "c2", assignmentId: "c9a9" });
  assert.deepStrictEqual([gone.courseId, gone.assignmentId], ["c2", "c2a1"]);
  assert.deepStrictEqual(NM.settle(SEM, { ...NONE, year: "2025-2026", semester: "B", courseId: "c9", assignmentId: "c9a9" }),
    { ...NONE, year: "2025-2026", semester: "B", picking: true });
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
  const open = NM.pickers(SEM, LA);
  assert.deepStrictEqual(labels(open.year), ["2025-2026", "*2026-2027"]);
  assert.deepStrictEqual(labels(open.semester), ["*סמסטר א׳", "סמסטר ב׳", "סמסטר קיץ"]);
  assert.deepStrictEqual(open.semester.options.map((o) => o.value), ["A", "B", "C"]);
  assert.deepStrictEqual(labels(open.course), ["מתמטיקה בדידה", "*אלגברה לינארית"]);
  assert.deepStrictEqual(labels(open.assignment), ["הגשה 0 - קבוצות", "*הגשה 1 - וקטורים", "הגשה 2 (עוד לא נמשכה)"]);
  assert.deepStrictEqual([open.year.disabled, open.semester.disabled, open.course.disabled, open.assignment.disabled], [false, false, false, false]);
  assert.deepStrictEqual(labels(NM.pickers(SEM, NM.settle(SEM, NONE)).course), ["*?יש לבחור קורס…", "מתמטיקה בדידה", "אלגברה לינארית"]);  // the first load
  const sel1 = NM.goToPeriod(SEM, LA, "2025-2026", "B");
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

await run();
