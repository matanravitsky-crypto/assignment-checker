// The pull and the upload go by a script that the person pastes in Moodle's page: the steps, copying it, and what to
// show when the system on this computer cannot do that yet.
import * as NM from "../model/index.js";
import { NA } from "../api.js";
import { healthOf } from "../core/health.js";
import { esc } from "../core/html.js";
import { ICON } from "../core/icons.js";
import { S } from "../core/state.js";

// what to show instead of a script button: asking, no answer, or a system from before the scripts
export function healthBlock(A, what) {
  const h = healthOf();
  if (S.healthErr) return `<div class="banner warn" role="alert">${ICON.warn}<div><b>לא הצלחתי לשאול את המערכת במחשב הזה אם היא ${what === "pull" ? "מושכת" : "מעלה"} בסקריפט.</b> ${esc(NA.describeError(S.healthErr))}.</div><button class="btn secondary small" data-act="health-retry">לנסות שוב</button></div>`;
  if (!h) return `<div class="banner">${ICON.spin}<div>בודק מה המערכת במחשב הזה יודעת…</div></div>`;
  if (!(what === "pull" ? h.pullByScript : h.uploadByScript)) return manualHTML(A, what);
  return "";
}
// A system without pullByScript / uploadByScript in api/health: the current site would pull or upload through Claude in
// Chrome. Here: say it needs an update, and the manual protocol (docs/Protocol - manual pull and return.md)
function manualHTML(A, what) {
  const id = A.moodleId || "<מזהה>";
  const steps = what === "pull" ? [
    `בעמוד ההגשות של המטלה במודל${A.moodleId ? ` (<a href="https://moodle.bgu.ac.il/moodle/mod/assign/view.php?id=${encodeURIComponent(A.moodleId)}&action=grading" target="_blank" rel="noopener">פתיחה</a>)` : ""}: פעולות ← "הורדת כל ההגשות", לתיקיית ההורדות.`,
    `בתיקיית המערכת במחשב הזה (assignment-checker): <code dir="ltr">${esc(NM.pullManualCmd(A))}</code>${A.empty ? `. במקום <span dir="ltr">&lt;מזהה&gt;</span>: המספר שאחרי <span dir="ltr">id=</span> בכתובת של המטלה במודל` : ""}`,
    "הדוח בסוף (Pull report.txt) אומר כמה נקלטו. ההגשות מופיעות כאן לבד.",
  ] : [
    `בתיקיית המערכת במחשב הזה (assignment-checker): <code dir="ltr">python -m moodle upload ${esc(id)}</code>. הוא מכין את קובצי ה-ZIP ב-"3 - Ready to upload to Moodle".`,
    `במודל, בעמוד ההגשות של המטלה: פעולות ← "העלאת מספר קובצי משוב כקובץ 7Zip אחד", ZIP אחרי ZIP.`,
    `אחרי כל ZIP: <code dir="ltr">python -m moodle record ${esc(id)} "&lt;שם ה-ZIP&gt;"</code>`,
  ];
  return `<div class="banner warn manual">${ICON.warn}<div><b>צריך עדכון של המערכת במחשב הזה</b> כדי ${what === "pull" ? "למשוך" : "להעלות"} מכאן בסקריפט, כמו באתר הנוכחי. בינתיים, לפי הפרוטוקול הידני:
      <ol class="how-to">${steps.map((t) => `<li>${t}</li>`).join("")}</ol></div></div>`;
}

// the clipboard (website/app.js copyText): without leave to use it, the old way
export async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch (e) {
    const t = document.createElement("textarea");
    t.value = text;
    t.style.cssText = "position:fixed;opacity:0";
    document.body.appendChild(t);
    t.select();
    const ok = document.execCommand("copy");
    t.remove();
    return ok;
  }
}
// what to do on Moodle's page, step by step (website/app.js PASTE_STEPS, UPLOAD_PASTE_STEPS)
// Chrome's keys: a Mac has no F12 for the developer tools (Option+Cmd+J opens the Console itself), and pastes with Cmd+V
const IS_MAC = typeof navigator !== "undefined" && /mac/i.test(navigator.userAgentData?.platform || navigator.platform || navigator.userAgent || "");
const pasteSteps = (third, last = "פס בראש העמוד של מודל מראה את ההתקדמות. לא סוגרים את הלשונית עד שהוא ירוק. כאן הכול ממשיך לבד.") => `<ol class="paste-steps">
    <li>בלשונית של מודל שנפתחה: ${IS_MAC ? "לוחצים <kbd>Option</kbd>+<kbd>Cmd</kbd>+<kbd>J</kbd>. נפתחת הלשונית <b>Console</b>." : "לוחצים <kbd>F12</kbd> ובוחרים בלשונית <b>Console</b>."}</li>
    <li>מדביקים (${IS_MAC ? "<kbd>Cmd</kbd>+<kbd>V</kbd>" : "<kbd>Ctrl</kbd>+<kbd>V</kbd>"}) ולוחצים <kbd>Enter</kbd>. בפעם הראשונה Chrome מבקש להקליד <span class="ltr">allow pasting</span> ואז <kbd>Enter</kbd>, ומדביקים שוב.</li>
    ${third ? `<li>${third}</li>` : ""}
    <li>${last}</li>
  </ol>`;
export const PASTE_STEPS = pasteSteps("אם Chrome שואל אם לאפשר לאתר להוריד כמה קבצים: מאשרים.");
export const COUNT_PASTE_STEPS = pasteSteps("", "המספרים מגיעים לכאן לבד, ואז בוחרים כאן כמה למשוך. לא סוגרים את הלשונית של מודל.");
export const UPLOAD_PASTE_STEPS = pasteSteps("אם Chrome שואל אם לאפשר למודל גישה לרשת המקומית או לאפליקציות במחשב הזה: מאשרים. כך הסקריפט מקבל את הקבצים מהמערכת שבמחשב.");
