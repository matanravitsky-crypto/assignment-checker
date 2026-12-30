// What is open on the work and not saved yet, and on which version of the work it was made.
import * as NM from "../../model/index.js";
import { asg, S } from "../../core/state.js";
import { workKey } from "../../parts/works.js";

// S.work: {aid, id, ids (the filtered list it was opened from), edit, kept, placing, sel, busy, error, notice, base}
// edit: the note open now; kept: {key: edit}, the notes that were changed and put aside when another one was opened. What an
//   edit holds, and what is done with several: model/note-draft.js
// base: NM.subSig of the work when a change began. A save goes out only while the work is still that work.
export const FRESH = () => ({ edit: null, kept: {}, placing: false, sel: null, busy: false, error: "", notice: "", base: null, at: -1 });
export const curSub = () => { const A = S.work && asg(S.work.aid); return (A && (A.subs || []).find((s) => s.id === S.work.id)) || null; };
export const fbOf = (A, s) => S.fb[workKey(A.id, s.id)] ?? (s.feedback ?? "");

// the notes of this work that were changed and not saved yet, the open one with them
export const pending = () => { const W = S.work; return W ? NM.pendingEdits(W.kept, W.edit) : []; };
// why the work may not be changed in another way or left ("" = it may): a note open with nothing changed holds nothing
export const heldBy = () => {
  const W = S.work, n = pending().length;
  if (!W) return "";
  if (n) return n === 1 ? "קודם שומרים או מבטלים את ההערה ששינית." : `קודם שומרים או מבטלים את ${n} ההערות ששינית.`;
  return W.placing ? "קודם בוחרים מקום להערה, או מבטלים." : "";
};
// everything changed on the notes is dropped (saved, or refused)
export const closeNotes = (W) => { W.edit = null; W.kept = {}; W.placing = false; W.base = null; };
// The work is another one now (graded again, saved on another computer): what was changed moves to the same notes of the
// work as it is, and waits there to be saved; the words of a note that is gone are said. Returns what to tell the person
export function carryOver(s) {
  const W = S.work, list = pending(), open = NM.editChanged(W.edit) ? W.edit : null;
  if (!s) { closeNotes(W); return NM.lostWords(list); }
  const { kept, lost } = NM.rebaseEdits(s, list), n = Object.keys(kept).length;
  const at = open && Object.keys(NM.rebaseEdits(s, [open]).kept)[0];
  closeNotes(W);
  W.kept = kept;
  if (n) W.base = NM.subSig(s);
  if (at) { W.edit = kept[at]; delete W.kept[at]; }
  return (n ? ` ${n === 1 ? "ההערה ששינית נשארה פתוחה" : `${n} ההערות ששינית נשארו פתוחות`}, ואפשר לשמור.` : "") + NM.lostWords(lost);
}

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
  const busy = pending().length || W.placing || fb !== undefined, said = carryOver(s);
  if (busy) {
    W.notice = "העבודה השתנתה במערכת בזמן ששינית אותה (נבדקה מחדש, או נשמרה במחשב אחר), ולכן שום דבר לא נשמר. זו העבודה כמו שהיא עכשיו."
      + said + (fb !== undefined ? ` המשוב שכתבת ולא נשמר: "${fb}"` : "");
  }
  delete S.fb[key];
}
// nothing open and no unsaved feedback: the next change begins from the work as it is then
export const releaseBase = () => {
  const W = S.work, A = W && asg(W.aid), s = curSub();
  if (W && !W.edit && !pending().length && !W.placing && !(A && s && fbOf(A, s) !== (s.feedback ?? "")) && !(s && S.hd[workKey(W.aid, s.id)])) W.base = null;
};
export const hooks = {
  beforeDraw: () => syncWork(),
  // a note open or being placed, or feedback not saved: the page stays on this work
  holds() {
    const W = S.work;
    if (!W) return "";
    return heldBy() || (S.fb[workKey(W.aid, W.id)] !== undefined ? "קודם שומרים או מבטלים את המשוב שכתבת." : "");
  },
  unsaved: () => (S.work && (heldBy() || S.work.busy))
    || Object.keys(S.fb).length || Object.keys(S.hd).length || Object.keys(S.retry).length,
  saving: () => S.work && S.work.busy,
  // what was kept for a work that left the state can never be saved: dropped, so the page does not stay "not saved" for ever
  gone() { for (const kept of [S.retry, S.fb, S.hd]) for (const k of NM.goneKeys(S.state, kept)) delete kept[k]; },
};
