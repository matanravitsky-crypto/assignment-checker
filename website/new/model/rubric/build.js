// Building a rubric: what it costs, the progress of a build, and going on after one that was cut.
import { thousands } from "../text.js";
import { SAMPLE_COST } from "./samples.js";

// how many works the committee builds from: 5, or every one when there are fewer (rubric/build.py WORKS). Nobody is asked
export const buildY = (pulled) => Math.min(5, Number(pulled) || 0);
// what a build costs, before the click (ruling 12: whoever clicks pays): tokens of the person's own Claude subscription
const buildTokens = (y) => 670000 + 14000 * Math.max(0, Number(y) || 0);
// the yes dialog: the cost first, then the question. The build goes on by itself to the committee's first works
export const buildAsk = (y) => `כ-${thousands(buildTokens(y))} טוקנים לבנייה${y ? `, ועוד ${SAMPLE_COST} ב-${y} העבודות הראשונות` : ""}, מהמנוי של Claude שלך. 15–35 דקות, ואפשר לצאת מהעמוד.\n\nלהתחיל לבנות מכוון?`;
// going on with a build that stopped: only what is not finished yet runs, so the full cost is the most it can be
export const resumeAsk = (y) => `ממשיכים רק את מה שלא הסתיים, מהמנוי של Claude שלך: פחות מבנייה שלמה (כ-${thousands(buildTokens(y))} טוקנים). אפשר לצאת מהעמוד.\n\nלהמשיך את הבנייה?`;
// a system that did not take the version in which nothing is required refuses a build without its materials ({missing}), or from
// fewer than 5 works: what to say instead of its refusal, else ""
export const oldBuildRefusal = (e, y) => ((e && e.data && e.data.missing) || (e && e.status === 400 && y < 5)
  ? "המערכת במחשב הזה עוד לא התעדכנה, ולכן היא עוד דורשת את כל החומרים. היא מתעדכנת לבד תוך כשעה." : "");
// the line under a running build (job.phase: rubric/build.py `job.step`): what it does now, and how far when it counts
const JOB_PHASES = { prepare: "מכינים את החומרים ואת העבודות", solutions: "כותבים את הפתרון המלא", committee: "הוועדה קוראת",
  merge: "היושב ראש מאחד את הדוחות למכוון", pdf: "בונים את ה-PDF", "new-grader": "בודק חדש מנסה את המכוון על עבודות שהוועדה לא ראתה",
  draft: "שומרים את הטיוטה", round: "הוועדה קוראת את ההערות וכותבת תיקונים", calibration: "הוועדה קוראת את דוחות הבדיקה ומציעה שורות וניסוחים",
  import: "מתמללים את המכוון מילה במילה", lint: "בודקים את המכוון מול פרטי המטלה" };
export function jobLine(job) {
  const j = job || {}, text = JOB_PHASES[j.phase];
  if (!text) return j.message || "";
  if (j.phase === "committee" && j.total) return `${text}: ${j.current} מתוך ${j.total}`;
  if (j.phase === "merge" && j.current > 1) return `${text} (ניסיון ${j.current} מתוך ${j.total})`;
  return text;
}
// why a build that began is not running (the draft waits at step "building"): the quota, a stop, a failure, or no job at all (a restart)
export function interruptedWhy(r) {
  const j = r && r.job && r.job.kind === "build" && !r.job.running ? r.job : null;
  if (!j) return "השרת במחשב הזה הופעל מחדש באמצע (או שהמחשב כבה), והבנייה נעצרה.";
  if (j.limit) return "המכסה של Claude נגמרה. כשהיא מתאפסת אפשר להמשיך מאיפה שנעצר.";
  if (!j.error) return "";
  return j.error.startsWith("הבנייה נעצרה") ? j.error : `הבנייה נעצרה: ${j.error}`;
}
