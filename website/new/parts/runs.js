// What runs on this computer for an assignment, and following a grading run. One run of an assignment at a time.
import * as NM from "../model/index.js";
import { NA } from "../api.js";
import { ICON } from "../core/icons.js";
import { loadFresh } from "../core/loading.js";
import { route } from "../core/registry.js";
import { quietRender } from "../core/router.js";
import { S } from "../core/state.js";
import { store } from "../core/store.js";
import { toast } from "../core/toast.js";
import { sleep } from "../core/wait.js";

const GRADE_POLL_MS = 2000;

// the grading instructions saved in this browser (the grading page's fold); null: the default ones
export const savedInstr = () => store.get("instr.grade", null);

// One run of an assignment at a time (website/app.js stageButton: state.run[A.id]): what runs now for it on this
// computer. A stage whose button waits says why (NM.runBlock)
export const runsOf = (A) => ({
  pull: !!(S.pull.run && S.pull.run.aid === A.id),
  grade: !!gradeRunOf(A) || (S.grade.busy && S.grade.aid === A.id),
  upload: !!(S.up.job && S.up.job.running && upJobHere(A)) || (S.up.busy && S.up.aid === A.id),
});

// The grading run of this computer (GET api/grade; at load, `grading` of api/state): one at a time, of one assignment
export const gradeRunOf = (A) => { const j = S.grade.job; return j && j.running && A && j.course === A.courseFolder && j.assignment === A.folder ? j : null; };
export const otherGradeRun = (A) => !!(S.grade.job && S.grade.job.running) && !gradeRunOf(A);
// asks GET api/grade every 2 seconds until the run ends; also a run that began before this page loaded
export async function followGrade() {
  const G = S.grade;
  if (G.follow) return;
  G.follow = true;
  let job = G.job, failures = 0;
  try {
    while (job && job.running) {
      await sleep(GRADE_POLL_MS);
      try { job = await NA.gradeStatus(); failures = 0; } catch (e) { if (++failures >= 3) throw e; continue; }
      G.job = job;
      if (route() === "grade") quietRender();
    }
  } catch (e) {
    toast(`אי אפשר לקבל את מצב הבדיקה: ${NA.describeError(e)}`, ICON.warn);
    G.job = null; job = null;
  } finally {
    G.follow = false; G.stopping = false;
  }
  S.rq = null;
  await loadFresh();
  if (job && !job.running) { const end = NM.gradeEnd(job); toast(end.text, end.warn ? ICON.warn : ICON.check); }
}
export const upJobHere = (A) => NM.sendFor(S.up.job, A);

export const hooks = {
  // a grading run of this computer that began before this page (or in the current site): follow it
  loaded(next) {
    if (!S.grade.follow) S.grade.job = next.grading || null;
    if (S.grade.job && S.grade.job.running) setTimeout(followGrade, 0);
  },
};
