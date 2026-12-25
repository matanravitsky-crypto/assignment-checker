// Pieces of the rubric's page that several steps show.
import { esc, pretty, when } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { cur, S } from "../../core/state.js";

export function rbJobHTML(r, fallback) {
  const j = r.job || {};
  const bar = j.total ? ` (${esc(j.current)} מתוך ${esc(j.total)})` : "";
  return `<div class="banner">${ICON.spin}<div>${esc(j.message || fallback)}${bar}</div></div>`;
}
// what the build has to say to a person (rubric/build.py `report`): open where the draft is first met, folded at the approval
export function rbReportHTML(r, open) {
  const lines = ((r.draft || {}).report || []).filter((l) => typeof l === "string" && l.trim());
  return lines.length ? `<details class="rb-report" ${(S.rbReport[(cur() || {}).id] ?? open) ? "open" : ""}><summary>סיכום הבנייה</summary><ul>${lines.map((l) => `<li dir="auto">${pretty(l)}</li>`).join("")}</ul></details>` : "";
}
export function rbDraftHTML(r, text) {
  const d = r.draft || {}, asked = (r.dilemmas || {}).open || (r.dilemmas || {}).decided;    // with dilemmas, the summary was read there
  return `<p class="lead-line" style="margin:0 0 6px">${esc(text)}</p>
    <p class="hint">טיוטה${d.by ? ` של ${esc(d.by)}` : ""}${d.at ? `, נפתחה ב-${esc(when(d.at))}` : ""}.</p>${rbReportHTML(r, !(r.samples && r.samples.count) && !(d.step === "samples" && asked))}`;
}
export const rbStepFoot = (buttons) => `<div class="rb-foot"><span class="hint" role="status">${S.rb.busy === "step" && !(((S.rb.data || {}).draft || {}).rendered) ? `${ICON.spin}בונים את ה-PDF עם ההכרעות (כ-10 שניות)…` : ""}</span><div class="rb-acts" style="margin:0">${buttons.map(([step, label, primary]) =>
  `<button class="btn ${primary ? "primary" : "ghost"}" data-act="rb-step" data-step="${step}" ${S.rb.busy ? "disabled" : ""}>${esc(label)}</button>`).join("")}</div></div>`;
export const rbJobError = (r) => {
  const j = r.job && r.job.kind === "approve" ? r.job : null;
  const text = j && (j.error || (j.result && j.result.draftError));
  return text ? `<div class="banner warn" role="alert">${ICON.warn}<div style="white-space:pre-line">${esc(text)}</div></div>` : "";
};
export const rbDiscardBtn = () => `<button class="btn ghost small" data-act="rb-discard" ${S.rb.busy ? "disabled" : ""}>זריקת הטיוטה</button>`;
