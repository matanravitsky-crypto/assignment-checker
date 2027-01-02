// Stage 2 (#rubric): the page of the rubric. It shows the step the rubric is in (RUBRIC_PHASES), and beside it what the
// grading reads. Each step is a file of this folder; engine.js holds the state they all share (S.rb).
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { esc } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { course, cur, S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { heroHTML, panel } from "../../core/ui.js";
import { chooseView } from "../../parts/choose.js";
import { readyPanelHTML } from "../../parts/ready.js";
import { stalePanelHTML } from "../../parts/regrade.js";
import { rbApproveHTML } from "./approve.js";
import { rbBuildingHTML, rbElsewhereHTML, rbInterruptedHTML, rbStartHTML } from "./build.js";
import { rbDiscardBtn, rbJobHTML } from "./common.js";
import { dlKeep, rbDilemmasHTML } from "./dilemmas.js";
import { rbDo, rbForget, rbLoad } from "./engine.js";
import { keyLine, rubricPanel } from "./files.js";
import { guidePanel } from "./guidance.js";
import { rbImportingHTML, rbReimportHTML } from "./import.js";
import { rbCalibrationHTML, rbNextHTML, rbReopenHTML, rbSkillHTML } from "./publish.js";
import { rbRemarksHTML } from "./remarks.js";
import { rbSamplesHTML, smKeep } from "./samples.js";
import { tbDirty } from "./table.js";
import { rbTexHTML, TEX_PHASES } from "./tex.js";
import { hooks as table } from "./table.js";
import { hooks as build } from "./build.js";
import { hooks as dilemmas } from "./dilemmas.js";
import { hooks as guidance } from "./guidance.js";
import { hooks as samples } from "./samples.js";
import { hooks as approve } from "./approve.js";
import { hooks as remarks } from "./remarks.js";
import { hooks as importing } from "./import.js";
import { hooks as publish } from "./publish.js";
import { hooks as tex } from "./tex.js";
import { hooks as files } from "./files.js";

// the page: the steps of the rubric, and under them only what there is (the team's words about the assignment, the rubric's questions).
// An assignment with no rubric shows the place to build one or to drop its file, and nothing else (Matan, 2027-01-02)
function rubricView() {
  const A = cur();
  if (!A) return chooseView();
  if (S.rb.aid !== A.id) rbLoad(A);
  const rubric = A.rubric || [], total = rubric.reduce((p, q) => p + (Number(q.points) || 0), 0), k = A.officialKey;
  const only = NM.pointsOnly(A);
  const kind = A.noRubric || only || (!rubric.length && !k) ? "todo" : "done";
  const status = A.noRubric ? "אין מכוון" : only ? `יש ניקוד (${total}), עוד אין מכוון` : rubric.length ? `${ICON.check}${NM.noGrade(A) ? `${rubric.length} סעיפים, רק הערות` : `${rubric.length} שאלות, ${total} נקודות`}` : k ? `${ICON.check}הניקוד ממכוון המרצה` : "אין מכוון";
  const guide = S.rb.data && NM.rubricPhase(S.rb.data) !== "start" ? guidePanel(A) : "", under = guide || rubricPanel(A);
  return `${heroHTML("מכוון והנחיות לבדיקה", kind, `<span class="stage-status ${kind}">${status}</span>`, "rubric")}
    ${rbReadyHTML(A)}${keyLine(A)}${rbHTML(A)}
    ${under ? `<div class="split wide-first"><div class="stack">${guide}${guide ? "" : rubricPanel(A)}</div><div class="stack">${guide ? rubricPanel(A) : ""}</div></div>` : ""}
    ${kind === "done" ? `<div class="row-end" style="margin-top:16px"><a class="btn primary" href="#grade">${ICON.grade}לשלב הבא: הבדיקה ←</a></div>` : ""}`;
}
// the phase → its title, its "מה קורה כאן" and what it shows
const RUBRIC_PHASES = {
  start: { title: "מכוון חדש", lg: "rubricStart", body: (r) => rbStartHTML(r, cur()) },
  importing: { title: "מייבאים מכוון", lg: "rubricImporting", body: (r) => rbImportingHTML(r) },
  building: { title: "הבנייה רצה", lg: "rubricBuilding", body: (r) => rbBuildingHTML(r) },
  interrupted: { title: "הבנייה נקטעה", lg: "rubricBuilding", body: (r) => rbInterruptedHTML(r) },
  elsewhere: { title: "מחשב אחר בונה", lg: "rubricElsewhere", body: (r) => rbElsewhereHTML(r) },
  dilemmas: { title: "שאלות על המכוון", lg: "rubricDilemmas", body: (r) => rbDilemmasHTML(r) },
  samples: { title: "הוועדה עוברת על 5 עבודות", lg: "rubricSamples", body: (r) => rbSamplesHTML(r) },
  approve: { title: "ממתין לאישור", lg: "rubricApprove", body: (r) => rbApproveHTML(r) },
  publishing: { title: "המכוון נמסר עכשיו", lg: "rubricApprove", body: (r) => rbJobHTML(r, r.job && r.job.kind === "publish" ? "בונים את סקיל הבדיקה…" : "מוסרים את המכוון לתיקיית פדגוגי…") },
  delivered: { title: "נמסר, ממתין לאישור", lg: "rubricApprove", body: (r) => `${rbSkillHTML(r, false)}${r.imported ? rbReimportHTML(r, true) : rbReopenHTML(r, true)}${rbRemarksHTML(r)}` },
  approved: { title: "מכוון מאושר", lg: "rubricApproved", body: (r) => `${rbNextHTML()}${rbSkillHTML(r, true)}${stalePanelHTML(cur())}${rbCalibrationHTML(r)}${r.imported ? rbReimportHTML(r, false) : rbReopenHTML(r, false)}${rbRemarksHTML(r)}` },
};
const rbStepsHTML = (phase, r) => `<ol class="rb-steps" aria-label="שלבי בניית המכוון">${NM.rubricSteps(phase, r).map((st, i) => {
    const inner = `<span class="rb-n">${st.state === "done" ? ICON.check : i + 1}</span><span>${esc(st.label)}${st.note ? ` <small>· ${esc(st.note)}</small>` : ""}</span>`;
    return `<li class="${st.state}" ${st.state === "now" ? `aria-current="step"` : ""}>${st.go ? `<button type="button" data-act="rb-step" data-step="${st.key}" ${S.rb.busy ? "disabled" : ""}>${inner}</button>` : inner}</li>`;
  }).join("")}</ol>`;
// Claude Code of this computer (item 1's readiness panel, the same one the grading page shows) where a build may be started
function rbReadyHTML(A) {
  const ph = S.rb.data && S.rb.aid === A.id ? NM.rubricPhase(S.rb.data) : "";
  return ["start", "interrupted", "importing", "samples"].includes(ph) || (S.rb.data && S.rb.data.imported && ["delivered", "approved"].includes(ph)) ? readyPanelHTML(A, "build") : "";
}
function rbHTML(A) {
  const R = S.rb;
  if (!R.data) {
    return panel("מכוון חדש", `<div class="panel-body">${R.error ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(R.error)}</div></div>`
      : `<div class="banner">${ICON.spin}<div>קורא את מצב המכוון…</div></div>`}</div>`);
  }
  const r = R.data, phase = NM.rubricPhase(r), P = RUBRIC_PHASES[phase];
  const bad = r.draft && r.draft.error
    ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(r.draft.error)}<br><small>אם הקובץ לא נקרא גם אחרי שהסנכרון נגמר, צריך לזרוק את הטיוטה.</small></div>${rbDiscardBtn()}</div>`
    : r.draft && r.draft.orphan
      ? `<div class="banner warn" role="alert">${ICON.warn}<div>בתיקיית הטיוטה יש קבצים בלי קובץ מצב: אולי OneDrive עוד מביא אותה ממחשב אחר, ואולי פתיחה שנקטעה.<br><small>אחרי שהסנכרון נגמר, אפשר לזרוק אותה.</small></div>${rbDiscardBtn()}</div>` : "";
  return panel(P.title, `<div class="panel-body">${rbStepsHTML(phase, r)}${bad}${P.body(r)}${TEX_PHASES.includes(phase) ? rbTexHTML(r, phase === "start") : ""}</div>`,
    { lg: P.lg, cls: "rb-panel" });
}
// a step of the list above, or of the buttons at its end: the server moves the draft to it
function goStep(step) {
  if (tbDirty()) { toast("יש שינויים שלא נשמרו בטבלה: שומרים אותם לפני שעוברים שלב.", ICON.warn); return; }
  rbDo("step", async (A) => {
    await dlKeep(A);                                        // the answers picked and not saved yet go into the draft first
    await smKeep(A);                                        // and what was typed under a work waits as a remark
    const got = await NA.setStep(A, step);
    if (got.error) toast(`ה-PDF לא נבנה: ${got.error}`, ICON.warn);
  });
}

export const hooks = [{
  views: { rubric: rubricView },
  moved(now, was) {
    if (now === "rubric" && was !== "rubric") rbForget();   // read again each time the page opens
    if (now !== "rubric" && was === "rubric") clearTimeout(S.rb.timer);
  },
  click(t) {                                                // the browser folds these by itself; the next drawing keeps them as the person left them
    const fold = t.closest("details[data-fold] > summary");
    if (fold) { S.folds[fold.parentElement.dataset.fold] = !fold.parentElement.open; return true; }
    const report = t.closest("details.rb-report > summary");
    if (report) { S.rbReport[(cur() || {}).id] = !report.parentElement.open; return true; }
    return false;
  },
  acts: { "rb-step": (btn) => goStep(btn.dataset.step) },
}, table, build, guidance, dilemmas, samples, approve, remarks, importing, publish, tex, files];
