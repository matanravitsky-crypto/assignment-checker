// After the approval: the assignment's grading skill, the calibration, and opening the rubric to change it.
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { esc } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { cur, S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { rbJobError } from "./common.js";
import { rbDo } from "./engine.js";

// ---------- the table editor, reopening and approve (rubric/edit.py; GET/POST api/new/rubric/table, open, render, approve, discard) ----------
// the grading skill of the assignment (state.skill): its line, why the last build left none, and "לבנות שוב"; shown where the rubric is
// delivered or approved (the approval stands when the build fails)
export function rbSkillHTML(r, approved) {
  const s = r.skill || {}, behind = Object.keys(s.behind || {}).length > 0, fail = NM.skillFailure(r);
  const off = S.rb.busy || !s.canPublish;
  const button = approved
    ? `<button class="btn secondary small" data-act="rb-publish" ${off ? "disabled" : ""}>${esc(NM.publishLabel(s))}</button>` : "";
  const line = approved ? NM.skillLine(s) : `${NM.skillLine(s)} · ${NM.SKILL_AT_APPROVAL}`;
  return `<div class="rb-skill" role="group" aria-label="סקיל הבדיקה">
    ${fail ? `<div class="banner warn" role="alert">${ICON.warn}<div style="white-space:pre-line"><b>הסקיל לא נבנה.</b> ${esc(fail)}${(r.job && r.job.kind === "approve") ? "<br>האישור נשאר בתוקף." : ""}</div></div>` : ""}
    <div class="banner ${behind || s.error ? "warn" : ""}" role="status">${behind || s.error ? ICON.warn : ICON.check}<div id="rb-skill-line">${esc(line)}</div>${button}</div>
    ${approved && !s.published ? `<p class="hint">${esc(NM.publishNote(s))}</p>` : ""}</div>`;
}
// calibration from the works the current rubric graded (rubric/calibration.py): the line, its cost, and "לכיול ←" after a yes
export const rbNextHTML = () => (!cur() || NM.countsOf(cur()).graded ? "" : `<p style="margin:0 0 12px"><a class="btn primary" href="#grade">${ICON.grade}לשלב הבא: הבדיקה ←</a></p>`);   // nothing graded yet: this is what comes now
export function rbCalibrationHTML(r) {
  const c = r.calibration, st = NM.calibrationState(c, r.job);
  if (st === "none") return "";
  const j = r.job && r.job.kind === "calibrate" ? r.job : null;
  const off = S.rb.busy || st !== "ready";
  const fail = j && !j.running && j.error ? `<div class="banner warn" role="alert">${ICON.warn}<div style="white-space:pre-line">${esc(j.limit ? "המכסה של Claude נגמרה. " : "")}${esc(j.error)}</div></div>` : "";
  const none = j && !j.running && !j.error && j.result && j.result.n === 0
    ? `<div class="banner" role="status">${ICON.check}<div>הכיול לא מצא מה להוסיף למחוון.${j.result.voices ? ` ${esc(j.result.voices)}` : ""}</div></div>` : "";
  const run = st === "running" ? `<div class="banner" role="status">${ICON.spin}<div id="rb-job-line">${esc(NM.jobLine(j) || "הוועדה קוראת את דוחות הבדיקה…")}</div></div>` : "";
  const button = st === "imported" || st === "running" ? ""
    : `<button class="btn secondary small" data-act="rb-calibrate" ${off ? "disabled" : ""}>לכיול ←</button>`;
  return `<div class="rb-skill" role="group" aria-label="כיול מעבודות שנבדקו">${fail}${none}${run}
    <div class="banner ${st === "error" || st === "imported" || st === "open" ? "warn" : ""}" role="status">${st === "error" || st === "open" ? ICON.warn : st === "waiting" ? ICON.clock : ICON.check}<div id="rb-calibration-line">${esc(NM.calibrationLine(c, r.job))}</div>${button}</div>
    ${st === "ready" || st === "waiting" ? `<p class="hint">${esc(NM.CALIBRATE_COST)} מהמנוי שלכם. ההצעות מגיעות למסך הדילמות ונכנסות למחוון רק ב"כן".</p>` : ""}
    ${NM.calibrationUncounted(c) ? `<p class="hint" id="rb-calibration-uncounted">${esc(NM.calibrationUncounted(c))}</p>` : ""}</div>`;
}
const rbCalibrate = () => {
  const c = (S.rb.data || {}).calibration;
  if (!c || !c.ok || Number(c.open) > 0 || !confirm(NM.calibrateAsk(c))) return;
  rbDo("calibrate", async (A) => { await NA.rubricCalibrate(A); toast("הכיול התחיל. אפשר לצאת מהעמוד."); });
};
const rbPublish = () => {
  const ask = NM.publishAsk((S.rb.data || {}).skill);       // a first publish writes the standard grading options: a yes first
  if (ask && !confirm(ask)) return;
  rbDo("publish", async (A) => { await NA.publish(A); toast("בונים את הסקיל. אפשר לצאת מהעמוד."); });
};
// "פתיחה לעריכה" (a draft from the rubric as delivered) for an approved or a delivered rubric; a delivered one can also be approved as it is
export const rbReopenHTML = (r, asIs) => `${rbJobError(r)}<div class="rb-acts">
    <button class="btn secondary" data-act="rb-open" ${S.rb.busy ? "disabled" : ""}>פתיחה לעריכה</button>
    ${asIs ? `<button class="btn secondary" data-act="rb-approve-asis" ${S.rb.busy ? "disabled" : ""}>אישור כמו שהוא</button>` : ""}</div>
  <p class="hint">${asIs ? "\"אישור כמו שהוא\" רושם אישור למחוון שנמסר, בלי לשנות בו כלום" : "פתיחה לעריכה פותחת טיוטה מהמחוון המאושר: שום דבר לא משתנה בבדיקה עד שמאשרים שוב"}.</p>`;

export const hooks = {
  acts: {
    "rb-publish": () => rbPublish(),
    "rb-calibrate": () => rbCalibrate(),
  },
};
