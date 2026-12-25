// Made-up assignments, works and people that the tests of more than one file use. Fake data only.
import { read } from "../page.mjs";

export const sub = (id, status, extra = {}) => ({ id, status, q: [], score: null, approved: false, reviewKind: "", marks: [], ...extra });
export const state = {
  courses: [{ id: "la", name: "אלגברה לינארית", folder: "Linear Algebra" }],
  assignments: [
    { id: "la0", courseId: "la", empty: true, subs: [] },
    { id: "la1", courseId: "la", noRubric: true, rubric: [], subs: [sub("0001", "pulled")] },
    { id: "la2", courseId: "la", noRubric: false, rubric: [{ label: "1", points: 50 }], subs: [
      sub("0001", "pulled"), sub("0002", "graded", { score: 80, approved: true }),
      sub("0003", "returned", { score: 90 }), sub("0004", "graded", { score: 70, reviewKind: "unreadable" })] },
  ],
};
export const nums = (xs) => xs.map((s) => s.id);
export const A8 = { courseFolder: "Linear Algebra", folder: "Assignment 0", maxGrade: 100,
  rubric: [{ label: "11", points: 25 }, { label: "12", points: 25 }, { label: "6", points: 50 }] };
export const box = (y) => ({ x0: 100, y0: y, x1: 900, y1: y + 60 });
export const S8 = { id: "0004", status: "graded", score: 80, approved: false, feedback: "עבודה טובה.", comments: ["a", "b", "c"],
  q: [20, 25, 35], marks: [
    { page: 1, ...box(150), text: "חסר נימוק", part: "11", deduct: 5 },
    { page: 2, ...box(600), text: "טעות חישוב", part: "6", deduct: 10 },
    { page: 2, ...box(800), text: "גם כאן", part: "6", deduct: 5 },
    { page: 1, x0: 10, y0: 10, x1: 12, y1: 70, text: "צר", part: "12", deduct: 0 }] };
export const csRead = (over = {}) => ({ level: "normal", ignore: { calc: false, copy: false }, moodle: { mode: "grade", fixed: null, table: [] },
  learned: [], free: { text: "" }, at: null, by: null, ...over });
export const EVERY = ["pull", "grade", "review", "rubric", "reports", "return"];  // moodle/access.py EDITOR_CAN
export const ME = {
  admin: { role: "admin", can: EVERY }, manager: { role: "manager", can: EVERY }, grader: { role: "editor", can: EVERY },
  gradeReview: { role: "editor", can: ["grade", "review"] }, viewer: { role: "viewer", can: [] },
};
export const ACCESS_JS = read("website", "access.js");
export const P = {
  admin: { email: "lecturer@example.com", name: "מרצה לדוגמה", role: "admin", courses: null, signedIn: true },
  manager: { email: "manager@example.com", name: "מנהלת לדוגמה", role: "manager", courses: ["Linear Algebra"], signedIn: false },
  grader: { email: "grader@example.com", name: "", role: "editor", courses: ["Linear Algebra", "Discrete Mathematics"], signedIn: true },
  everywhere: { email: "all@example.com", name: "בכל הקורסים", role: "editor", courses: null, signedIn: false },
};
export const MAIN_APP = read("website", "app.js");
export const PERIODS = ["2025-2026", "2026-2027"].flatMap((year) => ["A", "B", "C"].map((semester) => ({ year, semester, semesterTitle: "x" })));
export const labels = (pk) => pk.options.map((o) => `${o.selected ? "*" : ""}${o.placeholder ? "?" : ""}${o.label}`);
// a graded work of an assignment whose Moodle grade is by what was handed in (a real /api/state shape: rubric, coursePolicy
// with groups per rubric row, and per work q, score, courseGrade, submitted)
export const policyA = { id: "a3", courseFolder: "2026-2027/A/Linear Algebra", folder: "Assignment 3 - Linear Equations", maxGrade: 100,
  rubric: [{ label: "דף 1", points: 25 }, { label: "דף 2", points: 25 }, { label: "דף 3", points: 25 }, { label: "דף 4", points: 25 }],
  coursePolicy: { perQuestion: "any", groups: ["דף 1", "דף 2", "דף 3", "דף 4"] } };
export const gradedWithCourseGrade = { id: "0004", status: "graded", score: 80, q: [20, 20, 20, 20], courseGrade: 100, submitted: [true, true, true, true],
  comments: ["", "", "", ""], marks: [], feedback: "", approved: false, reviewKind: "" };
// the shapes the server really returns: /api/state (an assignment: id, courseId, course, courseFolder, folder, title, subs
// with a status) and datastore.doctor.check(...).as_dict() (course, folder, moodle_id, checked_at, summary, fixable, problems)
export const SYNC_COURSE = "2026-2027/A/Linear Algebra", SYNC_A0 = "Assignment 0 - Sets and Complex Numbers";
export const doctor = (folder, problems, fixable = []) => ({ course: SYNC_COURSE, folder, moodle_id: "99000001", checked_at: "2026-12-23T10:00:00",
  summary: { reject: problems.filter((p) => p.level === "reject").length, warn: problems.filter((p) => p.level === "warn").length, info: problems.filter((p) => p.level === "info").length },
  fixable, problems });
export const STUCK = { code: "stale_lock", message: "Pull in progress.txt: נעילה של יוסי (PC-2) בלי דופק 120 דקות (תקועה)", level: "warn", where: "Pull in progress.txt", number: null };
export const IA0 = { courseFolder: SYNC_COURSE, folder: SYNC_A0 }, IA1 = { courseFolder: SYNC_COURSE, folder: "Assignment 1 - Vectors" };
