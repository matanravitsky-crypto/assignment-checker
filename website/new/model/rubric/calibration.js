// Calibrating the rubric from the graded works (rubric/calibration.py).

export const CALIBRATE_COST = "≈ 15–25K טוקנים";               // SKILL.md Step 7; rubric.calibration.COST: shown before the click (ruling 12: whoever clicks pays)
// c = state.calibration {graded, needed, ok, cost, imported, last, error?}, job = state.job:
// "none" (no answer yet) | "imported" (no rubric.json to calibrate) | "running" | "error" (the material cannot be read) | "waiting" (fewer works than the round needs) | "ready"
export function calibrationState(c, job) {
  if (!c) return "none";
  if (job && job.running && job.kind === "calibrate") return "running";
  if (c.imported) return "imported";
  if (c.error) return "error";
  if (Number(c.open) > 0) return "open";
  return c.ok ? "ready" : "waiting";
}
// the panel's one line: how many works of the CURRENT rubric were graded, and what is missing
export function calibrationLine(c, job) {
  const st = calibrationState(c, job);
  if (st === "none") return "";
  if (st === "imported") return "מחוון מיובא אי אפשר לכייל: הוא משתנה בייבוא מחדש";
  if (st === "error") return c.error;
  if (st === "open") return `יש ${c.open} דילמות כיול פתוחות מסבב קודם: פותחים את המחוון לעריכה ומכריעים בהן (או מוחקים אותן) לפני כיול נוסף`;
  const n = Number(c.graded) || 0;
  if (st === "waiting") return `כיול המחוון נפתח אחרי ${n + (Number(c.needed) || 0)} עבודות שנבדקו לפיו. עד עכשיו נבדקו ${n}`;
  return `כיול מ-${n} עבודות שנבדקו`;
}
// Ruling F-minors (b): graded works with no fingerprint that do not count (graded before the site delivered the rubric), in one line
export function calibrationUncounted(c) {
  const n = Number(c && c.uncounted) || 0;
  if (!n || c.imported) return "";
  return n === 1 ? "עבודה אחת נבדקה לפני שהמחוון נמסר מהאתר, ולכן אינה נספרת בכיול"
    : `${n} עבודות נבדקו לפני שהמחוון נמסר מהאתר, ולכן אינן נספרות בכיול`;
}
// the yes before a run: the cost first, then what is read and that nothing enters the rubric without a yes on the dilemma screen
export const calibrateAsk = (c) => `${CALIBRATE_COST} מהמנוי של Claude שלך, בערך כמה דקות. אפשר לצאת מהעמוד.\nהוועדה קוראת את דוחות הבדיקה של ${Number(c && c.graded) || 0} העבודות שנבדקו במחוון הנוכחי (מספרים בלבד, בלי שמות) ומציעה שורות וניסוחים. שום דבר לא נכנס למחוון בלי "כן" שלך במסך הדילמות, והניקוד לא משתנה.\n\nלכייל את המחוון?`;
