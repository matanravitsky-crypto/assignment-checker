// The work as the student gets it: the pages of its marked PDF, and over them, unseen, the places of its boxes and notes. A
// click on one opens it there; dragging moves it (move.js). Nothing is drawn over the page but what was changed and waits.
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { esc, noteHTML, num } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { S } from "../../core/state.js";
import { boxStyle, pagesQ } from "../../parts/works.js";
import { noteEditHTML } from "./note.js";
import { editing, movedLine, partName } from "./notes.js";
import { markedFor } from "./pages.js";

// the marked pages when they are what is shown: null for the original with the notes beside it (asked for, or there is no
// marked file: a work not graded yet, or a system that does not know them yet)
export function shownMarked(A, s) {
  if (S.wkShow !== "student" || NM.firstGrade(A, s)) return null;
  const got = markedFor(A, s);
  return got.error || (got.info && !got.info.n) ? null : got;
}
// why the original is shown although "as the student gets it" is chosen
export function insteadLine(A, s) {
  if (S.wkShow !== "student" || NM.firstGrade(A, s)) return "";
  const got = markedFor(A, s);
  return `<p class="hint wk-instead">${got.error ? `את העבודה כמו שהסטודנט יקבל אותה אי אפשר להציג כאן: ${esc(got.error)}. ` : "לעבודה הזו עוד אין קובץ מסומן. "}בינתיים מוצגת העבודה המקורית, וההערות בצד.</p>`;
}
export const showSwitch = () => `<div class="seg" role="group" aria-label="איך להציג את העבודה">${[["student", "כמו שהסטודנט יקבל"], ["beside", "המקור, הערות בצד"]].map(([k, name]) =>
  `<button type="button" data-act="wk-show" data-show="${k}" aria-pressed="${S.wkShow === k}">${name}</button>`).join("")}</div>`;

const said = (A, x) => `הערה ${x.n}, ${partName(A, x.m.part)}${Number(x.m.deduct) && !NM.noGrade(A) ? `, −${num(x.m.deduct)}` : ""}`;
// a box: seen only when it was moved, is my own, or is open
function boxHTML(A, x, info, page, can) {
  const b = NM.markBox(info, x.i, x.m, page, x.e), moved = x.mine || !!(x.e && x.e.box), grip = can && (info.boxes || x.mine);
  const was = x.e && x.e.box ? `<div class="hs-was" style="${boxStyle(NM.markBox(info, x.i, x.was, page, null))}"></div>` : "";
  return `${was}<div class="hs box ${moved ? "shown" : ""} ${x.mine ? "mine" : ""} ${S.work.sel === x.key ? "sel" : ""} ${grip ? "grip" : ""}" id="mk-${x.key}" data-mark="${x.key}" ${grip ? `data-grip="box"` : ""}
    tabindex="0" role="button" aria-label="${esc(`המסגרת של ${said(A, x)}`)}" title="${esc(said(A, x))}${can ? " · לחיצה פותחת, גרירה מזיזה" : ""}" style="${boxStyle(b)}">${grip ? `<i class="corner" data-corner></i>` : ""}</div>`;
}
// the note itself: a cut of the page's own picture where it was moved to, or its new words
function spotHTML(A, x, info, page, url, can) {
  const now = NM.noteSpot(info, x.i, page, x.e);
  if (!now) return "";
  const from = NM.noteSpot(info, x.i, page, null), moved = !!(x.e && x.e.at && x.e.at.length) && from, reworded = x.e && NM.noteText(x.e.text) !== NM.noteText(x.e.was.text);
  const grip = can && info.moves, crop = moved && !reworded ? NM.cropOf(from) : null;
  const look = crop ? `;background-image:url('${esc(url)}');background-size:${crop.size};background-position:${crop.position}` : "";
  return `${moved ? `<div class="hs-was" style="${boxStyle(from)}"></div>` : ""}
    <div class="hs spot ${moved || reworded ? "shown" : ""} ${S.work.sel === x.key ? "sel" : ""} ${grip ? "grip" : ""}" id="sp-${x.key}" data-mark="${x.key}" ${grip ? `data-grip="note"` : ""}
      tabindex="0" role="button" aria-label="${esc(said(A, x))}" title="${esc(said(A, x))}${can ? ` · לחיצה פותחת${grip ? ", גרירה מזיזה" : ""}` : ""}" style="${boxStyle(now)}${look}">${reworded ? `<span class="hs-text">${noteHTML(x.m.text)}</span>` : ""}</div>`;
}
// the open note, just under where it stands
function popHTML(A, s, x, info, page) {
  const box = NM.markBox(info, x.i, x.m, page, x.e), at = (!x.mine && NM.noteSpot(info, x.i, page, x.e)) || box;
  const top = Math.max(at.y1, Math.abs(box.y0 - at.y1) < 120 ? box.y1 : 0);
  return `<div class="note note-pop ${x.dirty ? "dirty" : ""}" data-note="${x.key}" style="top:${Math.min(top, 1000) / 10}%;--from:${(1000 - at.x1) / 10}%">
    <div class="note-top"><span class="note-n">${x.n}</span><span class="note-q">${esc(partName(A, x.m.part))}</span>${x.dirty ? `<span class="note-wait">לא נשמרה</span>` : ""}</div>
    ${x.mine ? "" : movedLine(x)}${noteEditHTML(A, s, x)}</div>`;
}
const area = (x) => (x.m.x1 - x.m.x0) * (x.m.y1 - x.m.y0);

export function studentHTML(A, s, got, notes, can) {
  const { info } = got, W = S.work;
  if (!info) return `<div class="rv-page loading">${ICON.spin}טוען את העבודה כמו שהסטודנט יקבל אותה…</div>`;
  const blind = info.boxes && notes.some((x) => !x.mine) && !Object.keys(info.spots).length;
  const lines = [blind && can ? "העבודה נשמרה לפני שהמערכת התחילה לרשום איפה עומדת כל הערה, ולכן לוחצים כאן על המסגרת האדומה כדי לפתוח הערה. אחרי השמירה הבאה אפשר יהיה ללחוץ גם על ההערות עצמן ולהזיז אותן." : "",
    !info.boxes ? "עמודי הקובץ המסומן לא תואמים לעמודים שהוגשו, ולכן כאן רק צופים. משנים הערות בתצוגה \"המקור, הערות בצד\"." : ""].filter(Boolean);
  const may = can && info.boxes;
  const pages = Array.from({ length: info.n }, (_, k) => k + 1).map((p) => {
    const page = NM.workPage(info, p), share = page ? NM.shareOf(info, page) : 1, size = info.sizes[p - 1];
    const url = NA.markedUrl({ ...pagesQ(A, s.id), page: p, v: info.v });
    const here = info.boxes && page ? notes.filter((x) => x.page === page).sort((a, b) => area(b) - area(a)) : [];
    const open = here.find((x) => editing(x.key));
    return `<div class="wk-sheet" ${page ? `id="wk-p${page}"` : ""}>
      <div class="page-no">${page ? `עמוד ${page} מתוך ${info.n - info.first}` : `העמוד הראשון שהסטודנט רואה${can ? ` · <button type="button" class="link" data-act="fb-go">לעריכת המשוב</button>` : ""}`}</div>
      <div class="paper real marked ${W.placing && page ? "placing" : ""}" ${page && info.boxes ? `data-paper="${page}" data-share="${share}"` : ""}>
        <img src="${esc(url)}" alt="עבודה ${esc(s.id)} כמו שהסטודנט יקבל אותה, ${page ? `עמוד ${page}` : "עמוד הציון"}" ${p <= 2 ? 'fetchpriority="high"' : 'loading="lazy"'} draggable="false" style="aspect-ratio:${size[0]} / ${size[1]}">
        ${here.map((x) => boxHTML(A, x, info, page, may)).join("")}${here.filter((x) => !x.mine).map((x) => spotHTML(A, x, info, page, url, may)).join("")}
      </div>${open ? popHTML(A, s, open, info, page) : ""}</div>`;
  }).join("");
  return `${lines.map((t) => `<p class="hint wk-instead">${t}</p>`).join("")}${got.loading ? `<p class="hint wk-instead" role="status">${ICON.spin}מציג את העבודה אחרי השמירה…</p>` : ""}${pages}`;
}
