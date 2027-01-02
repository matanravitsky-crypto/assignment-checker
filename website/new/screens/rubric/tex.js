// MiKTeX on this computer, which prints the rubric's PDF.
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { esc } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { render } from "../../core/router.js";
import { cur, S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { rbRead } from "./engine.js";

// MiKTeX on this computer, in the phases that need a PDF: its one line (NM.texLine), "בדיקה" (a real build of a tiny rubric) and
// "התקנה" (after a yes that names the size, the time and what gets installed; the server refuses without it)
export const TEX_PHASES = ["start", "approve"];
// `quiet`: before a build it is said only when something is wrong or running
export function rbTexHTML(r, quiet) {
  const t = r.tex;
  if (!t) return "";
  const busy = NM.texBusy(t) || S.rb.texBusy;
  const line = NM.texLine(t), bad = !busy && (!t.found || (t.checked && !t.ok) || (t.install && t.install.error) || (t.check && t.check.error));
  if (quiet && !bad && !busy) return "";
  return `<div class="rb-tex" role="group" aria-label="MiKTeX">
    <p class="rb-tex-line ${bad ? "warn-text" : "hint"}" ${busy ? `aria-live="polite"` : ""}>${busy ? ICON.spin : t.ok ? ICON.check : ICON.warn}${esc(line)}</p>
    <div class="rb-tex-acts">
      <button class="btn ghost small" data-act="tex-check" ${busy || !t.found ? "disabled" : ""}>בדיקה</button>
      ${t.found && t.ok ? "" : `<button class="btn secondary small" data-act="tex-install" ${busy ? "disabled" : ""}>התקנה</button>`}
    </div></div>`;
}
async function texAct(kind) {
  const A = cur();
  if (!A || S.rb.texBusy) return;
  if (kind === "install" && !confirm(NM.TEX_INSTALL_ASK)) return;
  S.rb.texBusy = true;
  render();
  try {
    await (kind === "install" ? NA.texInstall() : NA.texCheck());
    toast(kind === "install" ? "ההתקנה התחילה. אפשר להמשיך לעבוד." : "הבדיקה התחילה.");
  } catch (e) {
    toast(`${kind === "install" ? "ההתקנה" : "הבדיקה"} לא התחילה: ${NA.describeError(e)}`, ICON.warn);
  } finally {
    S.rb.texBusy = false;
    clearTimeout(S.rb.timer);
    await rbRead(A, true);
  }
}

export const hooks = {
  acts: {
    "tex-check": () => { texAct("check"); },
    "tex-install": () => { texAct("install"); },
  },
};
