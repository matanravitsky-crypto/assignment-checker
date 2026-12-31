// The line that comes up at the bottom for a few seconds.
import { $, esc } from "./html.js";
import { ICON } from "./icons.js";

export function toast(msg, icon = ICON.check) {
  const el = document.createElement("div");
  el.className = "toast";
  el.innerHTML = `${icon}<span>${esc(msg)}</span>`;
  $("#toasts").append(el);
  setTimeout(() => el.remove(), 3600);
}

// one line that stays until it is taken off: stay("...") shows it, stay("") takes it off
let held = null;
export function stay(msg, icon = ICON.warn) {
  if (!msg) { if (held) held.remove(); held = null; return; }
  if (held) return;
  held = document.createElement("div");
  held.className = "toast";
  held.innerHTML = `${icon}<span>${esc(msg)}</span>`;
  $("#toasts").append(held);
}
