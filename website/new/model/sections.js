// The sections of the open work: which of them this person already went over, where each one begins, and which comes next.
// No DOM here.
import { questionOf, shortLabels } from "./questions.js";

// one row per section of the assignment. seen: the labels marked as gone over; whole: the whole work was; places: where each
// answer begins (GET api/new/marked), or null; notes: the notes of the work. page 0: nothing says where the section is
export function sectionRows(A, { q = [], notes = [], seen = [], whole = false, places = [] } = {}) {
  const rubric = A.rubric || [], short = shortLabels(rubric.map((r) => r.label)), had = new Set(seen);
  return rubric.map((r, i) => {
    const mine = notes.filter((x) => questionOf(A, x.m.part) === i), at = places[i];
    const first = mine.filter((x) => x.page >= 1).sort((a, b) => a.page - b.page || a.m.y0 - b.m.y0)[0];
    const spot = at && at.page >= 1 ? { page: at.page, y: Number(at.y) || 0 } : first ? { page: first.page, y: Number(first.m.y0) || 0 } : { page: 0, y: 0 };
    return { i, label: r.label, short: short[i], done: whole || had.has(r.label), lost: q[i] != null && Number(q[i]) < Number(r.points), count: mine.length, ...spot };
  });
}

// the section after `at` (-1: none is open) that was not gone over yet, around to the first; null when none is left
export function nextLeft(rows, at = -1) {
  const left = rows.filter((r) => !r.done && r.i !== at);
  return left.find((r) => r.i > at) || left[0] || null;
}
// what one press does now: mark the section that is open (when it is not marked yet), and go on to `to`
export function sectionStep(rows, at = -1) {
  const here = rows[at];
  return { mark: here && !here.done ? here : null, to: nextLeft(rows, at) };
}

// the section that is being read: the last one that begins above the line. tops: where each begins, by i (none: not on a
// page). keep: the one that is open now stays when it begins beside that one, so two answers on one line don't jump
export function sectionAt(tops, line, keep = -1) {
  let at = -1;
  for (const [i, top] of Object.entries(tops)) if (top <= line && (at < 0 || top > tops[at])) at = Number(i);
  return at >= 0 && tops[keep] !== undefined && tops[keep] <= line && tops[at] - tops[keep] < 40 ? keep : at;
}

const NAMES = 5;
const names = (list) => list.slice(0, NAMES).map((r) => r.short).join(", ") + (list.length > NAMES ? ` ועוד ${list.length - NAMES}` : "");
// what is left, for whoever started marking sections; "" when nothing was marked, or nothing is left
export function leftLine(rows) {
  const left = rows.filter((r) => !r.done);
  if (!left.length || left.length === rows.length) return "";
  return left.length === 1 ? `נשאר סעיף אחד שעוד לא סימנת: ${left[0].short}.` : `נשארו ${left.length} סעיפים שעוד לא סימנת: ${names(left)}.`;
}
