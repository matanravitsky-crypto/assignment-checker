// "סנכרון" (POST api/refresh): what changed in every assignment since the state we held, and OneDrive's own word.
import { countsOf } from "./assignments.js";
import { plural } from "./text.js";

// the wording of website/app.js stageCounts / syncChanges / oneDriveNotes (the current site's files cannot change)
function stageCounts(state) {
  const out = {};
  ((state && state.assignments) || []).filter((a) => !a.empty).forEach((a) => {
    const c = countsOf(a);
    out[`${a.courseFolder}/${a.folder}`] = { a, pulled: c.pulled, graded: c.graded, returned: c.returned };
  });
  return out;
}
// OneDrive is not connected to the shared folder on this computer (dashboard/onedrive_check.py connected)
export const OFFLINE_TITLE = "OneDrive לא מחובר לתיקייה המשותפת במחשב הזה";
const OFFLINE = "מה שהצוות עושה לא מגיע לכאן, ומה שנעשה כאן לא עולה, אז המספרים במסך עלולים להיות ישנים. לא מתחילים בדיקה ולא מעלים למודל עד שהחיבור חוזר. אם פתוחה במסך הודעה של OneDrive, סוגרים אותה; אם זה לא עוזר, מפעילים מחדש את OneDrive.";
// the box every page shows by itself while it is not connected (api/changes oneDriveConnected); null: connected, or not known
export const offlineBox = (connected) => (connected === false ? { warn: true, title: OFFLINE_TITLE, lines: [OFFLINE] } : null);
// the title of "סנכרון": never "up to date" while nothing comes from the cloud
export const syncTitle = (changed, rep) => {
  if (rep && rep.onedrive && rep.onedrive.connected === false) return OFFLINE_TITLE;
  return changed > 0 ? `${plural(changed, "מטלה אחת התעדכנה", "מטלות התעדכנו")} מתיקיית OneDrive` : "הכול מעודכן: המספרים במסך זהים לתיקיית OneDrive";
};
// [{warn, text}]: what api/refresh's `onedrive` says about OneDrive on this computer (dashboard/onedrive_check.py status)
function oneDriveNotes(od) {
  if (!od) return [];
  const out = [];
  if (od.synced === false) out.push({ warn: true, text: "התיקייה במחשב הזה היא עותק מקומי ולא תיקייה של OneDrive: מה שאחרים בצוות עושים לא מגיע אליה לבד." });
  if (od.signin) out.push({ warn: true, text: "OneDrive לא מצליח להתחבר לאוניברסיטה (צריך אימות דו-שלבי), ולכן לא מביא את מה שהשתנה בענן. מפעילים את הקיצור \"חיבור OneDrive BGU\" בשולחן העבודה, מתחברים ומאשרים בטלפון, ולוחצים שוב על סנכרון." });
  if (od.connected === false && !od.signin && !od.started) out.push({ warn: true, text: OFFLINE });
  if (od.started) out.push({ warn: true, text: "OneDrive לא רץ במחשב, אז הפעלתי אותו. עד שיביא את מה שהשתנה בענן יכולות לעבור כמה דקות: כדאי ללחוץ שוב על סנכרון בעוד דקה." });
  else if (od.running === false) out.push({ warn: true, text: "OneDrive לא רץ במחשב ולא הצלחתי להפעיל אותו. מפעילים אותו מתפריט התחל ולוחצים שוב על סנכרון." });
  if (od.pending) out.push({ warn: true, text: `${plural(od.pending, "קובץ אחד מהמחשב הזה עוד לא עלה", "קבצים מהמחשב הזה עוד לא עלו")} ל-OneDrive (למשל ${(od.pendingFiles && od.pendingFiles[0]) || ""}). שאר הצוות יראה אותם כשיעלו, בדרך כלל תוך דקה.` });
  if (!out.length && od.synced) out.push({ warn: false, text: "האפליקציה של OneDrive רצה ומחוברת, וכל הקבצים של המחשב הזה כבר בענן." });
  return out;
}
export const syncWarn = (rep) => oneDriveNotes(rep && rep.onedrive).some((n) => n.warn);
// prev: the state held before the sync (null: none, so nothing to compare), next: the state it brought, rep: the answer
// of api/refresh. One line per assignment that changed, then one line from OneDrive (never none: "not known" says so)
export function syncLines(prev, next, rep) {
  const what = [["pulled", "נמשכו"], ["graded", "נבדקו"], ["returned", "הוחזרו"]];
  const before = prev ? stageCounts(prev) : null;
  const changes = !before ? [] : Object.entries(stageCounts(next)).flatMap(([k, n]) => {
    const o = before[k] || { pulled: 0, graded: 0, returned: 0 };
    const parts = what.filter(([f]) => n[f] !== o[f]).map(([f, w]) => `${w} ${n[f]} (קודם ${o[f]})`);
    return parts.length ? [`${n.a.title}, ${n.a.course}: ${parts.join(", ")}`] : [];
  });
  const notes = oneDriveNotes(rep && rep.onedrive);
  return [...changes, notes.length ? notes.map((n) => n.text).join(" ") : "מצב OneDrive במחשב הזה לא ידוע."];
}
