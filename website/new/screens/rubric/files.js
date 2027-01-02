// What the grading reads, beside the rubric's steps: its questions with the PDF, and the lecturer's key when one is there.
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { esc, when } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { loadFresh } from "../../core/loading.js";
import { render } from "../../core/router.js";
import { mayNot } from "../../core/session.js";
import { cur, S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { panel } from "../../core/ui.js";

// the PDF of the delivered rubric and what it was built from
function pdfHTML(A) {
  const r = A.rubricFile || {};
  if (!r.pdf) return r.md === "council" ? `<p class="lead-line" style="margin:0 0 8px">הבדיקה הולכת לפי Rubric.md ישן שבתיקייה "פדגוגי".</p>` : "";
  const bot = r.md === "rendered" ? "" : r.md === "council" ? " · Rubric.md של הבדיקה ישן ולא מאותו מקור" : " · אין Rubric.md לבדיקה";
  return `<div class="row-start" style="gap:10px;margin-bottom:10px"><a class="btn secondary small" href="${esc(NA.fileUrl(r.path))}" target="_blank" rel="noopener">${ICON.link}פתח את ה-PDF</a>
      <span class="hint" style="margin:0">נבנה ${esc(when(r.pdfAt))}${bot ? `<span class="warn-text">${bot}</span>` : ""}</span></div>`;
}
// "" when the assignment has no rubric: the page then shows only the place to build one or to drop its file (Matan, 2027-01-02)
export function rubricPanel(A) {
  const rubric = A.noRubric || NM.pointsOnly(A) ? [] : A.rubric || [], r = A.rubricFile || {}, file = pdfHTML(A);
  if (!rubric.length && !file) return "";
  const total = rubric.reduce((p, q) => p + (Number(q.points) || 0), 0), bare = NM.noGrade(A);
  const rows = rubric.map((q) => `<div class="rubric-row">
      <span class="rq">${esc(q.label)}</span>
      ${bare ? "" : `<span class="rpts"><b class="num">${esc(q.points)}</b><span>נק׳</span></span>`}
      <span>${q.criteria ? esc(q.criteria) : ""}</span></div>`).join("");
  return panel("המכוון", `<div class="panel-body">${file}${rows}${rows && !bare ? `<div class="total-line"><span>סך הכל</span><span class="num">${total} נק׳</span></div>` : ""}</div>`,
    { end: r.pdf ? `<span class="tag ${r.approved ? "ok" : "warn"}">${r.approved ? "מאושר" : "ממתין לאישור"}</span>` : "" });
}
// a key of the lecturer that was brought in from the current site outranks this rubric: said only when there is one, with the way out
export function keyLine(A) {
  const k = A.officialKey;
  if (!k) return "";
  const files = (k.files || []).map((f) => (f.path ? `<a class="link" href="${esc(NA.fileUrl(f.path))}" target="_blank" rel="noopener">${esc(f.name)}</a>` : esc(f.name))).join(", ");
  return `<div class="banner warn">${ICON.warn}<div>הבדיקה הולכת עכשיו לפי מכוון המרצה, והוא גובר על המכוון הזה.${files ? ` ${files}` : ""}</div>
      ${mayNot("key") ? "" : `<button class="btn secondary small" data-act="key-remove" ${S.keyBusy ? "disabled" : ""}>${S.keyBusy ? ICON.spin : ""}להוציא אותו</button>`}</div>`;
}
// POST api/official-key {remove}, after the same question as the current site's
async function keyRemove() {
  const A = cur();
  if (!A || S.keyBusy || !confirm(NM.KEY_REMOVE_CONFIRM)) return;
  S.keyBusy = true;
  render();
  try {
    await NA.officialKey(NM.keyOut(A));
    await loadFresh();
    toast("מכוון המרצה הוצא מהבדיקה.");
  } catch (e) {
    toast(`מכוון המרצה לא הוצא: ${NA.describeError(e)}`, ICON.warn);
  } finally {
    S.keyBusy = false;
    render();
  }
}

export const hooks = { acts: { "key-remove": () => { keyRemove(); } } };
