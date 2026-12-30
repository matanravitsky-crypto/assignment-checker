// The step "שאלות": what Claude asks about the rubric, ten questions at a time. An answer goes into the draft, and so into the rubric and
// the skill that grade; a question nobody answers keeps its first option (rubric/dilemmas.py, rubric/questions.py).
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { esc, pretty } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { route } from "../../core/registry.js";
import { render } from "../../core/router.js";
import { cur, S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { rbDraftHTML, rbStepFoot } from "./common.js";
import { rbDo } from "./engine.js";

const items = () => (S.dl.data && S.dl.data.items) || [];
// the job that asked Claude for more questions, when it is the last one that ran here
const askJob = () => { const j = (S.rb.data || {}).job; return j && j.kind === "questions" ? j : null; };
// GET api/new/rubric/dilemmas. `more`: Claude just asked new questions; the answers picked meanwhile stay, and the new ones join the block
async function dlLoad(A, more) {
  const job = askJob();
  if (!more) S.dl = { aid: A.id, data: null, error: "", loading: true, cards: {}, block: [], editing: [], mine: S.dl.aid === A.id ? S.dl.mine : null, job: null, left: false };
  const D = S.dl;
  D.job = job && !job.running ? job.finishedAt : null;
  try { dlTake(await NA.dilemmas(A), more); }
  catch (e) { D.error = NA.describeError(e); }
  finally { if (S.dl === D) { D.loading = false; if (route() === "rubric") render(); } }
}
// the server answers every change with the list as it is now
function dlTake(got, more) {
  S.dl.data = got; S.dl.error = "";
  S.dl.block = NM.dilemmaBlock(got.items, S.dl.block, got.block, more).block;
}
const dlCard = (id) => (S.dl.cards[id] = S.dl.cards[id] || { pick: "", other: "", course: false });
const whereOf = (d) => [d.q, d.section ? `סעיף ${d.section.letter}` : ""].filter(Boolean).join(" · ") || "כל המטלה";

function dlCardHTML(d) {
  const c = dlCard(d.id), name = `dl-${d.id}`, opts = d.options || [], editing = S.dl.editing.includes(d.id), id = esc(d.id);
  if (!opts.length) c.pick = "other";                          // nothing to choose from: the answer's box is simply there
  const radio = (value, text) => `<label class="dl-opt"><input type="radio" name="${esc(name)}" value="${value}" data-dl-pick="${id}" ${String(c.pick) === String(value) ? "checked" : ""}>${text}</label>`;
  const seen = NM.dilemmaSeen(d), label = NM.sourceLabel(d.source);
  return `<div class="dl-card" data-dl-card="${id}">
    <div class="dl-head"><b>${esc(whereOf(d))}</b>${label ? `<span class="tag">${esc(label)}</span>` : ""}
      ${d.file ? `<a class="link small" href="${esc(NA.fileUrl(d.file))}" target="_blank" rel="noopener">${esc(seen)}</a>` : seen ? `<span class="hint">${esc(seen)}</span>` : ""}</div>
    <p class="dl-text" dir="auto">${pretty(d.text)}</p>
    <div class="dl-opts" role="radiogroup" aria-label="האפשרויות">${opts.map((o, i) => radio(i, `<span dir="auto">${pretty(o)}</span>${i === 0 && NM.hasDefault(d) ? `<span class="tag">אם לא עונים</span>` : ""}`)).join("")}
      ${opts.length ? radio("other", "<span>תשובה אחרת</span>") : ""}
      <textarea class="tb-in" rows="2" dir="auto" data-dl-other="${id}" aria-label="התשובה שלכם" placeholder="התשובה שלכם" ${c.pick === "other" ? "" : "hidden"}>${esc(c.other)}</textarea></div>
    <label class="dl-course"><input type="checkbox" data-dl-course="${id}" ${c.course ? "checked" : ""}><span>להציע לכל הקורס</span></label>
    ${editing ? `<div class="rb-acts"><button class="btn primary small" data-act="dl-save" ${dlOff()}>שמירה</button><button class="btn ghost small" data-act="dl-cancel" data-id="${id}">ביטול</button></div>`
      : d.source === "manual" ? `<div class="rb-acts"><button class="btn ghost small" data-act="dl-remove" data-id="${id}" ${dlOff()}>מחיקה</button></div>` : ""}</div>`;
}
const dlOff = () => (S.rb.busy || (askJob() || {}).running ? "disabled" : "");
function dlDoneHTML(d) {
  if (S.dl.editing.includes(d.id)) return `<li>${dlCardHTML(d)}</li>`;
  const x = d.decision, table = d.patch && x.scope !== "course";        // a decision that changed a row of the table is edited there
  return `<li class="dl-done"><div><small class="muted">${esc(whereOf(d))}: <span dir="auto">${pretty(d.text)}</span></small>
      <div dir="auto"><b>${pretty(x.text)}</b></div></div>
    <span class="tag">${x.default ? "ברירת מחדל" : esc(x.scope === "course" ? NM.scopeLabel(x.scope) : x.by || "")}</span>
    ${table ? "" : `<button class="btn ghost small" data-act="dl-edit" data-id="${esc(d.id)}" ${dlOff()}>שינוי</button>`}</li>`;
}
// saving, and the next ten: the ones that already wait, or a question to Claude (its cost is said beside the button)
function dlFootHTML(shown, waiting) {
  const D = S.dl, j = askJob();
  if (j && j.running) return `<div class="banner" role="status">${ICON.spin}<div>${esc(j.message || "Claude מחפש מה עוד לשאול…")}</div></div>`;
  const size = D.data.block, n = waiting ? Math.min(waiting, size) : size;
  const none = j && !j.error && j.result && !j.result.added;
  const hint = waiting ? "" : none ? "Claude לא מצא עוד מה לשאול." : `${D.data.cost} מהמנוי שלכם`;
  return `${j && j.error ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(j.error)}</div></div>` : ""}
    <div class="rb-acts dl-foot">${shown ? `<button class="btn primary" data-act="dl-save" ${dlOff()}>${S.rb.busy === "answers" ? `${ICON.spin}שומר…` : "שמירת התשובות"}</button>` : ""}
      <button class="btn secondary" data-act="dl-more" ${dlOff()}>${n === 1 ? "עוד שאלה אחת" : `עוד ${esc(n)} שאלות`}</button>${hint ? `<span class="hint">${esc(hint)}</span>` : ""}
      ${D.mine ? "" : `<button class="btn ghost" data-act="dl-mine-on">שאלה משלי</button>`}</div>`;
}
const dlMineHTML = (m) => `<div class="dl-card" data-dl-form="mine">
    <label class="tb-note">על מה<select class="tb-in" data-dl-mine="q"><option value="">כל המטלה</option>${NM.questionsToPick(cur()).map((q) => `<option value="${esc(q.label)}" ${q.label === m.q ? "selected" : ""}>${esc(q.label)}</option>`).join("")}</select></label>
    <label class="tb-note">השאלה<textarea class="tb-in" rows="3" dir="auto" data-dl-mine="text">${esc(m.text)}</textarea></label>
    <div class="rb-acts"><button class="btn primary small" data-act="dl-add" ${dlOff()}>הוספה</button><button class="btn ghost small" data-act="dl-mine-off">ביטול</button></div></div>`;
export function rbDilemmasHTML(r) {
  const D = S.dl, foot = rbStepFoot([["approve", "דלג לאישור"], ["samples", "המשך ל-5 עבודות לדוגמה", true]]);
  const head = rbDraftHTML(r, "כל תשובה נכנסת למכוון ולבדיקה. שאלה שלא עונים עליה נקבעת לפי האפשרות הראשונה.");
  const error = D.error ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(D.error)}</div></div>` : "";
  if (D.loading || !D.data) return `${head}${error || `<div class="banner">${ICON.spin}<div>קורא את השאלות…</div></div>`}${foot}`;
  const all = items(), cards = all.filter((d) => !d.decision && D.block.includes(d.id)), done = all.filter((d) => d.decision);
  const waiting = NM.dilemmaCounts(all).open - cards.length;
  return `${head}${error}
    ${cards.map(dlCardHTML).join("") || `<p class="hint">${waiting ? "עניתם על כל השאלות שכאן." : "אין שאלות פתוחות."}</p>`}
    ${D.mine ? dlMineHTML(D.mine) : ""}
    ${dlFootHTML(cards.length, waiting)}
    ${done.length ? `<h4 class="dl-answered">נקבעו (${done.length})</h4><ul class="dl-list">${done.map(dlDoneHTML).join("")}</ul>` : ""}
    ${foot}`;
}

// Every answer picked or typed and not saved goes to the draft, one after the other. An answer that fails stays in its card
export async function dlKeep(A) {
  if (S.dl.aid !== A.id) return 0;
  const answers = NM.dilemmaAnswers(items(), S.dl.cards);
  for (const a of answers) {
    dlTake(await NA.decideDilemma(A, a.id, a.text, a.scope));
    dlClose(a.id);
  }
  return answers.length;
}
const dlClose = (id) => { delete S.dl.cards[id]; S.dl.editing = S.dl.editing.filter((x) => x !== id); };
function dlSave() {
  if (!NM.dilemmaAnswers(items(), S.dl.cards).length) { toast("עוד לא נבחרה תשובה", ICON.warn); return; }
  rbDo("answers", async (A) => { const n = await dlKeep(A); toast(n === 1 ? "התשובה נכנסה לטיוטה." : `${n} תשובות נכנסו לטיוטה.`); });
}
const dlMore = () => rbDo("answers", async (A) => {
  await dlKeep(A);
  const { data, block } = S.dl;
  if (data.items.some((d) => !d.decision && !block.includes(d.id))) S.dl.block = NM.dilemmaBlock(data.items, block, data.block, true).block;
  else await NA.rubricQuestions(A);
});
const dlRemove = (id) => {
  if (!confirm("למחוק את השאלה?")) return;
  rbDo("dilemma", async (A) => { dlTake(await NA.removeDilemma(A, id)); dlClose(id); });
};
const dlAdd = async () => {
  let id = "";
  const m = S.dl.mine || { q: "", text: "" };
  if (!String(m.text).trim()) { toast("כותבים את השאלה", ICON.warn); return; }
  await rbDo("dilemma", async (A) => { const got = await NA.addDilemma(A, m.q.trim(), m.text.trim()); dlTake(got); S.dl.mine = null; id = (got.item || {}).id || ""; });
  const box = id && document.querySelector(`textarea[data-dl-other="${CSS.escape(id)}"]`);
  if (box) { box.closest(".dl-card").scrollIntoView({ block: "center" }); box.focus({ preventScroll: true }); }
};
// "שינוי" of an answered question: its card opens in its place, with the answer it has
function dlEdit(id) {
  const d = items().find((x) => x.id === id);
  if (!d || !d.decision) return;
  const at = (d.options || []).indexOf(d.decision.text);
  S.dl.editing = [...S.dl.editing, id];
  S.dl.cards[id] = { pick: at < 0 ? "other" : String(at), other: at < 0 ? d.decision.text : "", course: d.decision.scope === "course" };
  render();
}
// the option picked: its box shows only for "תשובה אחרת", with no new drawing (the other cards keep what is typed)
function dlPicked(id, value) {
  dlCard(id).pick = value;
  const box = document.querySelector(`[data-dl-other="${CSS.escape(id)}"]`);
  if (!box) return;
  box.hidden = value !== "other";
  if (value === "other") box.focus();
}

export const hooks = {
  rubricRead(A, phase) {
    if (route() !== "rubric" || phase !== "dilemmas") { S.dl.left = true; return; }          // the next step answers what was left open: read again on the way back
    const j = askJob();
    if (S.dl.aid !== A.id || S.dl.left) dlLoad(A);
    else if (j && !j.running && S.dl.data && j.finishedAt !== S.dl.job) dlLoad(A, true);     // Claude asked: the new questions join the ones here
  },
  change(t) {
    if (t.dataset.dlPick !== undefined) { dlPicked(t.dataset.dlPick, t.value); return true; }
    if (t.dataset.dlCourse !== undefined) { dlCard(t.dataset.dlCourse).course = t.checked; return true; }
    return false;
  },
  input(t) {
    if (t.dataset.dlOther !== undefined) { dlCard(t.dataset.dlOther).other = t.value; return true; }
    if (t.dataset.dlMine && S.dl.mine) { S.dl.mine[t.dataset.dlMine] = t.value; return true; }
    return false;
  },
  acts: {
    "dl-save": () => dlSave(),
    "dl-more": () => { dlMore(); },
    "dl-edit": (btn) => dlEdit(btn.dataset.id),
    "dl-cancel": (btn) => { dlClose(btn.dataset.id); render(); },
    "dl-remove": (btn) => dlRemove(btn.dataset.id),
    "dl-mine-on"() { S.dl.mine = { q: "", text: "" }; render(); },
    "dl-mine-off"() { S.dl.mine = null; render(); },
    "dl-add": () => { dlAdd(); },
  },
};
