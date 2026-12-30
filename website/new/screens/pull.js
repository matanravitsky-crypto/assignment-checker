// Stage 1 (#pull): pulling the submissions, by a script the person pastes in Moodle's page.
import * as NM from "../model/index.js";
import { NA } from "../api.js";
import { $, esc, ltrHTML, plural, when } from "../core/html.js";
import { ICON } from "../core/icons.js";
import { loadFresh } from "../core/loading.js";
import { route } from "../core/registry.js";
import { render } from "../core/router.js";
import { mayNot } from "../core/session.js";
import { asg, asgOf, cur, myName, S, sel, setSel } from "../core/state.js";
import { toast } from "../core/toast.js";
import { blockBanner, denyBanner, heroHTML, panel, peopleHTML, runStepsHTML } from "../core/ui.js";
import { sleep } from "../core/wait.js";
import { copyText, healthBlock, PASTE_STEPS } from "../parts/by-script.js";
import { chooseView } from "../parts/choose.js";
import { runsOf } from "../parts/runs.js";

const PULL_POLL_MS = 1000;

// "כמה הגשות למשוך" (website/app.js pullPickHTML): the first ones of Moodle's table that have a submission
const PULL_CHIPS = [10, 25, 50, 100];
const pullGoLabel = () => (S.pull.limit > 0 ? `משוך ${S.pull.limit}` : "משוך הכול");
function pullPickHTML(A) {
  const n = S.pull.limit > 0 ? S.pull.limit : 0, known = n && !PULL_CHIPS.includes(n);
  const chip = (v, label) => `<button type="button" class="chip" data-pull-chip="${v}" aria-pressed="${n === v}">${label}</button>`;
  const again = A.pulledAt
    ? "המשיכה הזו כבר נעשתה פעם: נמשכים רק מי שההגשה שלו השתנתה מאז, ובתוכם לא יותר מהמספר שבחרת."
    : "נמשכות ההגשות הראשונות בטבלת ההגשות במודל. משיכה בלי מספר מביאה אחר כך את כל השאר, והמספרים של מי שכבר נמשך נשמרים.";
  return `<div class="grade-pick pull-pick" role="dialog" aria-label="כמה הגשות למשוך">
    <div class="pp-title">כמה הגשות למשוך?</div>
    <div class="chips pp-chips">${PULL_CHIPS.map((c) => chip(c, c)).join("")}${chip(0, "הכול")}</div>
    <label class="team-count pp-custom">או מספר אחר
      <input type="number" id="pull-limit" min="1" step="1" inputmode="numeric" placeholder="למשל 30" value="${known ? n : ""}"></label>
    <p class="hint">${again}</p>
    <div class="gp-act">
      <button class="btn primary small" data-act="pull-go">${ICON.pull}<span id="pull-go-label">${pullGoLabel()}</span></button>
      <button class="btn ghost small" data-act="pull-pick-close">ביטול</button>
    </div>
  </div>`;
}
// an empty slot: its first pull needs the Moodle link (website/app.js draftMoodleId). undefined: not given yet
function draftMoodleId(A) {
  const moodleId = A.empty ? NM.parseMoodleId(S.pull.draft[A.id]) : null;
  if (A.empty && !moodleId) {
    toast("קודם מדביקים את הקישור למטלה במודל (או את המספר שאחרי id=), ואז מושכים.", ICON.warn);
    setTimeout(() => $("#moodle-id")?.focus(), 50);
    return undefined;
  }
  const taken = A.empty && NM.moodleIdTaken((S.state || {}).assignments, A, moodleId);
  if (taken) {
    toast(`המספר ${moodleId} כבר שייך ל${taken.title}. מעתיקים את הקישור מהעמוד של ${A.title} במודל.`, ICON.warn);
    setTimeout(() => $("#moodle-id")?.focus(), 50);
    return undefined;
  }
  return moodleId;
}
// "משוך" (website/app.js startPullFlow): the server gives the script and the grading page; nothing starts yet
async function startPull({ full = false, limit = 0 } = {}) {
  const A = cur(), P = S.pull;
  if (!A || P.run || P.busy || !(S.state && S.state.root) || !(S.health && S.health.pullByScript) || NM.runBlock("pull", runsOf(A))) return;
  const moodleId = draftMoodleId(A);
  if (moodleId === undefined) return;
  P.busy = true; P.script = null; render();
  try {
    const s = await NA.pull(NM.pullBody(A, { script: true, moodleId, full, limit }));
    if (!s.script) throw Object.assign(new Error(), { status: 200, error: "המערכת במחשב הזה לא החזירה סקריפט. כדאי לרענן את הדף." });
    P.script = { ...s, aid: A.id, full, limit, started: false };
  } catch (e) {
    toast(NA.describeError(e), ICON.warn);
  } finally {
    P.busy = false; render();
  }
}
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
async function runPull(A, full, limit) {
  const P = S.pull;
  if (P.run || !(S.state && S.state.root)) return;
  const moodleId = draftMoodleId(A);
  if (moodleId === undefined) return;
  const run = (P.run = { aid: A.id, startedAt: Date.now(), p: { phase: "paste" } });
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
    toast(NA.describeError(e), ICON.warn);
  }
}
async function followPull(A, run, over) {
  while (!over()) {
    await sleep(PULL_POLL_MS);
    const p = await NA.pullStatus().catch(() => null);
    if (over() || S.pull.run !== run) return;
    if (p && p.running && p.course === A.courseFolder && p.assignment === A.folder) run.p = p;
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

function pullScriptHTML(A) {
  const s = S.pull.script;
  if (!s || s.aid !== A.id || s.started) return "";
  const what = s.since ? "רק הגשות שהשתנו מאז המשיכה הקודמת" : "את כל ההגשות";
  return `<section class="panel report send-panel pull-script" aria-live="polite">
    <div class="panel-head"><h3>משיכה ממודל: הסקריפט מוכן</h3><span class="meta">יוריד ${what}${s.limit ? `, עד ${s.limit} סטודנטים` : ""}</span></div>
    <div class="panel-body">
      <p class="send-line"><b>לחיצה אחת מעתיקה את הסקריפט ופותחת את עמוד ההגשות במודל. אחריה:</b></p>
      ${PASTE_STEPS}
      <div class="gp-act">
        <button class="btn primary" data-act="pull-script-go">${ICON.pull}העתק את הסקריפט ופתח את מודל</button>
        <button class="btn ghost" data-act="pull-script-close">ביטול</button>
      </div>
      <p class="hint">הסקריפט רק מוריד, בחיבור שלך למודל. הוא לא משנה ציון, הגשה או הגדרה, ו-Claude לא פותח את מודל.</p>
    </div>
  </section>`;
}
function pullRunHTML(A, run) {
  const v = NM.pullProgress(run.p), known = v.pct != null, s = S.pull.script;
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
      <p class="hint">${esc(v.hint)}</p>
    </div>
  </section>`;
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
  const v = run ? NM.pullProgress(run.p) : null;
  const kind = run ? "running" : n.pulled ? "done" : "todo";
  const block = run ? "" : NM.runBlock("pull", runsOf(A)), no = mayNot("pull");
  const can = !!(h && h.pullByScript) && !P.run && !P.busy && !!(S.state && S.state.root) && !block && !no;
  const status = run ? `${ICON.spin}${esc(v.short)}` : A.pulledAt ? `${ICON.check}נמשכה ${esc(when(A.pulledAt))}` : "עוד לא נמשכה";
  const btn = `<span class="pick-wrap"><button class="btn ${n.pulled ? "secondary" : "primary"} lg" data-act="pull-pick" aria-expanded="${P.pick === A.id}" aria-haspopup="dialog" ${can ? "" : "disabled"}>${run || P.busy ? ICON.spin : ICON.pull}${run ? "מושך…" : P.busy ? "מכין סקריפט…" : "משוך הגשות"}${can ? `<span class="caret" aria-hidden="true">▾</span>` : ""}</button>${can && P.pick === A.id ? pullPickHTML(A) : ""}</span>`;
  const side = `<span class="stage-status ${kind}">${status}</span>${btn}`;
  const warnings = (A.warnings || []).length ? `<div class="banner warn">${ICON.warn}<div>${A.warnings.map((w) => `<div>${esc(w)}</div>`).join("")}</div></div>` : "";
  const idField = A.empty && !run ? panel("המטלה במודל", `<div class="panel-body"><p class="lead-line">${esc(A.title)} עוד לא נמשכה. בפעם הראשונה המערכת צריכה לדעת איזו מטלה במודל זו: מדביקים כאן את הקישור לעמוד המטלה. מהפעם הבאה הוא כבר שמור.</p>
      <div class="field moodle-id"><label for="moodle-id">הקישור למטלה במודל, או רק המספר שאחרי <span dir="ltr">id=</span></label>
        <input id="moodle-id" dir="ltr" inputmode="url" autocomplete="off" value="${esc(P.draft[A.id] || "")}" placeholder="https://moodle.bgu.ac.il/moodle/mod/assign/view.php?id=…"></div></div>`) : "";
  const st = run ? v.step : n.pulled ? 4 : -1;
  const steps = ["הורדה ממודל (סקריפט בדפדפן שלך)", "בדיקה שה-ZIP שלם", "חילוץ ה-ZIP (במחשב הזה בלבד)", "מספור ההגשות ועדכון טבלת המפתח"]
    .map((t, i) => [t, i < st ? "done" : i === st ? "running" : "pending", i === st && run ? v.short : ""]);
  const pulls = NM.pullsOf(A, myName()), owner = A.owners && A.owners.pull, me = myName();
  const moodleUrl = A.moodleId ? `https://moodle.bgu.ac.il/moodle/mod/assign/view.php?id=${encodeURIComponent(A.practiceOf || A.moodleId)}&action=grading` : "";
  const status2 = panel("מצב המשיכה", `<div class="panel-body"><dl class="kv basis">
      <div><dt>עבודות בתיקייה</dt><dd class="num">${n.pulled}</dd></div>
      <div><dt>המשיכה האחרונה</dt><dd>${A.pulledAt ? esc(when(A.pulledAt)) : "עוד לא"}</dd></div>
      <div><dt>מי משך כמה עבודות</dt><dd>${peopleHTML(NM.pulledBy(A, me), "עוד לא נרשם")}</dd></div>
      <div><dt>משיכות שנרשמו</dt><dd class="num">${pulls.length}</dd></div>
      <div><dt>אחראי/ת על המשיכה</dt><dd>${owner ? `${owner.who === me ? "את/ה" : esc(owner.who)}${owner.at ? `, מ-${esc(when(owner.at))}` : ""}` : "אף אחד עוד לא: מי שמושך ראשון נרשם"}${pullTaskHTML(A, owner, me)}</dd></div>
      <div><dt>המטלה במודל</dt><dd>${A.moodleId ? `<a class="link" href="${moodleUrl}" target="_blank" rel="noopener"><span dir="ltr">${esc(A.practiceOf || A.moodleId)}</span> · עמוד ההגשות</a>${A.practiceOf ? " (מטלת תרגול: לא מחזירים ממנה כלום)" : ""}` : "עוד לא ידוע"}</dd></div>
    </dl>
    ${A.pulledAt && can ? `<div class="row-end"><button class="btn secondary small" data-act="pull-full">משוך הכול מחדש</button></div>` : ""}</div>`, { lg: "pull" });
  const log = panel("המשיכות האחרונות", pulls.length ? `<ul class="report-lines pull-log">${pulls.slice(0, 10).map((l) => `<li><b>${esc(when(l.at))}</b> · ${l.n == null ? esc(l.text) : l.n ? `${plural(l.n, "עבודה חדשה אחת", "עבודות חדשות")}` : "בלי עבודות חדשות"}${l.actor ? ` · ${esc(l.actor)}` : ""}</li>`).join("")}</ul>`
    : `<div class="empty slim">עוד לא נרשמה משיכה של ההגשה הזו.</div>`, { meta: pulls.length > 10 ? `10 מתוך ${pulls.length}` : "" });
  return `${heroHTML(1, "משיכת הגשות", "סקריפט שמדביקים בעמוד ההגשות של מודל מוריד את ההגשות, בדפדפן שלך ובחיבור שלך. המערכת במחשב הזה קולטת אותן לתיקיית הקורס, ממוספרות ובלי שמות. בכל משיכה חוזרת רק מה שחדש או השתנה.", kind, side, "pull")}
    <div class="stage-stack">${denyBanner(no)}${warnings}${healthBlock(A, "pull")}${blockBanner(block)}
    ${other ? `<div class="banner">${ICON.spin}<div>במחשב הזה רצה עכשיו משיכה של ${esc(otherA ? otherA.title : "מטלה אחרת")}. אפשר למשוך כאן כשהיא תסתיים.</div></div>` : ""}
    ${idField}${pullScriptHTML(A)}${run ? pullRunHTML(A, run) : ""}${pullReportHTML(A)}
    ${runStepsHTML("שלבי המשיכה", steps)}
    <div class="split wide-first">${status2}${log}</div>
    ${n.pulled && !run ? `<div class="row-end"><a class="btn primary" href="#rubric">${ICON.check}לשלב הבא: המכוון ←</a></div>` : ""}</div>`;
}

// "משוך" of the pick: the flow keeps how many, and the pick starts again from "הכול"
function pullPicked() {
  S.pull.pick = null;
  startPull({ limit: S.pull.limit });
  S.pull.limit = 0;
}

export const hooks = {
  views: { pull: pullView },
  loaded: () => { setTimeout(resumePull, 0); },
  unsaved: () => S.pull.script || S.pull.run || S.pull.busy,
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
      if (go) go.textContent = pullGoLabel();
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
    "pull-script-go": () => { pullScriptGo(); },
    "pull-script-copy": () => { pullScriptCopy(); },
    "pull-script-close"() { S.pull.script = null; render(); },
    "pull-script-cancel": () => { NA.pullCancel().catch(() => {}); },
    "pull-take": () => { setPullTask(cur(), true); },
    "pull-release": () => { setPullTask(cur(), false); },
  },
};
