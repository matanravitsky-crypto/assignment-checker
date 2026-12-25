// The copying check (copying/check.py).

// the words of copying/check.py KIND_TEXT, same keys in the same order (a test compares them)
export const COPY_KIND = {
  file: "אותו קובץ בדיוק",
  doc_id: "אותו מזהה מסמך פנימי (נוצרו מאותו מסמך)",
  author: "אותו מחבר במטא-דאטה של ה-PDF",
  created: "אותו רגע יצירה במטא-דאטה של ה-PDF",
  page: "עמוד זהה (אותה סריקה או תמונה)",
  text: "עמוד עם כמעט אותו טקסט",
};
// What the copying panel shows: a = the assignment ({copying, coursePolicy, courseFolder, folder}), job = GET api/copying
// ({running, done, total, course, assignment}). state: "running" (the job is this assignment's), "never" (no report),
// "stale" (files came or changed since it ran), else "done". warnPolicy: in a course whose Moodle grade is by what was
// handed in (identical work = 0), a check that never ran or is behind means no work is zeroed for copying (plan ruling H1)
export function copyingView(a, job) {
  const rep = (a && a.copying) || null, policy = !!(a && a.coursePolicy);
  const mine = !!(job && job.running && job.course === a.courseFolder && job.assignment === a.folder);
  const behind = !rep || !!rep.stale;
  const state = mine ? "running" : !rep ? "never" : rep.stale ? "stale" : "done";
  const text = state === "running" ? `נבדקו ${job.done || 0} מתוך ${job.total || 0}…`
    : state === "never" ? "בדיקת ההעתקות עוד לא רצה במטלה הזו."
    : state === "stale" ? `הגיעו הגשות או שינויים מאז הבדיקה האחרונה: ${rep.summary || ""}` : (rep.summary || "");
  const pairs = ((rep && rep.pairs) || []).map((p) => ({
    a: p.a, b: p.b, strong: p.level === "strong",
    why: (p.reasons || []).map((r) => COPY_KIND[r.kind] || r.kind).join(", "),
  })).sort((x, y) => Number(y.strong) - Number(x.strong));  // stable: the server's order inside each level
  return { state, text, pairs, warnPolicy: policy && behind };
}
