// What a person wrote to teach the system, and was not sent yet: from the review (why a note is not good) and from the rubric screen.
import * as NM from "../model/index.js";
import { NA } from "../api.js";
import { ICON } from "../core/icons.js";
import { store } from "../core/store.js";
import { toast } from "../core/toast.js";

// Remarks waiting to be sent (on the assignment's rubric, or for the whole course: `to`; or a box that failed): kept in this browser (localStorage), whole, with the
// course, the assignment, the work's number, the question and the source "review", so a refusal (a conflict copy, a computer that
// is off the network) loses nothing and a retry scrubs with that work's names exactly as the first try. Sent again whenever the
// rubric screen opens, after the next save, and by the button of the remarks panel.
export const rmQueue = () => store.get("pendingRemarks", []);
export const rmWaiting = (A) => NM.pendingFor(rmQueue(), A.courseFolder, A.folder);
let rmFlushing = false;
export async function rmFlush(quiet) {
  if (rmFlushing) return;
  rmFlushing = true;
  try {
    let failed = "";
    const sent = { rubric: 0, course: 0 };
    for (const b of rmQueue()) {
      let status = 200, data = {};
      try { if (b.to === "course") await NA.teach(b); else await NA.addRemark(b); sent[b.to || "rubric"]++; }
      catch (e) {
        status = e.status; data = e.data || {};
        if (status === 400 && data.kind === "content") toast(`ההסבר נדחה ולכן לא יישלח שוב: ${NA.describeError(e)}`, ICON.warn);
        else failed = NA.describeError(e);
      }
      store.set("pendingRemarks", NM.pendingAfterSend(rmQueue(), b, status, data));    // the decision (keep or drop) is NM's
    }
    if (sent.course) toast(`${sent.course === 1 ? "ההסבר נשמר כהצעה" : `${sent.course} הסברים נשמרו כהצעות`} לכלל. מאשרים בהגדרות הקורס.`);
    if (sent.rubric) toast(sent.rubric === 1 ? "ההערה על המכוון נשלחה לצוות." : `${sent.rubric} הערות על המכוון נשלחו לצוות.`);
    if (failed && !quiet) toast(`ההסבר עוד לא נשלח: ${failed}. הוא נשמר כאן ונשלח שוב עם השמירה הבאה.`, ICON.warn);
  } finally { rmFlushing = false; }
}
export function rmQueueAdd(body) {
  store.set("pendingRemarks", NM.pendingAdd(rmQueue(), body));
  return rmFlush(false);
}
