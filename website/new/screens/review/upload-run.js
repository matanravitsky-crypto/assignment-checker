// The return to Moodle: preparing a batch, starting it after a person's yes, following it, and the script it goes by.
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { ICON } from "../../core/icons.js";
import { loadFresh } from "../../core/loading.js";
import { quietRender, render } from "../../core/router.js";
import { asg, asgOf, course, cur, myName, S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { YES_WAIT_MS } from "../../core/ui.js";
import { sleep } from "../../core/wait.js";
import { copyText } from "../../parts/by-script.js";
import { feedbackOnlyOf } from "../../parts/course-policy.js";
import { runsOf } from "../../parts/runs.js";

const SEND_POLL_MS = 2000;

// As the current site uploads (website/app.js prepareLocalSend, startLocalSend, followSend, sendPanelHTML): prepare a
// batch (ZIPs on this computer, nothing goes up), a confirm panel, and only after the person's yes there the server
// gives the script to paste on Moodle's page. Only "all": a part of the works waits for a decision about Moodle
export const upAsg = () => asg(S.up.aid);
// the window itself is website/upload-window.js, the same one as in the current site. Below it stays this file's own
// window, for a system on this computer that does not prepare in the background yet (api/health uploadWindow)
function sharedWindow(A) {
  if (!(S.health && S.health.uploadWindow) || !globalThis.BodekUpload) return false;
  const c = course(A.courseId);
  globalThis.BodekUpload.open({
    api: NA.raw, copy: copyText, toast: (m) => toast(m, ICON.warn), course: A.courseFolder, assignment: A.folder,
    title: A.title, courseTitle: (c && c.name) || "",
    started(job) { S.up.aid = A.id; S.up.job = job; S.up.stopping = false; render(); followSend(); },
  });
  return true;
}
export function openUpload(A) {
  if (sharedWindow(A)) return;
  const U = S.up;
  if (U.aid !== A.id) { U.batch = null; U.grades = null; U.scope = "all"; }
  U.open = true; U.aid = A.id; U.ended = null;
  render();
}
// why the return of A can't start here now: someone else holds it, or another run of A is on ("": it can)
export const upLock = (A) => { const o = NM.returnOwner(A, myName()); return o ? `ההחזרה של המטלה הזו אצל ${o.who}.` : NM.runBlock("upload", runsOf(A)); };
async function uploadPrepare() {
  const A = upAsg(), U = S.up;
  if (!A || U.busy || (U.job && U.job.running) || !NM.uploadScopeOk(U.scope) || !(S.health && S.health.uploadByScript) || upLock(A)) return;
  U.busy = true; U.batch = null; U.ended = null; render();
  try {
    const rep = await NA.uploadPrepare({ course: A.courseFolder, assignment: A.folder, byScript: true });
    const only = NM.gradesOnly(rep);  // every marked work is already in Moodle: only grades wait (website/app.js prepareLocalSend)
    if (only) U.grades = { count: only, aid: A.id, summary: NM.gradesOnlyText(only), shownAt: Date.now() };
    else U.batch = { ...rep, aid: A.id, shownAt: Date.now() };  // its yes counts only after YES_WAIT_MS (a double click)
  } catch (e) {
    toast(NA.describeError(e), ICON.warn);
  } finally {
    U.busy = false; render();
  }
}
// after the yes on the batch (or "המשך" after a stop): the server starts, and gives the script to paste
async function uploadStart(batchId, dryRun = false) {
  const A = upAsg(), U = S.up;
  if (!A || !batchId || U.busy || (U.job && U.job.running) || upLock(A)) return;
  U.busy = true; U.ended = null; render();
  try {
    const rep = await NA.uploadStart({ course: A.courseFolder, assignment: A.folder, batchId, byScript: true, dryRun: !!dryRun });
    U.script = rep.script ? { script: rep.script, url: rep.url, batchId } : null;
    delete rep.script;
    U.job = rep;
    if (!dryRun) U.batch = null;  // after a dry run the confirm panel stays, for the upload itself
    U.stopping = false;
    followSend();
  } catch (e) {
    toast(NA.describeError(e), ICON.warn);
  } finally {
    U.busy = false; render();
  }
}
// "בדיקה מול מודל": only the check after an upload (POST api/upload/verify/start). Nothing is prepared or uploaded: the
// server gives the script, the person pastes it in Moodle's console, and it only reads what Moodle holds
async function verifyStart() {
  const A = upAsg(), U = S.up;
  if (!A || U.busy || (U.job && U.job.running) || NM.returnOwner(A, myName()) || NM.runBlock("upload", runsOf(A)) || !(S.health && S.health.uploadByScript)) return;
  U.busy = true; U.batch = null; U.grades = null; U.ended = null; render();
  try {
    const rep = await NA.verifyStart(A);
    U.script = rep.script ? { script: rep.script, url: rep.url, batchId: "" } : null;
    delete rep.script;
    U.job = rep;
    U.stopping = false;
    followSend();
  } catch (e) {
    toast(NA.describeError(e), ICON.warn);
  } finally {
    U.busy = false; render();
  }
}
// "העלה N ציונים" (website/app.js gradesButton → prepareLocalGrades): how many wait, and the confirm panel
async function gradesPrepare() {
  const A = upAsg(), U = S.up;
  // feedbackOnlyOf: the count of grades waiting may be older than the course's settings (the server's view of an
  // assignment does not watch the course's settings folder); its button is off, and the click is refused here too
  if (!A || U.busy || (U.job && U.job.running) || upLock(A) || feedbackOnlyOf(A)) return;
  U.busy = true; U.batch = null; U.ended = null; render();
  try {
    const g = await NA.grades(A.courseFolder, A.folder);
    if (g.uploading) toast(`${g.uploading} מעלה את המטלה הזו עכשיו.`, ICON.warn);
    else if (!g.count) toast("אין ציונים חדשים להעלאה.", ICON.check);
    else U.grades = { ...g, aid: A.id, shownAt: Date.now() };
  } catch (e) {
    toast(NA.describeError(e), ICON.warn);
  } finally {
    U.busy = false; render();
  }
}
// after the yes on the grades (website/app.js startLocalGrades): the server starts and gives the script to paste
async function gradesStart() {
  const A = upAsg(), U = S.up;
  if (!A || !U.grades || U.grades.aid !== A.id || U.busy || (U.job && U.job.running) || upLock(A)) return;
  U.busy = true; U.ended = null; render();
  try {
    const rep = await NA.gradesStart({ course: A.courseFolder, assignment: A.folder, byScript: true });
    U.script = rep.script ? { script: rep.script, url: rep.url, batchId: "" } : null;
    delete rep.script;
    U.job = rep;
    U.grades = null;
    U.stopping = false;
    followSend();
  } catch (e) {
    toast(NA.describeError(e), ICON.warn);
  } finally {
    U.busy = false; render();
  }
}
async function followSend() {
  const U = S.up;
  if (U.follow) return;
  U.follow = true;
  let job = U.job, shown = job && job.done, failures = 0;
  try {
    while (job && job.running) {
      await sleep(SEND_POLL_MS);
      try { job = await NA.uploadStatus(); failures = 0; } catch (e) { if (++failures >= 3) throw e; continue; }
      U.job = job;
      quietRender();
      if (job.done !== shown) { shown = job.done; await loadFresh(); }  // every ZIP that went up marks its works "הוחזרה"
    }
  } catch (e) {
    toast(`אי אפשר לקבל את מצב ההעלאה: ${NA.describeError(e)}`, ICON.warn);
  } finally {
    U.follow = false; U.stopping = false;
  }
  await loadFresh();
  if (job && !job.running) {
    const verifying = job.phase === "verify";
    let text = [job.message || (verifying ? (job.stopped ? "הבדיקה נעצרה" : "הבדיקה הסתיימה") : job.stopped ? "ההעלאה נעצרה" : "ההעלאה הסתיימה"), NM.verifyAdvice(job)].filter(Boolean).join(" ");
    const A = asgOf(job.course, job.assignment);
    if (A && !verifying && !job.dry_run && feedbackOnlyOf(A)) text = `${text} ${NM.NO_GRADES_LINE}.`;
    if (A) U.ended = { aid: A.id, text, warn: !!job.stopped || (verifying && !(job.verify && job.verify.ok && job.verify.complete)) };
    if (!job.stopped) U.script = null;
    render();
    if (!(globalThis.BodekUpload && globalThis.BodekUpload.isOpen())) toast(text, job.stopped ? ICON.warn : ICON.check);  // the window says it
  }
}
async function uploadStop() {
  const U = S.up;
  if (!U.job || !U.job.running || U.stopping) return;
  U.stopping = true; render();
  try {
    const j = await NA.uploadStop();
    if (!U.follow) U.job = j;
  } catch (e) {
    U.stopping = false; render();
    toast(NA.describeError(e), ICON.warn);
  }
}
// "העבר אליי" (website/app.js changeTask, from its task board): the return of A becomes mine, with the same body
async function takeReturn(A) {
  if (!A || S.up.taking) return;
  S.up.taking = true; render();
  try {
    const rep = await NA.task({ course: A.courseFolder, assignment: A.folder, stage: "return", take: true });
    A.owners = { ...(A.owners || {}), return: rep.owner };
    toast(`ההחזרה של ${A.title} אצלך עכשיו`);
  } catch (e) {
    toast(NA.describeError(e), ICON.warn);
  } finally {
    S.up.taking = false; render();
  }
}
async function sendScriptCopy() {
  const sc = S.up.script;
  if (!sc) return false;
  const ok = await copyText(sc.script);
  toast(ok ? "הסקריפט הועתק. מדביקים ב-Console של מודל." : "ההעתקה נכשלה. לוחצים שוב על הכפתור.", ok ? ICON.check : ICON.warn);
  return ok;
}
async function sendScriptGo() {
  const sc = S.up.script;
  if (!sc || !(await sendScriptCopy())) return;
  window.open(sc.url, "_blank");  // no noopener: the script on Moodle's page asks the system through this tab
}

// Moodle's page may not connect to this computer (Content-Security-Policy), so the script there asks through this
// tab (website/app.js, the same listener): only Moodle's page, only the four addresses of the script upload
// (NM.relayAsk), and the server checks the run's token
async function relay(e) {
  const ask = NM.relayAsk(e.data, e.origin, S.health && S.health.moodleOrigin, !!e.source);
  if (!ask) return;
  const out = { bodekReply: ask.id, ...(await NA.scriptRelay(ask.path, ask.post, ask.body)) };
  e.source.postMessage(out, e.origin, out.body ? [out.body] : []);
}
// the yes on the prepared batch: for the window's assignment only (website/app.js), and not as the second click of a
// double click on "הכנת הקבצים"
const yesCounts = (x) => !!x && Date.now() - (x.shownAt || 0) >= YES_WAIT_MS;
function sendYes(dryRun) {
  const b = S.up.batch;
  if (b && b.aid === S.up.aid && yesCounts(b)) uploadStart(b.id, dryRun);
}

export const hooks = {
  start: () => window.addEventListener("message", relay),
  // an upload of this computer that began before this page (or in the current site): follow it
  loaded(next) {
    if (!S.up.follow) S.up.job = next.sending || null;
    if (S.up.job && S.up.job.running) setTimeout(followSend, 0);
  },
  unsaved: () => S.up.batch || S.up.busy || (S.up.script && S.up.job && S.up.job.running),
  acts: {
    "send-prepare": () => { uploadPrepare(); },
    "send-cancel"() { S.up.batch = null; render(); },
    "send-confirm": () => sendYes(false),
    "send-dry": () => sendYes(true),
    "send-resume"() { const r = NM.sendResume(S.up.job); if (r) uploadStart(r.batchId, r.dryRun); },   // a dry run stays dry
    "send-stop": () => { uploadStop(); },
    "send-script-go": () => { sendScriptGo(); },
    "send-script-copy": () => { sendScriptCopy(); },
    "grades-flow": () => { gradesPrepare(); },
    "grades-confirm"() { if (yesCounts(S.up.grades)) gradesStart(); },
    "grades-cancel"() { S.up.grades = null; render(); },
    "verify-go": () => { verifyStart(); },
    "return-take"() { const A = S.up.open ? upAsg() : cur(); if (A) takeReturn(A); },
  },
};
