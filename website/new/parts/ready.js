// "המחשב הזה מוכן לבדיקה": Claude Code installed and signed in. Shown by the grading page and by the rubric screen.
import * as NM from "../model/index.js";
import { NA } from "../api.js";
import { esc } from "../core/html.js";
import { ICON } from "../core/icons.js";
import { route } from "../core/registry.js";
import { render } from "../core/router.js";
import { mayNot } from "../core/session.js";
import { cur, S } from "../core/state.js";
import { panel } from "../core/ui.js";

// ---------- המחשב הזה מוכן לבדיקה: Claude Code מותקן ומחובר (GET api/ready, NM.readyStep) ----------
// Asked when the grading page opens for an assignment, and again every READY_POLL_MS while an install or a sign-in
// runs; it stops when the page is left, after READY_GIVE_UP_MS, or when nothing runs any more. Never api/ready/check
export const readyStep = () => NM.readyStep(S.ready.data);
function readyReset() {
  clearTimeout(S.ready.timer);
  S.ready = { aid: null, data: null, error: null, ask: false, msg: "", busy: false, since: 0, timer: null, gaveUp: false };
}
async function readyLoad(A) {
  const R = S.ready;
  if (R.busy) return;
  R.busy = true;
  try { R.data = await NA.ready(A); R.error = null; } catch (e) { R.error = NA.describeError(e); }
  if (S.ready !== R) return;  // the page was left (or the assignment changed) meanwhile
  R.busy = false;
  render();
  readyPoll(A);
}
function readyPoll(A) {
  const R = S.ready;
  clearTimeout(R.timer);
  if (!readyStep().busy) { R.since = 0; return; }
  R.since = R.since || Date.now();
  if (Date.now() - R.since >= NM.READY_GIVE_UP_MS) { R.gaveUp = true; render(); return; }
  R.timer = setTimeout(() => { if (["grade", "rubric"].includes(route()) && cur() && cur().id === A.id) readyLoad(A); }, NM.READY_POLL_MS);
}
// the panel: nothing for a person who may not grade (api/ready is for staff), and nothing once Claude Code is ready
export function readyPanelHTML(A, thing = "grade") {
  if (mayNot(thing)) return "";
  const R = S.ready;
  if (R.aid !== A.id) { readyReset(); S.ready.aid = A.id; setTimeout(() => readyLoad(A), 0); }
  const st = readyStep();
  if (st.step === "ok") return "";
  const off = R.busy && !st.busy ? "disabled" : "";
  let acts = "";
  if (st.step === "install") {
    acts = R.ask ? `<span class="ready-ask">להתקין את Claude Code במחשב הזה? ההתקנה הרשמית של Anthropic, כדקה.</span>
        <button class="btn primary small" data-act="ready-install-yes" ${off}>כן, התקן</button><button class="btn ghost small" data-act="ready-install-no">לא</button>`
      : `<button class="btn primary small" data-act="ready-install" ${off}>התקנת Claude Code</button>`;
  } else if (st.step === "login") acts = `<button class="btn primary small" data-act="ready-login" ${off}>התחברות ל-Claude</button>`;
  else if (st.step === "logging") acts = `<button class="btn secondary small" data-act="ready-login-again" ${off}>נסה שוב</button>`;
  const spin = st.busy ? ICON.spin : st.step === "unknown" ? "" : ICON.warn;
  return panel("המחשב הזה מוכן לבדיקה", `<div class="panel-body"><p class="ready-line">${spin}<b>${esc(st.text)}</b></p>
    ${R.error ? `<p class="hint">${esc(R.error)}</p>` : ""}${R.msg ? `<p class="hint">${esc(R.msg)}</p>` : ""}
    ${R.gaveUp ? `<p class="hint">זה לא התעדכן תוך כמה דקות. אפשר לרענן את הדף ולבדוק שוב.</p>` : ""}
    ${acts ? `<div class="row ready-acts">${acts}</div>` : ""}</div>`, { lg: "ready", cls: "ready-panel" });
}
// after the person's click: the install (only after "כן, התקן") or the sign-in; the page then asks until it is done
async function readyAct(A, run, flag) {
  const R = S.ready;
  if (R.busy) return;
  R.ask = false; R.msg = ""; R.busy = true;
  render();
  try {
    const r = await run();
    if (!r.started && !r.running) R.msg = r.message || "";
    else R.data = { ...(R.data || {}), [flag]: true };  // until the next answer of the system
  } catch (e) { R.msg = NA.describeError(e); }
  if (S.ready !== R) return;
  R.busy = false; R.since = 0; R.gaveUp = false;
  render();
  readyPoll(A);
}

export const hooks = {
  // asked again each time the grading page opens, and each time the rubric page does: a build needs Claude Code here
  moved(now, was) { if (now === "grade" || (now === "rubric" && was !== "rubric")) readyReset(); },
  acts: {
    "ready-install"() { S.ready.ask = true; render(); },
    "ready-install-no"() { S.ready.ask = false; render(); },
    "ready-install-yes"() { const A = cur(); if (A && S.ready.ask) readyAct(A, () => NA.claudeInstall(), "installing"); },   // only after the in-place yes
    "ready-login"() { const A = cur(); if (A) readyAct(A, () => NA.claudeLogin(false), "login_running"); },
    "ready-login-again"() { const A = cur(); if (A) readyAct(A, () => NA.claudeLogin(true), "login_running"); },
  },
};
