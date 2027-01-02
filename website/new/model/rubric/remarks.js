// Remarks on the rubric and the committee's rounds on them (rubric/remarks.py, rubric/rounds.py).

export const REMARK_MAX = 1000;                               // characters of a remark (remarks.MAX_TEXT)
export const ROUND_COST = "≈ 10–30K טוקנים";                   // rubric.rounds.ROUND_COST, as measured; shown before the click (ruling 12: whoever clicks pays)
const REMARK_SOURCES = { review: "מהבדיקה", sample: "מעבודה שהוועדה בדקה", rubric: "מהמסך" };
export const remarkSource = (s) => REMARK_SOURCES[s] || "";
// what a typed remark may be: a line saying why not, or "" when it can be sent
export function remarkCheck(text) {
  const t = String(text == null ? "" : text).trim();
  if (!t) return "כותבים מה לשנות במכוון";
  return t.length > REMARK_MAX ? `ההערה ארוכה מדי: ${t.length} תווים, עד ${REMARK_MAX}` : "";
}
// where a remark is about, in a few words: "עבודה 0003 · דף קבוצות 11 · סעיף א"
export const remarkWhere = (r) => [r && r.number ? `עבודה ${r.number}` : "", r && r.q ? r.q : "", r && r.letter ? `סעיף ${r.letter}` : ""].filter(Boolean).join(" · ");
// the body of POST api/new/rubric/remark from a typed remark ({text, q, letter}); empty fields are left out
export function remarkBody(A, d, source) {
  const out = { course: A.courseFolder, assignment: A.folder, text: String(d.text || "").trim(), source: source || "rubric" };
  for (const k of ["number", "q", "letter"]) if (d[k] != null && String(d[k]).trim() !== "") out[k] = String(d[k]).trim();
  return out;
}
// the body of POST api/new/rubric/note-why: why a note of the system is not good, for the whole course (rubric/taught.py).
// `to` tells the two apart while they wait in one queue; `missed`: the note is the person's own, the system did not write it
export function teachBody(A, d) {
  const b = { to: "course", course: A.courseFolder, assignment: A.folder, text: String(d.text || "").trim(), note: String(d.note || "").trim() };
  for (const k of ["number", "q"]) if (d[k] != null && String(d[k]).trim() !== "") b[k] = String(d[k]).trim();
  return d.missed ? { ...b, missed: true } : b;
}
// The remarks waiting to be sent (what a person explained at a note, and its send was refused): a list of whole request bodies,
// kept by app.js in localStorage. Pure: every function returns a new list.
const pendingKey = (b) => [b.to || "", b.note || "", b.course, b.assignment, b.number || "", b.q || "", b.letter || "", b.source || "", String(b.text || "").trim()].join("\u0001");
const pendingValid = (b) => !!(b && typeof b === "object" && String(b.text || "").trim() && b.course && b.assignment);
// `body` added once: the same remark twice (a double click, a retry of the same save) is one entry
export function pendingAdd(queue, body) {
  const q = (queue || []).filter(pendingValid);
  return pendingValid(body) && !q.some((x) => pendingKey(x) === pendingKey(body)) ? [...q, body] : q;
}
// the ones of this course and assignment (the rubric screen shows only its own; one for the whole course is not the rubric's)
export const pendingFor = (queue, course, assignment) => (queue || []).filter((b) => pendingValid(b) && b.to !== "course" && b.course === course && b.assignment === assignment);
// after sending `body` the answer was `status` (0 = no answer, 200 = saved) and `data` (the server's answer): it goes only when it is saved
// or when the server says the text itself can never be accepted (400 with kind "content"). A 409 (conflict copy, who holds it), a 500,
// no answer and any 400 that is not about the content (an unreadable remarks file, still syncing) keep it for the next try.
export function pendingAfterSend(queue, body, status, data) {
  const done = status === 200 || (status === 400 && !!data && data.kind === "content");
  return (queue || []).filter((x) => !(done && pendingKey(x) === pendingKey(body)));
}
// one patch of a round as a line, as the skill's apply_patches prints it: "+ added row", "~ reworded row", "* note"
export function patchLine(p) {
  p = p || {};
  const where = [p.q, p.letter].filter((x) => x != null && String(x).trim() !== "").join(" ");
  if (p.action === "add") return `שורה חדשה, ${where}: ${p.desc} (${p.type}, מורידים ${p.regular})`;
  if (p.action === "reword") return `ניסוח חדש, ${where}: ${p.old_desc} ← ${p.desc}`;
  if (p.action === "note") return `הערה לסעיף, ${where}: ${p.note}`;
  if (p.action === "points" && p.desc) return `שינוי הורדה, ${where}: ${p.desc}: ${p.was != null && p.was !== "" ? `במקום ${p.was} מורידים ${p.regular}` : `מורידים ${p.regular}`}`;
  return `? ${where}: ${p.action || ""}`;
}
// the patches of a round a person may still tick (the indexes the server takes), and the ones already in the draft
export const patchesLeft = (round) => ((round && round.patches) || []).map((_, i) => i).filter((i) => !((round.accepted || []).includes(i)));
// the yes before a round: the cost first, then the question
export const roundAsk = (n) => `${ROUND_COST} מהמנוי של Claude שלך, בדרך כלל כמה דקות. אפשר לצאת מהעמוד.\n\nלכנס את הוועדה על ${n} ${n === 1 ? "הערה" : "הערות"}?`;
// what the committee said, by voice: the names in Hebrew, and without the answer's own fields when a voice repeats them
const VOICES = { solver: "הפותר", student: "הסטודנט", lecturer: "המרצה", ta: "המתרגל", grader: "הבודק" };
export const voicesText = (text) => String(text || "").split("\n").filter((l) => !/^\s*(patches|questions)\s*:\s*\[/.test(l))
  .map((l) => l.replace(/^(\s*\**)(solver|student|lecturer|ta|grader)(?=\**\s*:)/i, (_, a, who) => a + VOICES[who.toLowerCase()])).join("\n").trim();
