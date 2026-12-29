// Changing a work: a note's text and points, a note of my own, the feedback, and what was handed in.
import * as NM from "../../model/index.js";
import { $, esc, num, pretty } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { render } from "../../core/router.js";
import { asg, S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { canPoints, workKey } from "../../parts/works.js";
import { curSub, fbOf, releaseBase, touchBase } from "./draft.js";
import { saveWork } from "./save.js";

// the change of the open edit as a draft for NM.reviewBody (and the feedback written so far)
function draftOf(A, s, e) {
  const rubric = A.rubric || [];
  const base = e.add ? { edits: {}, adds: [{ ...e.add, text: e.text, part: rubric[e.qi] ? rubric[e.qi].label : "", deduct: e.deduct }] }
    : { edits: { [e.i]: e.remove ? { remove: true } : { text: e.text, deduct: e.deduct } }, adds: [] };
  return { ...base, feedback: fbOf(A, s) };
}
// the question a note is on, and its points: an edit of a note on no question changes its text only
const questionOfEdit = (A, s, e) => (e.add ? e.qi : NM.questionOf(A, ((s.marks || [])[e.i] || {}).part));

// ready-made comments for the note being added (NM.readyComments): a click fills the text and, where points may be set, the deduction
const CHIP_SRC = { rubric: "מהמחוון", common: "נפוצה בהגשה", claude: "של Claude" };
function chipsHTML(A, s, qi, busy) {
  const list = NM.readyComments(A, qi, s);
  if (!list.length) return "";
  return `<div class="chips-box"><label>הערות מוכנות</label><div class="chips" role="group" aria-label="הערות מוכנות לסעיף">${list.map((c, i) =>
    `<button type="button" class="chip ${c.src}" data-act="chip" data-i="${i}" ${busy ? "disabled" : ""} title="${esc(CHIP_SRC[c.src])}${c.n ? `, ${c.n} עבודות` : ""}">${pretty(c.text)}${Number(c.pts) && !NM.noGrade(A) ? ` <b class="num">−${num(c.pts)}</b>` : ""}${c.n ? ` <small class="num">×${c.n}</small>` : ""}</button>`).join("")}</div></div>`;
}
function pickChip(i) {
  const W = S.work, A = W && asg(W.aid), s = curSub(), e = W && W.edit;
  if (!e || !e.add || W.busy || !s) return;
  const q = (A.rubric || [])[e.qi], c = q && NM.readyComments(A, e.qi, s)[i];
  if (!c) return;
  e.text = window.PlainMath ? window.PlainMath.plain(NM.mathReady(c.text)) : c.text;  // the student reads A=B, not $A=B$
  if (c.pts != null && canPoints()) e.deduct = Math.min(Number(c.pts) || 0, Number(q.points));
  render();
  $("#ne-text")?.focus();
}

export function noteEditHTML(A, s, x) {
  const e = S.work.edit, rubric = A.rubric || [], busy = S.work.busy, qi = questionOfEdit(A, s, e), q = rubric[qi];
  let after = "";
  const bare = NM.noGrade(A);
  if (q && bare) {
    const pts = NM.pointsAfterEdits(A, s, NM.draftEdits(s, draftOf(A, s, e)));
    after = `אחרי השמירה, ${esc(q.label)}: <b>${NM.LEVELS[NM.levelOf(pts[qi], q.points)][1]}</b>`;
  } else if (q) {
    const pts = NM.pointsAfterEdits(A, s, NM.draftEdits(s, draftOf(A, s, e))), was = Number((s.q || [])[qi]) || 0;
    const grade = NM.gradeFor(A, pts);
    after = pts[qi] !== was || (s.score != null && grade !== Number(s.score))
      ? `אחרי השמירה: ${esc(q.label)} <b class="num">${num(was)} ← ${num(pts[qi])}</b> מתוך ${num(q.points)} · הציון ${grade === Number(s.score) ? `נשאר <b class="num">${grade}</b>` : `<b class="num">${num(s.score)} ← ${grade}</b>`}`
      : "הציון לא משתנה.";
  }
  return `<div class="note-edit">
    <label for="ne-text">טקסט ההערה (כך יופיע על העבודה)</label>
    <textarea id="ne-text" rows="3" placeholder="מה הסטודנט צריך לדעת" ${busy ? "disabled" : ""}>${esc(e.text)}</textarea>
    ${e.add ? `<label for="ne-q">סעיף</label><select id="ne-q" ${busy ? "disabled" : ""}>${qi < 0 ? `<option value="-1" selected>בחרו סעיף</option>` : ""}${rubric.map((r, i) => `<option value="${i}" ${i === qi ? "selected" : ""}>${esc(r.label)}</option>`).join("")}</select>` : ""}
    ${e.add && q ? chipsHTML(A, s, qi, busy) : ""}
    <label>${bare ? "מה ההערה אומרת על הסעיף" : "נקודות שירדו בגלל ההערה"}</label>
    ${bare && q && canPoints() ? `<div class="rv-levels" role="group" aria-label="מה ההערה אומרת על הסעיף">${Object.entries(NM.NOTE_LEVELS).map(([k, name]) =>
        `<button type="button" class="lv ${k}" data-act="pts" data-level="${k}" aria-pressed="${NM.noteLevel(e.deduct, q.points) === k}" ${busy ? "disabled" : ""}>${name}</button>`).join("")}</div>`
      : bare && !q ? `<p class="ne-after">${e.add ? "קודם בוחרים סעיף." : `הסעיף של ההערה (${esc(x.m.part || "—")}) לא נמצא במחוון, ולכן כאן משנים רק את הטקסט.`}</p>`
      : bare ? `<p class="ne-after">את מצב הסעיף משנים אחרי עדכון של המערכת במחשב הזה; כאן אפשר לשנות את הטקסט או למחוק את ההערה.</p>`
      : q && !canPoints() ? `<p class="ne-after"><b class="num">${num(e.deduct)}</b> מתוך ${num(q.points)}. נקודות של הערה משנים אחרי עדכון של המערכת במחשב הזה; כאן אפשר לשנות את הטקסט או למחוק את ההערה.</p>`
      : q ? `<div class="pts-row"><span class="stepper"><button type="button" id="ne-minus" data-act="pts" data-d="-0.5" aria-label="פחות" ${busy || e.deduct <= 0 ? "disabled" : ""}>−</button><span id="ne-pts" class="num">${num(e.deduct)}</span><button type="button" id="ne-plus" data-act="pts" data-d="0.5" aria-label="יותר" ${busy || e.deduct >= Number(q.points) ? "disabled" : ""}>+</button></span>
      <small>מתוך ${num(q.points)} בסעיף. 0 = הערה בלי הורדה</small></div>`
      : e.add ? `<p class="ne-after">קודם בוחרים סעיף, ואז נקודות.</p>`
      : `<p class="ne-after">הסעיף של ההערה (${esc(x.m.part || "—")}) לא נמצא במחוון, ולכן כאן משנים רק את הטקסט.</p>`}
    ${after ? `<p class="ne-after ne-sum">${after}</p>` : ""}
    <label class="ne-rm"><input type="checkbox" id="ne-rm" ${e.rm && e.rm.on ? "checked" : ""} ${busy ? "disabled" : ""}> זו הערה למחוון</label>
    ${e.rm && e.rm.on ? `<textarea id="ne-rm-text" rows="2" dir="auto" maxlength="${NM.REMARK_MAX}" placeholder="מה במחוון צריך להשתנות, ולמה" aria-label="הערה למחוון" ${busy ? "disabled" : ""}>${esc(e.rm.text)}</textarea>
      <p class="hint" style="margin:2px 0 8px">אחרי השמירה היא נשלחת לצוות כהערה על המחוון, עם מספר העבודה והשאלה. ועדה בוחנת אותה במסך המחוון.</p>` : ""}
    <div class="row"><button class="btn primary small" data-act="note-save" ${busy ? "disabled" : ""}>${busy ? ICON.spin : ICON.check}${busy ? "שומר…" : "שמור"}</button>
      <button class="btn ghost small" data-act="note-cancel" ${busy ? "disabled" : ""}>ביטול</button>
      ${e.add ? "" : `<button class="btn ghost small del" data-act="note-del" ${busy ? "disabled" : ""}>${ICON.trash}מחק הערה</button>`}</div>
  </div>`;
}

function openEdit(key) {
  const W = S.work, s = curSub(), i = Number(String(key).slice(1)), m = s && (s.marks || [])[i];
  if (!W || W.busy || W.edit || !m) return;
  touchBase();
  W.edit = { key, i, text: String(m.text ?? ""), deduct: Number(m.deduct) || 0 };
  W.sel = key; W.placing = false;
  render();
  $("#ne-text")?.focus();
}
// "הערה משלי": the click's place in thousandths of the page; the question of the nearest note on that page, if any
export function placeNote(paper, ev) {
  const W = S.work, A = asg(W.aid), s = curSub(), at = NM.pointAt(paper.getBoundingClientRect(), ev.clientX, ev.clientY);
  if (!s || !at || !canPoints()) return;
  const { x, y } = at, page = Number(paper.dataset.paper);
  const mid = (m) => (Number(m.y0) + Number(m.y1)) / 2;
  const near = (s.marks || []).filter((m) => Number(m.page) === page).sort((a, b) => Math.abs(mid(a) - y) - Math.abs(mid(b) - y))[0];
  W.edit = { key: "new", add: { page, ...NM.newBox(x, y) }, text: "", qi: near ? NM.questionOf(A, near.part) : -1, deduct: 0 };
  W.placing = false; W.sel = "new";
  render();
  $("#ne-text")?.focus();
}
function stepPoints(by, level) {
  const W = S.work, A = W && asg(W.aid), s = curSub(), e = W && W.edit;
  if (!e || W.busy || !s || !canPoints()) return;
  const q = (A.rubric || [])[questionOfEdit(A, s, e)];
  if (!q) return;
  e.deduct = level ? Number(q.points) - NM.levelPoints(level, q.points, Number(q.points) - e.deduct) : NM.stepDeduct(e.deduct, by, q.points);
  render();
}
function saveNote() {
  const W = S.work, A = W && asg(W.aid), s = curSub(), e = W && W.edit;
  if (!e || W.busy || !s) return;
  if (!String(e.text || "").trim()) {
    toast(e.add ? "כתבו מה ההערה אומרת." : "הטקסט ריק. כדי להוריד את ההערה לוחצים \"מחק הערה\".", ICON.warn);
    $("#ne-text")?.focus();
    return;
  }
  if (e.add && !(A.rubric || [])[e.qi]) { toast("בחרו לאיזה סעיף ההערה שייכת.", ICON.warn); $("#ne-q")?.focus(); return; }
  const d = draftOf(A, s, e);
  if (!NM.isChanged(s, d)) { W.edit = null; W.sel = null; releaseBase(); render(); toast("לא השתנה כלום, ולכן אין מה לשמור."); return; }
  const m = e.add ? null : s.marks[e.i];
  let remark = null;                                   // "זו הערה למחוון": the reason goes to the team once the edit is saved
  if (e.rm && e.rm.on) {
    const why = NM.remarkCheck(e.rm.text);
    if (why) { toast(why, ICON.warn); $("#ne-rm-text")?.focus(); return; }
    remark = NM.remarkBody(A, { text: e.rm.text, number: s.id, q: (A.rubric || [])[questionOfEdit(A, s, e)]?.label }, "review");
  }
  saveWork(d, e.add ? "ההערה שלך נוספה לעבודה." : !NM.noGrade(A) && (Number(m.deduct) || 0) !== e.deduct
    ? `ההורדה שונתה מ-${num(Number(m.deduct) || 0)} ל-${num(e.deduct)}.` : "ההערה עודכנה.", remark);
}
function deleteNote() {
  const W = S.work, A = W && asg(W.aid), s = curSub(), e = W && W.edit;
  if (!e || e.add || W.busy || !s) return;
  const ded = Number(s.marks[e.i].deduct) || 0;
  saveWork(draftOf(A, s, { ...e, remove: true }), `ההערה נמחקה${ded && !NM.noGrade(A) ? `, ו${ded === 1 ? "הנקודה חזרה" : ded === 0.5 ? "חצי הנקודה חזר" : `-${num(ded)} הנקודות חזרו`} לסעיף` : ""}.`);
}
function saveHanded() {
  const W = S.work, A = W && asg(W.aid), s = curSub(), hd = W && s && S.hd[workKey(W.aid, W.id)];
  if (!hd || W.busy || W.edit || W.placing) return;
  touchBase();
  saveWork({ edits: {}, adds: [], feedback: fbOf(A, s), handed: hd.handed, handedChanged: true }, "מה שהוגש נשמר.");
}
function saveFeedback() {
  const W = S.work, A = W && asg(W.aid), s = curSub();
  if (!W || W.busy || W.edit || !s) return;
  touchBase();
  saveWork({ edits: {}, adds: [], feedback: fbOf(A, s) }, "המשוב נשמר.");
}

// "מה הוגש" (rv-handed): which questions were handed in, on a graded work whose Moodle grade is by submission
function handedClick(which) {
  const W = S.work, A = W && asg(W.aid), s = W && curSub(), key = A && s && workKey(A.id, s.id);
  if (!key || W.busy || W.edit || W.placing || S.retry[key]) return;
  touchBase();
  S.hd[key] = NM.reviewHanded(A, s, S.hd[key] || {}, which);
  render();
}
// what was typed for this work and not saved yet (feedback, what was handed in) is dropped
function dropTyped(kept) {
  const W = S.work;
  if (!W || W.busy) return;
  delete kept[workKey(W.aid, W.id)];
  releaseBase();
  render();
}
// the feedback is kept per work until it is saved; the bar "שמור משוב" shows once it differs
function feedbackTyped(text) {
  const A = asg(S.work.aid), s = curSub();
  if (!A || !s) return;
  const key = workKey(A.id, s.id), saved = s.feedback ?? "", differed = fbOf(A, s) !== saved;
  if (text === saved) delete S.fb[key]; else { touchBase(); S.fb[key] = text; }
  if ((fbOf(A, s) !== saved) !== differed) { releaseBase(); render(); }
}
function placing(on) {
  const W = S.work;
  W.placing = on;
  if (on) touchBase(); else releaseBase();
  render();
}

export const hooks = {
  cancel() {                                                // Escape while a note is being placed
    if (!S.work || !S.work.placing) return false;
    placing(false);
    return true;
  },
  change(t) {
    const e = S.work && S.work.edit;
    if (!e) return false;
    if (t.id === "ne-rm") {                                 // "זו הערה למחוון"
      e.rm = { on: t.checked, text: (e.rm || {}).text || "" };
      render();
      if (t.checked) $("#ne-rm-text")?.focus();
      return true;
    }
    if (t.id === "ne-q") {                                  // the question the note is on: its points are the most that can come off
      const q = (asg(S.work.aid).rubric || [])[Number(t.value)];
      e.qi = q ? Number(t.value) : -1;
      if (q) e.deduct = Math.min(e.deduct, Number(q.points));
      render();
      return true;
    }
    return false;
  },
  input(t) {
    const W = S.work, e = W && W.edit;
    if (t.id === "ne-text" && e) { e.text = t.value; return true; }
    if (t.id === "ne-rm-text" && e && e.rm) { e.rm.text = t.value; return true; }
    if (t.id === "wk-fb" && W) { feedbackTyped(t.value); return true; }
    return false;
  },
  acts: {
    place() { const W = S.work; if (W && !W.busy && !W.edit) placing(!W.placing); },
    "note-edit": (btn) => openEdit(btn.dataset.key),
    pts: (btn) => stepPoints(Number(btn.dataset.d), btn.dataset.level),
    chip: (btn) => pickChip(Number(btn.dataset.i)),
    "note-save": () => saveNote(),
    "note-cancel"() { const W = S.work; if (W && !W.busy) { W.edit = null; W.sel = null; releaseBase(); render(); } },
    "note-del": () => deleteNote(),
    "rv-handed": (btn) => handedClick(btn.dataset.which),
    "rv-handed-save": () => saveHanded(),
    "rv-handed-undo": () => dropTyped(S.hd),
    "fb-save": () => saveFeedback(),
    "fb-undo": () => dropTyped(S.fb),
  },
};
