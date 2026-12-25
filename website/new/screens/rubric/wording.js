// The panel "נוסח השאלות והפתרונות".
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { lgBox, lgBtn } from "../../core/help.js";
import { esc, when } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { route } from "../../core/registry.js";
import { render } from "../../core/router.js";
import { mayNot } from "../../core/session.js";
import { cur, S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { denyBanner } from "../../core/ui.js";

// ---------- the team's wording of the questions and solutions (GET/POST api/reference), folded on the rubric page ----------
const refKey = (label, field) => `${label}|${field}`;
const refDirty = () => Object.keys(S.ref.edit).length > 0 || !!S.ref.busy;
// read again each time the page opens, unless a draft waits
function refForget() { if (!refDirty()) { S.ref.data = null; S.ref.error = ""; S.ref.aid = null; } }
function refLoad(A) {
  if (S.ref.aid !== A.id) { S.ref = { ...S.ref, aid: A.id, data: null, error: "", edit: {}, busy: "" }; }
  if (S.ref.data || S.ref.error || S.ref.loading) return;
  S.ref.loading = true;
  NA.reference(A).then((r) => { S.ref.data = r; }, (e) => { S.ref.error = NA.describeError(e); })
    .then(() => { S.ref.loading = false; if (route() === "rubric" && S.ref.aid === A.id) render(); });
}
export function refPanel(A) {
  const R = S.ref, no = mayNot("key");
  const head = `<summary>נוסח השאלות והפתרונות<span class="meta">${esc(A.title)}</span></summary>`;
  let body;
  if (!R.open) body = "";
  else {
    if (R.aid !== A.id || (!R.data && !R.error && !R.loading)) refLoad(A);
    const rows = R.data ? NM.refRows(A, R.data.questions) : [];
    body = `<div class="panel-body"><div class="row-start" style="gap:8px;margin-bottom:8px">${lgBtn("reference")}</div>${lgBox("reference")}
      ${no ? denyBanner(no) : ""}
      ${R.error ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(R.error)}</div></div>`
        : !R.data ? `<div class="banner">${ICON.spin}<div>טוען את הנוסח…</div></div>`
        : !rows.length ? `<p class="lead-line">אין מחוון למטלה הזו, ולכן אין שאלות.</p>`
        : rows.map(refRowHTML).join("")}</div>`;
  }
  return `<details class="panel ref-panel" data-ref-open${S.ref.open ? " open" : ""}>${head}${body}</details>`;
}
function refRowHTML(r) {
  if (!r.ref) return `<div class="ref-q"><h4>${esc(r.label)}</h4><p class="muted">השרת לא החזיר נוסח לסעיף הזה.</p></div>`;
  return `<div class="ref-q"><h4>${esc(r.label)}</h4>${NM.REF_FIELDS.map((f) => refFieldHTML(r.label, r.ref, f)).join("")}</div>`;
}
function refFieldHTML(label, ref, field) {
  const v = NM.refField(ref, field), k = refKey(label, field), draft = S.ref.edit[k], editing = draft !== undefined, busy = S.ref.busy === k;
  const who = v.team ? `<span class="tag ok">נוסח הצוות${v.team.by ? `: ${esc(v.team.by)}` : ""}${v.team.at ? `, ${esc(when(v.team.at))}` : ""}</span>` : `<span class="tag">נוסח המרצה</span>`;
  const at = `data-label="${esc(label)}" data-field="${esc(field)}"`;
  const restore = v.team ? `<button class="btn ghost small" data-act="ref-restore" ${at} ${busy ? "disabled" : ""}>חזרה לנוסח המרצה</button>` : "";
  if (!editing) {
    return `<div class="ref-f"><div class="ref-fh"><b>${esc(NM.REF_TITLES[field])}</b>${who}</div>
      <div class="ref-text" dir="auto">${v.text ? esc(v.text) : `<span class="muted">אין נוסח</span>`}</div>
      <div class="row-start" style="gap:8px"><button class="btn secondary small" data-act="ref-edit" ${at}>${ICON.pen}עריכה</button>${restore}</div></div>`;
  }
  return `<div class="ref-f editing"><div class="ref-fh"><b>${esc(NM.REF_TITLES[field])}</b>${who}</div>
    <label class="sr" for="ref-t">${esc(NM.REF_TITLES[field])}: ${esc(label)}</label>
    <textarea id="ref-t" rows="5" dir="auto" data-ref-draft="${esc(k)}" style="width:100%;box-sizing:border-box">${esc(draft)}</textarea>
    <p class="hint">נוסחאות בין $...$, שורה חדשה היא שורה חדשה. טקסט ריק מחזיר את נוסח המרצה.</p>
    <div class="row-start" style="gap:8px"><button class="btn primary small" data-act="ref-save" ${at} ${busy ? "disabled" : ""}>${busy ? ICON.spin : ICON.check}שמור</button>
      <button class="btn ghost small" data-act="ref-cancel" ${at}>ביטול</button>${restore}</div></div>`;
}
// "שמור" and "חזרה לנוסח המרצה" (text ""): POST api/reference; the answer is the wording as it is now
async function refSave(A, label, field, text, restored) {
  const k = refKey(label, field);
  if (!A || S.ref.busy) return;
  S.ref.busy = k;
  render();
  try {
    const r = await NA.saveReference(A, label, field, text);
    S.ref.data = r;
    delete S.ref.edit[k];
    toast(restored || !String(text).trim() ? "הנוסח של המרצה חזר." : "הנוסח של הצוות נשמר.");
  } catch (e) {
    toast(`הנוסח לא נשמר: ${NA.describeError(e)}`, ICON.warn);
  } finally {
    S.ref.busy = "";
    render();
  }
}

const refOf = (btn) => refKey(btn.dataset.label, btn.dataset.field);
// "עריכה": the field opens with the wording as it is now
function refEdit(btn) {
  const { label, field } = btn.dataset, rows = S.ref.data ? NM.refRows(cur(), S.ref.data.questions) : [];
  S.ref.edit[refOf(btn)] = NM.refField((rows.find((r) => r.label === label) || {}).ref, field).text;
  render();
}

export const hooks = {
  unsaved: () => refDirty(),
  moved(now, was) { if (now === "rubric" && was !== "rubric") refForget(); },   // read again each time the page opens, unless a draft waits
  click(t, e) {
    if (!t.closest("details[data-ref-open] > summary")) return false;
    // the body is drawn only while open (refPanel), so every toggle draws the page again: the browser must not fold the old <details> as well
    e.preventDefault();
    S.ref.open = !S.ref.open;
    const A = cur();
    if (S.ref.open && A) refLoad(A);
    render();
    return true;
  },
  input(t) {
    if (t.dataset.refDraft === undefined) return false;
    S.ref.edit[t.dataset.refDraft] = t.value;
    return true;
  },
  acts: {
    "ref-edit": (btn) => refEdit(btn),
    "ref-cancel"(btn) { delete S.ref.edit[refOf(btn)]; render(); },
    "ref-save": (btn) => { refSave(cur(), btn.dataset.label, btn.dataset.field, S.ref.edit[refOf(btn)] ?? "", false); },
    "ref-restore"(btn) { delete S.ref.edit[refOf(btn)]; refSave(cur(), btn.dataset.label, btn.dataset.field, "", true); },
  },
};
