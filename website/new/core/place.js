// Which course is open. No course is open on "הקורסים שלי" and when the page opens: the menu, the pickers and the pages
// have one only after the person chose it. The browser keeps it with its entry of the page (history.state), so a reload,
// also the one after the system updates itself, and "back" return to the same course and assignment.
import * as NM from "../model/index.js";
import { route } from "./registry.js";
import { S, sel, setSel } from "./state.js";

const kept = () => (history.state && history.state.open) || null;

// after every load and before every drawing: what is chosen and still there stays (NM.settle)
export function pickDefaults() {
  const state = S.state || {};
  if (!S.courseId && !S.picking) comeBack();                 // the first load
  setSel(NM.settle(state, sel()));
  if (!NM.coursesOf(state).length) return;                   // nothing was read yet: what the browser keeps stays
  if (route() === "courses") setSel(NM.noCourse(state, sel()));
  const open = NM.placeOf(state, sel());
  if (JSON.stringify(open) !== JSON.stringify(kept())) history.replaceState({ open }, "");
}
// the course and the assignment this entry of the browser had, when none is open now
export function comeBack() {
  if (!S.courseId && kept()) setSel(NM.openPlace(S.state || {}, sel(), kept()));
}
