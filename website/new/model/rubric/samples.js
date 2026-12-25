// Five sample works graded by the draft (rubric/samples.py).

export const SAMPLE_COST = "≈ $0.6–1.1 לעבודה";              // rubric.samples.COST: shown before the click (ruling 12: whoever clicks pays)
// the yes before a run: the cost first, then how many works and that nothing is saved
export const samplesAsk = (n) => `${SAMPLE_COST} מהמנוי של Claude שלך, בערך 4–5 דקות לכולן. שום דבר לא נשמר בתיקיית המטלה ושום ציון לא נכתב.\n\nלבדוק ${Number(n) === 1 ? "עבודה אחת" : `${n} עבודות`} לפי הטיוטה?`;
// a sample whose grading would ask a person: a part that cannot be read (unsure), a reason to look, or not graded at all
const sampleFlagged = (r) => !!(r && (String(r.review || "").trim() || (Array.isArray(r.unsure) && r.unsure.some(Boolean)) || String(r.not_graded || "").trim()));
// the works of a sample run (results of GET samples), by number only: [{number, grade, flagged, notes}]
export function sampleRows(results) {
  return (Array.isArray(results) ? results : []).filter((r) => r && r.number)
    .map((r) => ({ number: String(r.number), grade: r.grade, flagged: sampleFlagged(r), notes: Array.isArray(r.marks) ? r.marks.length : 0 }));
}
// what the last sample run of this computer came to (GET samples' view without results = state.samples, and state.job):
// "none" | "running" | "touched" (Ruling T12-touched: kept, but those works' grading files changed meanwhile) | "error" |
// "stopped" | "interrupted" (not finished, no error, no stop and no job here: a crash, a closed laptop) | "done"
export function sampleRunState(sv, job) {
  const s = sv || {}, j = job || {};
  if (j.running && j.kind === "samples") return "running";
  if (s.touched) return "touched";
  if (s.error || (j.kind === "samples" && j.error)) return "error";
  if (!s.at) return "none";
  if (s.stopped) return "stopped";
  return s.finished ? "done" : "interrupted";
}
// a sample's marks as the work view draws them: [{key, i, m, page, n}], by page and then from the top, numbered from 1
export function sampleMarks(result) {
  const out = ((result && result.marks) || []).map((m, i) => ({ key: `s${i}`, i, m, page: Number(m.page) || 0 }));
  out.sort((a, b) => a.page - b.page || (Number(a.m.y0) || 0) - (Number(b.m.y0) || 0));
  out.forEach((x, k) => { x.n = k + 1; });
  return out;
}
// the samples that the build has read too, when too few works were left out of it
export function samplesSeenLine(v) {
  const seen = ((v && v.seen) || []).length, all = ((v && v.next) || []).length;
  return !seen ? "" : `${seen === all ? "כולן" : seen === 1 ? "אחת מהן" : `${seen} מהן`} ${seen === 1 && all !== 1 ? "שימשה" : "שימשו"} גם לבנייה, כי לא נשארו מספיק עבודות אחרות.`;
}
