// The lecturer's official key (מכוון המרצה): it is brought in from the current site only. When one is there this page says so, and can take it out.

export const KEY_REMOVE_CONFIRM = "להוציא את מכוון המרצה מהבדיקה? הקבצים לא נמחקים: הם עוברים לתיקייה Earlier official keys.";
// the questions a remark or a dilemma can be about: the rubric's, else the assignment's labels; "כל המטלה" is not one of them (the
// select offers it by itself)
export const questionsToPick = (a) => (a && Array.isArray(a.rubric) && a.rubric.length ? a.rubric
  : ((a && a.questionLabels) || []).map((l) => ({ label: l, points: 0 }))).filter((q) => q.label !== "כל המטלה");
// a file's bytes as base64, in chunks of 0x8000 (String.fromCharCode.apply takes only so many arguments), as app.js
export function b64(bytes, toB64) {
  let bin = "";
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return (toB64 || ((s) => btoa(s)))(bin);
}
// the body of POST api/official-key that takes the key out
export const keyOut = (a) => ({ course: a.courseFolder, assignment: a.folder, remove: true });
