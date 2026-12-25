// The state of the assignment's rubric, S.rb (GET api/new/rubric), read again while something runs, and rbDo: the way every
// button of this folder asks the server for something. It knows none of the steps: each step reads its own part when
// the state was read (the hook rubricRead).
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { ICON } from "../../core/icons.js";
import { loadFresh } from "../../core/loading.js";
import { each, route } from "../../core/registry.js";
import { quietRender, render } from "../../core/router.js";
import { asg, cur, S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { rmFlush, rmQueue } from "../../parts/remark-queue.js";

// One panel by phase: NM.rubricPhase.
const RUBRIC_POLL_MS = 3000;
export const rbForget = () => { S.dl.aid = null; S.sm.aid = null; S.rb.aid = null; S.rb.data = null; S.rb.error = ""; S.rb.tb = null; S.rb.busy = ""; S.rb.y = null; S.rb.imp = null; S.rb.stopAsked = false; clearTimeout(S.rb.timer); };  // read again each time the page opens
export async function rbLoad(A) {
  clearTimeout(S.rb.timer);
  if (S.rm.aid !== A.id) S.rm = { aid: A.id, text: "", q: "", letter: "", off: {}, ticks: {} };
  if (S.rb.imp && S.rb.imp.aid !== A.id) S.rb.imp = null;               // a chosen file and an unsaved text belong to the assignment they were made in
  S.rb = { ...S.rb, aid: A.id, data: null, error: "", loading: true };
  if (rmQueue().length) rmFlush(true).then(() => rbRead(A));
  await rbRead(A);
}
// a step opens from its top: the one before it may be thousands of pixels long
const rbTop = () => { const p = route() === "rubric" && document.querySelector(".rb-panel"); if (p && p.getBoundingClientRect().top < 0) window.scrollTo(0, Math.max(0, p.getBoundingClientRect().top + window.scrollY - barHeight() - 12)); };
export const barHeight = () => { const b = document.querySelector(".topbar"); return b ? b.getBoundingClientRect().height : 0; };
const phaseNow = () => (S.rb.data ? NM.rubricPhase(S.rb.data) : "");
// an action of this screen that asks the server and then reads the state again; one that moved the rubric to another
// step (a build that started, an approval) shows that step from its top
export async function rbDo(label, fn, after) {
  const A = cur(), was = phaseNow();
  if (!A || S.rb.busy) return;
  S.rb.busy = label; render();
  try { await fn(A); if (after) await after(A); }
  catch (e) { toast(NA.describeError(e), ICON.warn); }
  finally { S.rb.busy = ""; clearTimeout(S.rb.timer); await rbRead(A, true); if (S.rb.aid === A.id && phaseNow() !== was) rbTop(); }
}

// A rubric that was delivered (here or on another computer) changes files that api/changes does not watch when the points
// stay as they were. The state of the rubric tells: another file than the page has = the assignment is read again, once a file
let sawFile = "";
async function newRubricFile(A, r) {
  const file = NM.deliveredFile((asg(A.id) || {}).rubricFile, r.file);
  if (!file || file === sawFile) return;
  sawFile = file;
  await loadFresh();
}

// what makes the page ask again in a few seconds
const RUNNING_PHASES = ["building", "publishing", "elsewhere", "importing"];
const stillRuns = (r, phase) => RUNNING_PHASES.includes(phase) || !!(r && (NM.texBusy(r.tex) || (r.job && r.job.running)));
// reads the state; while a job runs here, or another computer holds the lock, it asks again in a few seconds
// `draw`: draw the page also when the server's answer is the same as before (the page itself changed: the buttons were off while it worked)
export async function rbRead(A, draw) {
  const before = !draw && S.rb.data && !S.rb.loading ? JSON.stringify([S.rb.data, S.rb.error]) : "";
  try {
    const r = await NA.rubric(A);
    if (S.rb.aid !== A.id) return;
    S.rb.data = r; S.rb.error = "";
    await newRubricFile(A, r);
  } catch (e) {
    if (S.rb.aid === A.id) S.rb.error = NA.describeError(e);
  } finally {
    if (S.rb.aid === A.id) {
      S.rb.loading = false;
      const phase = phaseNow();
      each("rubricRead", A, phase);                         // each step reads what it shows (the table, the dilemmas, the sample works)
      if (route() === "rubric") {
        // the page is drawn again only when something changed: a redraw every few seconds loses a click or a marked text
        const same = before && before === JSON.stringify([S.rb.data, S.rb.error]);
        if (!same) quietRender();
        if (stillRuns(S.rb.data, phase)) S.rb.timer = setTimeout(() => { if (route() === "rubric" && (cur() || {}).id === A.id) rbRead(A); }, RUBRIC_POLL_MS);
      }
    }
  }
}
