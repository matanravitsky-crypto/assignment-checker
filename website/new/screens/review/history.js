// The history of a work's grade, under its notes.
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { esc, when } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { render } from "../../core/router.js";
import { S } from "../../core/state.js";
import { pagesQ, workKey } from "../../parts/works.js";

// the history of the grade (GET api/grade-log): every grading and edit, who and when (website/app.js histLine)
function gradeLogOf(A, id) {
  const key = workKey(A.id, id), known = S.logs[key];
  if (known !== undefined) return known;
  S.logs[key] = null;
  NA.gradeLog(pagesQ(A, id)).then(
    (r) => { S.logs[key] = r.history && r.history.length ? r.history : (r.entries || []); },
    (e) => { S.logs[key] = { error: NA.describeError(e) }; },
  ).then(() => { if (S.work && workKey(S.work.aid, S.work.id) === key) render(); });
  return null;
}
const KIND_TEXT = { edit: "עריכה", review: "אישור מהבדיקה הידנית", first: "ציון ראשון" };
function histLine(e, bare) {
  const who = `${esc(e.by || "")} · ${esc(when(e.at))}`;
  if (bare) {                                               // "רק הערות, בלי ציון": who and when, no number
    const what = { grade_set: "בדיקה אוטומטית", grade_failed: "הבדיקה נכשלה", grade_replayed: "שוחזרה מהיומן" }[e.action]
      || (e.kind === "first" ? "בדיקה ראשונה בידי אדם" : KIND_TEXT[e.kind] || "עריכה");
    return `<div class="rv-hist-top"><span>${esc(what)} · ${who}</span></div>${e.reason ? `<p>${esc(e.reason)}</p>` : ""}
      ${e.error ? `<p class="rv-hist-err">${esc(e.error)}</p>` : ""}`;
  }
  if (e.action === "grade_set") return `<div class="rv-hist-top"><b class="num">${esc(e.grade)}</b><span>בדיקה אוטומטית · ${who}</span></div>`;
  if (e.action === "grade_failed") return `<div class="rv-hist-top"><b class="num">—</b><span>הבדיקה נכשלה · ${who}</span></div>
      <p class="rv-hist-err">${esc(e.error || "")}</p>`;
  if (e.action === "grade_replayed") return `<div class="rv-hist-top"><b class="num">${esc(e.grade)}</b><span>שוחזר מהיומן · ${who}</span></div>`;
  return `<div class="rv-hist-top"><b class="num">${e.from == null ? "—" : esc(e.from)} ← ${esc(e.to)}</b>
        <span>${esc(KIND_TEXT[e.kind] || "")} · ${who}</span></div>
      ${e.reason ? `<p>${esc(e.reason)}</p>` : ""}
      ${e.action === "grade_edit_failed" ? `<p class="rv-hist-err">לא הגיע לכל המקומות: ${esc(e.error || "")}</p>` : ""}`;
}
export function historyHTML(A, s) {
  // read again when the work was graded again while the page was open (an edit from here forgets it by itself)
  const key = workKey(A.id, s.id), at = NM.gradedWhen(s);
  if (S.logsOf[key] !== at) { delete S.logs[key]; S.logsOf[key] = at; }
  const log = gradeLogOf(A, s.id), bare = NM.noGrade(A), name = bare ? "היסטוריית הבדיקה" : "היסטוריית הציון";
  if (log === null) return `<div class="wk-hist"><p class="muted">${ICON.spin}טוען את ${name}…</p></div>`;
  if (!Array.isArray(log)) return `<div class="wk-hist"><p class="muted">${name} לא נטענה: ${esc(log.error)}</p></div>`;
  const list = log.filter((e) => e.action !== "grade_edit_intent");
  if (!list.length) return `<div class="wk-hist"><p class="muted">אין עדיין היסטוריה ${bare ? "" : "לציון "}של העבודה הזו.</p></div>`;
  return `<div class="wk-hist"><details class="rv-hist" ${S.histOpen ? "open" : ""}><summary>${name} (${list.length})</summary><ol>${list.slice().reverse().map((e) => `
    <li class="${["grade_edit_failed", "grade_failed"].includes(e.action) ? "failed" : ""}">${histLine(e, bare)}</li>`).join("")}</ol></details></div>`;
}
