// The step "דילמות": the questions the committee left for a person.
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { esc, pretty, when } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { route } from "../../core/registry.js";
import { render } from "../../core/router.js";
import { cur, S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { rbDraftHTML, rbStepFoot } from "./common.js";
import { rbDo } from "./engine.js";

// ---------- dilemmas (rubric/dilemmas.py; GET/POST api/new/rubric/dilemmas) ----------
async function dlLoad(A) {
  S.dl = { aid: A.id, data: null, error: "", loading: true, cards: {}, editing: null, mine: null };
  const D = S.dl;
  try { D.data = await NA.dilemmas(A); }
  catch (e) { D.error = NA.describeError(e); }
  finally { if (S.dl === D) { D.loading = false; if (route() === "rubric") render(); } }
}
// what a person did with the list: the server answers with the list as it is now
const dlTake = (got) => { S.dl.data = got; S.dl.error = ""; };
const dlCard = (id) => (S.dl.cards[id] = S.dl.cards[id] || { pick: "", other: "", course: false });
function dlCardHTML(d) {
  const c = dlCard(d.id), name = `dl-${d.id}`, opts = d.options || [];
  if (!opts.length) c.pick = "other";                          // nothing to choose from: the answer's box is simply there
  const where = [d.q, d.section ? `סעיף ${d.section.letter}` : ""].filter(Boolean).join(" · ");
  const radios = opts.map((o, i) => `<label class="dl-opt"><input type="radio" name="${esc(name)}" value="${i}" data-dl-pick="${esc(d.id)}" ${String(c.pick) === String(i) ? "checked" : ""}><span dir="auto">${pretty(o)}</span></label>`).join("");
  return `<div class="dl-card" data-dl-card="${esc(d.id)}">
    <div class="dl-head"><b>${esc(where || "כללי")}</b>${NM.sourceLabel(d.source) ? `<span class="tag">${esc(NM.sourceLabel(d.source))}</span>` : ""}
      ${d.file ? `<a class="link small" href="${esc(NA.fileUrl(d.file))}" target="_blank" rel="noopener" title="פתיחת העבודה בלשונית חדשה">${esc(NM.dilemmaSeen(d))}</a>` : NM.dilemmaSeen(d) ? `<span class="hint">${esc(NM.dilemmaSeen(d))}</span>` : ""}</div>
    <p class="dl-text" dir="auto">${pretty(d.text)}</p>
    <div class="dl-opts" role="radiogroup" aria-label="האפשרויות">${radios}
      ${opts.length ? `<label class="dl-opt"><input type="radio" name="${esc(name)}" value="other" data-dl-pick="${esc(d.id)}" ${c.pick === "other" ? "checked" : ""}><span>תשובה אחרת</span></label>` : ""}
      <textarea class="tb-in" rows="2" dir="auto" data-dl-other="${esc(d.id)}" aria-label="${opts.length ? "תשובה אחרת" : "ההכרעה"}" placeholder="כותבים את ההכרעה במילים שלכם" ${c.pick === "other" ? "" : "hidden"}>${esc(c.other)}</textarea></div>
    <label class="dl-course"><input type="checkbox" data-dl-course="${esc(d.id)}" ${c.course ? "checked" : ""}><span>נוגע לכל הקורס</span></label>
    <div class="rb-acts"><button class="btn primary small" data-act="dl-save" data-id="${esc(d.id)}" ${S.rb.busy ? "disabled" : ""}>${S.rb.busy === `dl:${d.id}` ? `${ICON.spin}שומר…` : "שמור הכרעה"}</button>
      ${S.dl.editing === d.id ? `<button class="btn ghost small" data-act="dl-cancel">ביטול</button>` : d.source === "manual" ? `<button class="btn ghost small" data-act="dl-remove" data-id="${esc(d.id)}" data-in-draft="0" ${S.rb.busy ? "disabled" : ""}>מחיקה</button>` : ""}</div></div>`;
}
function dlDecidedHTML(d) {
  const x = d.decision, inDraft = x.scope !== "course";
  return `<li class="dl-done"><div class="dl-head"><b>${esc([d.q, d.section ? `סעיף ${d.section.letter}` : ""].filter(Boolean).join(" · ") || "כללי")}</b>
      <span class="tag ${inDraft ? "ok" : ""}">${esc(NM.scopeLabel(x.scope))}</span></div>
    <p class="hint" dir="auto" style="margin:2px 0">${pretty(d.text)}</p>
    <p style="margin:2px 0" dir="auto"><b>${pretty(x.text)}</b> <small class="muted">${esc(x.by || "")}${x.at ? `, ${esc(when(x.at))}` : ""}</small></p>
    ${d.applied ? `<p class="hint" style="margin:2px 0">${esc(d.applied)}</p>` : ""}
    <div class="rb-acts">${inDraft ? "" : `<button class="btn ghost small" data-act="dl-edit" data-id="${esc(d.id)}" ${S.rb.busy ? "disabled" : ""}>עריכה</button>`}
      <button class="btn ghost small" data-act="dl-remove" data-id="${esc(d.id)}" data-in-draft="${inDraft ? 1 : 0}" ${S.rb.busy ? "disabled" : ""}>מחיקה</button></div></li>`;
}
export function rbDilemmasHTML(r) {
  const D = S.dl, head = rbDraftHTML(r, "אלה שאלות על המחוון שהבנייה (או אדם) העלו. מכריעים כאן, או מדלגים והבדיקה תכריע לפי הכללים.");
  if (D.loading || !D.data) {
    return `${head}${D.error ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(D.error)}</div></div>` : `<div class="banner">${ICON.spin}<div>קורא את הדילמות…</div></div>`}${rbStepFoot([["approve", "דלג לאישור"], ["samples", "המשך ל-5 עבודות לדוגמה", true]])}`;
  }
  const items = D.data.items || [], c = NM.dilemmaCounts(items);
  const cards = items.filter((d) => !d.decision || D.editing === d.id), done = items.filter((d) => d.decision && D.editing !== d.id);
  const mine = D.mine ? `<div class="dl-card" data-dl-form="mine">
      <label class="tb-note">על איזו שאלה<select class="tb-in" data-dl-mine="q"><option value="">כל המטלה</option>${NM.keyQuestions(cur()).map((q) => `<option value="${esc(q.label)}" ${q.label === D.mine.q ? "selected" : ""}>${esc(q.label)}</option>`).join("")}</select></label>
      <label class="tb-note">השאלה שלכם<textarea class="tb-in" rows="3" dir="auto" data-dl-mine="text">${esc(D.mine.text)}</textarea></label>
      <div class="rb-acts"><button class="btn primary small" data-act="dl-add" ${S.rb.busy ? "disabled" : ""}>הוספה</button><button class="btn ghost small" data-act="dl-mine-off">ביטול</button></div></div>`
    : `<div class="rb-acts"><button class="btn secondary small" data-act="dl-mine-on">דילמה משלי</button></div>`;
  return `${head}${D.error ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(D.error)}</div></div>` : ""}
    <p class="lead-line" style="margin:8px 0">${c.open ? `${esc(c.open)} דילמות פתוחות` : "אין דילמות פתוחות"}${c.decided ? `, ${esc(c.decided)} הוכרעו` : ""}.</p>
    ${cards.map(dlCardHTML).join("") || `<p class="hint">אין דילמות שמחכות להכרעה.</p>`}
    ${done.length ? `<h4 style="margin:14px 0 6px">הכרעות</h4><ul class="dl-list">${done.map(dlDecidedHTML).join("")}</ul>` : ""}
    ${mine}
    ${rbStepFoot([["approve", "דלג לאישור"], ["samples", "המשך ל-5 עבודות לדוגמה", true]])}`;
}
const dlSave = (id) => {
  const D = S.dl, item = ((D.data && D.data.items) || []).find((d) => d.id === id), got = NM.dilemmaDecision(D.cards[id], item);
  if (!item) return;
  if (!got) { toast("בוחרים אפשרות או כותבים תשובה", ICON.warn); return; }
  rbDo(`dl:${id}`, async (A) => {
    const sent = await NA.decideDilemma(A, id, got.text, got.scope);
    dlTake(sent); delete D.cards[id]; if (D.editing === id) D.editing = null;
    toast(got.scope === "course" ? "ההכרעה נשמרה כהצעה לכל הקורס." : "ההכרעה נכנסה לטיוטה.");
  });
};
const dlRemove = (id, inDraft) => {
  if (!confirm(inDraft ? "למחוק את הרישום של ההכרעה?\nמה שההכרעה שינתה בטיוטה נשאר: לשינוי עורכים את הטבלה." : "למחוק את הדילמה?")) return;
  rbDo("dilemma", async (A) => { dlTake(await NA.removeDilemma(A, id)); toast("הדילמה נמחקה."); });
};
const dlAdd = async () => {
  let id = "";
  const m = S.dl.mine || { q: "", text: "" };
  if (!String(m.text).trim()) { toast("כותבים את השאלה", ICON.warn); return; }
  await rbDo("dilemma", async (A) => { const got = await NA.addDilemma(A, m.q.trim(), m.text.trim()); dlTake(got); S.dl.mine = null; id = (got.item || {}).id || ""; toast("הדילמה נוספה."); });
  const box = id && document.querySelector(`textarea[data-dl-other="${CSS.escape(id)}"]`);   // its card is at the end of the open ones, above the form
  if (box) { box.closest(".dl-card").scrollIntoView({ block: "center" }); box.focus({ preventScroll: true }); }
};

// "עריכה" of a decision: its card opens again with what was decided
function dlEdit(id) {
  const d = ((S.dl.data && S.dl.data.items) || []).find((x) => x.id === id);
  if (!d || !d.decision) return;
  S.dl.editing = d.id;
  S.dl.cards[d.id] = { pick: "other", other: d.decision.text, course: d.decision.scope === "course" };
  render();
}
// the option picked: its box "אחר" shows only for "אחר", with no new drawing (the other cards keep what is typed)
function dlPicked(id, value) {
  dlCard(id).pick = value;
  const box = document.querySelector(`[data-dl-other="${CSS.escape(id)}"]`);
  if (!box) return;
  box.hidden = value !== "other";
  if (value === "other") box.focus();
}

export const hooks = {
  rubricRead(A, phase) { if (route() === "rubric" && phase === "dilemmas" && S.dl.aid !== A.id) dlLoad(A); },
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
    "dl-save": (btn) => dlSave(btn.dataset.id),
    "dl-edit": (btn) => dlEdit(btn.dataset.id),
    "dl-cancel"() { if (S.dl.editing) { delete S.dl.cards[S.dl.editing]; S.dl.editing = null; render(); } },
    "dl-remove": (btn) => dlRemove(btn.dataset.id, btn.dataset.inDraft === "1"),
    "dl-mine-on"() { S.dl.mine = { q: "", text: "" }; render(); },
    "dl-mine-off"() { S.dl.mine = null; render(); },
    "dl-add": () => { dlAdd(); },
  },
};
