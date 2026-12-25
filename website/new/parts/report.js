// The lecturers' report: its button, and the dialog of the current site (website/report.js) over this page.
import { NA } from "../api.js";
import { ICON } from "../core/icons.js";
import { cur } from "../core/state.js";
import { toast } from "../core/toast.js";

export const reportBtn = (A, cls = "secondary") => `<button class="btn ${cls}" data-act="report-open">${ICON.rubric}הפקת דוח לסגל</button>`;
// the report dialog is the current site's own (website/report.js): drawn over the page, asks this page's api()
function reportOpen() {
  const A = cur();
  if (!A) return;
  if (!window.ReportDialog) { toast("חלון הדוח לא נטען. מרעננים את הדף.", ICON.warn); return; }
  window.ReportDialog.open(NA.reportCtx(A));
}
// Back while it is open: it closes with its own key (it has no close of its own to call), unless a summary was typed in it
function reportLeft() {
  const w = document.querySelector(".rp-overlay");
  if (!w || [...w.querySelectorAll("textarea, input")].some((f) => /^(checkbox|radio)$/.test(f.type) ? false : f.value !== f.defaultValue)) return;
  document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
}

export const hooks = {
  moved: () => reportLeft(),
  acts: { "report-open": () => reportOpen() },
};
