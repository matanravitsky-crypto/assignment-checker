// The table of the rubric, edited in place (S.rb.tb), what is not saved in it, and the foot with the approval.
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { $, esc, pretty } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { route } from "../../core/registry.js";
import { render, whenReleased } from "../../core/router.js";
import { S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { rbJobError } from "./common.js";
import { rbDo } from "./engine.js";

export async function tbLoad(A) {
  const old = S.rb.tb && S.rb.tb.aid === A.id ? S.rb.tb : {};      // the table on the screen stays (and cannot be typed in) until the new one is here
  S.rb.tb = { aid: A.id, data: old.data || null, edit: old.edit || null, base: old.base || "", error: "", msg: null, loading: true };
  const T = S.rb.tb;
  try {
    const d = await NA.rubricTable(A);
    if (S.rb.tb !== T) return;
    T.data = d;
    T.edit = d.rubric ? NM.withPoints(d.rubric) : null;
    T.base = JSON.stringify(T.edit);
  } catch (e) {
    if (S.rb.tb === T) T.error = NA.describeError(e);
  } finally {
    if (S.rb.tb === T) { T.loading = false; if (route() === "rubric") render(); }
  }
}
// "יש שינויים שלא נשמרו": in the bar above the table, and in the one that stays at the bottom of the window (the table is long)
const tbMark = () => { for (const id of ["#tb-dirty", "#tb-float"]) { const x = $(id); if (x) x.hidden = !tbDirty(); } };
export const tbDirty = () => !!(S.rb.tb && S.rb.tb.edit && JSON.stringify(S.rb.tb.edit) !== S.rb.tb.base) || impDirty();
// what is typed on the rubric page and not saved: the table (or the text of an imported rubric), an answer to a dilemma, a remark on a
// sample work. Another page or assignment would drop it (rbForget), so openFirst refuses to leave, and dirtyDrafts counts it
function rbUnsaved() {
  if (tbDirty()) return "קודם שומרים או מבטלים את השינויים בטבלת המחוון.";
  if (!(S.rb.data && S.rb.data.draft)) return "";                       // the draft is gone, and what was typed about it with it
  const items = (S.dl.data && S.dl.data.items) || [], card = (d) => (S.dl.cards || {})[d.id], mine = S.dl.mine;
  if (items.some((d) => card(d) && card(d).pick === "other" && card(d).other.trim() && card(d).other !== ((d.decision || {}).text || ""))
    || (mine && (mine.q.trim() || mine.text.trim()))) return "בשלב הדילמות יש תשובה שעוד לא נשלחה: קודם שולחים או מוחקים אותה.";
  const left = Object.keys(S.sm.text || {}).find((k) => String(S.sm.text[k] || "").trim());
  return left ? `בעבודה לדוגמה ${left.split("|")[0]} יש הערה שעוד לא נוספה: קודם מוסיפים או מוחקים אותה.` : "";
}
function tbRevert() {
  const T = S.rb.tb;
  if (!T || S.rb.busy) return;
  if (T.edit) T.edit = JSON.parse(T.base);
  if (S.rb.imp) S.rb.imp.md = null;
  T.msg = null;
  render();
}
const tbPath = (s) => s.split(".").map((k) => (/^\d+$/.test(k) ? Number(k) : k));
const tbGet = (obj, path) => path.reduce((o, k) => (o == null ? o : o[k]), obj);
function tbSet(path, value) {
  const P = tbPath(path), last = P.pop(), host = tbGet(S.rb.tb.edit, P);
  if (host) host[last] = value;
}
// the totals and the strict deductions follow an edit with no redraw, so the next field a person clicks keeps its click
function tbSync() {
  const T = S.rb.tb;
  if (!T || !T.edit) return;
  T.edit = NM.withPoints(T.edit);
  const rows = NM.tableTotals(T.edit, T.data && T.data.points, T.data && T.data.matches);
  T.edit.questions.forEach((q, i) => {
    const row = rows[i], tot = $(`#tb-q-${i}`);
    if (tot) { tot.textContent = `${row.total} נק׳${row.expected != null && !row.ok ? ` (היום ${row.expected})` : ""}`; tot.classList.toggle("warn-text", !row.ok); }
    (q.sections || []).forEach((sec, j) => {
      const sp = $(`#tb-s-${i}-${j}`); if (sp) sp.textContent = String(sec.points);
      (sec.errors || []).forEach((er, k) => { const st = $(`#tb-e-${i}-${j}-${k}`); if (st) st.textContent = String(er.strict); });
    });
  });
  tbMark();
  const go = document.querySelector('[data-act="rb-approve"]'); if (go) go.disabled = true;
}
// a text of the table: shown whole, the math readable (plain-math.js); a click, or Enter on it, opens it as it is written ($...$)
const tbText = (path, value, label, lines) => `<div class="tb-in tb-show" tabindex="0" role="button" title="${esc(label)}: לחיצה לעריכה" data-tb-show="${path}" data-label="${esc(label)}" ${lines ? `data-lines="1"` : ""} dir="auto">${value ? pretty(value) : `<span class="muted">${lines ? "אין הערה" : "ריק"}</span>`}</div>`;
function tbOpen(el) {
  if (!S.rb.tb || !S.rb.tb.edit) return;
  const path = el.dataset.tbShow, t = document.createElement("textarea"), value = tbGet(S.rb.tb.edit, tbPath(path));
  t.className = "tb-in tb-edit"; t.dir = "auto"; t.dataset.tb = path; t.dataset.tbText = el.dataset.label; t.setAttribute("aria-label", el.dataset.label);
  if (el.dataset.lines) t.dataset.lines = "1";
  t.value = value == null ? "" : value;
  t.rows = Math.max(2, Math.ceil(t.value.length / 34));
  el.replaceWith(t); t.focus(); t.setSelectionRange(t.value.length, t.value.length);
}
// the field was left: its text again (after the click that left it, which a page that moves would lose)
const tbClose = (t) => whenReleased(() => {
  if (!t.isConnected || document.activeElement === t || !S.rb.tb || !S.rb.tb.edit) return;
  t.outerHTML = tbText(t.dataset.tb, tbGet(S.rb.tb.edit, tbPath(t.dataset.tb)), t.dataset.tbText, !!t.dataset.lines);
});
function tbSectionHTML(q, i, sec, j) {
  const at = `questions.${i}.sections.${j}`;
  const steps = (sec.steps || []).map((st, k) => `<div class="tb-step">${tbText(`${at}.steps.${k}.desc`, st.desc, "מה בודקים")}
      <input class="tb-in tb-pts num" type="number" min="0" data-tb="${at}.steps.${k}.points" data-tb-num="1" value="${esc(st.points)}" aria-label="ניקוד">`).join("</div>") + ((sec.steps || []).length ? "</div>" : "");
  const errs = (sec.errors || []).map((er, k) => `<div class="tb-err">${tbText(`${at}.errors.${k}.desc`, er.desc, "ההורדה")}
      <select class="tb-in" data-tb="${at}.errors.${k}.type" aria-label="סוג">${NM.ERROR_TYPES.map((t) => `<option ${t === er.type ? "selected" : ""}>${esc(t)}</option>`).join("")}</select>
      <input class="tb-in tb-pts" data-tb="${at}.errors.${k}.regular" data-tb-regular="${at}" value="${esc(er.regular)}" aria-label="רגיל" title="רגיל">
      <span class="tb-strict" title="מחמיר: רגיל + 1, לא יותר מהסעיף">מחמיר <b id="tb-e-${i}-${j}-${k}" class="num">${esc(er.strict)}</b></span></div>`).join("");
  return `<div class="tb-sec">
      <div class="tb-sec-head"><b>סעיף ${esc(sec.letter)}</b>${Number(sec.count) > 1 ? ` <small>(כל אחד, ${esc(sec.count)} סעיפים)</small>` : ""}
        <span class="num tb-sec-pts"><span id="tb-s-${i}-${j}">${esc(sec.points)}</span> נק׳</span>${sec.title ? `<span class="tb-title" dir="auto">${pretty(sec.title)}</span>` : ""}</div>
      <div class="tb-cols"><div><h5>מה בודקים</h5>${steps || `<p class="hint">אין שלבים</p>`}</div>
        <div><h5>ההורדות העיקריות</h5>${errs || `<p class="hint">אין הורדות</p>`}</div></div>
      <div class="tb-note">הערה לסעיף${tbText(`${at}.note`, sec.note || "", "הערה לסעיף", true)}</div></div>`;
}
export function tbTableHTML(T) {
  const rows = NM.tableTotals(T.edit, T.data.points, T.data.matches);
  return T.edit.questions.map((q, i) => `<div class="tb-q"><div class="tb-q-head"><h4>${esc(rows[i].label)}</h4>
      <span id="tb-q-${i}" class="num ${rows[i].ok ? "" : "warn-text"}">${esc(rows[i].total)} נק׳${rows[i].expected != null && !rows[i].ok ? ` (היום ${esc(rows[i].expected)})` : ""}</span></div>
      ${(q.sections || []).map((sec, j) => tbSectionHTML(q, i, sec, j)).join("")}</div>`).join("");
}
export const impDirty = () => !!(S.rb.tb && S.rb.tb.data && S.rb.tb.data.kind === "imported" && S.rb.imp && S.rb.imp.aid === S.rb.aid && S.rb.imp.md != null && S.rb.imp.md !== S.rb.tb.data.markdown);
export function rbApproveFoot(r, T) {
  const gates = NM.approveGates({ ...r, table: T && T.data });
  const blocked = gates.some((g) => g.blocking) || tbDirty() || !!S.rb.busy;
  const dirty = tbDirty() ? [{ text: "יש שינויים שלא נשמרו: שומרים לפני האישור", blocking: true }] : [];
  return `<div class="tb-gates">${[...dirty, ...gates].map((g) => `<p class="${g.blocking ? "warn-text" : "hint"}" style="margin:4px 0">${g.blocking ? ICON.warn : ICON.check} ${esc(g.text)}</p>`).join("")}</div>
    ${rbJobError(r)}
    <p class="hint" style="margin:6px 0">${esc(NM.publishNote(r.skill))}</p>
    <div class="rb-foot"><button class="btn ghost small" data-act="rb-discard" ${S.rb.busy ? "disabled" : ""}>זריקת הטיוטה</button>
      <button class="btn ghost" data-act="rb-step" data-step="samples" ${S.rb.busy ? "disabled" : ""}>← ל-5 עבודות לדוגמה</button>
      <button class="btn primary" data-act="rb-approve" ${blocked ? "disabled" : ""}>אישור המחוון ובניית סקיל הבדיקה</button></div>`;
}
const tbSave = () => rbDo("save", async (A) => {
  const T = S.rb.tb;
  try {
    const got = await NA.saveTable(A, T.edit);
    toast(got.rendered ? "הטבלה נשמרה וה-PDF נבנה." : "הטבלה נשמרה, אבל ה-PDF לא נבנה.", got.rendered ? undefined : ICON.warn);
    await tbLoad(A);
    S.rb.tb.msg = { error: got.rendered ? "" : got.error, warnings: got.warnings || [] };
  } catch (e) {
    T.msg = { error: NA.describeError(e), warnings: [] };
  }
});
const tbRender = () => rbDo("render", async (A) => {
  const got = await NA.renderTable(A);
  await tbLoad(A);
  S.rb.tb.msg = { error: got.rendered ? "" : got.error, warnings: [] };
  toast(got.rendered ? "ה-PDF נבנה." : "ה-PDF לא נבנה.", got.rendered ? undefined : ICON.warn);
});

// a number or a regular deduction left, or a select picked: the totals follow
function tbLeft(t) {
  const { tb, tbNum, tbRegular } = t.dataset;
  if (tbNum) tbSet(tb, Math.max(0, Math.floor(Number(t.value) || 0)));
  else if (tbRegular !== undefined) {
    const P = tbPath(tbRegular), sec = tbGet(S.rb.tb.edit, P), i = Number(tb.split(".").slice(-2)[0]);
    sec.errors[i] = NM.setRegular(sec.errors[i], t.value, tbGet(NM.withPoints(S.rb.tb.edit), P).points);
  } else tbSet(tb, t.value);
  tbSync();
}
const editable = (t) => t.dataset.tb !== undefined && !!(S.rb.tb && S.rb.tb.edit);

export const hooks = {
  rubricRead(A, phase) {
    if (route() === "rubric" && phase === "approve" && S.rb.data.draft && (!S.rb.tb || S.rb.tb.aid !== A.id)) tbLoad(A);
  },
  holds: (to, picked) => (picked || to !== "rubric" ? rbUnsaved() : ""),
  unsaved: () => rbUnsaved(),
  reopen(path) {
    const text = document.querySelector(`[data-tb-show="${CSS.escape(path)}"]`);
    if (text) tbOpen(text);
  },
  click(t) {
    const cell = t.closest("[data-tb-show]");
    if (!cell) return false;
    tbOpen(cell);
    return true;
  },
  leftField(t) { if (t.dataset && t.dataset.tbText !== undefined) tbClose(t); },
  key(e) {
    const d = (e.target && e.target.dataset) || {};
    if (d.tbShow !== undefined && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); tbOpen(e.target); return true; }
    if (d.tbText !== undefined && ((e.key === "Enter" && !d.lines) || e.key === "Escape")) { e.preventDefault(); e.target.blur(); return true; }   // one line in the rubric: Enter ends it
    return false;
  },
  change(t) {
    if (!editable(t)) return false;
    tbLeft(t);
    return true;
  },
  input(t) {
    if (!editable(t) || t.dataset.tbNum || t.dataset.tbRegular !== undefined) return false;   // a number counts when its field is left
    tbSet(t.dataset.tb, t.value);
    tbMark();
    return true;
  },
  acts: {
    "tb-save": () => { tbSave(); },
    "tb-revert": () => tbRevert(),
    "tb-render": () => { tbRender(); },
  },
};
