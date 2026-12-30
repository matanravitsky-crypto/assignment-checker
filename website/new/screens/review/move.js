// Moving a box or a note on the page, with the mouse, a finger or the arrow keys. A move is a change of the note like any
// other: it waits, marked, until "שמור" (note.js), and the marked PDF is then drawn with everything in its new place.
import * as NM from "../../model/index.js";
import { asg, S } from "../../core/state.js";
import { render } from "../../core/router.js";
import { curSub, releaseBase, touchBase } from "./draft.js";
import { canChange } from "./notes.js";
import { boxStyle, workKey } from "../../parts/works.js";

const NEAR = 4;                                             // pixels: less than that is a click
let drag = null, dragged = false;

// what is held: a box or a note, on which page, and where it stands now, in thousandths of the page that is shown
function holding(el) {
  const W = S.work, A = W && asg(W.aid), s = curSub(), paper = el.closest("[data-paper]");
  if (!paper || !s || W.placing || !canChange(A, s)) return null;
  const key = el.dataset.mark, i = /^m\d+$/.test(key) ? Number(key.slice(1)) : -1, share = Number(paper.dataset.share) || 1, page = Number(paper.dataset.paper);
  const e = W.edit && W.edit.key === key ? W.edit : W.kept[key], m = i >= 0 ? (s.marks || [])[i] : e && e.add;
  if (!m) return null;
  const kind = el.dataset.grip, info = paper.classList.contains("marked") && (S.marked[workKey(A.id, s.id)] || {}).info, now = { ...m, ...(e && e.box) };
  const from = kind === "note" ? info && NM.noteSpot(info, i, page, e) : info ? NM.markBox(info, i, now, page, e) : NM.toMarked(now, share);
  return from ? { el, key, i, kind, share, paper, from, right: kind === "note" ? 1000 : 1000 * share, now: from } : null;
}
// the new place joins the note's change: the open one, one that waits already, or a new one that waits
function put(h) {
  const W = S.work, at = NM.fromMarked(h.now, h.share);
  touchBase();
  const e = W.edit && W.edit.key === h.key ? W.edit : (W.kept[h.key] ||= NM.newEdit(curSub(), h.i));
  if (e.add) Object.assign(e.add, at); else if (h.kind === "note") e.at = NM.asList(at); else e.box = at;
  W.sel = h.key;
  render();
}
function step(el, dx, dy) {
  const h = holding(el);
  if (!h) return;
  h.now = NM.moveBox(h.from, dx, dy, h.right);
  put(h);
}
// the open note's moves are taken back (auto: and the system chooses the note's place again, also after the save)
function unmove(auto) {
  const W = S.work, e = W && W.edit;
  if (!e || e.add || W.busy) return;
  delete e.box; delete e.at;
  if (auto) { touchBase(); e.at = []; } else releaseBase();
  render();
}
const ARROWS = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };

export const hooks = {
  press(t, e) {
    const el = t.closest && t.closest("[data-grip]");
    if (!el || e.button !== 0) return false;
    const h = holding(el);
    if (!h) return false;
    const r = h.paper.getBoundingClientRect();
    if (!r.width || !r.height) return false;
    drag = { ...h, r, corner: !!t.closest("[data-corner]"), x: e.clientX, y: e.clientY, moved: false };
    try { el.setPointerCapture(e.pointerId); } catch { /* a pointer that is gone */ }
    e.preventDefault();                                     // no picking of text, and no scrolling
    el.focus({ preventScroll: true });
    return true;
  },
  pull(e) {
    const g = drag;
    if (!g) return;
    if (e.pointerType === "mouse" && !(e.buttons & 1)) { hooks.letGo(e, true); return; }   // released outside the window
    if (!g.moved && Math.hypot(e.clientX - g.x, e.clientY - g.y) < NEAR) return;
    const dx = (1000 * (e.clientX - g.x)) / g.r.width, dy = (1000 * (e.clientY - g.y)) / g.r.height;
    if (!g.moved) {                                         // from here it is seen moving, as it looks on the page
      g.moved = true;
      const img = g.paper.querySelector("img"), crop = g.kind === "note" && !g.el.classList.contains("shown") && img ? NM.cropOf(g.from) : null;
      if (crop) Object.assign(g.el.style, { backgroundImage: `url("${img.src}")`, backgroundSize: crop.size, backgroundPosition: crop.position });
      g.el.classList.add("moving");
    }
    g.now = g.corner ? NM.sizeBox(g.from, dx, dy, g.right) : NM.moveBox(g.from, dx, dy, g.right);
    Object.assign(g.el.style, Object.fromEntries(boxStyle(g.now).split(";").map((x) => x.split(":"))));
  },
  letGo(e, kept) {
    const g = drag;
    drag = null;
    if (!g || !g.moved) return;
    dragged = true;                                         // the click that follows a drag is not a click on the note
    setTimeout(() => { dragged = false; }, 0);
    if (kept) put(g); else render();
  },
  click: () => dragged,
  key(e) {
    if (drag && e.key === "Escape") { hooks.letGo(e, false); return true; }
    const el = e.target.closest && e.target.closest("[data-mark]"), by = ARROWS[e.key];
    if (!el || !S.work) return false;
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); el.click(); return true; }
    if (!by || !el.dataset.grip) return false;
    e.preventDefault();
    step(el, by[0] * (e.shiftKey ? 10 : 2), by[1] * (e.shiftKey ? 10 : 2));
    return true;
  },
  acts: { "note-unmove": () => unmove(false), "note-auto": () => unmove(true) },
};
