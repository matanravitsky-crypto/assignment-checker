// MiKTeX on this computer, in one line (GET api/new/tex).

// MiKTeX on this computer (GET api/new/tex: {found, checked, ok, message, install, check}; install and check are the views of
// the two background jobs): the one line of the tex panel
export const TEX_INSTALL_ASK = "להתקין MiKTeX במחשב הזה?\nההתקנה היא של התוכנה שבונה את ה-PDF של המחוון: בערך ג'יגה אחד, 5 עד 15 דקות. היא עשויה להתקין גם Python 3.12 ושתי חבילות של Python (pymupdf ו-pillow), ואפשר להמשיך לעבוד בינתיים.";
export const texBusy = (t) => !!(t && ((t.install && t.install.running) || (t.check && t.check.running)));
export function texLine(t) {
  if (!t) return "";
  if (t.install && t.install.running) return t.install.message || "מתקינים MiKTeX…";
  if (t.check && t.check.running) return "בודקים שה-PDF נבנה…";
  if (t.install && t.install.error) return t.install.error;
  if (t.check && t.check.error) return t.check.error;
  if (!t.found) return "חסר MiKTeX במחשב הזה: התקנה של בערך ג'יגה אחד, 5 עד 15 דקות";
  if (!t.checked) return "MiKTeX נמצא ועוד לא נבדק: כדאי ללחוץ על בדיקה";
  return t.ok ? "MiKTeX מוכן" : t.message ? `MiKTeX לא מוכן: ${t.message}` : "MiKTeX לא מוכן";
}
