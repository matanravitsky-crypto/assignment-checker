// Building a rubric: how many works, what it costs, the progress of a build, and going on after one that was cut.
import { thousands } from "../text.js";

// how many works to give the committee by default: none below 5 (it builds from the solution alone), every one below 50, else 30
// 30, or fewer when the assignment is small: 11 works stay out (6 for the new grader, 5 for the samples), at least 5 are read
export const buildDefaultY = (n) => { n = Number(n) || 0; return n < 5 ? 0 : Math.min(30, Math.max(5, n - 11)); };
// what the number leaves for the checks after the build: "" when enough works stay out of it
export function buildLeftLine(y, n) {
  const left = (Number(n) || 0) - y;
  return left >= 9 ? "" : left > 0
    ? `${left === 1 ? "נשארת עבודה אחת" : `נשארות ${left} עבודות`} שהוועדה לא תקרא: הבודק החדש ו-5 העבודות לדוגמה יתחלקו בהן.`
    : "הוועדה תקרא את כל העבודות: הבודק החדש, שמנסה את המחוון על עבודות שלא נקראו, לא ירוץ.";
}
// chips for "how many works": 10, 20, 30 that the assignment has, and all of them; only below 50 works (above, the default 30 is typed over)
export function buildChips(n) {
  n = Number(n) || 0;
  if (n < 5 || n >= 50) return [];
  return [...[10, 20, 30].filter((y) => y < n).map((y) => ({ y, label: String(y) })), { y: n, label: "כולן" }];
}
// what the person typed as the number of works: a whole number from 5 to the works pulled, else null
export function buildY(text, n) {
  const t = String(text ?? "").trim();
  if (!/^\d+$/.test(t)) return null;
  const y = Number(t);
  return y >= 5 && y <= (Number(n) || 0) ? y : null;
}
// what a build costs, before the click (ruling 12: whoever clicks pays): tokens of the person's own Claude subscription and minutes
export const buildCost = (y) => ({ tokens: 670000 + 14000 * Math.max(0, Number(y) || 0), minutes: "10–30" });
export function buildCostLine(y) {
  const c = buildCost(y);
  return `כ-${thousands(c.tokens)} טוקנים מהמנוי של Claude שלך, ${c.minutes} דקות.`;
}
// the yes dialog: the cost first, then the question
export const buildAsk = (y) => `${buildCostLine(y)} אפשר לצאת מהעמוד.\n\nלהתחיל לבנות מחוון מ-${y} עבודות?`;
// going on with a build that stopped: only what is not finished yet runs, so the full cost is the most it can be
export const resumeAsk = (y) => `ממשיכים רק את מה שלא הסתיים, מהמנוי של Claude שלך: פחות מבנייה שלמה (כ-${thousands(buildCost(y).tokens)} טוקנים). אפשר לצאת מהעמוד.\n\nלהמשיך את הבנייה מ-${y} עבודות?`;
// the line under a running build (job.phase: rubric/build.py `job.step`): what it does now, and how far when it counts
const JOB_PHASES = { prepare: "מכינים את דף התרגיל ואת העבודות", solutions: "כותבים את הפתרון המלא", committee: "הוועדה קוראת",
  merge: "היושב ראש מאחד את הדוחות למחוון", pdf: "בונים את ה-PDF", "new-grader": "בודק חדש מנסה את המחוון על עבודות שהוועדה לא ראתה",
  draft: "שומרים את הטיוטה", round: "הוועדה קוראת את ההערות וכותבת תיקונים", calibration: "הוועדה קוראת את דוחות הבדיקה ומציעה שורות וניסוחים",
  import: "מתמללים את המחוון מילה במילה", lint: "בודקים את המחוון מול פרטי המטלה" };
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
