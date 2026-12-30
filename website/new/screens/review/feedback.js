// The feedback on a work and what was handed in: typed in the side column, kept per work until they are saved.
import * as NM from "../../model/index.js";
import { render } from "../../core/router.js";
import { asg, S } from "../../core/state.js";
import { ICON } from "../../core/icons.js";
import { toast } from "../../core/toast.js";
import { workKey } from "../../parts/works.js";
import { curSub, fbOf, heldBy, releaseBase, touchBase } from "./draft.js";
import { saveWork } from "./save.js";

// a note that was changed goes first: a save reads the work again, and its notes may move
const notesFirst = () => { const why = heldBy(); if (why) toast(why, ICON.warn); return !!why; };
function saveHanded() {
  const W = S.work, A = W && asg(W.aid), s = curSub(), hd = W && s && S.hd[workKey(W.aid, W.id)];
  if (!hd || W.busy || notesFirst()) return;
  touchBase();
  saveWork({ edits: {}, adds: [], feedback: fbOf(A, s), handed: hd.handed, handedChanged: true }, "מה שהוגש נשמר.");
}
function saveFeedback() {
  const W = S.work, A = W && asg(W.aid), s = curSub();
  if (!W || W.busy || !s || notesFirst()) return;
  touchBase();
  saveWork({ edits: {}, adds: [], feedback: fbOf(A, s) }, "המשוב נשמר.");
}

// "מה הוגש" (rv-handed): which questions were handed in, on a graded work whose Moodle grade is by submission
function handedClick(which) {
  const W = S.work, A = W && asg(W.aid), s = W && curSub(), key = A && s && workKey(A.id, s.id);
  if (!key || W.busy || S.retry[key] || notesFirst()) return;
  touchBase();
  S.hd[key] = NM.reviewHanded(A, s, S.hd[key] || {}, which);
  render();
}
// what was typed for this work and not saved yet (feedback, what was handed in) is dropped
function dropTyped(kept) {
  const W = S.work;
  if (!W || W.busy) return;
  delete kept[workKey(W.aid, W.id)];
  releaseBase();
  render();
}
// the feedback is kept per work until it is saved; the bar "שמור משוב" shows once it differs
function feedbackTyped(text) {
  const A = asg(S.work.aid), s = curSub();
  if (!A || !s) return;
  const key = workKey(A.id, s.id), saved = s.feedback ?? "", differed = fbOf(A, s) !== saved;
  if (text === saved) delete S.fb[key]; else { touchBase(); S.fb[key] = text; }
  if ((fbOf(A, s) !== saved) !== differed) { releaseBase(); render(); }
}
export const hooks = {
  input(t) {
    if (t.id !== "wk-fb" || !S.work) return false;
    feedbackTyped(t.value);
    return true;
  },
  acts: {
    "rv-handed": (btn) => handedClick(btn.dataset.which),
    "rv-handed-save": () => saveHanded(),
    "rv-handed-undo": () => dropTyped(S.hd),
    "fb-save": () => saveFeedback(),
    "fb-undo": () => dropTyped(S.fb),
  },
};
