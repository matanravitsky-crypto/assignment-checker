// The notes of the open work: their cards and boxes, on the original pages with the notes beside them.
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { esc, noteHTML, num, plural } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { mayNot } from "../../core/session.js";
import { S } from "../../core/state.js";
import { boxStyle, pagesQ, workKey } from "../../parts/works.js";
import { pending } from "./draft.js";
import { noteEditHTML } from "./note.js";

// the notes may be changed now: the work has points, was saved whole, and this person may review
export const canChange = (A, s) => !!s && !S.work.busy && !S.retry[workKey(A.id, s.id)] && !NM.firstGrade(A, s)
  && !NM.saveBlock(A, s, s.q || []) && !mayNot("review");

// the notes of a work, numbered by page and then from the top: its marks ("m<i>"), each as it was changed here, and the
// notes of my own that wait to be saved ("new<k>")
export function notesOf(A, s) {
  const W = S.work, rubric = A.rubric || [], open = W.edit, editOf = (key) => (open && open.key === key ? open : W.kept[key]);
  const out = (s.marks || []).map((m, i) => {
    const e = editOf(`m${i}`);
    return { key: `m${i}`, i, e, was: m, m: e ? { ...m, ...e.box, text: e.text, deduct: e.deduct } : m, page: Number(m.page), mine: false, dirty: NM.editChanged(e) };
  });
  for (const e of [...Object.values(W.kept), open]) {
    if (!e || !e.add) continue;
    const q = rubric[e.qi];
    out.push({ key: e.key, m: { ...e.add, text: e.text, deduct: e.deduct, part: q ? q.label : "" }, page: e.add.page, mine: true, dirty: NM.editChanged(e) });
  }
  out.sort((a, b) => (a.page || 0) - (b.page || 0) || (Number(a.m.y0) || 0) - (Number(b.m.y0) || 0));
  out.forEach((x, k) => { x.n = k + 1; });
  return out;
}
export const partName = (A, part) => { const i = NM.questionOf(A, part); return i >= 0 ? A.rubric[i].label : (part || "בלי סעיף"); };
export const editing = (key) => !!S.work.edit && S.work.edit.key === key;

function markHTML(x, can) {
  return `<div class="mk ${x.mine ? "mine" : ""} ${x.dirty ? "dirty" : ""} ${S.work.sel === x.key ? "sel" : ""} ${can ? "grip" : ""}" id="mk-${x.key}" data-mark="${x.key}" ${can ? `data-grip="box" tabindex="0" role="button" aria-label="המסגרת של הערה ${x.n}"` : ""} style="${boxStyle(x.m)}" title="${esc(NM.mathIsolated(x.m.text))}${can ? " · לחיצה פותחת לעריכה, גרירה מזיזה" : ""}"><b>${x.n}</b>${can ? `<i class="corner" data-corner></i>` : ""}</div>`;
}
function noteCard(A, s, x, can) {
  const ded = Number(x.m.deduct) || 0, open = editing(x.key), bare = NM.noGrade(A);
  return `<div class="note ${x.mine ? "mine" : ""} ${x.dirty ? "dirty" : ""} ${S.work.sel === x.key ? "sel" : ""} ${can && !open ? "opens" : ""}" data-note="${x.key}">
      <div class="note-top"><span class="note-n">${x.n}</span><span class="note-q">${esc(partName(A, x.m.part))}</span>${x.mine ? `<span class="note-who">שלך</span>` : ""}${x.dirty ? `<span class="note-wait">לא נשמרה</span>` : ""}
        ${bare ? "" : `<span class="note-ded ${ded ? "" : "zero"}">${ded ? `−${num(ded)}` : "בלי הורדה"}</span>`}
        ${open || !can ? "" : `<button type="button" class="plus" data-act="note-edit" data-key="${x.key}" title="עריכת ההערה" aria-label="עריכת הערה ${x.n}">${ICON.edit}</button>`}</div>
      ${open ? movedLine(x) + noteEditHTML(A, s, x) : `<p>${noteHTML(x.m.text) || `<span class="muted">(בלי טקסט)</span>`}</p>${x.dirty && can ? `<button type="button" class="link note-undo" data-act="note-drop" data-key="${x.key}">ביטול השינוי</button>` : ""}`}</div>`;
}
// what was moved in the open note, and how to take it back
export const movedLine = (x) => (NM.editMoved(x.e) ? `<p class="ne-after">${x.e.at && !x.e.at.length ? "אחרי השמירה המערכת תבחר להערה מקום." : "הוזזה. המקום החדש נשמר עם ההערה."} <button type="button" class="link" data-act="note-unmove">להחזיר למקום</button></p>`
  : x.m.at ? `<p class="ne-after">את ההערה הזו שמו כאן ביד. <button type="button" class="link" data-act="note-auto">שהמערכת תבחר לה מקום</button></p>` : "");
// what waits to be saved, at the foot of the window (so the page does not jump when it comes): one save for all of it
export function waitingBar(can) {
  const list = pending(), n = list.length;
  if (!n || (n === 1 && S.work.edit && editing(list[0].key))) return "";
  return `<div class="wk-wait" role="status"><span><b>${n === 1 ? "הערה אחת שונתה" : `${n} הערות שונו`}</b> ועוד לא ${n === 1 ? "נשמרה" : "נשמרו"}.</span>
    <button type="button" class="btn primary small" data-act="note-save" ${can ? "" : "disabled"}>${S.work.busy ? ICON.spin : ICON.check}שמור ${n === 1 ? "" : "הכול"}</button>
    <button type="button" class="btn ghost small" data-act="notes-drop" ${can ? "" : "disabled"}>ביטול ${n === 1 ? "השינוי" : "השינויים"}</button></div>`;
}

// the original pages, each with its notes beside it. pg: the pages of the work (pages.js)
export function besideHTML(A, s, pg, notes, can) {
  const W = S.work, onPage = (p) => notes.filter((x) => x.page === p), card = (x) => noteCard(A, s, x, can);
  if (pg === null) return `<div class="rv-page loading">${ICON.spin}טוען את העבודה…</div>`;
  if (pg.error) return `<div class="rv-page empty">העמודים לא נטענו: ${esc(pg.error)} <button class="btn secondary small" data-act="pages-retry">לנסות שוב</button></div>`;
  const pages = !pg.n ? `<div class="rv-page empty">אין בהגשה עמודים שאפשר להציג.</div>` : Array.from({ length: pg.n }, (_, k) => k + 1).map((p) => {
    const size = pg.sizes[p - 1];
    return `<div class="wk-page">
        <div class="paper real ${W.placing ? "placing" : ""}" data-paper="${p}" data-share="1">
          <img src="${esc(NA.pageUrl({ ...pagesQ(A, s.id), page: p, v: pg.v }))}" alt="עבודה ${esc(s.id)}, עמוד ${p}" ${p === 1 ? 'fetchpriority="high"' : 'loading="lazy"'} draggable="false"${size ? ` style="aspect-ratio:${size[0]} / ${size[1]}"` : ""}>
          ${onPage(p).map((x) => markHTML(x, can)).join("")}
        </div>
        <div class="notes">${pg.n > 1 ? `<div class="page-no">עמוד ${p} מתוך ${pg.n}</div>` : ""}${onPage(p).map(card).join("") || `<div class="notes-empty">אין הערות בעמוד ${p}</div>`}</div>
      </div>`;
  }).join("");
  // a mark on no page of the file (or a file that shows no pages): its note still shows, under the pages
  const stray = notes.filter((x) => !(x.page >= 1 && x.page <= pg.n));
  return pages + (stray.length ? `<div class="wk-page"><div class="notes-empty">${plural(stray.length, "הערה אחת שאין לה מקום", "הערות שאין להן מקום")} בעמודים שמוצגים</div><div class="notes">${stray.map(card).join("")}</div></div>` : "");
}
