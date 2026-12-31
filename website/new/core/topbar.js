// The frame around the pages, clicked: the four pickers, the side menu, the colors, and the "מה קורה כאן" boxes.
import * as NM from "../model/index.js";
import { lgOpen } from "./help.js";
import { LG } from "./help-texts.js";
import { ICON } from "./icons.js";
import { menu, menuOpen, renderPickers } from "./nav.js";
import { each, openFirst, route } from "./registry.js";
import { render } from "./router.js";
import { period, S, sel, setSel } from "./state.js";
import { toast } from "./toast.js";

const PICKERS = ["year-select", "semester-select", "course-select", "assignment-select"];
// "מה קורה כאן": one box; with "הלוגיקה בכל החלונות" on, closing one turns that off and keeps the others open
function toggleHelp(key) {
  S.logicOpen[key] = !lgOpen(key);
  if (S.logicAll && !S.logicOpen[key]) {
    S.logicAll = false;
    Object.keys(LG).forEach((x) => (S.logicOpen[x] = x !== key));
  }
  render();
}
function toggleTheme() {
  const r = document.documentElement;
  const dark = r.dataset.theme === "dark" || (!r.dataset.theme && matchMedia("(prefers-color-scheme: dark)").matches);
  r.dataset.theme = dark ? "light" : "dark";
}

export const hooks = {
  click(t, e) {
    const help = t.closest("[data-logic]");
    if (help) { e.preventDefault(); toggleHelp(help.dataset.logic); return true; }
    if (t.closest("#logic-all")) {
      S.logicAll = !S.logicAll;
      if (!S.logicAll) S.logicOpen = {};
      render();
      return true;
    }
    if (t.closest("#theme-btn")) { toggleTheme(); return true; }
    if (t.closest("#menu-btn")) { menu(!menuOpen()); return true; }
    if (t.closest("#scrim")) { menu(false); return true; }
    const link = t.closest("#sidebar a");
    if (link) {
      const why = openFirst((link.getAttribute("href") || "").replace(/^#/, ""));
      if (why) { e.preventDefault(); toast(why, ICON.warn); return true; }
      S.work = null;
    }
    if (t.closest("#sidebar a, #sidebar [data-act]")) menu(false);
    return false;
  },
  // year, semester, course, assignment: refused while something typed would be lost
  change(t) {
    if (!PICKERS.includes(t.id)) return false;
    // the course settings are per course: another assignment of the same course keeps the form, another course waits for it
    const why = openFirst(t.id === "assignment-select" ? route() : undefined, true);
    if (why) { toast(why, ICON.warn); renderPickers(); return true; }
    // another year or semester: the same course and assignment there if they exist, else "יש לבחור…" (NM.goToPeriod)
    if (t.id === "year-select") setSel(NM.goToPeriod(S.state, sel(), t.value, null));
    else if (t.id === "semester-select") setSel(NM.goToPeriod(S.state, sel(), (period() || {}).year, t.value));
    else if (t.id === "course-select") setSel(NM.chooseCourse(S.state, sel(), t.value));
    else setSel(NM.chooseAssignment(S.state, sel(), t.value));
    S.work = null;
    if (t.id !== "assignment-select") each("picked");
    if (route() === "courses" && S.courseId && t.id === "course-select") location.hash = "#course";   // as its card does
    render();
    return true;
  },
};
