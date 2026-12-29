// Saving a work: always on the newest state, and refused when the work changed meanwhile.
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { num } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { freshState, load, loadFresh } from "../../core/loading.js";
import { render } from "../../core/router.js";
import { asg, S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { rmQueueAdd } from "../../parts/remark-queue.js";
import { canPoints, workKey } from "../../parts/works.js";

// The work right now, as the system has it: this page may show an older one (the state reloads every few seconds).
// A change made on another work (regraded, saved somewhere else) is refused here, and the server refuses a mark that
// moved since (`was`, website/app.js movedMarks). Returns true when saved.
export async function saveWork(d, okMsg, remark) {
  const W = S.work, aid = W.aid, id = W.id, key = workKey(aid, id);
  W.busy = true; W.error = ""; W.notice = "";
  render();
  let body = null, s = null;
  try {
    await freshState();
    const A = asg(aid);
    s = A && (A.subs || []).find((x) => x.id === id);
    if (!s) { W.error = `עבודה ${id} כבר לא בתיקייה, ולכן שום דבר לא נשמר.`; W.edit = null; W.placing = false; W.base = null; return false; }
    if (W.base != null && NM.subSig(s) !== W.base) {
      W.error = "העבודה השתנתה מאז שהתחלת לשנות אותה (נבדקה מחדש, או נשמרה במחשב אחר), ולכן שום דבר לא נשמר: "
        + "ההערה שערכת אולי כבר לא אותה הערה. זו העבודה כמו שהיא עכשיו; אפשר לשנות שוב.";
      W.edit = null; W.placing = false; W.base = null;
      return false;
    }
    body = NM.reviewBody(A, s, d);
    const block = NM.saveBlock(A, s, body.points);
    if (block) { W.error = block; return false; }
    if (!canPoints() && body.marks.some((m) => m.add || m.deduct !== undefined)) {
      W.error = "צריך עדכון של המערכת במחשב הזה כדי לשנות נקודות של הערה, ולכן שום דבר לא נשמר.";
      return false;
    }
    const r = await NA.review(body);
    await saved(aid, id, body, r, okMsg, false);
    W.edit = null; W.placing = false; W.base = null;
    if (remark) rmQueueAdd(remark);                       // the edit is saved: the reason goes to the team (kept and retried if refused)
    return true;
  } catch (e) {
    const why = NA.describeError(e), dot = /[.!?]$/.test(why) ? "" : ".";
    if (e.status === 0) { W.error = `לא נשמר: ${why}${dot} מה שכתבת נשאר כאן; שומרים שוב כשהמערכת עונה.`; return false; }
    if (e.status === 409 && body && s) {
      // grade_edit.EditIncomplete: the places before the failed one were written (the notes come before the grade).
      // What was sent is kept, to save again (NM.resendBody); nothing else changes on this work until then
      S.retry[key] = { body, before: s, why: `${why}${dot}`, updated: (e.data && e.data.updated) || [] };
      if (remark) rmQueueAdd(remark);                     // partly saved (EditIncomplete): the reason is kept too, never dropped with the edit
      if (S.fb[key] === body.feedback) delete S.fb[key];
      delete S.logs[key];
      W.edit = null; W.placing = false; W.base = null;
      await loadFresh();
      return false;
    }
    W.error = `עבודה ${id} לא נשמרה: ${why}${dot}`;
    delete S.logs[key];  // a failed edit is in the log too
    await loadFresh();
    const now = (asg(aid) && asg(aid).subs.find((x) => x.id === id)) || null;
    if (!now || W.base == null || NM.subSig(now) !== W.base) {
      W.edit = null; W.placing = false; W.base = null;
      W.error += " העבודה נטענה מחדש, כמו שהיא עכשיו.";
    } else W.error += " מה שכתבת נשאר פתוח.";
    return false;
  } finally {
    W.busy = false;
    render();
  }
}

// a save the system answered: the toasts, and the work's row from the answer (website/app.js saveReview)
export async function saved(aid, id, body, r, okMsg, again) {
  const A = asg(aid), key = workKey(aid, id), bare = NM.noGrade(A), kept = bare ? "העבודה נשמרה" : "הציון נשמר";
  const short = again ? "" : NM.marksShort(body.marks.length, r);
  if (short === "old") toast(`${kept}, אבל המערכת במחשב הזה ישנה ולא שמרה את השינויים בהערות. היא מתעדכנת לבד תוך שעה.`, ICON.warn);
  else if (short) toast(`${kept}, אבל המערכת במחשב הזה שמרה רק ${r.marks_moved} מתוך ${body.marks.length} השינויים בהערות (אולי היא ישנה; היא מתעדכנת לבד תוך שעה). כדאי לפתוח את העבודה ולבדוק את ההערות.`, ICON.warn);
  // by submission: the grade that goes to Moodle is the course grade, not the rubric's
  const course = A && A.coursePolicy ? (r.course_grade ?? (r.sub ? r.sub.courseGrade : null)) : null;
  toast((bare ? `עבודה ${id} נשמרה.` : r.from != null && String(r.from) !== String(r.grade) ? `עבודה ${id}: הציון שונה מ-${r.from} ל-${r.grade}.` : `עבודה ${id} נשמרה: ${r.grade}.`)
    + (course != null ? ` למודל עולה ${num(course)}.` : "")
    + (okMsg ? ` ${okMsg}` : "") + (r.not_updated && r.not_updated.length ? ` לא עודכן עכשיו: ${r.not_updated.join(", ")} (יתעדכן בפעם הבאה).` : ""));
  if (r.sub && A) A.subs = A.subs.map((x) => (x.id === id ? r.sub : x)); else await load();
  if (S.fb[key] === body.feedback) delete S.fb[key];
  if (body.submitted) delete S.hd[key];
  delete S.logs[key];
  delete S.retry[key];
}

// "שמור שוב" after a partial save: what was sent, as NM.resendBody makes it from the work as it is now
async function resave() {
  const W = S.work, key = W && workKey(W.aid, W.id), R = W && S.retry[key];
  if (!R || W.busy) return;
  const aid = W.aid, id = W.id;
  W.busy = true; W.error = ""; W.notice = "";
  render();
  try {
    await freshState();
    const A = asg(aid), now = A && (A.subs || []).find((x) => x.id === id), body = NM.resendBody(R.body, R.before, now);
    if (!body) {
      delete S.retry[key];
      W.error = `עבודה ${id} לא נשמרה שוב: היא השתנתה מאז השמירה החלקית (נבדקה מחדש, או נשמרה במחשב אחר), ולכן שום דבר לא נשלח. זו העבודה כמו שהיא עכשיו; כדאי לבדוק את הציון ואת ההערות שלה.`;
      return;
    }
    const r = await NA.review(body);
    await saved(aid, id, body, r, "נשמר הכול.", true);
  } catch (e) {
    const why = NA.describeError(e), dot = /[.!?]$/.test(why) ? "" : ".";
    if (e.status === 0) { W.error = `לא נשמר: ${why}${dot} לוחצים "שמור שוב" כשהמערכת עונה.`; return; }
    if (e.status === 409) {  // still partly: again. A place written by the first try still holds what this one sent
      R.why = `${why}${dot}`; R.updated = [...new Set([...(R.updated || []), ...((e.data && e.data.updated) || [])])];
      delete S.logs[key]; await loadFresh(); return;
    }
    delete S.retry[key]; delete S.logs[key];
    W.error = `עבודה ${id} לא נשמרה: ${why}${dot} העבודה נטענה מחדש, כמו שהיא עכשיו.`;
    await loadFresh();
  } finally {
    W.busy = false;
    render();
  }
}

export const hooks = { acts: { resave: () => { resave(); } } };
