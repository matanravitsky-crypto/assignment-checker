// The registry: how the core reaches the screens without knowing any of them.
//
// A file with a page, buttons or fields of its own exports `hooks`, and main.js registers it, once. The core then asks
// "who shows this route", "who handles this button", "does anyone hold the page" here, and never imports a screen.
//
// What `hooks` may hold (each one is optional):
//   views       {route: () => html}        the page of #route
//   acts        {name: (btn, e) => {}}     what a click on data-act="name" does; one owner per name (register throws)
//   click, change, input (t, e)            t = the element. Return true when it was yours: nobody after you is asked
//   submit (form, e), key (e), drag (t, e), drop (t, e)     the same, for a form, a key and a dragged file
//   leftField (t)                          a field lost the focus
//   press (t, e), pull (e), letGo (e, kept)     a drag with the mouse or a finger: it begins, moves, and ends (kept: not cancelled)
//   scrolled ()                            the page was scrolled
//   closeWindow ()                         Escape: close the window or the pick you have open, and return true
//   cancel ()                              Escape, when no window, pick or menu was open: stop what the page is doing
//   gate ()                                html shown instead of the whole site (no connection, no name yet), or ""
//   modal ()                               html of the window over the page, or ""
//   beforeDraw (), drawn ()                around every drawing of the page itself
//   frame ()                               what is drawn around the page was drawn (the menu, the pickers, the window)
//   reopen (path)                          a table field had the focus before the drawing: open it again
//   start ()                               once, when the page starts
//   loaded (next)                          a state arrived (GET api/state); next is the answer
//   gone ()                                works or assignments may have left the state: drop what was kept for them
//   moved (now, was)                       another route: close what belongs to the page that was left, forget what is read again
//   picked ()                              another year, semester or course was picked at the top
//   holds (to, picked)                     why the page may not be left now (a Hebrew line), or ""
//   unsaved ()                             true when a reload of the page would lose something typed
//   saving ()                              true while a save is on its way (the poll waits for it)
//   rubricRead (A, phase)                  only inside screens/rubric/: the state of the rubric was read
// main.js registers in the order in which they are asked.
const HOOKS = [];
const VIEWS = new Map();
const ACTS = new Map();

function own(map, entries, what) {
  for (const [name, fn] of Object.entries(entries || {})) {
    if (map.has(name)) throw new Error(`${what} "${name}" has two owners`);
    map.set(name, fn);
  }
}
export function register(...list) {
  for (const h of list.flat(Infinity)) {
    own(VIEWS, h.views, "route");
    own(ACTS, h.acts, "data-act");
    HOOKS.push(h);
  }
}

export const viewOf = (name) => VIEWS.get(name);
export const actOf = (name) => ACTS.get(name);
export const routes = () => [...VIEWS.keys()];
export const acts = () => [...ACTS.keys()];

// every one that has this hook
export const each = (hook, ...args) => HOOKS.forEach((h) => { if (h[hook]) h[hook](...args); });
// the first answer that is not empty ("" when there is none)
export function first(hook, ...args) {
  for (const h of HOOKS) {
    const got = h[hook] && h[hook](...args);
    if (got) return got;
  }
  return "";
}

// the page the address names (#home, #grade); an address nobody owns is the courses page
export const route = () => {
  const r = location.hash.replace(/^#/, "");
  return VIEWS.has(r) ? r : "courses";
};
// why this page may not be left now ("" = it may). `to`: the route asked for (none: any move). `picked`: another
// assignment was picked at the top, which drops what is typed on this one even when the route stays
export const openFirst = (to, picked) => first("holds", to, picked);
