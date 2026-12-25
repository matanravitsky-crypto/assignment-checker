// What is open on the work and not saved yet, and on which version of the work it was made.
import * as NM from "../../model/index.js";
import { asg, S } from "../../core/state.js";
import { workKey } from "../../parts/works.js";

// ---------- עבודה אחת: הדפים עם הסימונים, ההערות ליד כל דף, והציון בצד ----------
// S.work: {aid, id, ids (the filtered list it was opened from), edit, placing, sel, busy, error, notice, base}
// edit: the note being edited, {key: "m<i>", i, text, deduct} or a note of my own {key: "new", add: {page, x0..y1}, text, qi, deduct}
// base: NM.subSig of the work when a change began. A save goes out only while the work is still that work.
export const FRESH = () => ({ edit: null, placing: false, sel: null, busy: false, error: "", notice: "", base: null });
export const curSub = () => { const A = S.work && asg(S.work.aid); return (A && (A.subs || []).find((s) => s.id === S.work.id)) || null; };
export const fbOf = (A, s) => S.fb[workKey(A.id, s.id)] ?? (s.feedback ?? "");

// when a change begins: the work it was made on (see saveWork)
export const touchBase = () => { const s = curSub(); if (S.work && S.work.base == null && s) S.work.base = NM.subSig(s); };
// the state reloaded while a change was open, and the work is another one now: what was open is closed, unsaved
function syncWork() {
  const W = S.work;
  if (!W || W.busy || W.base == null) return;
  const s = curSub();
  if (s && NM.subSig(s) === W.base) return;
  const key = workKey(W.aid, W.id), fb = S.fb[key];
  delete S.hd[key];
  if (W.edit || W.placing || fb !== undefined) {
    W.notice = "העבודה השתנתה במערכת בזמן ששינית אותה (נבדקה מחדש, או נשמרה במחשב אחר), ולכן מה שהיה פתוח נסגר בלי לשמור. זו העבודה כמו שהיא עכשיו."
      + (fb !== undefined ? ` המשוב שכתבת ולא נשמר: "${fb}"` : "");
  }
  delete S.fb[key];
  W.edit = null; W.placing = false; W.base = null;
}
// nothing open and no unsaved feedback: the next change begins from the work as it is then
export const releaseBase = () => {
  const W = S.work, A = W && asg(W.aid), s = curSub();
  if (W && !W.edit && !W.placing && !(A && s && fbOf(A, s) !== (s.feedback ?? "")) && !(s && S.hd[workKey(W.aid, s.id)])) W.base = null;
};
const OPEN_FIRST = "קודם שומרים או מבטלים את ההערה הפתוחה.";

export const hooks = {
  beforeDraw: () => syncWork(),
  // a note open or being placed, or feedback not saved: the page stays on this work
  holds() {
    const W = S.work;
    if (!W) return "";
    if (W.edit || W.placing) return OPEN_FIRST;
    return S.fb[workKey(W.aid, W.id)] !== undefined ? "קודם שומרים או מבטלים את המשוב שכתבת." : "";
  },
  unsaved: () => (S.work && (S.work.edit || S.work.placing || S.work.busy))
    || Object.keys(S.fb).length || Object.keys(S.hd).length || Object.keys(S.retry).length,
  saving: () => S.work && S.work.busy,
  // what was kept for a work that left the state can never be saved: dropped, so the page does not stay "not saved" for ever
  gone() { for (const kept of [S.retry, S.fb, S.hd]) for (const k of NM.goneKeys(S.state, kept)) delete kept[k]; },
};
