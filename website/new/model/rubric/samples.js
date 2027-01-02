// The rounds of five works: the committee grades 5 works by the draft, the person corrects, and it takes 5 more (rubric/samples.py).
import { patchesLeft, patchLine } from "./remarks.js";

export const SAMPLE_COST = "≈ $0.6–1.1 לעבודה";              // rubric.samples.COST: shown before the click (ruling 12: whoever clicks pays)
const works = (n) => (n === 1 ? "עבודה אחת" : `${n} עבודות`);
const remarksOf = (n) => (n === 1 ? "את ההערה" : `את ${n} ההערות`);
// the one button of a round: `done` = a round was here already, `n` = works in the next one, `remarks` = the person's remarks that go first
export const roundLabel = (done, n, remarks) => `${remarks ? `לשלוח ${remarksOf(remarks)} ולעבור` : "לעבור"} על ${done && n > 1 ? `עוד ${n} עבודות` : works(n)}`;
// the yes before a round: the cost first, then what runs and that nothing is saved
export const samplesAsk = (n, remarks = 0) => `${SAMPLE_COST} מהמנוי של Claude שלך, ${remarks ? "5–10" : "4–5"} דקות. שום ציון לא נכתב.\n\n${remarks ? `לשלוח לוועדה ${remarksOf(remarks)}, ואז לבדוק` : "לבדוק"} ${works(n)} לפי הטיוטה?`;
// what a round of the committee did to the draft: the changes that went in, the ones that did not fit the table, and what it asks; null = no round yet
export function roundChanges(round) {
  if (!round) return null;
  const left = patchesLeft(round), lines = (round.patches || []).map(patchLine);
  return { n: round.n, done: lines.filter((_, i) => !left.includes(i)), left: left.map((i) => lines[i]), asks: round.questions || [] };
}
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
// what there is to know about the works of the next round: read by the build too, or in a round already (`again`: no others are left)
export function samplesSeenLine(v) {
  const all = ((v && v.next) || []).length, again = ((v && v.again) || []).length, seen = ((v && v.seen) || []).length;
  if (again) return again === all ? "כל העבודות כבר היו בסבב, ולכן חוזרים לראשונות." : `${again === 1 ? "אחת" : again} מהן כבר ${again === 1 ? "הייתה" : "היו"} בסבב, כי לא נשארו אחרות.`;
  return !seen ? "" : `${seen === all ? "כולן" : seen === 1 ? "אחת מהן" : `${seen} מהן`} ${seen === 1 && all !== 1 ? "שימשה" : "שימשו"} גם לבנייה, כי לא נשארו מספיק עבודות אחרות.`;
}
