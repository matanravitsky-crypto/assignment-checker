// The window of "עריכת קורסים": a course, its semesters and its assignments, and the bodies of POST api/course.
import { coursesOf, SEM_TITLE, SEMESTERS, slotOf } from "./courses.js";

// The form is strings, as the fields give them: {year, semester, course ("" | "__new" | an existing name), name, title,
// count, start ("0" | "1" | null)}. `opts` is what GET api/course/options says (moodle/new_folders.options)
export const addInit = (opts, here) => ({
  year: here && (opts.years || []).includes(here.year) ? here.year : opts.nextYear,
  semester: (here && here.semester) || "A",
  course: "", name: "", title: "", count: "", start: null,
});
// read + refresh of the current site's dialog: how many assignments the course has in the period (null: none yet), the
// counts that may be chosen (an existing course only grows: from what it has), whether it can be sent, the line saying what is made
export function addCheck(opts, form) {
  const isNew = form.course === "__new";
  const known = (opts.courses || []).find((c) => c.name === form.course);
  const have = known ? (known.counts || {})[`${form.year}/${form.semester}`] ?? null : null;
  const count = Number(form.count) || 0;
  const max = opts.maxAssignments || 15;
  const counts = Array.from({ length: max }, (_, i) => i + 1).filter((n) => n >= (have ?? 1));
  const name = isNew ? String(form.name || "").trim() : form.course;
  const s = form.start == null || form.start === "" ? null : form.start;
  const parts = [];
  if (!(opts.years || []).includes(form.year)) parts.push(`שנה חדשה ${form.year} עם שלושת הסמסטרים`);
  parts.push(((opts.semesters || []).find((x) => x.id === form.semester) || {}).title || "");
  parts.push(name || "…");
  let ok = !!form.course && (!isNew || (name && String(form.title || "").trim())) && count > 0;
  if (have !== null) {
    ok = ok && count > have;
    parts.push(count > have ? `יתווספו ${count - have} מטלות` : "אין מה להוסיף");
  } else if (form.course) {
    ok = ok && s !== null;
    parts.push(count ? (s !== null ? `Assignment ${s}${count > 1 ? `–${Number(s) + count - 1}` : ""}` : `${count} מטלות`) : "…");
  }
  return { ok: !!ok, have, counts, preview: form.course ? `ייווצרו: ${parts.join(" › ")}` : "" };
}
// refresh's rebuilding of the count list: when what the course has in the period changed (its first possible count or
// its `have`), the count is what the course has, or the old one if it is still among the counts, else none
export function addSettle(opts, prev, next) {
  const a = addCheck(opts, prev), b = addCheck(opts, next);
  if (a.counts[0] === b.counts[0] && a.have === b.have) return next;
  const keep = b.counts.includes(Number(next.count)) ? String(next.count) : "";
  return { ...next, count: b.have !== null ? String(b.have) : keep };
}
// the body of POST api/course: start only for a course that is new in that period
export function addBody(opts, form) {
  const isNew = form.course === "__new", have = addCheck(opts, form).have;
  const s = form.start == null || form.start === "" ? null : form.start;
  return { year: form.year, semester: form.semester, name: isNew ? String(form.name).trim() : form.course,
    title: isNew ? String(form.title).trim() : "", count: Number(form.count) || 0, ...(s !== null && have === null && { start: Number(s) }) };
}
// the change handler of the current site: a new course whose name (English, any case) or Hebrew name is one that exists
// is that course (its other name comes from it). The same object when nothing matches
export function addResolve(opts, form) {
  const n = String(form.name || "").trim().toLowerCase(), t = String(form.title || "").trim();
  const cs = opts.courses || [];
  const known = (n && cs.find((c) => c.name.toLowerCase() === n)) || (t && cs.find((c) => c.title && c.title === t));
  return known ? { ...form, course: known.name, name: "", title: "" } : form;
}
// after POST api/course: the pickers go to the course, at the first assignment that was just made
export function addLanding(state, sel, res) {
  const c = coursesOf(state || {}).find((x) => x.folder === res.course);
  if (!c) return sel;
  const first = c.assignments.find((a) => (res.created || []).includes(a.folder)) || c.assignments[0] || null;
  return { ...sel, year: c.year, semester: c.semester, courseId: c.id, assignmentId: first ? first.id : null, picking: !first };
}
export const addToast = (res) => (res.createdCourse ? `הקורס נפתח, עם ${res.count} מטלות` : `נוספו ${(res.created || []).length} מטלות`);
// ---------- "עריכת קורסים": a course in chosen years and semesters, assignments that only grow (Matan, 2026-12-23) ----------
// The window of "הוספה" grown into a grid: a cell per year × semester, each ticked cell is one POST api/course in the shape
// addBody gives for one period. form: {course ("" | "__new" | a name), title, name, cells: {"<year>/<sem>": true},
// count (all ticked cells), over: {"<year>/<sem>": n} (one cell's own count), start ("0" | "1" | null)}
export const EDIT_NOT_ADMIN = "רק אדמין פותח קורסים ומטלות.";
export const editInit = (opts, here, courseName) => ({
  course: courseName || "", title: "", name: "",
  cells: courseName && here && here.year && here.semester ? { [`${here.year}/${here.semester}`]: true } : {},
  count: "", over: {}, start: null,
});
// every year that exists, oldest first, then the next one (new), once
export function editRows(opts) {
  const years = [...new Set(opts.years || [])].sort();
  const rows = years.map((year) => ({ year, isNew: false }));
  if (opts.nextYear && !years.includes(opts.nextYear)) rows.push({ year: opts.nextYear, isNew: true });
  return rows;
}
// the highest assignment number a course has in a period, from the state; null when the state does not hold the course there
function highestNumber(state, key, name) {
  const c = state && coursesOf(state).find((x) => x.folder === `${key}/${name}`);
  const nums = c ? c.assignments.map(slotOf).filter((n) => n !== null) : [];
  return nums.length ? Math.max(...nums) : null;
}
// what is ticked, what each cell would make, and every refusal (the server checks again): {ok, errs, lines}
// state: GET /api/state, which holds the assignment numbers (options only has counts): the server numbers a grown course on
// from its highest number + 1 (moodle/new_folders.add_course), so the label uses that; unknown there: no numbers in the label
export function editCheck(opts, form0, state) {
  const form = addResolve(opts, form0);           // a new course typed with a name that exists is that course
  const isNew = form.course === "__new";
  const known = (opts.courses || []).find((c) => c.name === form.course);
  const rows = editRows(opts), max = opts.maxAssignments || 15, errs = [], lines = [];
  const name = isNew ? String(form.name || "").trim() : form.course;
  if (!form.course) errs.push("צריך לבחור קורס, או קורס חדש.");
  if (isNew && !name) errs.push("חסר שם הקורס באנגלית: הוא שם התיקייה בדרייב.");
  if (isNew && !String(form.title || "").trim()) errs.push("חסר שם הקורס בעברית: הוא מוצג באתר.");
  const s = form.start == null || form.start === "" ? null : Number(form.start);
  let needStart = false;
  for (const { year, isNew: newYear } of rows) for (const semester of SEMESTERS) {
    const key = `${year}/${semester}`;
    if (!(form.cells || {})[key]) continue;
    const at = `${year} · ${SEM_TITLE[semester]}`;
    const raw = (form.over || {})[key] != null && (form.over || {})[key] !== "" ? form.over[key] : form.count;
    const count = Number(raw);
    const have0 = known ? (known.counts || {})[key] ?? null : null;
    const have = have0 === 0 ? null : have0;        // a course folder with no assignment yet starts its numbering like a new one
    if (!Number.isInteger(count) || count < 1 || count > max) { errs.push(`${at}: מספר המטלות הוא בין 1 ל-${max}.`); lines.push({ key, year, semester, count: 0, text: `${at} — …` }); continue; }
    let text;
    if (have !== null) {
      if (count <= have) errs.push(`${at}: אפשר רק להגדיל: שום דבר לא נמחק (יש ${have}).`);
      const top = highestNumber(state, key, name), a = top === null ? null : top + 1, z = top === null ? null : top + (count - have);
      text = `${at} — יתווספו ${top === null ? `${count - have} מטלות` : a === z ? `Assignment ${a}` : `Assignment ${a}–${z}`}`;
    } else {
      needStart = true;
      const range = s === null ? `${count} מטלות` : count === 1 ? `Assignment ${s}` : `Assignment ${s}–${s + count - 1}`;
      text = `${at} — ${have0 === 0 ? "מטלות ראשונות" : known ? "קורס חדש בתקופה" : "קורס חדש"}${newYear ? ", שנה חדשה" : ""}, ${range}`;
    }
    lines.push({ key, year, semester, count, text });
  }
  if (!lines.length) errs.push("צריך לסמן לפחות שנה וסמסטר אחד.");
  if (needStart && s === null) errs.push("צריך לבחור אם המטלות מתחילות ב-0 או ב-1.");
  return { ok: errs.length === 0, errs: [...new Set(errs)], lines };
}
// the bodies of POST api/course, one per line of the check, in its order
export function editBodies(opts, form0, state) {
  const form = addResolve(opts, form0);
  const known = (opts.courses || []).find((c) => c.name === form.course);
  const s = form.start == null || form.start === "" ? null : Number(form.start);
  return editCheck(opts, form, state).lines.map((l) => {
    const b = addBody(opts, { ...form, year: l.year, semester: l.semester, count: String(l.count) });
    // addBody sends no start where the course "has" 0 assignments (an empty folder): the server needs it there
    return known && (known.counts || {})[l.key] === 0 && s !== null ? { ...b, start: s } : b;
  });
}
// results: [{year, semester, res} | {year, semester, error}] → the lines to show, a cell at a time
export function editSummary(results) {
  const done = [], failed = [];
  for (const r of results || []) {
    const at = `${r.year} · ${SEM_TITLE[r.semester] || r.semester}`;
    if (r.error) failed.push(`${at} — ${r.error}`);
    else done.push(`${at} — נפתחו ${((r.res && r.res.created) || []).length} מטלות`);
  }
  return { done, failed };
}
