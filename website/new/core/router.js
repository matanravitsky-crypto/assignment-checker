// Drawing the page: render() draws everything again from S. Everyone calls it after changing S.
import * as NM from "../model/index.js";
import { $ } from "./html.js";
import { menu, renderNav, renderPickers } from "./nav.js";
import { pickDefaults } from "./place.js";
import { each, first, route, viewOf } from "./registry.js";
import { guard } from "./session.js";
import { S } from "./state.js";
import { stepsHTML } from "./steps.js";

let lastView = "";
// a redraw that a timer asks for (a job's progress): never between the press and the release of a click, which the new
// page would lose; it waits for the release
let pressed = false;
const after = new Set();
const release = () => setTimeout(() => { pressed = false; const todo = [...after]; after.clear(); todo.forEach((f) => f()); }, 0);
export const whenReleased = (f) => { if (pressed) after.add(f); else f(); };
export const quietRender = () => whenReleased(render);

// watched from the start of the page (core/events.js), before anyone else sees the press
export function watchPresses() {
  addEventListener("pointerdown", () => { pressed = true; }, true);
  for (const type of ["pointerup", "pointercancel"]) addEventListener(type, release, true);
  addEventListener("blur", (e) => { if (e.target === window) release(); }, true);   // the window lost the focus, not a field in it
}

// the field a person is in: by its id, by its path in the rubric table (data-tb), or by its data (a dilemma's answer, a remark)
function fieldInUse() {
  const el = document.activeElement;
  if (!el) return null;
  const cell = el.dataset && el.dataset.tb, field = !el.id && !cell ? NM.fieldSelector(el) : "";
  return el.id || cell || field ? { id: el.id, cell, field, s: el.selectionStart, e: el.selectionEnd } : null;
}
function backToField(was) {
  if (was.cell) first("reopen", was.cell);
  const el = was.cell ? document.querySelector(`[data-tb="${CSS.escape(was.cell)}"]`)
    : was.field ? document.querySelector(was.field) : document.getElementById(was.id);
  if (!el || (!was.cell && el === document.activeElement)) return;
  el.focus({ preventScroll: true });
  try { el.setSelectionRange(was.s, was.e); } catch { /* a field with no caret */ }
}

// Draws everything again from S: the page of this route, the menu, the pickers and the window over the page. The place
// on the page and the caret stay where they were
export function render() {
  const gate = first("gate");
  $("#login").hidden = !gate;
  $("#shell").hidden = !!gate;
  $("#logic-all").setAttribute("aria-pressed", S.logicAll);
  const was = fieldInUse();
  if (gate) {
    menu(false);
    $("#modal").hidden = true;
    $("#login").innerHTML = gate;
  } else {
    pickDefaults();
    each("beforeDraw");
    const main = $("#main");
    const view = `${route()}|${S.assignmentId}|${S.work ? S.work.id : ""}`, y = window.scrollY;
    main.innerHTML = stepsHTML() + viewOf(route())();
    guard(main);
    each("drawn");
    window.scrollTo({ top: view === lastView ? y : 0, behavior: "instant" });
    lastView = view;
    renderNav();
    renderPickers();
    renderModal();
    each("frame");
    const badge = $("#folder-badge"), cut = S.oneDrive === false;
    badge.hidden = !(S.state && S.state.root);
    badge.textContent = cut ? "OneDrive מנותק" : "מחובר ל-OneDrive";
    badge.classList.toggle("ok", !cut);
  }
  if (was) backToField(was);
}
function renderModal() {
  const m = $("#modal"), html = first("modal");
  if (!m) return;
  m.hidden = !html;
  m.innerHTML = html;
  guard(m);
}
