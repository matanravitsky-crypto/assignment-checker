// Stage 1 (#pull), a pull from the click to its end: the script a person pastes in Moodle's page, following the parts that
// come, and the panels that show it. The tab that already counted (count.js) needs no second paste.
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { esc, plural } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { loadFresh } from "../../core/loading.js";
import { route } from "../../core/registry.js";
import { render } from "../../core/router.js";
import { asgOf, cur, S, sel, setSel } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { sleep } from "../../core/wait.js";
import { copyText, PASTE_STEPS } from "../../parts/by-script.js";
import { runsOf } from "../../parts/runs.js";
import { draftMoodleId } from "./slot.js";
import { liveTab, takeFromTab } from "./count.js";

const PULL_POLL_MS = 1000;

// "משוך" (website/app.js startPullFlow): the server gives the script and the grading page; nothing starts yet
export async function startPull({ full = false, limit = 0 } = {}) {
  const A = cur(), P = S.pull;
  if (!A || P.run || P.busy || !(S.state && S.state.root) || !(S.health && S.health.pullByScript) || NM.runBlock("pull", runsOf(A))) return;
  const moodleId = draftMoodleId(A);
  if (moodleId === undefined) return;
  P.busy = true; P.script = null; render();
  try {
    const s = await NA.pull(NM.pullBody(A, { script: true, moodleId, full, limit, rest: true }));
    if (!s.script) throw Object.assign(new Error(), { status: 200, error: "המערכת במחשב הזה לא החזירה סקריפט. כדאי לרענן את הדף." });
    P.script = { ...s, aid: A.id, full, limit, started: false };
  } catch (e) {
    toast(NA.describeError(e), ICON.warn);
  } finally {
    P.busy = false; render();
  }
}
// "משוך" when Moodle's tab already counted and waits: no second paste
export function pullTab(limit) {
  const A = cur();
  if (A && liveTab(A) && !S.pull.run && !NM.runBlock("pull", runsOf(A))) runPull(A, false, limit, true);
}
const TAB_LOST = "הלשונית של מודל נסגרה, ולכן שום דבר לא ירד. לוחצים שוב \"משוך\" ומדביקים.";
async function pullScriptCopy() {
  const ok = !!S.pull.script && await copyText(S.pull.script.script);
  toast(ok ? "הסקריפט הועתק. מדביקים ב-Console של מודל." : "ההעתקה לא הצליחה. כדאי לאשר ל-Chrome גישה ללוח ולנסות שוב.", ok ? ICON.check : ICON.warn);
  return ok;
}
// one click: copies the script, opens Moodle's grading page, and waits for the parts in Downloads (website/app.js pullScriptGo)
async function pullScriptGo() {
  const A = cur(), s = S.pull.script;
  if (!A || !s || s.aid !== A.id || s.started || S.pull.run) return;
  if (!(await pullScriptCopy())) return;
  window.open(s.url, "_blank", "noopener");
  s.started = true;
  await runPull(A, s.full, s.limit);
  if (S.pull.script === s) S.pull.script = null;
  render();
}
// POST api/pull {byScript} answers only when the pull ends; meanwhile GET api/pull every second (website/app.js runLocalPull)
async function runPull(A, full, limit, tab = false) {
  const P = S.pull;
  if (P.run || !(S.state && S.state.root)) return;
  const moodleId = draftMoodleId(A);
  if (moodleId === undefined) return;
  const run = (P.run = { aid: A.id, startedAt: Date.now(), p: { phase: "paste" }, tab, limit });
  render();
  let settled = false;
  const post = NA.pull(NM.pullBody(A, { moodleId, full, limit, byScript: true })).finally(() => { settled = true; });
  followPull(A, run, () => settled);
  try {
    const rep = await post, total = (rep.result || {}).total;
    P.report = { ...rep, aid: A.id };
    if (P.run === run) P.run = null;
    await loadFresh();
    // the ZIP was another assignment's: go to it, to see what came in
    const other = !total && (rep.routed || []).find((x) => x.total);
    const target = other && asgOf(other.course, other.assignment);
    if (target) {
      setSel(NM.chooseAssignment(S.state, sel(), target.id)); P.report.aid = target.id;
      render();
      toast(`ה-ZIP שייך ל${target.title}, אז עברתי אליה: ${plural(other.total, "הגשה אחת נקלטה", "הגשות נקלטו")}`);
    } else {
      toast(total ? `המשיכה הסתיימה: ${rep.summary}` : "המשיכה הסתיימה: לא נמצאו הגשות חדשות");
    }
  } catch (e) {
    if (P.run === run) P.run = null;
    // the Moodle id of an empty slot is saved even when the download failed: reload, so the field becomes a link
    if (moodleId) await loadFresh(); else render();
    toast(run.lost ? TAB_LOST : NA.describeError(e), ICON.warn);
  }
}
async function followPull(A, run, over) {
  while (!over()) {
    await sleep(PULL_POLL_MS);
    const p = await NA.pullStatus().catch(() => null);
    if (over() || S.pull.run !== run) return;
    if (p && p.running && p.course === A.courseFolder && p.assignment === A.folder) {
      run.p = p;
      // only now the system watches Downloads: Moodle's tab may begin
      if (run.tab && !run.told && p.phase === "paste") {
        run.told = true;
        if (!(await takeFromTab(run.limit))) { run.lost = true; NA.pullCancel().catch(() => {}); }
      }
    }
    if (route() === "pull") render();
  }
}
// a pull that runs when the page loads (a reload, the current site in another tab): its bar until it ends
async function resumePull() {
  const P = S.pull;
  if (P.run || P.resuming) return;
  P.resuming = true;
  try {
    let p = await NA.pullStatus().catch(() => null);
    const A = p && p.running && asgOf(p.course, p.assignment);
    if (!A || P.run) return;
    const run = (P.run = { aid: A.id, startedAt: Date.parse(p.started_at) || Date.now(), p });
    while (p.running) {
      run.p = p;
      if (route() === "pull") render();
      await sleep(PULL_POLL_MS);
      p = (await NA.pullStatus().catch(() => null)) || { running: false, error: "החיבור למערכת נפל באמצע המשיכה." };
    }
    if (P.run === run) P.run = null;
    await loadFresh();
    toast(p.error || `המשיכה הסתיימה: ${p.summary}`, p.error ? ICON.warn : ICON.check);
  } finally {
    P.resuming = false;
  }
}
const elapsed = (since) => { const sec = Math.max(0, Math.round((Date.now() - since) / 1000)); return `${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, "0")}`; };

export function pullScriptHTML(A) {
  const s = S.pull.script;
  if (!s || s.aid !== A.id || s.started) return "";
  const what = s.since ? "רק הגשות שהשתנו מאז המשיכה הקודמת" : "את כל ההגשות";
  return `<section class="panel report send-panel pull-script" aria-live="polite">
    <div class="panel-head"><h3>משיכה ממודל: הסקריפט מוכן</h3><span class="meta">יוריד ${what}${s.limit ? `, עד ${s.limit} סטודנטים` : ""}</span></div>
    <div class="panel-body">
      <div class="gp-act">
        <button class="btn primary" data-act="pull-script-go">${ICON.pull}העתק את הסקריפט ופתח את מודל</button>
        <button class="btn ghost" data-act="pull-script-close">ביטול</button>
      </div>
      ${PASTE_STEPS}
    </div>
  </section>`;
}
export function pullRunHTML(A, run) {
  const v = NM.pullProgress(run.p, run.tab), known = v.pct != null, s = S.pull.script;
  const paste = run.p.phase === "paste" && s && s.aid === A.id ? `${PASTE_STEPS}
      <div class="gp-act">
        <button class="btn secondary small" data-act="pull-script-copy">העתק שוב</button>
        <a class="btn secondary small" href="${esc(s.url)}" target="_blank" rel="noopener">פתח שוב את מודל</a>
        <button class="btn ghost small" data-act="pull-script-cancel">ביטול</button>
      </div>` : run.p.phase === "paste" ? `<div class="gp-act"><button class="btn ghost small" data-act="pull-script-cancel">ביטול ההמתנה</button></div>` : "";
  return `<section class="panel report send-panel pull-progress" aria-live="polite">
    <div class="panel-head"><h3>המשיכה רצה${known ? ` · <span class="num">${v.pct}%</span>` : ""}</h3><span class="meta num">עברו ${elapsed(run.startedAt)} דקות</span></div>
    <div class="panel-body">
      <p class="send-line">${ICON.spin}<b>${esc(v.text)}</b></p>
      <div class="send-bar ${known ? "" : "indet"}" role="progressbar" aria-label="התקדמות המשיכה" aria-valuemin="0" aria-valuemax="100" ${known ? `aria-valuenow="${v.pct}"` : ""}><i style="width:${known ? v.pct : 30}%"></i></div>
      ${paste}
      ${v.hint ? `<p class="hint">${esc(v.hint)}</p>` : ""}
    </div>
  </section>`;
}

export const hooks = {
  loaded: () => { setTimeout(resumePull, 0); },
  unsaved: () => S.pull.script || S.pull.run || S.pull.busy,
  acts: {
    "pull-script-go": () => { pullScriptGo(); },
    "pull-script-copy": () => { pullScriptCopy(); },
    "pull-script-close"() { S.pull.script = null; render(); },
    "pull-script-cancel": () => { NA.pullCancel().catch(() => {}); },
  },
};
