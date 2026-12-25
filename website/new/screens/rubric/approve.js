// The step "ממתין לאישור": the draft before the yes.
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { esc, when } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { rbJobHTML, rbReportHTML } from "./common.js";
import { rbDo, rbTop } from "./engine.js";
import { rbImportedHTML } from "./import.js";
import { rbRemarksHTML, rmOpen, rmRoundJob } from "./remarks.js";
import { rbApproveFoot, tbDirty, tbTableHTML } from "./table.js";

export function rbApproveHTML(r) {
  if (!r.draft) return `${rbJobHTML(r, "הוועדה פותחת טיוטה מהמחוון המאושר…")}${rbRemarksHTML(r)}`;      // a round that opens the draft: no table yet
  const T = S.rb.tb, d = r.draft || {}, busy = !!S.rb.busy;
  const head = `<p class="hint" style="margin:0 0 10px">טיוטה${d.by ? ` של ${esc(d.by)}` : ""}${d.at ? `, נפתחה ב-${esc(when(d.at))}` : ""}.</p>${rbReportHTML(r, false)}`;
  if (!T || (T.loading && !T.data)) return `${head}<div class="banner">${ICON.spin}<div>קורא את הטבלה…</div></div>${rbApproveFoot(r, null)}`;
  if (T.error) return `${head}<div class="banner warn" role="alert">${ICON.warn}<div>${esc(T.error)}</div></div>${rbApproveFoot(r, T)}`;
  if (T.data && T.data.kind === "imported") return rbImportedHTML(r, T, head);
  const warns = NM.tableWarnings(T.data, T.msg);          // the save's warnings and the server's coverage lines (Ruling L1c), each once
  const notes = `${T.msg && T.msg.error ? `<div class="banner warn" role="alert">${ICON.warn}<div style="white-space:pre-line">${esc(T.msg.error)}</div></div>` : ""}
      ${warns.length ? `<div class="banner" role="status">${ICON.warn}<div>${warns.map(esc).join("<br>")}</div></div>` : ""}`;
  const standing = (T.data.problems || []).length ? `<div class="banner warn" role="alert">${ICON.warn}<div style="white-space:pre-line">${T.data.problems.map(esc).join("\n")}</div></div>` : "";
  const diff = NM.tableTotals(T.edit, T.data.points, T.data.matches).flatMap((x) => x.parts || [x]).filter((x) => !x.ok);
  const diffLine = diff.length ? `<div class="banner" role="status">${ICON.warn}<div>סך של שאלה בטבלה שונה מהניקוד היום (${diff.map((x) => `${esc(x.label)}: ${esc(x.total)} במקום ${esc(x.expected)}`).join("; ")}). זו לא חסימה: הניקוד משתנה באישור, אחרי שאומרים כן עם מספר העבודות שכבר נבדקו.</div></div>` : "";
  const pdf = T.data.pdf ? `<a class="link" href="${esc(NA.fileUrl(T.data.pdf) + "&v=" + (T.data.pdfAt || ""))}" target="_blank" rel="noopener">פתיחת ה-PDF של הטיוטה</a>` : "";
  const table = T.edit ? tbTableHTML(T) : `<p class="hint">בטיוטה אין rubric.json: אין טבלה לערוך. אפשר לאשר אותה כמו שהיא אם היא נבנתה מהחומר שיובא.</p>`;
  const wait = rmOpen(r).length;
  const jump = wait || rmRoundJob(r) ? `<div class="banner" role="status">${ICON.info || ""}<div>${wait ? `${wait === 1 ? "הערה אחת" : `${wait} הערות`} על המחוון ${wait === 1 ? "מחכה" : "מחכות"} לטיפול, מתחת לטבלה.` : "סבב ההערות מתחת לטבלה."} <button type="button" class="btn secondary small" data-act="rm-jump">להערות</button></div></div>` : "";
  return `${head}${notes}${standing}${diffLine}${jump}
    <div class="tb-bar"><span class="${d.rendered ? "hint" : "warn-text"}">${d.rendered ? ICON.check + "ה-PDF נבנה מהטבלה כמו שהיא" : ICON.warn + "ה-PDF לא נבנה מהטבלה כמו שהיא"}</span>${pdf}
      <span id="tb-dirty" class="warn-text" ${tbDirty() ? "" : "hidden"}>יש שינויים שלא נשמרו<button type="button" class="btn ghost small" data-act="tb-revert">ביטול השינויים</button></span>
      <button class="btn secondary small" data-act="tb-save" ${busy || !T.edit ? "disabled" : ""}>${S.rb.busy === "save" ? `${ICON.spin}שומרים ובונים את ה-PDF…` : "שמירה"}</button>
      ${d.rendered || !T.edit ? "" : `<button class="btn ghost small" data-act="tb-render" ${busy ? "disabled" : ""}>${S.rb.busy === "render" ? `${ICON.spin}בונים את ה-PDF…` : "בניית ה-PDF מחדש"}</button>`}</div>
    <div ${T.loading ? "inert" : ""}>${table}</div>
    <div id="tb-float" class="tb-float" role="group" aria-label="שינויים שלא נשמרו" ${tbDirty() ? "" : "hidden"}><span>יש שינויים שלא נשמרו בטבלה</span>
      <button class="btn primary small" data-act="tb-save" ${busy ? "disabled" : ""}>${S.rb.busy === "save" ? `${ICON.spin}שומרים ובונים את ה-PDF…` : "שמירה"}</button><button class="btn ghost small" data-act="tb-revert" ${busy ? "disabled" : ""}>ביטול השינויים</button></div>${rbRemarksHTML(r)}${rbApproveFoot(r, T)}`;
}
// approve; a 409 with pointsChange asks for a yes that names the count of works, and sends again with it
const rbApprove = () => rbDo("approve", async (A) => {
  let sent;
  try { sent = await NA.approve(A); }
  catch (e) {
    const pc = e && e.status === 409 && e.data && e.data.pointsChange;
    if (!pc) throw e;
    if (!confirm(NM.pointsAsk(pc))) return;
    sent = await NA.approve(A, pc.count);
  }
  S.rb.tb = null;
  toast("האישור התחיל: מוסרים את המחוון.");
  return sent;
}).then(rbTop);
const rbOpen = () => rbDo("open", async (A) => { await NA.openDraft(A); S.rb.tb = null; toast("נפתחה טיוטה מהמחוון המאושר."); });
const rbDiscard = () => {
  if (!confirm(NM.discardAsk(S.rb.data))) return;      // with how many remarks its rounds handled come back open (Ruling F3)
  rbDo("discard", async (A) => {
    const got = await NA.discard(A);
    S.rb.tb = null;
    const n = Number(got && got.reopened) || 0;
    toast(n ? `הטיוטה נזרקה. ${n === 1 ? "הערה אחת חזרה" : `${n} הערות חזרו`} להיות פתוחות.` : "הטיוטה נזרקה.");
  });
};

export const hooks = {
  acts: {
    "rb-approve": () => { rbApprove(); },
    "rb-approve-asis": () => { rbApprove(); },
    "rb-open": () => { rbOpen(); },
    "rb-discard": () => rbDiscard(),
  },
};
