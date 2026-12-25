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
