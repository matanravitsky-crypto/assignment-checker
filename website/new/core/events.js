// The page's listeners: one per kind of event, on the whole document. Each asks the registered hooks in order, and the
// first that says "mine" ends it. A click nobody took goes to the owner of its data-act.
import { ICON } from "./icons.js";
import { dirtyDrafts, poll, touched } from "./loading.js";
import { menu, menuOpen } from "./nav.js";
import { comeBack } from "./place.js";
import { actOf, each, first, openFirst, route } from "./registry.js";
import { render, watchPresses } from "./router.js";
import { toast } from "./toast.js";

let lastHash = "";

function onClick(e) {
  if (first("click", e.target, e)) return;
  const btn = e.target.closest("[data-act]");
  const act = btn && !btn.disabled && actOf(btn.dataset.act);
  if (act) act(btn, e);
}
function onKey(e) {
  touched(e);
  if (first("key", e) || e.key !== "Escape") return;
  // one thing at a time: a window or an open pick, then the side menu, then what the page is in the middle of
  if (first("closeWindow")) return;
  if (menuOpen()) menu(false);
  else first("cancel");
}
// back, forward, a link or a typed address: refused like the menu while something typed would be lost
function onHash() {
  const why = openFirst(route());
  if (why) {
    history.replaceState(null, "", lastHash || location.pathname + location.search);
    toast(why, ICON.warn);
    return;
  }
  const was = lastHash.replace(/^#/, "");
  lastHash = location.hash;
  comeBack();
  each("moved", route(), was);
  render();
}

export function listen() {
  lastHash = location.hash;
  watchPresses();
  const on = (type, fn) => document.addEventListener(type, fn);
  on("click", onClick);
  on("change", (e) => { first("change", e.target, e); });
  on("input", (e) => { touched(e); first("input", e.target, e); });
  on("submit", (e) => { first("submit", e.target, e); });
  on("keydown", onKey);
  on("focusout", (e) => each("leftField", e.target));
  on("dragover", (e) => { first("drag", e.target, e); });
  on("drop", (e) => { first("drop", e.target, e); });
  on("pointerdown", (e) => { touched(e); first("press", e.target, e); });
  on("pointermove", (e) => each("pull", e));
  on("pointerup", (e) => each("letGo", e, true));
  on("pointercancel", (e) => each("letGo", e, false));
  window.addEventListener("blur", (e) => { if (e.target === window) each("letGo", e, true); });
  window.addEventListener("scroll", () => each("scrolled"), { passive: true });
  on("visibilitychange", poll);
  // closing or reloading the tab with something not saved: the browser asks in its own words
  window.addEventListener("beforeunload", (e) => {
    if (!dirtyDrafts()) return;
    e.preventDefault();
    e.returnValue = "";
  });
  window.addEventListener("hashchange", onHash);
}
