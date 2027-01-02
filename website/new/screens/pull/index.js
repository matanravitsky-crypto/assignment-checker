// Stage 1 (#pull): pulling the submissions, by a script the person pastes in Moodle's page. The page itself: how many to
// pull, where the pull stands, who holds it and what the last ones brought. count.js: how many Moodle has; run.js: a pull.
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { $, esc, ltrHTML, plural, when } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { render } from "../../core/router.js";
import { mayNot } from "../../core/session.js";
import { asg, cur, myName, S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { blockBanner, denyBanner, heroHTML, panel, peopleHTML } from "../../core/ui.js";
import { healthBlock } from "../../parts/by-script.js";
import { chooseView } from "../../parts/choose.js";
import { runsOf } from "../../parts/runs.js";
import { countHTML, liveTab, numbersOf } from "./count.js";
import { hooks as count } from "./count.js";
import { pullRunHTML, pullScriptHTML, pullTab, startPull } from "./run.js";
import { hooks as run } from "./run.js";

// "כמה הגשות למשוך": out of what waits in Moodle, when that is known (website/app.js pullPickHTML)
const leftOf = (A) => (numbersOf(A) || {}).waiting || 0;
function pullPickHTML(A) {
  const m = numbersOf(A), left = leftOf(A), chips = NM.pullChips(left), live = liveTab(A);
  const n = NM.pullLimit(S.pull.limit, left), typed = n && !chips.includes(n);
  const chip = (v, label) => `<button type="button" class="chip" data-pull-chip="${v}" aria-pressed="${n === v}">${label}</button>`;
  const hint = live ? "הלשונית של מודל מוכנה, אין צורך להדביק שוב."
    : m && m.known && !left ? `בבדיקה האחרונה במודל (${esc(when(m.at))}) הכול כבר נמשך.`
    : A.pulledAt ? "נמשכות רק הגשות חדשות, או שהוגשו שוב." : "נמשכות הראשונות בטבלה של מודל. את השאר אפשר למשוך אחר כך.";
  return `<div class="grade-pick pull-pick" role="dialog" aria-label="כמה הגשות למשוך">
    <div class="pp-title">${left ? `כמה למשוך מתוך ${left}?` : "כמה הגשות למשוך?"}</div>
    <div class="chips pp-chips">${chips.map((c) => chip(c, c)).join("")}${chip(0, left ? `הכול (${left})` : "הכול")}</div>
    <label class="team-count pp-custom">או מספר אחר
      <input type="number" id="pull-limit" min="1" ${left ? `max="${left}"` : ""} step="1" inputmode="numeric" placeholder="למשל 30" value="${typed ? n : ""}"></label>
    <p class="hint">${hint}</p>
    <div class="gp-act">
      <button class="btn primary small" data-act="pull-go">${ICON.pull}<span id="pull-go-label">${NM.pullGoText(n, left)}</span></button>
      <button class="btn ghost small" data-act="pull-pick-close">ביטול</button>
    </div>
  </div>`;
}
// what came of the last pull from this page (website/app.js pullReportHTML)
function pullReportHTML(A) {
  const r = S.pull.report;
  if (!r || r.aid !== A.id) return "";
  const lines = [...(r.notes || []), ...((r.result && r.result.problems) || []).map((p) => `דורשת טיפול: ${p}`)];
  return `<section class="panel report">
    <div class="panel-head"><h3>המשיכה האחרונה</h3><span class="meta">${esc(when(r.pulled_at))}</span><span class="end"><span class="tag ${r.result && r.result.total ? "ok" : ""}">${esc(r.summary)}</span></span></div>
    ${lines.length ? `<ul class="report-lines">${lines.map((l) => `<li>${ltrHTML(l)}</li>`).join("")}</ul>` : ""}
  </section>`;
}

// the pull's owner row: "העבר אליי" when someone else holds it, "שחרר" when it is mine (NA.task, as takeReturn does it);
// a person who may not pull sees both disabled, with the reason (guard)
const pullTaskHTML = (A, owner, me) => {
  const busy = !!S.pull.taking, spin = busy ? ICON.spin : "";
  if (NM.pullOwner(A, me)) return ` <button class="btn ghost small" data-act="pull-take" ${busy ? "disabled" : ""}>${spin}העבר אליי</button>`;
  return owner ? ` <button class="btn ghost small" data-act="pull-release" ${busy ? "disabled" : ""}>${spin}שחרר</button>` : "";
};
async function setPullTask(A, take) {
  if (!A || S.pull.taking) return;
  S.pull.taking = true; render();
  try {
    const rep = await NA.task({ course: A.courseFolder, assignment: A.folder, stage: "pull", take });
    A.owners = { ...(A.owners || {}) };
    if (rep.owner) A.owners.pull = rep.owner; else delete A.owners.pull;
    toast(take ? `המשיכה של ${A.title} אצלך עכשיו` : `המשיכה של ${A.title} שוחררה`);
  } catch (e) {
    toast(NA.describeError(e), ICON.warn);
  } finally {
    S.pull.taking = false; render();
  }
}
function pullView() {
  const A = cur();
  if (!A) return chooseView();
  const P = S.pull, h = S.health, n = NM.countsOf(A), run = P.run && P.run.aid === A.id ? P.run : null;
  const other = !!P.run && !run, otherA = other && asg(P.run.aid);
  const v = run ? NM.pullProgress(run.p, run.tab) : null;
  const kind = run ? "running" : n.pulled ? "done" : "todo";
  const block = run ? "" : NM.runBlock("pull", runsOf(A)), no = mayNot("pull");
  const can = !!(h && h.pullByScript) && !P.run && !P.busy && !!(S.state && S.state.root) && !block && !no;
  const status = run ? `${ICON.spin}${esc(v.short)}` : A.pulledAt ? `${ICON.check}נמשכה ${esc(when(A.pulledAt))}` : "עוד לא נמשכה";
  const btn = `<span class="pick-wrap"><button class="btn ${n.pulled ? "secondary" : "primary"} lg" data-act="pull-pick" aria-expanded="${P.pick === A.id}" aria-haspopup="dialog" ${can ? "" : "disabled"}>${run || P.busy ? ICON.spin : ICON.pull}${run ? "מושך…" : P.busy ? "מכין סקריפט…" : "משוך הגשות"}${can ? `<span class="caret" aria-hidden="true">▾</span>` : ""}</button>${can && P.pick === A.id ? pullPickHTML(A) : ""}</span>`;
  const side = `<span class="stage-status ${kind}">${status}</span>${btn}`;
  const warnings = (A.warnings || []).length ? `<div class="banner warn">${ICON.warn}<div>${A.warnings.map((w) => `<div>${esc(w)}</div>`).join("")}</div></div>` : "";
  const idField = A.empty && !run ? panel("המטלה במודל", `<div class="panel-body"><div class="field moodle-id"><label for="moodle-id">הקישור למטלה במודל, או רק המספר שאחרי <span dir="ltr">id=</span></label>
        <input id="moodle-id" dir="ltr" inputmode="url" autocomplete="off" value="${esc(P.draft[A.id] || "")}" placeholder="https://moodle.bgu.ac.il/moodle/mod/assign/view.php?id=…"></div></div>`) : "";
  const pulls = NM.pullsOf(A, myName()), owner = A.owners && A.owners.pull, me = myName();
  const moodleUrl = A.moodleId ? `https://moodle.bgu.ac.il/moodle/mod/assign/view.php?id=${encodeURIComponent(A.practiceOf || A.moodleId)}&action=grading` : "";
  const counted = countHTML(A, can);
  const status2 = panel("מצב המשיכה", `<div class="panel-body"><dl class="kv basis">
      ${counted ? "" : `<div><dt>עבודות בתיקייה</dt><dd class="num">${n.pulled}</dd></div>`}
      <div><dt>המשיכה האחרונה</dt><dd>${A.pulledAt ? esc(when(A.pulledAt)) : "עוד לא"}</dd></div>
      <div><dt>מי משך כמה עבודות</dt><dd>${peopleHTML(NM.pulledBy(A, me))}</dd></div>
      <div><dt>אחראי/ת על המשיכה</dt><dd>${owner ? `${owner.who === me ? "את/ה" : esc(owner.who)}${owner.at ? `, מ-${esc(when(owner.at))}` : ""}` : "—"}${pullTaskHTML(A, owner, me)}</dd></div>
      <div><dt>המטלה במודל</dt><dd>${A.moodleId ? `<a class="link" href="${moodleUrl}" target="_blank" rel="noopener"><span dir="ltr">${esc(A.practiceOf || A.moodleId)}</span> · עמוד ההגשות</a>${A.practiceOf ? " (תרגול)" : ""}` : "עוד לא ידוע"}</dd></div>
    </dl>
    ${A.pulledAt && can ? `<div class="row-end"><button class="btn secondary small" data-act="pull-full">משוך הכול מחדש</button></div>` : ""}</div>`, { lg: "pull" });
  const log = pulls.length ? panel("המשיכות האחרונות", `<ul class="report-lines pull-log">${pulls.slice(0, 10).map((l) => `<li><b>${esc(when(l.at))}</b> · ${l.n == null ? esc(l.text) : l.n ? `${plural(l.n, "עבודה חדשה אחת", "עבודות חדשות")}` : "בלי עבודות חדשות"}${l.actor ? ` · ${esc(l.actor)}` : ""}</li>`).join("")}</ul>`,
    { meta: pulls.length > 10 ? `10 מתוך ${pulls.length}` : "" }) : "";
  return `${heroHTML(1, "משיכת הגשות", kind, side, "pull")}
    <div class="stage-stack">${denyBanner(no)}${warnings}${healthBlock(A, "pull")}${blockBanner(block)}
    ${other ? `<div class="banner">${ICON.spin}<div>במחשב הזה רצה עכשיו משיכה של ${esc(otherA ? otherA.title : "מטלה אחרת")}. אפשר למשוך כאן כשהיא תסתיים.</div></div>` : ""}
    ${idField}${counted}${pullScriptHTML(A)}${run ? pullRunHTML(A, run) : ""}${pullReportHTML(A)}
    ${A.empty && !A.pulledAt && !owner ? "" : `<div class="split wide-first">${status2}${log}</div>`}
    ${n.pulled && !run ? `<div class="row-end"><a class="btn primary" href="#rubric">${ICON.check}לשלב הבא: המכוון ←</a></div>` : ""}</div>`;
}

// "משוך" of the pick: the flow keeps how many, and the pick starts again from "הכול"
function pullPicked() {
  const A = cur();
  if (!A) return;
  const limit = NM.pullLimit(S.pull.limit, leftOf(A));
  S.pull.pick = null; S.pull.limit = 0;
  if (liveTab(A)) pullTab(limit); else startPull({ limit });
}

const page = {
  views: { pull: pullView },
  moved() { S.pull.pick = null; },
  closeWindow() {
    if (!S.pull.pick) return false;
    S.pull.pick = null; render();
    return true;
  },
  click(t) {
    const chip = t.closest("[data-pull-chip]");
    if (chip) { S.pull.limit = Number(chip.dataset.pullChip); render(); return true; }
    if (S.pull.pick && !t.closest(".pull-pick") && !t.closest('[data-act="pull-pick"]')) { S.pull.pick = null; render(); }   // a click outside the pick closes it
    return false;
  },
  key(e) {
    if (e.key !== "Enter" || e.target.id !== "pull-limit") return false;
    e.preventDefault();
    pullPicked();
    return true;
  },
  input(t) {
    if (t.id === "pull-limit") {
      S.pull.limit = Math.max(0, parseInt(t.value, 10) || 0);
      const go = $("#pull-go-label");
      if (go) go.textContent = NM.pullGoText(NM.pullLimit(S.pull.limit, leftOf(cur())), leftOf(cur()));
      document.querySelectorAll("[data-pull-chip]").forEach((c) => c.setAttribute("aria-pressed", String(Number(c.dataset.pullChip) === S.pull.limit)));
      return true;
    }
    if (t.id === "moodle-id") { const A = cur(); if (A) S.pull.draft[A.id] = t.value; return true; }
    return false;
  },
  acts: {
    "pull-pick"() { const A = cur(); if (A) { S.pull.pick = S.pull.pick === A.id ? null : A.id; render(); } },
    "pull-pick-close"() { S.pull.pick = null; render(); },
    "pull-go": () => pullPicked(),
    "pull-full": () => { startPull({ full: true }); },
    "pull-take": () => { setPullTask(cur(), true); },
    "pull-release": () => { setPullTask(cur(), false); },
  },
};

export const hooks = [page, count, run];
