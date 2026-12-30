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
import { claudePanel, keyPanel, rubricFileHTML } from "./files.js";
import { guidePanel } from "./guidance.js";
import { rbImportingHTML, rbReimportHTML } from "./import.js";
import { rbCalibrationHTML, rbNextHTML, rbReopenHTML, rbSkillHTML } from "./publish.js";
import { rbRemarksHTML } from "./remarks.js";
import { rbSamplesHTML } from "./samples.js";
import { tbDirty } from "./table.js";
import { rbTexHTML, TEX_PHASES } from "./tex.js";
import { refPanel } from "./wording.js";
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
import { hooks as wording } from "./wording.js";
import { hooks as files } from "./files.js";

// grading/grade.py RUBRIC_RULE, as the current site says it (website/app.js RUBRIC_RULE)
const RUBRIC_RULE = "הניקוד ניתן אך ורק לפי המכוון של המטלה: לכל שאלה הניקוד שלה במכוון, ולא יותר. המערכת לא מחלקת ניקוד בעצמה, ובלי מכוון אין ציונים.";

// what the grading of this assignment reads: the rubric (read only, from Assignment details.json), its PDF, the
// lecturer's official key (saved here for the whole team), and the instructions and Claude settings kept in this
// browser in the current site's keys. Building a rubric stays in the current site's way (the design's part 6)
function rubricView() {
  const A = cur();
  if (!A) return chooseView();
  if (S.rb.aid !== A.id) rbLoad(A);
  const rubric = A.rubric || [], total = rubric.reduce((p, q) => p + (Number(q.points) || 0), 0), k = A.officialKey;
  const only = NM.pointsOnly(A);
  const kind = A.noRubric || only || (!rubric.length && !k) ? "todo" : "done";
  const status = A.noRubric ? "אין מכוון" : only ? `יש ניקוד (${total}), עוד אין מכוון` : rubric.length ? `${ICON.check}${NM.noGrade(A) ? `${rubric.length} סעיפים, רק הערות` : `${rubric.length} שאלות, ${total} נקודות`}` : k ? `${ICON.check}הניקוד ממכוון המרצה` : "אין מכוון";
  const desc = `${esc(course() ? course().name : "")} · ${esc(A.title)}. המכוון שלפיו נבדקות כל העבודות של ההגשה, מכוון המרצה וההנחיות לבדיקה.`;
  return `${heroHTML(2, "מכוון והנחיות לבדיקה", desc, kind, `<span class="stage-status ${kind}">${status}</span>`, "rubric")}
    ${rbReadyHTML(A)}${rbHTML(A)}
    <div class="split wide-first">
      <div class="stack">${S.rb.data && NM.rubricPhase(S.rb.data) !== "start" ? guidePanel(A) : ""}${rubricPanel(A)}${refPanel(A)}${keyPanel(A)}</div>
      <div class="stack">${rubricFileHTML(A)}${claudePanel(A)}</div>
    </div>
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
  samples: { title: "5 עבודות לדוגמה", lg: "rubricSamples", body: (r) => rbSamplesHTML(r) },
  approve: { title: "ממתין לאישור", lg: "rubricApprove", body: (r) => rbApproveHTML(r) },
  publishing: { title: "המכוון נמסר עכשיו", lg: "rubricApprove", body: (r) => rbJobHTML(r, r.job && r.job.kind === "publish" ? "בונים את סקיל הבדיקה…" : "מוסרים את המכוון לתיקיית פדגוגי…") },
  delivered: { title: "נמסר, ממתין לאישור", lg: "rubricApprove", body: (r) => `<p class="lead-line" style="margin:0 0 10px">המכוון נמסר לתיקיית פדגוגי וממתין לאישור של אדם מהצוות.</p>${rbSkillHTML(r, false)}<p class="hint">${esc(NM.publishNote(r.skill))}</p>${r.imported ? rbReimportHTML(r, true) : rbReopenHTML(r, true)}${rbRemarksHTML(r)}` },
  approved: { title: "מכוון מאושר", lg: "rubricApproved", body: (r) => `<p class="lead-line" style="margin:0 0 10px">המכוון מאושר, והבדיקה הולכת לפיו.</p>${rbNextHTML()}${rbSkillHTML(r, true)}${stalePanelHTML(cur())}${rbCalibrationHTML(r)}${r.imported ? rbReimportHTML(r, false) : rbReopenHTML(r, false)}${rbRemarksHTML(r)}` },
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
  return panel(P.title, `<div class="panel-body">${rbStepsHTML(phase, r)}${bad}${P.body(r)}${TEX_PHASES.includes(phase) ? rbTexHTML(r) : ""}</div>`,
    { lg: P.lg, cls: "rb-panel" });
}
function rubricPanel(A) {
  const rubric = A.rubric || [], total = rubric.reduce((p, q) => p + (Number(q.points) || 0), 0);
  const rows = rubric.map((q) => `<div class="rubric-row">
      <span class="rq">${esc(q.label)}</span>
      ${NM.noGrade(A) ? "" : `<span class="rpts"><b class="num">${esc(q.points)}</b><span>נק׳</span></span>`}
      <span>${q.criteria ? esc(q.criteria) : ""}</span></div>`).join("");
  const body = A.noRubric ? `<div class="banner warn">${ICON.warn}<div><b>${NM.noGrade(A) ? "עוד אין מכוון הערות." : "אין מכוון, ולכן אין ציונים."}</b> ${esc(A.noRubric)}</div></div>`
    : rubric.length ? `${rows}${NM.noGrade(A) ? "" : `<div class="total-line"><span>סך הכל</span><span class="num">${total} נק׳</span></div>`}`
    : `<p class="lead-line">${A.officialKey ? "אין מכוון בקובץ המטלה: הניקוד לכל שאלה מגיע ממכוון המרצה." : "עוד אין מכוון למטלה הזו."}</p>`;
  return panel("המכוון", `<div class="panel-body">${body}
      <p class="hint">${NM.noGrade(A) ? `בקורס הזה נותנים רק הערות. מה נחשב טעות ומה כותבים עליה נקבע במכוון (Rubric.md בתיקייה "פדגוגי"), ולא צריך בו ניקוד.` : `כך הבדיקה קוראת את המכוון מהקובץ Assignment details.json שבתיקיית המטלה. ${esc(RUBRIC_RULE)}`}</p>
      <p class="hint">בונים מכוון ומשנים אותו בחלון שלמעלה. כשהוא מאושר, הוא מופיע כאן, וגם <a class="link" href="../#/">באתר הנוכחי</a>.</p>
      <p class="hint"><a class="link" href="#details">פרטי המטלה</a>: הסעיפים, ${NM.noGrade(A) ? "" : "הניקוד והציון המרבי, "}דף התרגיל והפתרון הרשמי.</p></div>`,
    { meta: `${esc(course() ? course().name : "")}, ${esc(A.title)}` });
}

// a step of the list above, or of the buttons at its end: the server moves the draft to it
function goStep(step) {
  if (tbDirty()) { toast("יש שינויים שלא נשמרו בטבלה: שומרים אותם לפני שעוברים שלב.", ICON.warn); return; }
  rbDo("step", async (A) => {
    await dlKeep(A);                                        // the answers picked and not saved yet go into the draft first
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
}, table, build, guidance, dilemmas, samples, approve, remarks, importing, publish, tex, wording, files];
