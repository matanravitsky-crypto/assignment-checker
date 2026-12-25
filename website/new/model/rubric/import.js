// Bringing in a rubric that exists already (rubric/importing.py).
import { num, plural, thousands } from "../text.js";

export const IMPORT_ACCEPT = [".pdf", ".png", ".jpg", ".jpeg", ".docx", ".md", ".txt"];       // importing.ACCEPT
export const IMPORT_MAX = 30000000;                                                         // importing.MAX_BYTES
const extOf = (name) => { const m = /(\.[^.\\/]+)$/.exec(String(name == null ? "" : name).trim()); return m ? m[1].toLowerCase() : ""; };
// "" when the file may be sent, else the line saying why not (the server checks the same again)
export function importCheck(name, size) {
  const ext = extOf(name);
  if (!String(name || "").trim() || String(name).trim().startsWith(".") && !String(name).slice(1).includes(".")) return "לקובץ אין שם";
  if (!IMPORT_ACCEPT.includes(ext)) return `סוג הקובץ ${ext || "(בלי סיומת)"} לא נתמך. אפשר: ${IMPORT_ACCEPT.join(" ")}`;
  if (!(Number(size) > 0)) return "הקובץ ריק";
  return Number(size) > IMPORT_MAX ? "הקובץ גדול מדי (עד 30 MB)" : "";
}
// The tokens one transcription takes, estimated from the file's size alone (the browser does not count pages): 6,000 for the brief
// and the answer's shape; a PDF page (about 150 KB) 3,000 (read as an image, written back as text); an image one page; text read once and written
// once, about 3 bytes a token (a Word file's size is its compressed XML: it counts as much as that). Rounded up to a thousand.
export function importTokens(name, size) {
  const ext = extOf(name), n = Math.max(0, Number(size) || 0);
  let t;
  if (ext === ".pdf") t = 6000 + 3000 * Math.max(1, Math.ceil(n / 150000));
  else if ([".png", ".jpg", ".jpeg"].includes(ext)) t = 9000;
  else t = 6000 + 2 * Math.ceil(n / 3);
  return Math.ceil(t / 1000) * 1000;
}
// a round changes the table of a rubric that was built; an imported draft is a text, and a person changes it
export const IMPORT_FIX_LINE = "במחוון מיובא אין סבב ועדה: מתקנים את הטקסט של המחוון למעלה, שומרים, ואז מסירים את ההערה.";
// "" when a round of the committee can run on this rubric, else the line that says how it changes
export const noRound = (r) => (r && r.imported ? REIMPORT_LINE : r && r.draft && r.draft.kind === "imported" ? IMPORT_FIX_LINE : "");
export const REIMPORT_LINE = "זה מחוון מיובא: אין לו טבלה לפתוח ולא סבב הערות. הוא משתנה בייבוא מחדש של קובץ חדש.";
export const importCostLine = (name, size) => `≈ ${thousands(importTokens(name, size))} טוקנים מהמנוי של Claude שלך, בדרך כלל כמה דקות.`;
// the yes before the transcription: the cost first (whoever clicks pays), then the question; a stopped import starts over (the draft that is there goes aside, not away)
export const importAsk = (name, size, restart) => `${importCostLine(name, size)} אפשר לצאת מהעמוד.\n\n${restart ? "הטיוטה הקיימת תעבור הצידה (לא תימחק). " : ""}לתמלל את ${name} ולהפוך אותו לטיוטה?`;
// the import's points table against what grading uses now (expected = {label of the assignment: points}); `kind` says what a row is:
// same, differs (a points change: approve asks for a yes with the number of works), unmatched (blocks), missing (the rubric does not mention it)
// or new (the details have no questions yet: the approve writes these there, info.writes)
export function importRows(info, expected) {
  const now = expected || {}, rows = [], seen = new Set();
  if (info && info.writes && !Object.keys(now).length) {
    return info.writes.map((p) => ({ label: p.label, match: p.label, got: Number(p.points), expected: null, ok: true, kind: "new" }));
  }
  for (const p of (info && info.points) || []) {
    const got = Number(p.points), exp = p.match != null && now[p.match] != null ? Number(now[p.match]) : null;
    if (p.match != null) seen.add(p.match);
    rows.push({ label: p.label, match: p.match == null ? null : p.match, got, expected: exp, ok: exp != null && exp === got,
      kind: exp == null ? "unmatched" : exp === got ? "same" : "differs" });
  }
  for (const label of Object.keys(now)) if (!seen.has(label)) rows.push({ label, match: label, got: null, expected: Number(now[label]), ok: false, kind: "missing" });
  return rows;
}
// what the approve writes in the assignment's details from the rubric ("" when they stay as they are)
export function importWritesLine(info) {
  const w = (info && info.writes) || [];
  if (!w.length) return "";
  const what = `${plural(w.length, "סעיף אחד", "סעיפים")}, ${num(w.reduce((a, p) => a + num(p.points), 0))} נקודות`;
  return Object.keys(info.now || {}).length ? `באישור ייכתב בפרטי המטלה הניקוד של כל סעיף, מהמחוון (${what}).`
    : `בפרטי המטלה עוד אין שאלות וניקוד. האישור ימלא אותם מהמחוון (${what}): אין צורך להקליד כלום.`;
}
