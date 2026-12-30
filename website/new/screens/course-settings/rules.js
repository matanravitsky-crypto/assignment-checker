// The rules the course learned: the list, and what the system proposes to add to it.
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { $, esc, plural, pretty } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { route } from "../../core/registry.js";
import { render } from "../../core/router.js";
import { person } from "../../core/session.js";
import { myName, S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { panel } from "../../core/ui.js";
import { courseFolder, CS_ROUTES, csChanged, csDirtyOf, csFresh, csOf, csOpenRule, LEARN_FIRST, whenLtr } from "./state.js";

// "הצעות לכללים": what the team explained to the system, decided for the whole course or edited again and again (rubric/learned.py). A course manager adds one
// to the rules in her own wording, or sets it aside; anyone else sees it wait. Hidden for a person the server does not let read it
// a rule is read by people and by the grading as words: "s=0", not the "$s=0$" the rubric's builder wrote
const lpText = (L, p) => (p.id in L.texts ? L.texts[p.id] : window.PlainMath ? window.PlainMath.plain(NM.mathReady(p.text)) : p.text);
export function csProposalsHTML() {
  const folder = courseFolder(), L = S.lrn[folder];
  if (!L || L.hidden || (!L.loading && !L.error && !(L.proposals || []).length)) return "";
  const may = NM.learnedMay(person(), folder), busy = !!L.busy, dis = busy ? "disabled" : "";
  const err = L.error ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(L.error)}</div></div>` : "";
  const items = L.loading ? `<li><span class="muted">${ICON.spin} טוען…</span></li>`
    : (L.proposals || []).map((p, i) => {
      const text = lpText(L, p);
      const why = (p.reasons || []).length ? `<ul class="lp-reasons">${p.reasons.map((r) => `<li>${esc(r)}</li>`).join("")}</ul>` : "";
      const act = may
        ? `<div class="add-form" style="margin:8px 0 0"><label for="lp-text-${i}">הנוסח של הכלל</label>
            <textarea id="lp-text-${i}" rows="2" data-lp-text="${esc(p.id)}" ${dis}>${esc(text)}</textarea>
            <div class="row"><button class="btn ghost small" data-act="lp-dismiss" data-id="${esc(p.id)}" ${dis}>לא עכשיו</button>
              <button class="btn primary small" data-act="lp-accept" data-id="${esc(p.id)}" ${dis}>${L.busy === p.id ? ICON.spin : ICON.plus}להוסיף לכללים</button></div></div>`
        : `<div class="lp-wait"><span class="tag warn">${NM.WAITING_FOR_MANAGER}</span> <span class="muted">${esc(text)}</span></div>`;
      return `<li data-prop="${esc(p.id)}"><div class="lt"><b>${esc(NM.proposalLine(p))}</b>${p.question ? `<div class="muted">${pretty(p.question)}</div>` : ""}${p.note ? `<div class="muted">ההערה: ${pretty(p.note.replace(/^הערה:\s*/, ""))}</div>` : ""}${p.why ? `<div>ההסבר: ${pretty(p.why)}</div>` : ""}${why}${act}</div></li>`;
    }).join("") || `<li><span class="muted">אין הצעות כרגע.</span></li>`;
  return panel("הצעות לכללים", `<div class="panel-body tight">${err}<ul class="learned proposals">${items}</ul></div>`,
    { lg: "csProposals", cls: "full", meta: L.loading ? "" : (L.proposals || []).length ? plural(L.proposals.length, "אחת ממתינה", "ממתינות") : "" });
}
export function lrnLoad(folder) {
  S.lrn[folder] = { loading: true, hidden: false, proposals: [], texts: {}, busy: "", error: "" };
  const L = S.lrn[folder];
  NA.learned(folder).then((r) => { L.proposals = Array.isArray(r.proposals) ? r.proposals : []; },
    (e) => { if (e && (e.status === 403 || e.status === 404)) L.hidden = true; else L.error = NA.describeError(e); })   // an older system has no such address: no panel
    .then(() => { L.loading = false; if (CS_ROUTES.includes(route())) render(); });
}
const LRN_SAVE_FIRST = "יש בטופס שינויים שעוד לא נשמרו. שמרו או בטלו אותם לפני שמוסיפים כלל להגדרות.";
async function lrnAct(act, id) {
  const folder = courseFolder(), L = S.lrn[folder], E = csOf(folder);
  if (!L || L.busy || L.loading || !E || !E.draft) return;
  const p = (L.proposals || []).find((x) => x.id === id);
  if (!p) return;
  const accept = act === "lp-accept", text = lpText(L, p).trim();
  if (accept) {
    if (!text) { toast("כתבו את הכלל.", ICON.warn); return; }
    if ([...text].length > NM.CS_MAX.learnedText) { toast(`הכלל ארוך מדי: ${[...text].length} תווים, עד ${NM.CS_MAX.learnedText}.`, ICON.warn); return; }
    if (csDirtyOf(E)) { toast(LRN_SAVE_FIRST, ICON.warn); return; }
  }
  L.busy = id; L.error = ""; render();
  try {
    const r = await NA.learnedAct(folder, id, accept ? "accept" : "dismiss", text);
    L.proposals = Array.isArray(r.proposals) ? r.proposals : []; delete L.texts[id];
    if (accept && r.settings) {
      S.csEdit[folder] = { ...csFresh(r.settings), skillsBehind: Array.isArray(r.skillsBehind) ? r.skillsBehind : [] };   // the rules list and the "skills behind" line, as after a save
      S.cset[folder] = { data: r.settings };
      toast("הכלל נוסף לכללי הקורס. הוא בתוקף מהבדיקה הבאה.");
    } else toast("ההצעה הוסרה.");
  } catch (e) {
    L.error = NA.describeError(e);
    NA.learned(folder).then((r) => { L.proposals = Array.isArray(r.proposals) ? r.proposals : L.proposals; }, () => {}).then(() => render());   // maybe someone handled it first
  } finally {
    L.busy = "";
    render();
  }
}

export function csLearnedHTML(E) {
  const d = E.draft, dis = E.busy ? "disabled" : "";
  const saved = new Set(NM.csDraft(E.base).learned.map((x) => JSON.stringify(x)));
  const inForce = d.learned.filter((x) => saved.has(JSON.stringify(x))).length;
  const items = d.learned.map((l, i) => (E.editI === i
    ? `<li><div class="add-form" style="flex:1;margin:0"><label for="learn-edit">שינוי הכלל</label><textarea id="learn-edit" rows="2">${esc(E.editText)}</textarea>
        <div class="row"><button class="btn ghost small" data-act="learn-cancel">ביטול</button><button class="btn primary small" data-act="learn-save" data-i="${i}">עדכן</button></div></div></li>`
    : `<li><div class="lt">${esc(l.text)}<small>${[l.by, l.at ? whenLtr(l.at) : ""].filter(Boolean).map(esc).join(" · ")}${l.by || l.at ? " · " : ""}${saved.has(JSON.stringify(l)) ? "בתוקף" : `<span class="warn-text">עוד לא נשמר</span>`}</small></div>
        <button class="icon-act" data-act="learn-edit" data-i="${i}" title="עריכה" aria-label="עריכת כלל ${i + 1}" ${dis}>${ICON.pen}</button><button class="icon-act del" data-act="learn-del" data-i="${i}" title="מחיקה" aria-label="מחיקת כלל ${i + 1}" ${dis}>${ICON.trash}</button></li>`)).join("")
    || `<li><span class="muted">עוד אין כללים בקורס הזה.</span></li>`;
  const add = E.adding
    ? `<div class="add-form" style="margin-bottom:14px"><label for="learn-new">הגדרה חדשה לכל הקורס</label><textarea id="learn-new" rows="2" placeholder="למשל: מקבלים גם סימון [v]B לווקטור קואורדינטות">${esc(E.newText)}</textarea>
        <div class="row"><button class="btn ghost small" data-act="learn-add-cancel">ביטול</button><button class="btn primary small" data-act="learn-add">הוסף</button></div></div>`
    : `<div style="padding:4px 0 14px"><button class="btn secondary small" data-act="learn-add-open" ${dis}>${ICON.plus}הוספת הגדרה</button></div>`;
  return panel("כללים לקורס", `<div class="panel-body tight"><ul class="learned">${items}</ul>${add}</div>`, { lg: "csLearned", cls: "full", meta: `${inForce} בתוקף` });
}
function csLearned(act, i) {
  const E = csOf(), d = E && E.draft;
  if (!d || E.busy) return;
  const tooLong = (t) => [...t].length > NM.CS_MAX.learnedText;
  switch (act) {
    case "learn-add-open":
      if (csOpenRule(E)) { toast(LEARN_FIRST, ICON.warn); return; }
      E.adding = true; E.newText = ""; render(); $("#learn-new")?.focus(); return;
    case "learn-add-cancel": E.adding = false; E.newText = ""; render(); return;
    case "learn-add": {
      const text = E.newText.trim();
      if (!text) { toast("כתבו את הכלל.", ICON.warn); $("#learn-new")?.focus(); return; }
      if (tooLong(text)) { toast(`הכלל ארוך מדי: ${[...text].length} תווים, עד ${NM.CS_MAX.learnedText}.`, ICON.warn); return; }
      d.learned.push({ text, at: NM.localIso(new Date()), by: myName() });
      E.adding = false; E.newText = ""; csChanged(E); render();
      return;
    }
    case "learn-edit":
      if (csOpenRule(E)) { toast(LEARN_FIRST, ICON.warn); return; }
      if (!d.learned[i]) return;
      E.editI = i; E.editText = d.learned[i].text; render(); $("#learn-edit")?.focus(); return;
    case "learn-cancel": E.editI = null; E.editText = ""; render(); return;
    case "learn-save": {
      const text = E.editText.trim(), old = d.learned[E.editI];
      if (!old) { E.editI = null; render(); return; }
      if (!text) { toast("הטקסט ריק. כדי להוריד את הכלל לוחצים על סמל המחיקה.", ICON.warn); $("#learn-edit")?.focus(); return; }
      if (tooLong(text)) { toast(`הכלל ארוך מדי: ${[...text].length} תווים, עד ${NM.CS_MAX.learnedText}.`, ICON.warn); return; }
      if (text !== old.text) { d.learned[E.editI] = { text, at: NM.localIso(new Date()), by: myName() }; csChanged(E); }
      E.editI = null; E.editText = ""; render();
      return;
    }
    case "learn-del":
      if (csOpenRule(E)) { toast(LEARN_FIRST, ICON.warn); return; }
      d.learned.splice(i, 1); csChanged(E); render();
      return;
    default:
  }
}

const learned = (btn) => csLearned(btn.dataset.act, Number(btn.dataset.i));
const proposal = (btn) => { lrnAct(btn.dataset.act, btn.dataset.id); };

export const hooks = {
  input(t) {                                                // a proposal's wording: kept, no new drawing (the field keeps its caret)
    if (t.dataset.lpText === undefined) return false;
    const L = S.lrn[courseFolder()];
    if (L) L.texts[t.dataset.lpText] = t.value;
    return true;
  },
  acts: {
    "learn-add-open": learned, "learn-add": learned, "learn-add-cancel": learned,
    "learn-edit": learned, "learn-save": learned, "learn-cancel": learned, "learn-del": learned,
    "lp-accept": proposal, "lp-dismiss": proposal,
  },
};
