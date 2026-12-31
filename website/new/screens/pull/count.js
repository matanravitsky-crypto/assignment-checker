// Stage 1 (#pull): how many works Moodle has. A person pastes one script in Moodle's page: it counts, tells this page,
// and waits there until the person chooses here how many to pull (moodle/console_count.js). S.pull.count is that count.
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { esc, plural, when } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { render } from "../../core/router.js";
import { mayNot } from "../../core/session.js";
import { asg, cur, S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { panel } from "../../core/ui.js";
import { copyText, COUNT_PASTE_STEPS } from "../../parts/by-script.js";
import { draftMoodleId } from "./slot.js";

const LIVE_MS = 14 * 60 * 1000;                             // the script in Moodle's page waits 15 minutes for an answer
const HEAR_MS = 5000;                                       // and answers at once: longer than this, its tab is gone
const countOf = (A) => (S.pull.count && S.pull.count.aid === A.id ? S.pull.count : null);
export const numbersOf = (A) => NM.moodleCount(A, (countOf(A) || {}).found);
// Moodle's tab is still there, waiting to hear how many to pull
export function liveTab(A) {
  const c = countOf(A);
  return !!(c && c.found && c.found.waiting && c.tab && !c.tab.closed && Date.now() - c.at < LIVE_MS);
}

async function countStart() {
  const A = cur(), P = S.pull;
  if (!A || P.run || P.busy) return;
  const moodleId = draftMoodleId(A);
  if (moodleId === undefined) return;
  P.busy = true; P.script = null; P.pick = null; render();
  try {
    const got = await NA.moodleCount({ course: A.courseFolder, assignment: A.folder, script: true, origin: location.origin, ...(moodleId && { moodleId }) });
    P.count = { aid: A.id, script: got.script, url: got.url, token: got.token, tab: null, found: null, at: 0, answer: null };
  } catch (e) {
    toast(NA.describeError(e), ICON.warn);
  } finally {
    P.busy = false; render();
  }
}
async function countCopy() {
  const c = S.pull.count, ok = !!c && await copyText(c.script);
  toast(ok ? "הסקריפט הועתק. מדביקים ב-Console של מודל." : "ההעתקה לא הצליחה. כדאי לאשר ל-Chrome גישה ללוח ולנסות שוב.", ok ? ICON.check : ICON.warn);
  return ok;
}
async function countGo() {
  const c = S.pull.count;
  if (!c || !(await countCopy())) return;
  c.tab = window.open(c.url, "_blank");                     // no noopener: the script there answers through this tab
  render();
}
// what the script says: only from the tab that was opened here, at Moodle's address, with this count's token
function heard(e) {
  const c = S.pull.count;
  if (!c || !c.tab || e.source !== c.tab) return;
  const said = NM.countSaid(e.data, e.origin, S.health && S.health.moodleOrigin, c.token);
  if (!said) return;
  if (said.taking) { if (c.answer) c.answer(true); return; }
  c.at = Date.now();
  c.found = { ...said, at: new Date(c.at - new Date(c.at).getTimezoneOffset() * 60000).toISOString().slice(0, 19) };   // local time, as the server writes it
  if (said.waiting) S.pull.pick = c.aid;                    // the choice opens by itself: that is what the count was for
  render();
  toast(said.waiting ? `במודל ${plural(said.submitted, "הגשה אחת", "הגשות")}, ומהן ${said.waiting} עוד לא נמשכו` : "כל מה שהוגש במודל כבר נמשך");
  const A = asg(c.aid);
  if (A) NA.moodleCount({ course: A.courseFolder, assignment: A.folder, count: said })
    .then((rep) => { A.moodle = rep.moodle; render(); }, (err) => toast(NA.describeError(err), ICON.warn));
}
// tells Moodle's tab how many to pull. false: nobody answered there
export async function takeFromTab(limit) {
  const c = S.pull.count;
  if (!c || !c.tab || c.tab.closed) return false;
  const origin = NM.moodleOriginOf(S.health);
  try {
    return await new Promise((done) => {
      c.answer = done;
      setTimeout(() => done(false), HEAR_MS);
      c.tab.postMessage({ bodekTake: c.token, limit }, origin);
    });
  } finally {
    S.pull.count = null;                                    // answered or not, this tab counts and pulls once
  }
}

// "נמשכו 668 מתוך 985", when it was counted, and the button that counts again
export function countHTML(A, can) {
  const m = numbersOf(A);
  if (!m) return "";                                        // a system from before the count
  const c = countOf(A), more = m.known ? m.waiting - Math.max(0, m.submitted - m.here) : 0;
  const line = !m.known ? "עוד לא נבדק כמה יש במודל."
    : `${m.waiting ? `<b>${plural(m.waiting, "עבודה אחת מחכה", "עבודות מחכות")} למשיכה</b>${more > 0 ? ` (${more} מהן הוגשו שוב)` : ""}` : "הכול נמשך"} · נבדק במודל ${esc(when(m.at))}`;
  const button = c ? "" : `<button class="btn secondary" data-act="moodle-count" ${can ? "" : `disabled title="${esc(mayNot("pull"))}"`}>${S.pull.busy ? ICON.spin : ICON.redo}לבדוק במודל כמה יש${m.known ? " עכשיו" : ""}</button>`;
  return panel("כמה נמשכו מתוך כמה יש במודל", `<div class="panel-body pull-count">
      <div class="stage-count num">${m.here}<small>${m.known ? `מתוך ${m.submitted} שהוגשו במודל` : m.here === 1 ? "עבודה נמשכה" : "עבודות נמשכו"}</small></div>
      ${m.known ? `<div class="send-bar" role="img" aria-label="נמשכו ${m.here} מתוך ${m.submitted}"><i style="width:${m.pct}%"></i></div>` : ""}
      <div class="pull-count-foot"><p>${line}</p>${button}</div>
      ${c && !c.found ? askHTML(c) : ""}
    </div>`);
}
const askHTML = (c) => (c.tab ? `<p class="send-line" aria-live="polite">${ICON.spin}<b>מחכה למספרים ממודל…</b></p>${COUNT_PASTE_STEPS}
      <div class="gp-act"><button class="btn secondary small" data-act="moodle-count-copy">העתק שוב</button><button class="btn ghost small" data-act="moodle-count-close">ביטול</button></div>`
  : `<div class="gp-act"><button class="btn primary" data-act="moodle-count-go">${ICON.pull}העתק את הסקריפט ופתח את מודל</button><button class="btn ghost" data-act="moodle-count-close">ביטול</button></div>${COUNT_PASTE_STEPS}`);

export const hooks = {
  start: () => window.addEventListener("message", heard),
  acts: {
    "moodle-count": () => { countStart(); },
    "moodle-count-go": () => { countGo(); },
    "moodle-count-copy": () => { countCopy(); },
    "moodle-count-close"() { S.pull.count = null; render(); },
  },
};
