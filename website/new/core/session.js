// Who is signed in, and what they may do.
import * as NM from "../model/index.js";

// Who is signed in (website/auth.js), on a system with a permissions list; null without one (website/access.js me).
// mayNot(thing): "" or the one line that says why that action is not theirs (NM.denied). Only so that nobody clicks
// what the server will refuse: the server is the gate (dashboard/permissions.py), and its refusal still shows
export const person = () => { const a = window.BodekAuth; return a && a.on && a.on() ? a.me() : null; };
export const mayNot = (thing) => NM.denied(person(), thing);
// after a page or the upload window is drawn: every button of an action that is not theirs is disabled, with the
// reason as its title (NM.actDenied). The click listener skips a disabled button
export function guard(root) {
  const m = person();
  if (!m || !root) return;
  root.querySelectorAll("button[data-act]").forEach((b) => {
    const why = NM.actDenied(m, b.dataset.act);
    if (why) { b.disabled = true; b.title = why; }
  });
}
