// The board of an assignment (#home): where each of the four stages stands, the activity log, and the panels beside them.
import * as NM from "../../model/index.js";
import { lgBox, lgBtn } from "../../core/help.js";
import { dots, esc, plural, when } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { render } from "../../core/router.js";
import { course, cur, periodText, S } from "../../core/state.js";
import { KIND, panel, STAGES, stageTitle, usageHTML } from "../../core/ui.js";
import { chooseView } from "../../parts/choose.js";
import { integrityHTML } from "../../parts/integrity.js";
import { reportBtn } from "../../parts/report.js";
import { copyingHTML } from "./copying.js";
import { folderHTML } from "./folder.js";
import { hooks as copying } from "./copying.js";
import { hooks as folder } from "./folder.js";

function homeView() {
  const A = cur(), c = course();
  if (!A || !c) return chooseView();
  const n = NM.countsOf(A), st = NM.stageOf(A), rubric = A.rubric || [];
  const total = rubric.reduce((s, q) => s + (Number(q.points) || 0), 0);
  const g = NM.gradesOf(A), bare = NM.noGrade(A);
  const text = {
    pull: st.pull === "done" ? `נמשכו ${when(A.pulledAt)}` : A.empty ? "עוד אין להגשה תיקייה" : "עוד לא נמשכו הגשות",
    rubric: st.rubric === "done" ? (rubric.length ? "יש מכוון" : "יש מכוון מהמרצה") : A.empty ? "אחרי המשיכה" : "עוד אין מכוון",
    grade: st.grade === "done" ? "הכל נבדק" : st.grade === "now" ? `${n.pulled - n.graded} מחכות לבדיקה` : n.pulled ? "מחכה למכוון" : "מחכה להגשות",
    review: st.review === "done" ? "הכל הוחזר למודל" : st.review === "now" ? (n.graded > n.returned ? `${n.graded - n.returned} עוד לא הוחזרו` : `${n.review} מחכות לאדם`) : "מחכה לבדיקה",
  };
  const body = {
    pull: `<div class="stage-count num">${n.pulled}<small>הגשות נמשכו</small></div><div class="dots" title="כל ריבוע הוא עבודה שנמשכה">${dots(n.pulled, n.pulled)}</div>`,
    rubric: A.empty ? `<div class="stage-count num">—<small>אין עדיין מכוון</small></div>`
      : A.noRubric ? `<div class="stage-count num">—<small>אין עדיין מכוון</small></div><p class="stage-note">${esc(A.noRubric)}</p>`
      : `<div class="stage-count num">${rubric.length}<small>${rubric.length ? bare ? "סעיפים · רק הערות" : `סעיפים · ${total} נקודות` : "מכוון המרצה"}</small></div>${NM.pointsOnly(A) ? `<p class="stage-note">${esc(NM.POINTS_ONLY)}</p>` : ""}`,
    grade: `<div class="stage-count num">${n.graded}<small>מתוך ${n.pulled} נבדקו</small></div><div class="dots">${dots(n.pulled, n.graded)}</div>`,
    review: `<div class="stage-count num">${n.returned}<small>מתוך ${n.graded} הוחזרו</small></div><div class="dots">${dots(n.graded, n.returned)}</div>
      ${n.review && n.graded > n.returned ? `<p class="stage-warn">${ICON.flag}${plural(n.review, "עבודה אחת מחכה", "מחכות")} לאדם</p>` : ""}`,
  };
  const go = { pull: [ICON.pull, "לעמוד המשיכה"], rubric: [ICON.rubric, "לעמוד המכוון"], grade: [ICON.grade, "לעמוד הבדיקה"], review: [ICON.eye, "לסקירה ולהעלאה"] };
  const head = A.empty ? `${esc(c.name)}, ${esc(periodText())}. ההגשה עוד לא נמשכה: אין לה עדיין מזהה מודל.`
    : `${esc(c.name)}, ${esc(periodText())}. מועד הגשה ${esc(when(A.due))}. ${A.noRubric || !rubric.length ? "עוד אין מכוון." : bare ? `${plural(rubric.length, "סעיף אחד", "סעיפים")}.` : `${rubric.length} שאלות, ${total} נקודות.`}${bare ? " רק הערות, בלי ציון." : ""}`;
  return `<div class="page-head"><div><h1>${esc(A.title)}</h1><p>${head}</p></div>
      <span style="margin-inline-start:auto">${lgBtn("pipeline")}</span></div>${lgBox("pipeline", true)}
    <section class="pipeline four" aria-label="מסלול הבדיקה">${STAGES.map(([k, , href], i) => `
      <article class="stage" data-state="${KIND[st[k]]}">
        ${i ? `<span class="stage-arrow" aria-hidden="true">${ICON.chev}</span>` : ""}
        <header class="stage-top"><span class="stage-mark ${st[k] === "done" ? "done" : ""}">${st[k] === "done" ? ICON.check : i + 1}</span>
          <div><h2>${stageTitle(A, k)}</h2><p class="stage-status ${KIND[st[k]]}">${esc(text[k])}</p></div></header>
        ${body[k]}
        <footer class="stage-foot"><a class="btn ${st[k] === "now" ? "primary" : "secondary"}" href="#${href}">${go[k][0]}${go[k][1]}</a></footer>
      </article>`).join("")}
    </section>
    <p class="hint" style="margin:10px 0 0"><a class="link" href="#details">פרטי המטלה</a>: סעיפים, ${bare ? "" : "ניקוד, ציון מרבי, "}דף התרגיל והפתרון הרשמי.</p>
    ${usageHTML()}
    ${n.graded ? `<div class="row-start" style="margin-top:14px">${reportBtn(A)}<a class="btn ghost" href="#stats">${ICON.chart}סטטיסטיקה</a></div>` : ""}
    ${integrityHTML(A)}
    ${folderHTML(A)}
    ${copyingHTML(A)}
    ${n.graded ? `<a class="stats-mini" href="#review" style="margin-top:18px">
      <span class="sm-icon" aria-hidden="true">${ICON.chart}</span>
      <span class="sm-item"><b class="num">${n.graded}<i>/${n.pulled}</i></b><small>נבדקו</small></span>
      ${bare ? "" : `<span class="sm-item"><b class="num">${NM.mean(g) ?? "—"}</b><small>ממוצע</small></span>
      <span class="sm-item"><b class="num">${NM.median(g) ?? "—"}</b><small>חציון</small></span>`}
      <span class="sm-item"><b class="num">${n.review}</b><small>מחכות לאדם</small></span>
      <span class="sm-item"><b class="num">${n.approved}<i>/${n.graded}</i></b><small>אושרו</small></span>
      <span class="sm-more">לסקירה<span aria-hidden="true">${ICON.chev}</span></span></a>` : ""}
    ${activityHTML(A)}`;
}
// the activity log of the assignment (its state's `log`), newest first: the last 10, or all with "הכול"
const ACT_KIND = { pull: "משיכה", grade: "בדיקה", return: "העלאה", error: "שגיאה" };
function activityHTML(A) {
  const all = NM.activity(A), shown = S.actAll ? all : all.slice(0, 10);
  const body = shown.length ? `<ul class="act-list">${shown.map((e) => `<li><span class="when num">${esc(when(e.at))}</span><span class="tag ${e.kind === "error" ? "warn" : ""}">${esc(ACT_KIND[e.kind] || e.kind || "")}</span>
        <span class="act-text">${esc(e.text)}</span>${e.actor ? `<span class="act-by">${esc(e.actor)}</span>` : ""}</li>`).join("")}</ul>
      ${all.length > 10 ? `<div class="row-start"><button class="btn secondary small" data-act="activity-all" aria-pressed="${S.actAll}">${S.actAll ? "רק 10 אחרונות" : `הכול (${all.length})`}</button></div>` : ""}`
    : `<p class="hint" style="margin:0">עוד לא קרה כאן כלום.</p>`;
  return `<div style="margin-top:18px">${panel("יומן פעילות", `<div class="panel-body">${body}</div>`, { lg: "activity", meta: all.length ? `${all.length} רשומות` : "", cls: "activity" })}</div>`;
}

export const hooks = [{
  views: { home: homeView },
  acts: { "activity-all"() { S.actAll = !S.actAll; render(); } },
}, copying, folder];
