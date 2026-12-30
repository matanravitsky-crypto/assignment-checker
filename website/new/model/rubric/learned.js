// The rules that the system proposes to add to the course (rubric/learned.py).

// the source of one proposal in a line: where it came from, never a work's number (the server sends counts, labels and assignment names)
const hwOf = (folder) => String(folder || "").replace(/^Assignment (\d+).*$/, "הגשה $1");
export const proposalLine = (p) => (p.kind === "edits"
  ? `בשאלה ${p.label} (${hwOf(p.from)}) הניקוד ${p.direction === "up" ? "הועלה" : "הורד"} בבדיקה ב-${p.count} עבודות`
  : p.kind === "note" ? [p.label ? `${p.label} (${hwOf(p.from)})` : hwOf(p.from), p.missed ? "הערה שהמערכת פספסה" : "הערה לא טובה של המערכת", p.by].filter(Boolean).join(" · ")
  : `${p.label ? `בשאלה ${p.label} (${hwOf(p.from)})` : `ב${hwOf(p.from)}`} הוכרע לכל הקורס`);
// may this person accept or dismiss a course's proposals: with no permissions list (me null) everyone; the admin; a course manager OF THIS
// course (me.manages with no list of courses = all of them). The server is the gate (permissions.COURSE_MANAGE); this only hides the buttons
export const learnedMay = (me, courseFolder) => {
  if (!me || me.role === "admin") return true;
  const name = String(courseFolder || "").split("/").pop();
  return me.manages === true && (me.courses == null || (Array.isArray(me.courses) && me.courses.includes(name)));
};
export const WAITING_FOR_MANAGER = "מחכה למנהל הקורס";
