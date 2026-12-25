// Grading again: one work, the manual queue, and the works that were graded with an older rubric.
import * as NM from "../model/index.js";
import { NA } from "../api.js";
import { esc } from "../core/html.js";
import { ICON } from "../core/icons.js";
import { loadFresh } from "../core/loading.js";
import { route } from "../core/registry.js";
import { render } from "../core/router.js";
import { mayNot } from "../core/session.js";
import { cur, S } from "../core/state.js";
import { toast } from "../core/toast.js";
import { followGrade, gradeRunOf, otherGradeRun, runsOf, savedGrade } from "./runs.js";

// "לבדוק שוב עם Claude" (one work) and "בדוק שוב את כל התור" (the manual queue): POST api/new/regrade, then the same follow
// as "בדוק". The new grade and notes replace the old ones; the server refuses an approved work and one another grader holds
// (the queue's works stay registered to their holders), and says so here
async function regradeGo(ids) {
  const A = cur(), G = S.grade;
  if (!A || !ids.length || G.busy || gradeRunOf(A) || otherGradeRun(A)) return;
  if (NM.gradeOff(S.state, S.health)) { toast(NM.GRADE_NO_KEY, ICON.warn); return; }
  if (A.noRubric) { toast(A.noRubric, ICON.warn); return; }
  const block = NM.runBlock("grade", runsOf(A));
  if (block) { toast(block, ICON.warn); return; }
  G.busy = true; G.aid = A.id; S.rq = null; render();
  try {
    G.job = await NA.regrade(NM.regradeBody(A, ids, savedGrade()));
    (A.subs || []).filter((x) => ids.includes(x.id)).forEach((x) => { x.status = "grading"; });
    followGrade();
  } catch (e) {
    toast(NA.describeError(e), ICON.warn);
    await loadFresh();
  } finally {
    G.busy = false; render();
  }
}
// the queue's count for the review page, asked again when the assignment changed (its sig) or a run ended
function loadRegradeQueue(A) {
  if (mayNot("grade") || S.newApi === false || (S.rq && S.rq.aid === A.id && S.rq.sig === A.sig)) return;
  const aid = A.id, sig = A.sig;
  S.rq = { aid, sig, queue: [], error: "", confirm: false, loading: true };
  NA.regradeQueue(A).then(
    (r) => { if (S.rq && S.rq.aid === aid && S.rq.sig === sig) S.rq = { aid, sig, queue: r.queue || [], error: "", confirm: false }; },
    (e) => { if (S.rq && S.rq.aid === aid && S.rq.sig === sig) S.rq = { aid, sig, queue: [], error: NA.describeError(e), confirm: false }; },
  ).then(() => { if (route() === "review") render(); });
}
export function regradeQueueHTML(A) {
  loadRegradeQueue(A);
  const Q = S.rq;
  if (!Q || Q.aid !== A.id || Q.loading || !Q.queue.length) return "";
  const running = !!gradeRunOf(A) || otherGradeRun(A) || S.grade.busy;
  const why = running ? ` title="רצה עכשיו בדיקה. אפשר להמשיך כשהיא תסתיים."` : "";
  if (Q.confirm) return `<div class="banner" role="alertdialog" aria-label="בדיקה חוזרת של התור">${ICON.warn}<div><b>לבדוק שוב ${Q.queue.length === 1 ? "עבודה אחת" : `${Q.queue.length} עבודות`} מתור הבדיקה הידנית?</b>
    הציון וההערות שלהן יוחלפו בבדיקה החדשה. גם עבודות שבודקים אחרים לקחו; הן נשארות רשומות עליהם.</div>
    <button class="btn primary small" data-act="regrade-queue-yes" ${running ? "disabled" : ""}${why}>${ICON.grade}כן, לבדוק שוב</button>
    <button class="btn ghost small" data-act="regrade-queue-no">ביטול</button></div>`;
  return `<div class="rq-bar"><button class="btn secondary" data-act="regrade-queue" ${running ? "disabled" : ""}${why}>${ICON.grade}בדוק שוב את כל התור (${Q.queue.length})</button>
    <span class="hint">עבודות שנכשלו או שמחכות לבדיקה ידנית, בבדיקה חדשה של Claude</span></div>`;
}

// "N עבודות לא מאושרות נבדקו במחוון קודם" (item 21, the grade page and the approved rubric): read again when the assignment changed
// (its sig). Reading never starts a grading: "לבדוק שוב" asks first (the works, the cost) and only its yes goes to regradeGo
function loadStale(A) {
  if (mayNot("grade") || S.newApi === false) return;
  const aid = A.id, sig = A.sig, model = NM.gradeBody(A, [], savedGrade()).model;
  const run = !!gradeRunOf(A) || otherGradeRun(A) || S.grade.busy;
  if (!NM.staleNeeds(S.stale, { aid, sig, model, run })) return;
  const keep = NM.staleKeep(S.stale, aid), unknown = S.stale && S.stale.aid === aid ? S.stale.unknown : false;
  const mine = () => S.stale && S.stale.aid === aid && S.stale.sig === sig && S.stale.model === model;
  S.stale = { aid, sig, model, data: keep, error: "", loading: true, confirm: false, unknown };   // the old answer stays on screen meanwhile
  NA.rubricStale(A, model).then(
    (r) => { if (mine()) S.stale = { aid, sig, model, data: r, error: "", loading: false, confirm: false, unknown }; },
    (e) => { if (mine()) S.stale = { aid, sig, model, data: keep, error: NA.describeError(e), loading: false, confirm: false, unknown }; },
  ).then(() => { if (["grade", "rubric"].includes(route())) render(); });
}
export function stalePanelHTML(A) {
  if (!A) return "";
  loadStale(A);
  const T = S.stale;
  if (!T || T.aid !== A.id) return "";
  if (T.error) return `<section class="panel stale-panel" role="alert"><div class="panel-body"><p class="send-line">${ICON.warn}<b>לא הצלחתי לבדוק אילו עבודות נבדקו במחוון קודם:</b> ${esc(T.error)}</p></div></section>`;
  if (!T.data) return "";
  const d = T.data, line = NM.staleLine(d), ids = NM.staleIds(d, T.unknown), held = NM.staleHolders(d);
  if (!line && !(d.unknown || []).length) return "";
  const running = !!gradeRunOf(A) || otherGradeRun(A) || S.grade.busy;
  const why = running ? ` title="רצה עכשיו בדיקה. אפשר להמשיך כשהיא תסתיים."` : "";
  const unknown = (d.unknown || []).length
    ? `<label class="check"><input type="checkbox" data-act="stale-unknown" ${T.unknown ? "checked" : ""}> ${NM.STALE_UNKNOWN} (${d.unknown.length})</label>` : "";
  const holders = held.length ? `<p class="hint">${held.map(([who, k]) => `${esc(who)}: ${k}`).join(" · ")}. העבודות האלה נשארות אצל מי שלקח אותן.</p>` : "";
  const ask = T.confirm && ids.length
    ? `<div class="banner" role="alertdialog" aria-label="בדיקה חוזרת במחוון החדש">${ICON.warn}<div><b>${esc(NM.staleAsk(ids.length, d.perWorkUsd))}</b></div>
        <button class="btn primary small" data-act="stale-yes" ${running ? "disabled" : ""}${why}>${ICON.grade}כן, לבדוק שוב ${ids.length}</button>
        <button class="btn ghost small" data-act="stale-no">ביטול</button></div>` : "";
  const button = ids.length && !T.confirm
    ? `<button class="btn secondary" data-act="stale" ${running ? "disabled" : ""}${why}>${ICON.grade}לבדוק שוב ${ids.length}</button>` : "";
  const none = !ids.length ? `<p class="hint">${line ? "אין כאן עבודות שאפשר לבדוק שוב: הן אצל בודקים אחרים." : "סמנו כדי לבדוק גם אותן."}</p>` : "";
  return `<section class="panel stale-panel" aria-label="עבודות שנבדקו במחוון קודם"><div class="panel-body">
    <p class="send-line">${ICON.warn}<b>${esc(line || `${d.unknown.length} עבודות לא מאושרות בלי רישום של המחוון שבדק אותן`)}</b></p>
    ${holders}${unknown}${none}
    <div class="rq-bar">${button}<span class="hint">רק עבודות שלי ועבודות חופשיות. שום דבר לא נבדק בלי "כן".</span></div>${ask}</div></section>`;
}

const askQueue = (on) => { if (S.rq) { S.rq.confirm = on; render(); } };
const askStale = (on) => { if (S.stale) { S.stale.confirm = on; render(); } };

export const hooks = {
  acts: {
    "regrade-one"() { if (S.work) regradeGo([S.work.id]); },
    "regrade-queue": () => askQueue(true),
    "regrade-queue-no": () => askQueue(false),
    "regrade-queue-yes"() { if (S.rq) regradeGo(S.rq.queue.slice()); },
    stale: () => askStale(true),
    "stale-no": () => askStale(false),
    "stale-unknown"(btn) { if (S.stale) { S.stale.unknown = !!btn.checked; askStale(false); } },
    // the person's yes: the works of the panel go through the same regrade as "בדוק שוב את כל התור"
    "stale-yes"() {
      const ids = S.stale && S.stale.data ? NM.staleIds(S.stale.data, S.stale.unknown) : [];
      if (!ids.length) return;
      S.stale.confirm = false;
      if (route() !== "grade") location.hash = "#grade";
      regradeGo(ids);
    },
  },
};
