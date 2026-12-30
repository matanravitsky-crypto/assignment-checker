// Finding your way inside a work: its sections, which of them were already gone over, a click that goes to a section, and
// "✓ נבדק" that marks the open one and goes on to the next. The marks are kept per person (POST api/new/reviewed-sections).
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { esc } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { render } from "../../core/router.js";
import { mayNot } from "../../core/session.js";
import { asg, S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { seenSet } from "../../parts/works.js";
import { curSub } from "./draft.js";
import { notesOf } from "./notes.js";
import { markedFor } from "./pages.js";

const known = (A) => (S.reviewed && S.reviewed.aid === A.id ? S.reviewed.sections : null);   // null: not read yet, or a system that does not keep them
function rowsOf(A, s) {
  const info = NM.firstGrade(A, s) ? null : markedFor(A, s).info, marks = known(A);
  return NM.sectionRows(A, { q: s.q || [], notes: notesOf(A, s), seen: (marks && marks[s.id]) || [], whole: seenSet(A).has(s.id), places: info ? info.places : [] });
}

const chip = (r, at) => {
  const say = `${r.label}${r.done ? ", נבדק" : ""}${r.count ? `, ${r.count === 1 ? "הערה אחת" : `${r.count} הערות`}` : ""}`;
  return `<button type="button" class="sec ${r.done ? "done" : ""} ${r.lost ? "lost" : ""} ${r.i === at ? "on" : ""}" id="sec-g${r.i}" data-act="sec-go" data-i="${r.i}" aria-label="${esc(`מעבר ל-${say}`)}" title="${esc(say)}" ${r.i === at ? `aria-current="true"` : ""}>${r.done ? ICON.check : ""}${esc(r.short)}</button>`;
};
// what to do with the section that is open: "✓ 2א נבדק" marks it and goes on; a marked one can be taken back
function stepHTML(rows, at, whole) {
  if (whole) return "";
  const { mark, to } = NM.sectionStep(rows, at), here = rows[at];
  return `${here && here.done ? `<button type="button" class="link" data-act="sec-unmark">ביטול ${esc(here.short)}</button>` : ""}
    ${mark ? `<button type="button" class="btn primary small" id="sec-next" data-act="sec-next" title="${esc(to ? `מסמן, ועובר לסעיף ${to.short}` : "מסמן")}">${ICON.check}${esc(mark.short)} נבדק</button>`
    : to ? `<button type="button" class="btn secondary small" id="sec-next" data-act="sec-next">לסעיף ${esc(to.short)}</button>` : `<span class="sec-all">${ICON.check}הכול נבדק</span>`}`;
}
// the sections over the pages, always in view. A system that does not keep the marks still goes to a section
export function mapHTML(A, s) {
  const rows = rowsOf(A, s), whole = seenSet(A).has(s.id);
  if (!rows.length) return "";
  return `<div class="sec-map" id="sec-map" role="group" aria-label="הסעיפים של העבודה"><div class="sec-list">${rows.map((r) => chip(r, S.work.at)).join("")}</div>
    ${known(A) ? `<div class="sec-end"><span class="sec-n" title="סעיפים שנבדקו"><b>${rows.filter((r) => r.done).length}</b>/${rows.length}</span>${mayNot("review") ? "" : stepHTML(rows, S.work.at, whole)}</div>` : ""}</div>`;
}
export const leftHint = (A, s) => (known(A) && !seenSet(A).has(s.id) ? NM.leftLine(rowsOf(A, s)) : "");

// ----- where things are on the screen -----
function headBottom() {                                      // the foot of what stays over the pages (a phone: only the sections)
  const map = document.querySelector("#sec-map"), css = map && getComputedStyle(map), el = css && css.position === "sticky" ? map : map && map.closest(".wk-top");
  return el ? (parseFloat(getComputedStyle(el).top) || 0) + el.offsetHeight : 0;
}
const paperOf = (page) => document.querySelector(`.wk-pages [data-paper="${page}"]`) || document.querySelector(`#wk-p${page} .paper`);
function topOf(r) {
  const box = r.page >= 1 && paperOf(r.page);
  if (!box) return null;
  const at = box.getBoundingClientRect();
  return at.top + (r.y / 1000) * at.height;
}
let going = 0, landed = -1, frame = 0;                       // until when the page is on its way to a section, and where it stops; the drawing asked for
function redrawMap(A, s) {
  const el = document.querySelector("#sec-map"), had = el && el.contains(document.activeElement) ? document.activeElement.id : "";
  if (!el) return;
  el.outerHTML = mapHTML(A, s);
  const list = document.querySelector("#sec-map .sec-list"), on = list && list.querySelector(".on");
  if (on) list.scrollLeft += on.getBoundingClientRect().left - list.getBoundingClientRect().left - (list.clientWidth - on.offsetWidth) / 2;   // a phone: one line
  if (had) document.getElementById(had)?.focus({ preventScroll: true });
}
// the section that is being read now, by where the page was scrolled to
function follow() {
  frame = 0;
  const W = S.work, A = W && asg(W.aid), s = A && curSub();
  if (Math.abs(window.scrollY - landed) < 2) going = 0;      // it arrived
  if (!s || Date.now() < going || Math.abs(window.scrollY - landed) < 60 || !document.querySelector("#sec-map")) return;
  landed = -1;                                               // the person scrolled away from the section that was asked for
  const tops = {};
  for (const r of rowsOf(A, s)) { const top = topOf(r); if (top !== null) tops[r.i] = top; }
  const end = window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4;   // at the foot of the page the last one is read
  const at = NM.sectionAt(tops, end ? window.innerHeight : headBottom() + 150, W.at);
  if (at !== W.at) { W.at = at; redrawMap(A, s); }
}
// goes to a section, and shows for a moment where it begins
function goSection(A, s, i) {
  const r = rowsOf(A, s)[i], top = r && topOf(r);
  if (!r) return;
  S.work.at = i;
  redrawMap(A, s);
  if (top === null) { toast(`המערכת לא מצאה איפה ${r.label} בעבודה. ייתכן שלא נענה.`, ICON.warn); return; }
  going = Date.now() + 1500;
  landed = Math.max(0, Math.min(window.scrollY + top - headBottom() - 36, document.documentElement.scrollHeight - window.innerHeight));
  window.scrollTo({ top: landed, behavior: "smooth" });
  const here = document.createElement("div");
  here.className = "sec-here"; here.style.top = `${r.y / 10}%`; here.textContent = r.short;
  here.addEventListener("animationend", () => here.remove());
  paperOf(r.page).append(here);
}

let asked = 0;
async function mark(A, s, r, on) {
  const set = (add) => {
    const all = known(A), list = (all && all[s.id]) || [];
    if (all) all[s.id] = add ? [...new Set([...list, r.label])] : list.filter((x) => x !== r.label);
  };
  const mine = ++asked;
  set(on);
  try {
    const got = await NA.markSections({ course: A.courseFolder, assignment: A.folder, number: s.id, sections: [r.label], seen: on });
    if (mine === asked && known(A)) S.reviewed.sections = got.sections || {};
  } catch (e) {
    set(!on);
    toast(`הסימון של ${r.label} לא נשמר: ${NA.describeError(e)}`, ICON.warn);
    render();
  }
}
const open = () => { const W = S.work, A = W && asg(W.aid), s = A && curSub(); return s ? { A, s, rows: rowsOf(A, s) } : null; };

export const hooks = {
  scrolled() { if (S.work && !frame) frame = requestAnimationFrame(follow); },
  // the bar at the top of the page is higher on a phone: the sections stay just under it
  start() {
    const bar = document.querySelector(".topbar");
    if (bar) new ResizeObserver(() => document.documentElement.style.setProperty("--bar-h", `${bar.offsetHeight}px`)).observe(bar);
  },
  acts: {
    "sec-go"(btn) { const o = open(); if (o) goSection(o.A, o.s, Number(btn.dataset.i)); },
    "sec-unmark"() {
      const o = open(), r = o && o.rows[S.work.at];
      if (r) { mark(o.A, o.s, r, false); render(); }
    },
    "sec-next"() {
      const o = open(), step = o && NM.sectionStep(o.rows, S.work.at);
      if (!step) return;
      if (step.mark) { mark(o.A, o.s, step.mark, true); render(); }
      if (step.to) goSection(o.A, o.s, step.to.i);
    },
  },
};
