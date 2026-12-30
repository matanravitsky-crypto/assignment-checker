// Changing the notes of a work: a click opens a note, its text and points change here, and "שמור" saves all that changed.
import * as NM from "../../model/index.js";
import { $, esc, num, pretty } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { render } from "../../core/router.js";
import { asg, S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { rmQueueAdd } from "../../parts/remark-queue.js";
import { canPoints } from "../../parts/works.js";
import { curSub, fbOf, pending, releaseBase, touchBase } from "./draft.js";
import { saveWork } from "./save.js";

// everything that waits on this work as one draft for NM.reviewBody (and the feedback written so far); `open`: the open note as it is
const draftOf = (A, s, open = S.work.edit) => {
  const list = NM.pendingEdits(S.work.kept, open);
  return NM.draftFrom(A, open && open.remove && !list.includes(open) ? [...list, open] : list, fbOf(A, s));
};
// the question a note is on, and its points: an edit of a note on no question changes its text only
const questionOfEdit = (A, s, e) => (e.add ? e.qi : NM.questionOf(A, ((s.marks || [])[e.i] || {}).part));

// ready-made comments for the note being added (NM.readyComments): a click fills the text and, where points may be set, the deduction
const CHIP_SRC = { rubric: "מהמכוון", common: "נפוצה בהגשה", claude: "של Claude" };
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

// "the note is not good, and why": the system learns it, for the whole course (a proposal for a rule) or for this assignment's rubric
const TEACH = { course: ["לכל הקורס", "הצעה לכלל. אחרי אישור בהגדרות הקורס, כל בדיקה חדשה פועלת לפיו."], rubric: ["רק במטלה הזו", "הערה על המכוון של המטלה, לוועדה במסך המכוון."] };
const teachTo = (e) => (e.rm && TEACH[e.rm.to] ? e.rm.to : "course");
function teachHTML(e, busy) {
  const on = !!(e.rm && e.rm.on), to = teachTo(e), dis = busy ? "disabled" : "";
  return `<label class="ne-rm"><input type="checkbox" id="ne-rm" ${on ? "checked" : ""} ${dis}> ${e.add ? "ללמד את המערכת" : "ההערה לא טובה? ללמד את המערכת"}</label>
    ${on ? `<textarea id="ne-rm-text" rows="2" dir="auto" maxlength="${NM.REMARK_MAX}" placeholder="${e.add ? "מתי צריך לכתוב הערה כזו" : "למה היא לא טובה, ומה נכון לעשות"}" aria-label="הסבר למערכת" ${dis}>${esc(e.rm.text)}</textarea>
      <div class="seg" role="group" aria-label="איפה זה נכון">${Object.entries(TEACH).map(([k, [name, say]]) =>
        `<button type="button" data-act="teach-to" data-to="${k}" aria-pressed="${k === to}" title="${esc(say)}" ${dis}>${name}</button>`).join("")}</div>
      <p class="hint" style="margin:4px 0 8px">${TEACH[to][1]}</p>` : ""}`;
}
// what goes to the team with these notes; "" for a text that cannot go, and then the note opens on it
function teaching(A, s, list) {
  const out = [];
  for (const x of list.filter((k) => k.rm && k.rm.on)) {
    const why = NM.remarkCheck(x.rm.text);
    if (why) { openEdit(x.key); toast(why, ICON.warn); $("#ne-rm-text")?.focus(); return null; }
    const d = { text: x.rm.text, number: s.id, q: (A.rubric || [])[questionOfEdit(A, s, x)]?.label };
    out.push(teachTo(x) === "rubric" ? NM.remarkBody(A, d, "review") : NM.teachBody(A, { ...d, note: x.add ? x.text : x.was.text, missed: !!x.add }));
  }
  return out;
}

export function noteEditHTML(A, s, x) {
  const e = S.work.edit, rubric = A.rubric || [], busy = S.work.busy, qi = questionOfEdit(A, s, e), q = rubric[qi];
  const more = NM.pendingEdits(S.work.kept, null).filter((k) => k.key !== e.key).length;
  const all = more + (NM.editChanged(e) ? 1 : 0);
  let after = "";
  const bare = NM.noGrade(A);
  if (q && bare) {
    const pts = NM.pointsAfterEdits(A, s, NM.draftEdits(s, draftOf(A, s)));
    after = `אחרי השמירה, ${esc(q.label)}: <b>${NM.LEVELS[NM.levelOf(pts[qi], q.points)][1]}</b>`;
  } else if (q) {
    const pts = NM.pointsAfterEdits(A, s, NM.draftEdits(s, draftOf(A, s))), was = Number((s.q || [])[qi]) || 0;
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
      : bare && !q ? `<p class="ne-after">${e.add ? "קודם בוחרים סעיף." : `הסעיף של ההערה (${esc(x.m.part || "—")}) לא נמצא במכוון, ולכן כאן משנים רק את הטקסט.`}</p>`
      : bare ? `<p class="ne-after">את מצב הסעיף משנים אחרי עדכון של המערכת במחשב הזה; כאן אפשר לשנות את הטקסט או למחוק את ההערה.</p>`
      : q && !canPoints() ? `<p class="ne-after"><b class="num">${num(e.deduct)}</b> מתוך ${num(q.points)}. נקודות של הערה משנים אחרי עדכון של המערכת במחשב הזה; כאן אפשר לשנות את הטקסט או למחוק את ההערה.</p>`
      : q ? `<div class="pts-row"><span class="stepper"><button type="button" id="ne-minus" data-act="pts" data-d="-0.5" aria-label="פחות" ${busy || e.deduct <= 0 ? "disabled" : ""}>−</button><span id="ne-pts" class="num">${num(e.deduct)}</span><button type="button" id="ne-plus" data-act="pts" data-d="0.5" aria-label="יותר" ${busy || e.deduct >= Number(q.points) ? "disabled" : ""}>+</button></span>
      <small>מתוך ${num(q.points)} בסעיף. 0 = הערה בלי הורדה</small></div>`
      : e.add ? `<p class="ne-after">קודם בוחרים סעיף, ואז נקודות.</p>`
      : `<p class="ne-after">הסעיף של ההערה (${esc(x.m.part || "—")}) לא נמצא במכוון, ולכן כאן משנים רק את הטקסט.</p>`}
    ${after ? `<p class="ne-after ne-sum">${after}</p>` : ""}
    ${teachHTML(e, busy)}
    <div class="row"><button class="btn primary small" data-act="note-save" ${busy ? "disabled" : ""}>${busy ? ICON.spin : ICON.check}${busy ? "שומר…" : more ? `שמור הכול${all > 1 ? ` (${all})` : ""}` : "שמור"}</button>
      <button class="btn ghost small" data-act="note-cancel" ${busy ? "disabled" : ""}>ביטול</button>
      ${e.add ? "" : `<button class="btn ghost small del" data-act="note-del" ${busy ? "disabled" : ""}>${ICON.trash}מחק הערה</button>`}</div>
  </div>`;
}

// The open note is put aside: kept when it changed (its card says "לא נשמר"), closed when nothing in it would be lost
function park() {
  const W = S.work;
  W.kept = NM.parkEdit(W.kept, W.edit);
  W.edit = null;
}
// a click on a note, or on its box: it opens to be changed. Returns false when nothing may be changed now
export function openEdit(key) {
  const W = S.work, s = curSub(), kept = W && W.kept[key];
  if (!W || W.busy || W.placing || !s) return false;
  if (W.edit && W.edit.key === key) return true;
  const e = kept || (/^m\d+$/.test(key) ? NM.newEdit(s, Number(key.slice(1))) : null);
  if (!e) return false;
  touchBase();
  park();
  delete W.kept[key];
  W.edit = e; W.sel = key;
  render();
  $("#ne-text")?.focus({ preventScroll: true });
  return true;
}
// closed with nothing saved: what was changed in this note is dropped, the other notes stay as they are
function dropEdit(key) {
  const W = S.work;
  if (!W || W.busy) return;
  if (W.edit && W.edit.key === key) W.edit = null;
  delete W.kept[key];
  W.sel = null;
  releaseBase();
  render();
}
function dropAll() {
  const W = S.work;
  if (!W || W.busy) return;
  W.edit = null; W.kept = {}; W.sel = null;
  releaseBase();
  render();
}
// "הערה משלי": the click's place in thousandths of the page; the question of the nearest note on that page, if any
export function placeNote(paper, ev) {
  const W = S.work, A = asg(W.aid), s = curSub(), at = NM.pointAt(paper.getBoundingClientRect(), ev.clientX, ev.clientY);
  if (!s || !at || !canPoints()) return;
  const x = Math.min(1000, at.x / (Number(paper.dataset.share) || 1)), { y } = at, page = Number(paper.dataset.paper);   // the student's page, without its margin
  const mid = (m) => (Number(m.y0) + Number(m.y1)) / 2;
  const near = (s.marks || []).filter((m) => Number(m.page) === page).sort((a, b) => Math.abs(mid(a) - y) - Math.abs(mid(b) - y))[0];
  park();
  const key = NM.newKey(W.kept, null);
  W.edit = { key, add: { page, ...NM.newBox(x, y) }, text: "", qi: near ? NM.questionOf(A, near.part) : -1, deduct: 0 };
  W.placing = false; W.sel = key;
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
const WHY_NOT = { "empty-add": "כתבו מה ההערה אומרת.", empty: "הטקסט ריק. כדי להוריד את ההערה לוחצים \"מחק הערה\".", question: "בחרו לאיזה סעיף ההערה שייכת." };
// "שמור": the open note, and with it every note that was changed and waits (a save reads the work again: one save for all)
function saveNote() {
  const W = S.work, A = W && asg(W.aid), s = curSub(), e = W && W.edit;
  if (!W || W.busy || !s) return;
  const list = pending(), bad = NM.badEdit(A, e && e.add && !list.includes(e) ? [...list, e] : list);
  if (bad) {
    openEdit(bad.key);
    toast(WHY_NOT[bad.why], ICON.warn);
    $(bad.why === "question" ? "#ne-q" : "#ne-text")?.focus();
    return;
  }
  if (!list.length) { W.edit = null; W.sel = null; releaseBase(); render(); if (e) toast("לא השתנה כלום, ולכן אין מה לשמור."); return; }
  const remarks = teaching(A, s, list);                // what was explained goes to the team once the notes are saved
  if (!remarks) return;
  const d = draftOf(A, s);
  if (!NM.isChanged(s, d)) {                           // only a remark was written: it goes to the team, and the work stays as it is
    remarks.forEach((x) => rmQueueAdd(x));
    dropAll();
    return;
  }
  saveWork(d, savedLine(A, s, list), remarks);
}
function savedLine(A, s, list) {
  if (list.length > 1) return `${list.length} הערות עודכנו.`;
  const e = list[0], was = e.add ? 0 : Number(e.was.deduct) || 0, moved = NM.editMoved(e) && NM.noteText(e.text) === NM.noteText(e.was.text) && was === e.deduct;
  return moved ? "המקום החדש נשמר." : e.add ? "ההערה שלך נוספה לעבודה." : !NM.noGrade(A) && was !== e.deduct ? `ההורדה שונתה מ-${num(was)} ל-${num(e.deduct)}.` : "ההערה עודכנה.";
}
function deleteNote() {
  const W = S.work, A = W && asg(W.aid), s = curSub(), e = W && W.edit;
  if (!e || e.add || W.busy || !s) return;
  const list = NM.pendingEdits(W.kept, null), bad = NM.badEdit(A, list);
  if (bad) { openEdit(bad.key); toast(WHY_NOT[bad.why], ICON.warn); return; }
  const remarks = teaching(A, s, String((e.rm || {}).text || "").trim() ? [...list, e] : list);   // a deleted note teaches too
  if (!remarks) return;
  const ded = Number(s.marks[e.i].deduct) || 0;
  saveWork(draftOf(A, s, { ...e, remove: true }), `ההערה נמחקה${ded && !NM.noGrade(A) ? `, ו${ded === 1 ? "הנקודה חזרה" : ded === 0.5 ? "חצי הנקודה חזר" : `-${num(ded)} הנקודות חזרו`} לסעיף` : ""}.`
    + (list.length ? ` נשמרו גם ${list.length === 1 ? "ההערה ששינית" : `${list.length} ההערות ששינית`}.` : ""), remarks);
}

function placing(on) {
  const W = S.work;
  W.placing = on;
  if (on) touchBase(); else releaseBase();
  render();
}

export const hooks = {
  cancel() {                                                // Escape: no note is placed, and the open note closes (kept when it changed)
    const W = S.work;
    if (!W || W.busy || !(W.placing || W.edit)) return false;
    if (W.placing) placing(false); else { park(); releaseBase(); render(); }
    return true;
  },
  change(t) {
    const e = S.work && S.work.edit;
    if (!e) return false;
    if (t.id === "ne-rm") {                                 // "ללמד את המערכת"
      e.rm = { ...e.rm, on: t.checked, text: (e.rm || {}).text || "" };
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
    if (!e || !["ne-text", "ne-rm-text"].includes(t.id)) return false;
    const was = NM.editChanged(e);
    if (t.id === "ne-text") e.text = t.value; else if (e.rm) e.rm.text = t.value;
    if (NM.editChanged(e) !== was) render();                // it begins (or stops) waiting to be saved: the page says so
    return true;
  },
  acts: {
    place() { const W = S.work; if (W && !W.busy) { park(); placing(!W.placing); } },
    "note-edit": (btn) => openEdit(btn.dataset.key),
    pts: (btn) => stepPoints(Number(btn.dataset.d), btn.dataset.level),
    chip: (btn) => pickChip(Number(btn.dataset.i)),
    "teach-to"(btn) { const e = S.work && S.work.edit; if (e && e.rm && !S.work.busy) { e.rm.to = btn.dataset.to; render(); } },
    "note-save": () => saveNote(),
    "note-cancel": () => dropEdit(S.work && S.work.edit && S.work.edit.key),
    "note-drop": (btn) => dropEdit(btn.dataset.key),
    "notes-drop": () => dropAll(),
    "note-del": () => deleteNote(),
  },
};
