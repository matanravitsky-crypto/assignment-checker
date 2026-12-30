// "פרטי המטלה" (dashboard/new_details.py, new_material.py): the form, what is wrong in it, and the body of its save.

// the labels grading gives the questions, as grading.question_labels: "<sheet> <number>"
export const labelsOf = (questions) => (Array.isArray(questions) ? questions : []).flatMap((q) => ((q && q.numbers) || []).map((n) => `${(q && q.sheet) || ""} ${n}`.trim()));
// what the person edits, from GET api/new/details: points as numbers, "" for a question with none yet
export const detailsDraft = (v) => ({
  questions: ((v && v.questions) || []).map((q) => ({ sheet: q.sheet, numbers: [...(q.numbers || [])] })),
  rules: [...((v && v.rules) || [])], maxGrade: v ? v.maxGrade : "",
  points: ((v && v.points) || []).map((p) => (p.points == null ? "" : p.points)), confirm: false,
});
// "" when this screen may write the points; else why not (the server's own words): the key's or the rubric's hold them
export const POINTS_KEY = "למטלה יש מכוון מהמרצה: הניקוד נלקח ממנו";
export const POINTS_TABLE = "במטלה יש מכוון: הניקוד נלקח ממנו; משנים אותו שם";
export const pointsLocked = (v) => (v && v.key ? POINTS_KEY : v && v.pedagogyRubric ? POINTS_TABLE : "");
// new questions, the points following their labels (a label that stays keeps its points, a new one has none)
export function detailsQuestions(d, questions) {
  const was = new Map(labelsOf(d.questions).map((l, i) => [l, d.points[i]]));
  return { ...d, questions, points: labelsOf(questions).map((l) => (was.has(l) ? was.get(l) : "")) };
}
// the first problem the server would refuse (its bounds: MAX_* in new_details.py), "" when none. With the view too,
// points that would be sent must be one for every question
export function detailsCheck(d, v) {
  const qs = d.questions || [];
  if (!qs.length || qs.length > 40) return "צריך בין 1 ל-40 דפים של שאלות";
  const asWere = v && sameQuestions(qs, v.questions || []);         // not sent: a rubric's questions may have no sheet's name ("8", "11")
  for (const q of asWere ? [] : qs) {
    const sheet = String(q.sheet || "").trim();
    if (!sheet || sheet.length > 60 || /[\r\n]/.test(sheet)) return "שם הדף צריך להיות שורה אחת של 1 עד 60 תווים";
    const n = q.numbers || [];
    if (!n.length || n.length > 40 || !n.every((x) => Number.isInteger(x) && x >= 1 && x <= 999)) return `${sheet}: צריך מספרי שאלות שלמים בין 1 ל-999`;
    if (new Set(n).size !== n.length) return `${sheet}: מספר שאלה כפול`;
  }
  const seen = new Set();
  for (const l of labelsOf(qs)) { if (seen.has(l)) return `סעיף כפול: ${l}`; seen.add(l); }
  if (d.rules.length > 30 || d.rules.some((r) => !String(r).trim() || String(r).trim().length > 500)) return "כללי ההגשה: עד 30, כל אחד טקסט של עד 500 תווים";
  const g = Number(d.maxGrade);
  if (d.maxGrade === "" || d.maxGrade == null || !Number.isFinite(g) || g < 1 || g > 1000) return "הציון המרבי צריך להיות מספר בין 1 ל-1000";
  const labels = labelsOf(qs);
  for (let i = 0; i < d.points.length; i++) {
    const p = d.points[i];
    if (p === "" || p == null) continue;
    if (!Number.isFinite(Number(p)) || Number(p) < 0.5 || Number(p) > 1000 || !Number.isInteger(Number(p) * 2)) return `הניקוד של ${labels[i] || "סעיף"} צריך להיות בין 0.5 ל-1000, בקפיצות של חצי נקודה`;
  }
  if (v && detailsSendsPoints(d, v)) {
    const miss = labels.filter((l, i) => d.points[i] === "" || d.points[i] == null);
    if (miss.length) return `חסר ניקוד ל${miss.join(", ")}`;
  }
  return "";
}
const sameList = (a, b) => a.length === b.length && a.every((x, i) => String(x) === String(b[i]));
const sameQuestions = (a, b) => a.length === b.length && a.every((q, i) => q.sheet === b[i].sheet && sameList(q.numbers || [], b[i].numbers || []));
const pointsOf = (v) => (v.points || []).map((p) => (p.points == null ? "" : p.points));
// the points go only where this screen writes them, when they changed (or the questions did, and the details keep points of their own)
export function detailsSendsPoints(d, v) {
  if (pointsLocked(v)) return false;
  const relabelled = !sameQuestions(d.questions, v.questions || []);
  return !sameList(d.points, pointsOf(v)) || (relabelled && (v.points || []).some((p) => p.from === "rubric"));
}
// the body of POST api/new/details: the course and assignment as the view echoes them, only what changed, `confirm`, and
// the two acknowledgements only when they are given (ack: the number of works graded; sumAck: the person ticked the scaling)
export function detailsBody(d, v, ack, sumAck) {
  const b = { course: v.course, assignment: v.assignment };
  if (!sameQuestions(d.questions, v.questions || [])) b.questions = d.questions.map((q) => ({ sheet: String(q.sheet).trim(), numbers: q.numbers }));
  if (!sameList(d.rules, v.rules || [])) b.rules = d.rules.map((r) => String(r).trim());
  if (Number(d.maxGrade) !== Number(v.maxGrade)) b.maxGrade = Number(d.maxGrade);
  if (detailsSendsPoints(d, v) && d.points.every((p) => p !== "" && p != null)) b.points = d.points.map(Number);
  if (d.confirm) b.confirm = true;
  if (ack != null) b.ack = ack;
  if (sumAck) b.sumAck = true;
  return b;
}
// the points are approved as they are on the screen: nothing to tick
export const confirmSettled = (d, v) => !!(v && v.pointsConfirmed && !d.confirm && !detailsSendsPoints(d, v) && sameQuestions(d.questions, v.questions || []));
export const detailsDirty = (d, v) => { const b = detailsBody(d, v); return Object.keys(b).length > 2; };
// "1-3, 7" → [1, 2, 3, 7]; null for anything else (empty, 0, a backwards range, a word)
export function parsePages(text) {
  const parts = String(text ?? "").split(",").map((x) => x.trim());
  const out = [];
  for (const part of parts) {
    const m = /^(\d+)(?:\s*-\s*(\d+))?$/.exec(part);
    if (!m) return null;
    const a = Number(m[1]), b = m[2] == null ? a : Number(m[2]);
    if (a < 1 || b < a || b - a > 200) return null;
    for (let i = a; i <= b; i++) out.push(i);
  }
  return out.length && out.length <= 200 ? out : null;
}
// what the rubric builder (plan B) needs, from the details view and the material view
export function materialsReady(v, mat, noPoints = false) {
  const labels = (v && v.labels) || [];
  const sheet = !!(mat && mat.sheets && mat.sheets.length), solution = !!(mat && mat.solution);
  const points = labels.length > 0 && (v.points || []).every((p) => Number(p.points) > 0) && !!v.pointsConfirmed;
  const missing = [!sheet && "דף התרגיל", !solution && "הפתרון הרשמי", !points && !noPoints && "ניקוד מאושר לכל סעיף"].filter(Boolean);
  return { sheet, solution, points, missing };
}
