// "בדיקת עבודות", the one page of grading an assignment: its four steps, what each says about itself, and which one opens.
import { countsOf, stageOf } from "./assignments.js";
import { pulledText } from "./pull.js";

export const STEPS = ["pull", "rubric", "grade", "review"];   // also their routes: #pull, #rubric, #grade, #review

// {pull: {state: "done" | "now" | "wait", note}, ...}
export function stepsOf(a) {
  const st = stageOf(a), n = countsOf(a), note = {
    pull: n.pulled ? `נמשכו ${pulledText(a)}` : "עוד לא נמשכו",
    rubric: st.rubric === "done" ? "יש מכוון" : "אין מכוון",
    grade: n.pulled ? `נבדקו ${n.graded} מתוך ${n.pulled}` : "",
    review: [n.graded ? `הוחזרו ${n.returned} מתוך ${n.graded}` : "", n.review ? `${n.review === 1 ? "אחת מחכה" : `${n.review} מחכות`} לאדם` : ""].filter(Boolean).join(" · "),
  };
  return Object.fromEntries(STEPS.map((k) => [k, { state: st[k], note: note[k] }]));
}
// the step "בדיקת עבודות" opens: the one this person was at (`last`), unless it is done since; else the first one with
// something to do. Everything done: the last step
export function stepToOpen(a, last) {
  const st = stageOf(a);
  return (STEPS.includes(last) && st[last] !== "done" && last) || STEPS.find((k) => st[k] === "now") || "review";
}
