// A course of "רק הערות, בלי ציון": every assignment of it comes with `feedbackOnly` (dashboard/actions.py), and no screen shows
// a grade, an average or points. Each section has a level instead, the ✓ / ✓✗ / ✗ drawn on the marked work
// (grading/grade.py check_kind); the points behind it are the system's own and nobody sees them.
export const noGrade = (a) => !!(a && a.feedbackOnly);
export const LEVELS = { full: ["✓", "תקין"], half: ["✓✗", "יש מה לתקן"], zero: ["✗", "שגוי או חסר"] };
// the level of p points out of max, "" when there are none yet
export const levelOf = (p, max) => (p == null || p === "" || !Number.isFinite(Number(p)) ? ""
  : Number(p) >= Number(max) && Number(max) > 0 ? "full" : Number(p) <= 0 ? "zero" : "half");
// the points behind a level that a person picks; a section that is partly right already keeps its own
export const levelPoints = (level, max, was) => (level === "full" ? Number(max) : level === "zero" ? 0
  : levelOf(was, max) === "half" ? Number(was) : Math.max(0.5, Math.round(Number(max)) / 2));
// how a note weighs on its section, from the points it takes: a note only, something to fix, or the whole section
export const noteLevel = (deduct, max) => ({ full: "full", half: "half", zero: "zero" })[levelOf(Number(max) - (Number(deduct) || 0), max)];
export const NOTE_LEVELS = { full: "הערה בלבד", half: "יש מה לתקן", zero: "הסעיף שגוי או חסר" };
// how many sections of a work are right: [right, all]
export const okSections = (a, sub) => {
  const q = (sub && sub.q) || [], rubric = (a && a.rubric) || [];
  return [q.filter((p, i) => rubric[i] && levelOf(p, rubric[i].points) === "full").length, q.length];
};
