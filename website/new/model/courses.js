// Years, semesters and courses, and what is chosen in the four pickers at the top.
import { currentOf, subsOf } from "./assignments.js";

// a course's id is "<year>/<semester>/<course>" (paths.course_id, `folder` in /api/state); its NAME, the last part, is
// what the permissions list holds, valid in every semester (paths.course_name: a plain name stays as it is)
export const courseName = (id) => String(id == null ? "" : id).replace(/\\/g, "/").replace(/\/+$/, "").split("/").pop();
// the year and semester of a course: from /api/state, or from its id when the answer has none
const periodOfCourse = (c) => {
  const parts = String((c && c.folder) || "").split("/");
  return { year: (c && c.year) || (parts.length === 3 ? parts[0] : null), semester: (c && c.semester) || (parts.length === 3 ? parts[1] : null) };
};
export const coursesOf = (state) => (state.courses || []).map((c) => ({
  id: c.id, name: c.name, folder: c.folder, ...periodOfCourse(c),
  assignments: (state.assignments || []).filter((a) => a.courseId === c.id),
}));

// years and semesters (#201), as the current site picks them (website/app.js: periodsList, viewPeriod,
// renderPickers, goToPeriod, chooseHTML and the default of loadLocal). The selection is {courseId, assignmentId,
// year, semester, picking, memory}: `picking` = after a move to a year or semester without what was open, the
// pickers ask "יש לבחור…" and nothing is chosen for the person; `memory` = the course name and assignment number
// that were open, to come back to them in a period that has them ----------
export const SEMESTERS = ["A", "B", "C"];
export const SEM_TITLE = { A: "סמסטר א׳", B: "סמסטר ב׳", C: "סמסטר קיץ" };  // paths.SEMESTER_NAMES
const periodKey = (p) => `${p.year}/${p.semester}`;
// every year/semester of the folder, also one with no course yet (state.periods); an answer without them: the courses'
export const periodsOf = (state) => {
  const given = ((state && state.periods) || []).filter((p) => p && p.year && p.semester);
  const list = given.length ? given : coursesOf(state || {}).filter((c) => c.year && c.semester);
  return [...new Map(list.map((p) => [periodKey(p), { year: p.year, semester: p.semester }])).values()];
};
export const yearsOf = (state) => [...new Set(periodsOf(state).map((p) => p.year))].sort();  // the oldest first
export const coursesIn = (state, period) => (period ? coursesOf(state).filter((c) => c.year === period.year && c.semester === period.semester) : []);
export const slotOf = (a) => { const m = /^Assignment (\d+)(?: - |$)/.exec((a && a.folder) || ""); return m ? Number(m[1]) : null; };
// courses for trying things out, by folder name: they do not decide in which semester the page opens.
// The same list is in website/app.js (loadLocal)
const TRIAL_COURSES = ["Shira and Matan"];
// the assignment of the last pull, in whatever year and semester; else the first with works; else the first.
// Trial courses are skipped, unless there is no other
export function lastPulled(state) {
  const every = (state && state.assignments) || [];
  const trial = new Set(((state && state.courses) || []).filter((c) => TRIAL_COURSES.includes(courseName(c.folder))).map((c) => c.id));
  const real = every.filter((a) => !trial.has(a.courseId));
  const all = real.length ? real : every;
  return all.filter((a) => a.pulledAt).sort((x, y) => String(y.pulledAt).localeCompare(String(x.pulledAt)))[0]
    || all.find((a) => subsOf(a).length) || all[0] || null;
}
// the year and semester shown: the chosen course's (a course is chosen only in the period shown); with none, the
// one picked; with nothing, the last period that has a course (else the last one)
export function viewPeriod(state, sel) {
  const ps = periodsOf(state), c = coursesOf(state || {}).find((x) => x.id === (sel && sel.courseId));
  if (c && c.year) return { year: c.year, semester: c.semester };
  if (sel && sel.year && SEMESTERS.includes(sel.semester) && ps.some((p) => p.year === sel.year)) return { year: sel.year, semester: sel.semester };
  const withCourses = ps.filter((p) => coursesIn(state, p).length);
  return (withCourses.length ? withCourses : ps).slice().sort((a, b) => periodKey(b).localeCompare(periodKey(a)))[0] || null;
}
// no course is open: the year and semester shown stay, and the person picks
export function noCourse(state, sel) {
  const p = viewPeriod(state, sel) || {};
  return { ...sel, year: p.year || null, semester: p.semester || null, courseId: null, assignmentId: null, picking: true, memory: null };
}
// what is open, by its folders (the ids move when a course is added), and the selection that opens it again
export function placeOf(state, sel) {
  const c = coursesOf(state || {}).find((x) => x.id === sel.courseId), a = c && c.assignments.find((x) => x.id === sel.assignmentId);
  return c ? { course: c.folder, assignment: a ? a.folder : null } : null;
}
export function openPlace(state, sel, place) {
  const c = coursesOf(state || {}).find((x) => x.folder === place.course), a = c && c.assignments.find((x) => x.folder === place.assignment);
  if (a) return chooseAssignment(state, sel, a.id);
  return c ? { ...chooseCourse(state, sel, c.id), assignmentId: null, picking: true } : sel;
}
// the selection after a load: what is chosen and still there stays, and only what is gone is dropped. Nothing chosen
// (the first load) = no course is open, in the year and semester of the last pull
export function settle(state, sel) {
  const cs = coursesOf(state || {}), all = (state && state.assignments) || [];
  const has = (id) => all.find((a) => a.id === id) || null;
  if (!cs.length) return { ...sel, courseId: null, assignmentId: null };
  if (sel.picking) {
    const courseId = cs.some((c) => c.id === sel.courseId) ? sel.courseId : null;
    const a = has(sel.assignmentId);
    return { ...sel, courseId, assignmentId: a && a.courseId === courseId ? a.id : null };
  }
  const c = cs.find((x) => x.id === sel.courseId), a = has(sel.assignmentId) || (c && currentOf(c.assignments));
  if (a) return { ...sel, courseId: a.courseId, assignmentId: a.id };
  if (c) return { ...sel, assignmentId: null, picking: true };  // a course with no assignment at all: pick one later
  const last = cs.find((x) => x.id === (lastPulled(state) || {}).courseId);
  return noCourse(state, last && !sel.year ? { ...sel, year: last.year, semester: last.semester } : sel);
}
// a course from the picker or its card: the assignment it is "at" (currentOf), else wait for a pick
export function chooseCourse(state, sel, courseId) {
  const c = coursesOf(state || {}).find((x) => x.id === courseId);
  const a = c ? currentOf(c.assignments) : null;
  return { ...sel, ...(c ? { year: c.year, semester: c.semester } : {}), courseId: c ? c.id : null, assignmentId: a ? a.id : null, picking: !a };
}
// an assignment from the picker or a row: its course with it
export function chooseAssignment(state, sel, id) {
  const a = ((state && state.assignments) || []).find((x) => x.id === id);
  const c = a && coursesOf(state).find((x) => x.id === a.courseId);
  return a ? { ...sel, ...(c ? { year: c.year, semester: c.semester } : {}), courseId: a.courseId, assignmentId: a.id, picking: false } : sel;
}
// another year or semester: the same course and the same assignment number there if they exist; if not, the pickers
// say "יש לבחור…" and do not choose for the person. A year has its three semesters even with no course in them
export function goToPeriod(state, sel, year, semester) {
  const here = viewPeriod(state, sel), cs = coursesOf(state || {});
  const sems = periodsOf(state).some((p) => p.year === year) ? SEMESTERS : [];
  const sem = sems.includes(semester) ? semester : here && sems.includes(here.semester) ? here.semester : sems[0];
  const open = cs.find((c) => c.id === sel.courseId);
  const memory = open ? { course: courseName(open.folder), number: slotOf(((state && state.assignments) || []).find((a) => a.id === sel.assignmentId)) }
    : sel.memory || null;
  const same = memory && memory.course ? cs.find((c) => c.year === year && c.semester === sem && courseName(c.folder) === memory.course) : null;
  const twin = same && memory.number != null ? same.assignments.find((a) => slotOf(a) === memory.number) : null;
  return { ...sel, year, semester: sem, memory, courseId: same ? same.id : null, assignmentId: twin ? twin.id : null, picking: !twin };
}
// the four pickers of the top bar: {year, semester, course, assignment}, each {options: [{value, label, selected,
// placeholder}], disabled}. A course or assignment that is not in the period shown is a placeholder "יש לבחור…"
export function pickers(state, sel) {
  const here = viewPeriod(state, sel), years = yearsOf(state), courses = coursesIn(state, here);
  const course = courses.find((c) => c.id === sel.courseId) || null;
  const list = course ? course.assignments : [];
  const chosen = list.find((a) => a.id === sel.assignmentId) || null;
  const opt = (value, label, selected) => ({ value, label, selected: !!selected });
  const hold = (label) => ({ value: "", label, selected: true, placeholder: true });
  const none = (label) => [{ value: "", label, selected: true, placeholder: true }];
  return {
    period: here,
    year: { options: years.length ? years.map((y) => opt(y, y, here && y === here.year)) : none("אין שנים"), disabled: years.length < 2 },
    semester: { options: here ? SEMESTERS.map((x) => opt(x, SEM_TITLE[x], x === here.semester)) : none("אין סמסטרים"), disabled: !here },
    course: { options: [...(course ? [] : [hold(courses.length ? "יש לבחור קורס…" : "אין קורסים בסמסטר הזה")]),
      ...courses.map((c) => opt(c.id, c.name, course && c.id === course.id))], disabled: !courses.length },
    assignment: { options: [...(chosen ? [] : [hold(!course ? "יש לבחור קורס קודם" : list.length ? "יש לבחור מטלה…" : "אין מטלות בקורס")]),
      ...list.map((a) => opt(a.id, `${a.title || a.folder}${a.empty ? " (עוד לא נמשכה)" : ""}`, chosen && a.id === chosen.id))],
      disabled: !course || !list.length },
  };
}
export const periodTitle = (p) => (p ? `${SEM_TITLE[p.semester] || p.semester} ${p.year}` : "");
// what a page that needs a course or an assignment says while none is chosen: [head, line] (website/app.js chooseHTML)
export function chooseLine(state, sel) {
  const here = viewPeriod(state, sel), where = periodTitle(here), inPeriod = coursesIn(state, here);
  const c = inPeriod.find((x) => x.id === sel.courseId);
  if (!inPeriod.length) return [`אין עדיין קורסים ב${where}`, "קורס נפתח ב״הקורסים שלי״, בכפתור ״עריכת קורסים״."];
  if (!c) return ["יש לבחור קורס", ""];
  if (c.assignments.length) return ["יש לבחור מטלה", ""];
  return [`ב${c.name} עוד אין מטלות`, "מטלות נפתחות ב״הקורסים שלי״, בכפתור ״עריכת קורסים״."];
}
