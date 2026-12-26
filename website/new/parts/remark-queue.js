// Remarks on the rubric that were not sent yet. Written by the review ("זו הערה למחוון") and by the rubric screen.
import * as NM from "../model/index.js";
import { NA } from "../api.js";
import { ICON } from "../core/icons.js";
import { store } from "../core/store.js";
import { toast } from "../core/toast.js";

// Remarks waiting to be sent ("זו הערה למחוון" of an edited grade, or a box that failed): kept in this browser (localStorage), whole, with the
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
    let sent = 0, failed = "";
    for (const b of rmQueue()) {
      let status = 200, data = {};
      try { await NA.addRemark(b); sent++; }
      catch (e) {
        status = e.status; data = e.data || {};
        if (status === 400 && data.kind === "content") toast(`ההערה על המחוון נדחתה ולכן לא תישלח שוב: ${NA.describeError(e)}`, ICON.warn);
        else failed = NA.describeError(e);
      }
      store.set("pendingRemarks", NM.pendingAfterSend(rmQueue(), b, status, data));    // the decision (keep or drop) is NM's
    }
    if (sent) toast(sent === 1 ? "ההערה על המחוון נשלחה לצוות." : `${sent} הערות על המחוון נשלחו לצוות.`);
    if (failed && !quiet) toast(`ההערה על המחוון עוד לא נשלחה: ${failed}. היא נשמרת כאן ונשלחת שוב בפתיחת מסך המחוון.`, ICON.warn);
  } finally { rmFlushing = false; }
}
export function rmQueueAdd(body) {
  store.set("pendingRemarks", NM.pendingAdd(rmQueue(), body));
  return rmFlush(false);
}
