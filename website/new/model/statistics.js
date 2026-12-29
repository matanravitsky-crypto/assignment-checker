// The statistics screen, and what is read from the statistics database (GET api/stats).
import { isGraded, subsOf } from "./assignments.js";
import { round } from "./text.js";

export const gradesOf = (a) => subsOf(a).filter(isGraded).map((s) => s.score)
  .filter((x) => x !== null && x !== undefined && x !== "" && Number.isFinite(Number(x))).map(Number);
export const mean = (xs) => (xs.length ? round(xs.reduce((p, q) => p + q, 0) / xs.length, 1) : null);
export const median = (xs) => {
  if (!xs.length) return null;
  const s = [...xs].sort((p, q) => p - q), m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
};
// the statistics screen and the lecturers' report (H2, H3).
// GET api/stats gives one entry per assignment of every semester (stats/compute.py: numbers only). An assignment's is the one
// of its course id and folder: the same folder name in two semesters is two entries
export const statsOf = (list, a) => ((list || []).find((s) => a && s.course === a.courseFolder && s.folder === a.folder)) || null;
const statNum = (x) => (x == null || !Number.isFinite(Number(x)) ? "—" : String(Number(x)));
// the six tiles of the screen, as the current site's statsDetailHTML words them
export function statsTiles(S, bare = false) {
  const g = S.grade || {}, k = S.counts || {}, max = Number(S.max_grade) || 0;
  const tiles = [
    { label: "נבדקו", value: `${k.graded ?? 0}/${k.submitted ?? 0}`, sub: k.submitted ? `${Math.round((100 * k.graded) / k.submitted)}% מההגשות` : "", warn: false },
    { label: "ממוצע", value: statNum(g.mean), sub: `מתוך ${statNum(max)}`, warn: false },
    { label: "חציון", value: statNum(g.median), sub: g.sd != null ? `סטיית תקן ${statNum(g.sd)}` : "", warn: false },
    { label: "עוברים", value: g.pass_pct != null ? `${g.pass_pct}%` : "—", sub: `ציון ${statNum(0.6 * max)} ומעלה`, warn: false },
    { label: "לבדיקה ידנית", value: String(k.needs_review ?? 0), sub: k.failed ? `${k.failed} נכשלו` : "מקרים לאדם", warn: (k.needs_review || 0) > 0 },
    { label: "אושרו", value: `${k.approved ?? 0}/${k.graded ?? 0}`, sub: bare ? "עבודות שאדם אישר" : "ציונים שאדם אישר", warn: false },
  ];
  return bare ? tiles.filter((t) => !["ממוצע", "חציון", "עוברים"].includes(t.label)) : tiles;   // "רק הערות, בלי ציון"
}
// the grade histogram: a bin that ends at 60% of the maximum or lower is low (red)
export const histBars = (S) => {
  const H = ((S.grade || {}).histogram) || { bins: [], counts: [] }, max = Number(S.max_grade) || 0;
  return H.bins.map((b, i) => ({ from: b.from, to: b.to, count: H.counts[i] || 0, low: b.to <= 0.6 * max }));
};
// the common mistakes of the assignment, one row per kind: the same wording in several questions is one row, with the
// questions it was made in. The count is cases (a work that made it in two questions counts twice). Most common first
// (then the question), at most n
export const topMistakes = (S, n) => {
  const byText = new Map();
  ((S && S.per_question) || []).forEach((q) => (q.mistakes || []).forEach((m) => {
    const e = byText.get(m.text) || { text: m.text, qs: [], count: 0 };
    if (!e.qs.includes(q.index)) e.qs.push(q.index);
    e.count += m.count;
    byText.set(m.text, e);
  }));
  const all = [...byText.values()].map((e) => ({ ...e, qs: e.qs.sort((a, b) => a - b) })).sort((a, b) => b.count - a.count || a.qs[0] - b.qs[0]);
  return n == null ? all : all.slice(0, n);
};
const halfOf = (x) => Math.round(x * 2) / 2;
// the mistakes the graded works of the assignment have per question, as website/app.js mistakeStats: how many works, and
// what a mistake cost when it was the only one of its question (the median of those losses, in half points)
export function mistakeRows(a) {
  const qs = a.rubric || [], map = new Map();
  (a.subs || []).filter((s) => s.score != null && Array.isArray(s.mistakes) && s.mistakes.length).forEach((s) => s.mistakes.forEach((ms, qi) => (ms || []).forEach((text) => {
    const k = `${qi}|${text}`, e = map.get(k) || { q: qi, text, n: 0, losses: [] };
    e.n += 1;
    if (ms.length === 1 && s.q && qs[qi]) e.losses.push(Number(qs[qi].points) - Number(s.q[qi]));
    map.set(k, e);
  })));
  return [...map.values()].map((e) => {
    const known = ((qs[e.q] || {}).deductions || []).find((d) => d.text === e.text);
    return { q: e.q, text: e.text, count: e.n, ded: known ? known.points : e.losses.length ? halfOf(median(e.losses)) : null };
  }).sort((x, y) => y.count - x.count);   // stable: equal counts stay in the order they were first seen
}
