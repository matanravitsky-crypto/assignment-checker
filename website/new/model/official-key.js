// The lecturer's official key (מכוון המרצה): its draft, and the body of POST api/official-key.

export const KEY_ACCEPT = ".pdf,.png,.jpg,.jpeg,.docx,.txt,.md";
export const KEY_REMOVE_CONFIRM = "להוציא את מכוון המרצה מהבדיקה? הקבצים לא נמחקים: הם עוברים לתיקייה Earlier official keys.";
// the questions the key gives points to: the rubric's, else the assignment's question labels with no points
export const keyQuestions = (a) => (a && Array.isArray(a.rubric) && a.rubric.length ? a.rubric
  : ((a && a.questionLabels) || []).map((l) => ({ label: l, points: 0 })));
// a draft of the key from the one the system has: no file, its text, its points
export const keyDraft = (a) => {
  const k = a && a.officialKey;
  return { file: null, text: (k && k.text) || "", points: { ...((k && k.points) || {}) } };
};
// the questions a remark or a dilemma can be about; "כל המטלה" is not one of them (the select offers it by itself)
export const questionsToPick = (a) => keyQuestions(a).filter((q) => q.label !== "כל המטלה");
// the questions with points from neither the key nor the rubric: no grades without them
export const keyMissing = (a, d) => keyQuestions(a).filter((q) => !(Number(d.points[q.label]) > 0) && !(q.points > 0));
export const keyHint = (a, d) => {
  const m = keyMissing(a, d);
  return m.length ? `אין ציונים בלי ניקוד לכל שאלה: חסר ל${m.map((q) => q.label).join(", ")}.` : "ריק = הניקוד מהמכוון.";
};
// a file's bytes as base64, in chunks of 0x8000 (String.fromCharCode.apply takes only so many arguments), as app.js
export function b64(bytes, toB64) {
  let bin = "";
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return (toB64 || ((s) => btoa(s)))(bin);
}
// the points typed, as the server takes them: an empty one is left out, the rest are numbers
export const keyPoints = (points) => Object.fromEntries(Object.entries(points || {}).filter(([, v]) => v !== "" && v != null).map(([k, v]) => [k, Number(v)]));
// the body of POST api/official-key (website/app.js saveOfficialKey): {remove}, or the file (its name and base64),
// the text and the points. file: {name, data} with data already base64, or null
export function keyBody(a, d, { remove = false, file = null } = {}) {
  const body = { course: a.courseFolder, assignment: a.folder };
  if (remove) { body.remove = true; return body; }
  if (file) Object.assign(body, { fileName: file.name, data: file.data });
  body.text = d.text;
  body.points = keyPoints(d.points);
  return body;
}
// the draft differs from the key the system has: a file chosen, another text, other points
export const keyDirty = (a, d) => {
  if (!d) return false;
  const pts = (p) => JSON.stringify(Object.entries(keyPoints(p)).sort((x, y) => (x[0] < y[0] ? -1 : x[0] > y[0] ? 1 : 0)));
  const was = keyDraft(a);
  return !!d.file || d.text !== was.text || pts(d.points) !== pts(was.points);
};
