// The step "מכוון חדש": what is worth adding before a build, the build while it runs, and one that was cut in the middle.
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { esc } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { readyStep } from "../../parts/ready.js";
import { rbDiscardBtn } from "./common.js";
import { rbDo } from "./engine.js";
import { guideHTML, guideKeep } from "./guidance.js";
import { rbImportZoneHTML } from "./import.js";

// POST api/new/rubric/build and stop (rubric/build.py). Nothing is required and nothing is asked: the list says what is worth adding,
// the committee builds from 5 works, and the same run goes on to its first round of works (samples.js).
// why a build cannot run here now, in one line (start and resume both need it): only Claude Code of this computer
const rbRunBlock = () => (readyStep().step !== "ok" ? "Claude Code לא מוכן במחשב הזה (למעלה)" : S.rb.busy ? "רגע, הפעולה הקודמת עוד רצה" : "");
// why the start button is off, in one line: "" when a build may start
const rbBlock = (r) => (NM.startItems(r.materials).nothing ? "אין עוד ממה לבנות: מושכים עבודות או מוסיפים דף תרגיל" : rbRunBlock());
const rbBuildError = (r) => {
  const j = r.job && r.job.kind === "build" && !r.job.running && r.job.error ? r.job : null;
  return j ? `<div class="banner warn" role="alert">${ICON.warn}<div style="white-space:pre-line">${esc(j.limit ? "המכסה של Claude נגמרה. " : "")}${esc(j.error)}</div></div>` : "";
};
export function rbStartHTML(r, A) {
  const m = NM.startItems(r.materials), why = rbBlock(r);
  const rows = m.items.map((i) => (i.ok ? `<li class="ok"><span class="rb-n">${ICON.check}</span><span>${esc(i.label)}</span></li>`
    : `<li><a class="rb-more" href="${i.link}"><span class="rb-n">${ICON.plus}</span><span>${esc(i.label)}</span><span class="link">להוסיף</span></a></li>`)).join("");
  return `${rbBuildError(r)}<ul class="rb-list">${rows}</ul>${m.advice ? `<p class="hint">${esc(m.advice)}</p>` : ""}
    ${guideHTML(A)}
    <div class="rb-acts"><button class="btn primary" data-act="rb-build" ${why ? "disabled" : ""} title="${esc(why)}">בניית מכוון</button>
      ${why ? `<span class="hint" id="rb-why">${esc(why)}</span>` : ""}</div>
    ${rbImportZoneHTML(false)}`;
}
// the yes before a build: the cost first (whoever clicks pays), then the question
const rbBuild = (y, again) => {
  if (!confirm(again ? NM.resumeAsk(y) : NM.buildAsk(y))) return;
  rbDo("build", async (A) => {
    await guideKeep(A);
    try { await NA.rubricBuild(A, y); } catch (e) {
      const old = NM.oldBuildRefusal(e, y);
      if (!old) throw e;
      toast(old, ICON.warn);
      return;
    }
    S.rb.stopAsked = false;
    toast("הבנייה התחילה. אפשר לצאת מהעמוד.");
  });
};
const rbStop = () => rbDo("stop", async (A) => {
  const got = await NA.rubricStop(A);
  S.rb.stopAsked = !!got.stopped;
  toast(got.stopped ? "העצירה התבקשה: הבנייה נעצרת אחרי התפקיד שרץ עכשיו." : "שום בנייה לא רצה כאן.", got.stopped ? undefined : ICON.warn);
});
export function rbBuildingHTML(r) {
  const j = r.job || {}, line = NM.jobLine(j) || "הוועדה בונה את הטיוטה…";
  const bar = j.phase === "committee" && j.total ? `<progress max="${esc(j.total)}" value="${esc(j.current)}" aria-label="${esc(line)}"></progress>` : "";
  const stop = S.rb.stopAsked ? `<p class="hint">העצירה התבקשה: הבנייה נעצרת אחרי התפקיד שרץ עכשיו, ומה שהסתיים נשמר.</p>`
    : `<div class="rb-acts"><button class="btn secondary small" data-act="rb-stop" ${S.rb.busy ? "disabled" : ""}>עצירה</button></div>`;
  return `<div class="banner" role="status">${ICON.spin}<div id="rb-job-line">${esc(line)}</div></div>${bar}${stop}
    <p class="hint">אפשר לצאת מהעמוד.</p>`;
}
export function rbInterruptedHTML(r) {
  const d = r.draft || {}, why = NM.interruptedWhy(r), block = rbRunBlock();
  return `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(why)}<br><small>מה שהסתיים נשמר בטיוטה${d.by ? ` של ${esc(d.by)}` : ""}.</small></div></div>
    <div class="rb-acts"><button class="btn primary" data-act="rb-resume" ${block ? "disabled" : ""} title="${esc(block)}">להמשיך מאיפה שנעצר</button>${rbDiscardBtn()}</div>
    ${block ? `<p class="hint">${esc(block)}</p>` : ""}`;
}
export const rbElsewhereHTML = (r) => `<div class="banner" role="status">${ICON.warn}<div>${esc(NM.lockLine(r.lock, Date.now()))}</div></div>`;

export const hooks = {
  acts: {
    "rb-build"() { rbBuild(NM.buildY(((S.rb.data || {}).materials || {}).submissions)); },
    "rb-resume"() { if (S.rb.data && !rbRunBlock()) rbBuild(Number((S.rb.data.draft || {}).y) || 0, true); },
    "rb-stop": () => { rbStop(); },
  },
};
