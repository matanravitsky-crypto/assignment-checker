// The integrity banner of an assignment and the admin's fix. Shown on the board; read again after every load and sync.
import * as NM from "../model/index.js";
import { NA } from "../api.js";
import { esc, when } from "../core/html.js";
import { ICON } from "../core/icons.js";
import { loadFresh } from "../core/loading.js";
import { route } from "../core/registry.js";
import { render } from "../core/router.js";
import { mayNot } from "../core/session.js";
import { cur, S } from "../core/state.js";
import { toast } from "../core/toast.js";
import { panel, YES_WAIT_MS } from "../core/ui.js";

// ---------- שלמות הנתונים (GET api/integrity) והתיקון של האדמין (POST api/integrity/fix) ----------
// The banner shows when this assignment's report has problems (NM.integrityOf). "תיקון" asks the server what it would
// change (dryRun), lists exactly that, and only "לתקן" changes it. The fix is the admin's: the others see it disabled
export function integrityHTML(A) {
  const I = NM.integrityOf(S.integrity, A);
  if (!I.problems.length) return "";
  const F = S.integ.fix && S.integ.fix.aid === A.id ? S.integ.fix : null, no = mayNot("admin");
  const shown = I.problems.slice(0, 12);
  const list = `<ul class="integrity-list">${shown.map((p) => `<li><span class="tag ${p.level === "reject" ? "warn" : ""}">${esc(NM.INTEGRITY_LEVEL[p.level] || p.level)}</span> ${esc(p.message)}</li>`).join("")}
    ${I.problems.length > shown.length ? `<li class="muted">ועוד ${I.problems.length - shown.length}…</li>` : ""}</ul>`;
  const wait = F && (F.stage === "asking" || F.stage === "busy");
  let act;
  if (F && F.stage === "plan") {
    act = F.plan.length
      ? `<div class="banner" role="alert">${ICON.warn}<div><b>אם לוחצים "לתקן", זה בדיוק מה שישתנה, ושום דבר אחר:</b>
          <ul class="integrity-plan">${F.plan.map((t) => `<li>${esc(String(t).replace(/^היה\s+/, "").trim())}</li>`).join("")}</ul></div></div>
        <div class="row-start" style="margin-top:10px"><button class="btn primary" data-act="integrity-fix-yes">${ICON.check}לתקן</button>
          <button class="btn secondary" data-act="integrity-fix-no">ביטול</button></div>`
      : `<p class="lead-line" style="margin:0 0 10px">אין כאן מה שהמערכת יכולה לתקן לבד: הבעיות האלה צריכות אדם.</p>
        <div class="row-start"><button class="btn secondary" data-act="integrity-fix-no">סגור</button></div>`;
  } else {
    act = I.fixable ? `<div class="row-start"><button class="btn secondary" data-act="integrity-fix" ${wait ? "disabled" : ""}>${wait ? ICON.spin : ICON.check}תיקון</button>
        ${no ? `<span class="hint">${esc(no)}</span>` : `<span class="hint">קודם יוצג מה בדיוק ישתנה, ורק אחרי "לתקן" זה ישתנה.</span>`}</div>`
      : `<p class="hint" style="margin:0">אין כאן מה שהמערכת יכולה לתקן לבד: אדם צריך לבדוק.</p>`;
  }
  return `<div style="margin-top:18px">${panel(`${ICON.warn} ${esc(I.text)}`, `<div class="panel-body">
      ${F && F.error ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(F.error)}</div></div>` : ""}${list}${act}</div>`,
    { lg: "integrity", meta: I.checkedAt ? `נבדק ${esc(when(I.checkedAt))}` : "", cls: "integrity" })}</div>`;
}
// GET api/integrity after the state, never in its way: a failure leaves what we had, and the page redraws only when the list changed
export function loadIntegrity() {
  return NA.integrity().then((list) => {
    if (!Array.isArray(list)) return;
    const sig = JSON.stringify(list);
    if (sig === S.integritySig) return;
    S.integrity = list; S.integritySig = sig;
    if (route() === "home" || route() === "course") render();
  }, () => {});
}
async function integrityFixGo() {
  const A = cur();
  if (!A || (S.integ.fix && S.integ.fix.stage === "busy")) return;
  S.integ.fix = { aid: A.id, stage: "asking" }; render();
  try {
    const out = await NA.integrityFix(A, true);
    S.integ.fix = { aid: A.id, stage: "plan", plan: out.done || [], shownAt: Date.now() };
  } catch (e) {
    S.integ.fix = { aid: A.id, stage: null, error: NA.describeError(e) };
  }
  render();
}
async function integrityFixYes() {
  const A = cur(), F = S.integ.fix;
  if (!A || !F || F.aid !== A.id || F.stage !== "plan" || Date.now() - (F.shownAt || 0) < YES_WAIT_MS) return;
  S.integ.fix = { ...F, stage: "busy" }; render();
  try {
    const out = await NA.integrityFix(A, false);
    S.integ.fix = null;
    toast(out.done && out.done.length ? out.done.map((t) => String(t).trim()).join(" · ") : "לא היה מה לתקן", ICON.check);
    await loadIntegrity();
    await loadFresh();
  } catch (e) {
    S.integ.fix = { aid: A.id, stage: null, error: NA.describeError(e) };
  }
  render();
}

export const hooks = {
  loaded: () => { loadIntegrity(); },                       // after the state, and never in its way
  acts: {
    "integrity-fix": () => integrityFixGo(),
    "integrity-fix-yes": () => integrityFixYes(),
    "integrity-fix-no"() { S.integ.fix = null; render(); },
  },
};
