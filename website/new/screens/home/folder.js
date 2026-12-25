// The board's panel that opens the assignment's folders.
import { NA } from "../../api.js";
import { ICON } from "../../core/icons.js";
import { cur } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { panel } from "../../core/ui.js";

// ---------- פתיחת התיקייה בסייר הקבצים של המחשב הזה (POST api/open) ----------
const FOLDER_SAID = { assignment: "נפתחה תיקיית ההגשה", inbox: "נפתחה תיקיית ההורדות", upload: "נפתחה תיקיית ההעלאה למודל" };
export function folderHTML(A) {
  if (A.empty) return "";
  return `<div style="margin-top:18px">${panel("פתיחת התיקייה", `<div class="panel-body"><div class="row-start">
      <button class="btn secondary small" data-act="open-folder-assignment">${ICON.link}תיקיית ההגשה</button>
      <button class="btn secondary small" data-act="open-folder-inbox">${ICON.link}תיקיית ההורדות</button>
      <button class="btn secondary small" data-act="open-folder-upload">${ICON.link}<bdi>3 - Ready to upload to Moodle</bdi></button></div></div>`,
    { lg: "folder", meta: "בסייר הקבצים של המחשב הזה" })}</div>`;
}
async function openFolderGo(which) {
  const A = cur();
  if (!A || !FOLDER_SAID[which]) return;
  try { await NA.openFolder(A, which); toast(`${FOLDER_SAID[which]} בסייר הקבצים`); } catch (e) { toast(NA.describeError(e), ICON.warn); }
}

export const hooks = {
  acts: {
    "open-folder-assignment": () => openFolderGo("assignment"),
    "open-folder-inbox": () => openFolderGo("inbox"),
    "open-folder-upload": () => openFolderGo("upload"),
  },
};
