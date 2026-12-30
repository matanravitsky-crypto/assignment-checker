// Stage 3 (#grade): how many to grade, who took what, and what the grading goes by.
import * as NM from "../../model/index.js";
import { esc, ltrHTML, plural, when } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { mayNot } from "../../core/session.js";
import { asgOf, cur, myName, S } from "../../core/state.js";
import { store } from "../../core/store.js";
import { stageTitle, blockBanner, denyBanner, heroHTML, KIND, panel, runStepsHTML, usageHTML } from "../../core/ui.js";
import { chooseView } from "../../parts/choose.js";
import { feedbackOnlyOf, settingsOf } from "../../parts/course-policy.js";
import { readyPanelHTML } from "../../parts/ready.js";
import { stalePanelHTML } from "../../parts/regrade.js";
import { gradeRunOf, otherGradeRun, runsOf, savedGrade } from "../../parts/runs.js";
import { hooks as pick, pickPanelHTML } from "./pick.js";
import { hooks as run } from "./run.js";

function teamHTML(A, I) {
  const free = I.free, count = Math.max(1, Math.min(S.grade.teamCount || 1, free || 1)), busy = S.grade.claimBusy;
  return panel("חלוקת העבודה בצוות", `<div class="panel-body">
      <div class="team-people">
        <span class="person mine"><b class="num">${I.mine.all}</b> שלך${I.mine.left ? ` · ${I.mine.left} עוד לא נבדקו` : ""}</span>
        <span class="person free"><b class="num">${free}</b> פנויות</span>
        ${I.others.map((p) => `<span class="person"><b class="num">${p.all}</b> ${esc(p.who)}${p.left ? ` · ${p.left} עוד לא נבדקו` : ""}</span>`).join("")}
      </div>
      <div class="team-act">
        <label class="team-count">קח <input type="number" id="team-count" min="1" max="${free || 1}" value="${count}" ${free ? "" : "disabled"}> עבודות פנויות</label>
        <button class="btn primary small" data-act="claim-next" ${free && !busy ? "" : "disabled"}>${busy ? ICON.spin : ""}סמן אותן עליי</button>
        ${I.mine.left ? `<button class="btn secondary small" data-act="release-mine" ${busy ? "disabled" : ""}>שחרר ${plural(I.mine.left, "עבודה אחת שלי", "עבודות שלי")} שלא נבדקו</button>` : ""}
      </div>
    </div>`, { lg: "gradeTeam", meta: `בודק/ת במחשב הזה: <b>${esc(myName())}</b>`, cls: "team" });
}

function basisHTML(A) {
  const rubric = A.rubric || [], total = rubric.reduce((p, q) => p + (Number(q.points) || 0), 0), rf = A.rubricFile || {};
  const key = A.officialKey, cs = settingsOf(A), saved = savedGrade(), body = NM.gradeBody(A, [], saved);
  const bare = NM.noGrade(A);
  const lines = String(body.instructions || "").split("\n").filter((l) => l.trim()).length;
  const rubricText = A.noRubric ? `אין: ${esc(A.noRubric)}`
    : NM.pointsOnly(A) ? `${rubric.length} שאלות, ${total} נקודות · ${esc(NM.POINTS_ONLY)}`
    : rubric.length ? `${bare ? `${plural(rubric.length, "סעיף אחד", "סעיפים")}, רק הערות` : `${rubric.length} שאלות, ${total} נקודות`}${rf.approved ? " · אושר" : ""}` : "הניקוד ממכוון המרצה";
  const keyText = key ? [key.files && key.files.length ? plural(key.files.length, "קובץ אחד", "קבצים") : "", key.text ? "טקסט" : "",
    key.by ? `${esc(key.by)}${key.at ? `, ${esc(when(key.at))}` : ""}` : ""].filter(Boolean).join(" · ") + " · גובר על המכוון" : "לא הועלה";
  const csText = cs === null ? `${ICON.spin}טוען…` : cs.error ? `לא נטענו: ${esc(cs.error)}`
    : esc(NM.settingsLine(cs.data) + (feedbackOnlyOf(A) ? " · רק הערות, בלי ציון" : ""));
  return panel("לפי מה הבדיקה הולכת", `<div class="panel-body"><dl class="kv basis">
      <div><dt>המכוון</dt><dd>${rubricText}</dd></div>
      <div><dt>מכוון המרצה</dt><dd>${keyText} · <a class="link" href="#rubric">${key ? "לשנות" : "להעלות"}</a></dd></div>
      <div><dt>הגדרות הקורס</dt><dd><span class="cs-line">${csText}</span> · <a class="link" href="#course-settings">הגדרות הקורס</a></dd></div>
      <div><dt>ההנחיות לבדיקה</dt><dd>${saved.instr != null ? `${plural(lines, "שורה אחת", "שורות")}, כמו שנשמרו בדפדפן הזה` : `ברירת המחדל (${plural(lines, "שורה אחת", "שורות")})`} · <a class="link" href="#rubric">לשנות</a></dd></div>
      <div><dt>Claude</dt><dd><span dir="ltr">${esc(body.model)}</span> · ${esc(body.parallel)} במקביל${body.sendSolution === false ? "" : " · עם הפתרון הרשמי"}</dd></div>
    </dl></div>`, { lg: "gradeBasis" });
}

function gradeView() {
  const A = cur();
  if (!A) return chooseView();
  const G = S.grade, I = NM.gradeInfo(A, myName()), n = NM.countsOf(A), job = gradeRunOf(A);
  const p = job ? NM.gradeProgress(job) : null, other = otherGradeRun(A), stopping = G.stopping || !!(job && job.stopping);
  const kind = job ? "running" : KIND[NM.stageOf(A).grade];
  const off = NM.gradeOff(S.state, S.health), block = NM.runBlock("grade", runsOf(A)), no = mayNot("grade");
  const why = no || (A.noRubric ? "אין מכוון" : off ? "אין חיבור ל-Claude" : other ? "רצה עכשיו בדיקה של מטלה אחרת" : block || (G.busy ? "מתחיל…" : ""));
  const status = job ? `${ICON.spin}${esc(p.text)}` : I.toGrade ? `${plural(I.toGrade, "עבודה אחת מחכה", "עבודות מחכות")} לבדיקה`
    : n.pulled ? `${ICON.check}${n.graded >= n.pulled ? "הכל נבדק" : "אין עבודות שמחכות לבדיקה"}` : "עוד אין עבודות";
  const btn = job ? `<button class="btn danger lg" data-act="grade-stop" ${stopping ? "disabled" : ""} title="העבודות שכבר נשלחו ל-Claude יסתיימו ויישמרו. השאר יחכו">${stopping ? ICON.spin : ICON.stop}${stopping ? "עוצר…" : "עצור בדיקה"}</button>` : "";
  const toReview = n.graded ? `<a class="btn ${!I.toGrade && !job ? "primary" : "secondary"}" href="#review">${ICON.eye}לסקירה של ${n.graded === 1 ? "העבודה הבדוקה" : `${n.graded} העבודות הבדוקות`} ←</a>` : "";
  const side = `<span class="stage-status ${kind}">${status}</span>${btn}`;
  const otherA = other && asgOf(G.job.course, G.job.assignment);
  const notes = [
    denyBanner(no),
    A.noRubric && I.toGrade ? `<div class="banner warn">${ICON.warn}<div><b>אין מכוון, ולכן אי אפשר לבדוק.</b> ${esc(A.noRubric)}</div><a class="btn secondary small" href="#rubric">לעמוד המכוון</a></div>` : "",
    NM.pointsOnly(A) && I.toGrade ? `<div class="banner warn">${ICON.warn}<div><b>${esc(NM.POINTS_ONLY)}</b> אפשר לבדוק, אבל הבדיקה תחליט לבד כמה כל טעות מורידה. עדיף קודם לבנות מכוון.</div><a class="btn secondary small" href="#rubric">לעמוד המכוון</a></div>` : "",
    other ? `<div class="banner">${ICON.spin}<div>במחשב הזה רצה עכשיו בדיקה של ${esc(otherA ? otherA.title : "מטלה אחרת")}. אפשר לבדוק כאן כשהיא תסתיים.</div></div>` : "",
    // what the server answered when "בדוק" did not start (its NO_KEY has lines), or the same text before any click
    G.error && G.error.aid === A.id ? `<div class="banner warn" role="alert">${ICON.warn}<div class="pre-line">${ltrHTML(G.error.text)}</div><button class="icon-act" data-act="grade-error-close" aria-label="סגירה">${ICON.close}</button></div>`
      : off && !job && I.toGrade ? `<div class="banner warn">${ICON.warn}<div class="pre-line">${ltrHTML(NM.GRADE_NO_KEY)}</div></div>` : "",
    !job && !other ? blockBanner(block) : "",
  ].join("");
  // after a run (here or on another computer): what was graded so far, of all the works pulled
  const ran = n.graded > 0;
  const steps = [
    ["קריאת המכוון, מכוון המרצה וההגדרות", job ? "done" : ran ? "done" : "pending"],
    ["בדיקת העבודות ב-Claude", job ? "running" : ran ? "done" : "pending", job ? `${p.done} מתוך ${p.total}` : ran && I.toGrade ? `נבדקו ${n.graded} מתוך ${n.pulled}` : ""],
    ["סימון ההערות על ה-PDF", job ? (p.done ? "running" : "pending") : ran ? "done" : "pending", job && p.done ? "לכל עבודה שנבדקה" : ""],
    [NM.noGrade(A) ? "שמירת ההערות" : "שמירת הציונים", job ? (p.done ? "running" : "pending") : ran ? "done" : "pending", job && p.done ? "לכל עבודה שנבדקה" : ""],
  ];
  const left = NM.gradeLeft(job, Date.now());
  const progress = job ? `<section class="panel report send-panel" aria-live="polite">
      <div class="panel-head"><h3>הבדיקה רצה · <span class="num">${p.pct}%</span></h3><span class="meta">התחילה ${esc(when(job.started_at))}</span></div>
      <div class="panel-body">
        <p class="send-line">${ICON.spin}<b>${esc(p.text)}</b>${left ? ` ${esc(left)}` : ""}</p>
        <div class="send-bar" role="progressbar" aria-label="התקדמות הבדיקה" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${p.pct}"><i style="width:${p.pct}%"></i></div>
        <p class="hint">${left ? "" : `בדרך כלל 1–4 דקות לעבודה${p.total > 1 ? ": הראשונה נבדקת לבד, והשאר אחריה כמה ביחד" : ""}. `}הבדיקה רצה במחשב הזה ברקע: אפשר לעבור לעמוד אחר. "עצור" לא שולח עוד עבודות ל-Claude; מה שכבר נשלח מסתיים ונשמר.</p>
      </div></section>` : "";
  return `${heroHTML(3, stageTitle(A, "grade"), `כל עבודה נבדקת לפי המכוון, מכוון המרצה והגדרות הקורס, ומקבלת ${NM.noGrade(A) ? "" : "ציון, "}הערה במקום של כל טעות ומשוב קצר${NM.noGrade(A) ? ", בלי ציון" : ""}. עבודה שהבדיקה מבקשת שאדם יסתכל בה מסומנת ⚑ בסקירה.`, kind, side, "grade")}
    <div class="stage-stack">${usageHTML()}${readyPanelHTML(A)}${stalePanelHTML(A)}${notes}${progress}${pickPanelHTML(A, I, !job, why)}
    ${toReview ? `<div class="row-end">${toReview}</div>` : ""}
    ${runStepsHTML("שלבי הבדיקה", steps)}
    <div class="split wide-first">${teamHTML(A, I)}${basisHTML(A)}</div>
    </div>`;
}

export const hooks = [{
  views: { grade: gradeView },
  start() { S.grade.teamCount = store.get("teamCount", 20); },   // what this computer chose last (the current site's key)
  input(t) {
    if (t.id !== "team-count") return false;
    S.grade.teamCount = Math.max(1, parseInt(t.value, 10) || 1);
    store.set("teamCount", S.grade.teamCount);
    return true;
  },
}, pick, run];
