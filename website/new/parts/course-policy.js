// The course settings that are in effect, for the pages that only read them (the grading and the return).
// Editing them is screens/course-settings/.
import * as NM from "../model/index.js";
import { NA } from "../api.js";
import { route } from "../core/registry.js";
import { render } from "../core/router.js";
import { S } from "../core/state.js";

// the course settings (GET api/new/course-settings), once per course while on the page
export function settingsOf(A) {
  const key = A.courseFolder, known = S.cset[key];
  if (known !== undefined) return known;
  S.cset[key] = null;
  NA.courseSettings(key).then((r) => { S.cset[key] = { data: r }; }, (e) => { S.cset[key] = { error: NA.describeError(e) }; })
    .then(() => { if (route() === "grade" || S.up.open) render(); });
  return null;
}
// the course says "רק הערות, בלי ציון" for A (NM.feedbackOnly): the return draws its grades line from it.
// Not when Moodle still gets the 100 or 0 of the work's first page (A.handInGrade, grades.HAND_IN): those grades go up
export const feedbackOnlyOf = (A) => { if (A.handInGrade) return false; const cs = settingsOf(A), d = cs && cs.data; return !!d && NM.feedbackOnly(d, d.ownPolicy || S.csOwn[A.courseFolder], A.folder); };

export const hooks = {
  moved: (now) => { if (now === "grade") S.cset = {}; },    // asked again each time the grading page opens
};
