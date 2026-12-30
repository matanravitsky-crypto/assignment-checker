// Taking works and starting or stopping the grading. Following the run is parts/runs.js: the review starts runs too.
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { plural } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { loadFresh } from "../../core/loading.js";
import { render } from "../../core/router.js";
import { cur, myName, S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { followGrade, gradeRunOf, otherGradeRun, runsOf, savedGrade } from "../../parts/runs.js";

// s.claim as the server read it from the folder now, without waiting for the next load (website/app.js applyClaims)
const applyClaims = (A, view) => { (A.subs || []).forEach((s) => { s.claim = (view.claims && view.claims[s.id]) || null; }); };
async function changeClaims(body) {
  const A = cur(), G = S.grade;
  if (!A || G.claimBusy) return;
  G.claimBusy = true; render();
  try {
    const rep = await NA.claim({ course: A.courseFolder, assignment: A.folder, ...body });
    applyClaims(A, rep);
    const others = Object.keys(rep.others || {}).length, taken = (rep.taken || []).length, released = (rep.released || []).length;
    const done = released ? `${plural(released, "עבודה אחת חזרה", "עבודות חזרו")} לפנויות`
      : taken ? `${plural(taken, "עבודה אחת סומנה", "עבודות סומנו")} עליך` : "לא נמצאו עבודות פנויות";
    toast(others ? `${done}. ${plural(others, "עבודה אחת כבר נלקחה", "עבודות כבר נלקחו")} על ידי מישהו אחר.` : done, others || !(taken || released) ? ICON.warn : ICON.check);
  } catch (e) {
    toast(NA.describeError(e), ICON.warn);
  } finally {
    G.claimBusy = false; render();
  }
}

// "בדוק N" (website/app.js gradePicked + runLocalGrade, with the current site's body): my works not graded yet, then
// free ones picked at random (NM.gradeIds); or `chosen`, the works pointed at on the map (pick.js). Nothing is claimed and no work changes here before the server takes the
// run: the run itself claims what it grades and leaves what someone else took in the meantime (grading/grade.py). So
// a run the server refuses (no Claude, no rubric, another run) leaves no claims and no works stuck "בבדיקה"
export async function gradeGo(chosen) {
  const A = cur(), G = S.grade;
  if (!A || G.busy || gradeRunOf(A) || otherGradeRun(A)) return;
  if (NM.gradeOff(S.state, S.health)) { G.error = { aid: A.id, text: NM.GRADE_NO_KEY }; render(); return; }
  if (A.noRubric) { render(); toast(A.noRubric, ICON.warn); return; }
  if (NM.runBlock("grade", runsOf(A))) { render(); return; }
  const ids = chosen || NM.gradeIds(A, myName(), G.count);
  if (!ids.length) { render(); return; }
  G.busy = true; G.aid = A.id; G.error = null; render();
  try {
    G.job = await NA.grade(NM.gradeBody(A, ids, savedGrade()));
    if (G.map) G.map.picked = [];
    // the server took the run: only now its works show as being graded here
    (A.subs || []).filter((s) => ids.includes(s.id) && s.status === "pulled").forEach((s) => { s.status = "grading"; });
    followGrade();
  } catch (e) {
    // the server's own words on the page (NO_KEY has lines), and the state as the server and the folder have it now
    G.error = { aid: A.id, text: NA.describeError(e) };
    await loadFresh();
  } finally {
    G.busy = false; render();
  }
}
async function gradeStop() {
  const G = S.grade;
  if (!G.job || !G.job.running || G.stopping) return;
  G.stopping = true; render();
  try {
    await NA.gradeStop({});
    toast("הבדיקה נעצרת: העבודות שכבר נשלחו ל-Claude יסתיימו ויישמרו");
  } catch (e) {
    G.stopping = false; render();
    toast(NA.describeError(e), ICON.warn);
  }
}

export const hooks = {
  unsaved: () => S.grade.busy,
  acts: {
    "grade-stop": () => { gradeStop(); },
    "grade-error-close"() { S.grade.error = null; render(); },
    "claim-next": () => { changeClaims({ next: Math.max(1, S.grade.teamCount || 1) }); },
    "release-mine"() { const A = cur(); if (A) changeClaims({ release: NM.gradeInfo(A, myName()).myLeft }); },
  },
};
