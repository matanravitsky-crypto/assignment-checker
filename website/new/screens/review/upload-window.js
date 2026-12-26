// The window of the return, its button on the review page, and the banner while it runs.
import * as NM from "../../model/index.js";
import { lgBox, lgBtn } from "../../core/help.js";
import { esc, plural, when } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { render } from "../../core/router.js";
import { mayNot } from "../../core/session.js";
import { asgOf, course, cur, myName, S } from "../../core/state.js";
import { blockBanner } from "../../core/ui.js";
import { healthBlock, UPLOAD_PASTE_STEPS } from "../../parts/by-script.js";
import { feedbackOnlyOf } from "../../parts/course-policy.js";
import { runsOf, upJobHere } from "../../parts/runs.js";
import { rvOf, seenSet, selSet } from "../../parts/works.js";
import { openUpload, upAsg, upLock } from "./upload-run.js";

// the return held by someone else: whose, since when, and taking it over
const ownerBanner = (A, o) => `<div class="banner warn">${ICON.warn}<div><b>ההחזרה של המטלה הזו אצל ${esc(o.who)}</b>${o.at ? `, מ-${esc(when(o.at))}` : ""}. רק מי שהיא אצלו מעלה אותה למודל. אפשר להעביר אותה אליך.</div>
    <button class="btn secondary small" data-act="return-take" ${S.up.taking ? "disabled" : ""}>${S.up.taking ? ICON.spin : ""}העבר אליי</button></div>`;

// the window's body, by where the return is: running (its script to paste, or its progress), a batch waiting for the
// yes, how it ended, or the choice of what goes up. foot: its buttons
function uploadBody(A) {
  const U = S.up, job = U.job, busy = U.busy;
  if (job && job.running && !upJobHere(A)) {
    const o = asgOf(job.course, job.assignment);
    return { body: `<div class="banner">${ICON.spin}<div>העלאה למודל רצה עכשיו ב${esc(o ? o.title : "מטלה אחרת")}. אפשר להכין העלאה חדשה כשהיא תסתיים.</div></div>`,
      foot: `<button class="btn secondary" data-act="modal-close">סגירה</button>` };
  }
  if (job && job.running) {
    if (job.by_script && job.script_state === "paste") {
      const sc = U.script && U.script.batchId === (job.batch_id || "") ? U.script : null;
      return { title: `${job.phase === "verify" ? "בדיקה מול מודל" : job.dry_run ? "בדיקה יבשה מול מודל" : job.phase === "grades" ? "העלאת ציונים למודל" : "העלאה למודל"}: הסקריפט מוכן`, body: `
        <p class="send-line">${ICON.spin}<b>${sc ? "לחיצה אחת מעתיקה את הסקריפט ופותחת את עמוד ההגשות במודל. אחריה:" : "ההעלאה מחכה לסקריפט, אבל העמוד נטען מחדש והסקריפט כבר לא כאן. מבטלים ולוחצים שוב על כפתור ההעלאה."}</b></p>
        ${sc ? UPLOAD_PASTE_STEPS : ""}
        <p class="hint">${job.phase === "verify" ? "הסקריפט רק קורא ממודל (גיליון ציונים טרי, וקובצי המשוב וההגשות של כל סטודנט) והמערכת משווה למה שנשלח. הוא לא מעלה ולא משנה כלום, ו-Claude לא פותח את מודל. אחרי 10 דקות בלי הדבקה ההמתנה נגמרת." : job.dry_run ? "בבדיקה יבשה הסקריפט בודק את הטופס של מודל ומצרף את הקובץ הראשון, בלי לייבא. שום דבר לא משתנה במודל." : "הסקריפט מעלה רק את מה שאישרת (קובצי ה-ZIP, ואחריהם הציונים), למטלה הזו בלבד, בחיבור שלך למודל. הוא לא משנה שום הגדרה, ו-Claude לא פותח את מודל."} אחרי 10 דקות בלי הדבקה ההמתנה נגמרת, ושום דבר לא עולה.</p>`,
        foot: `<span class="tag warn">מחכה שתדביקו</span>
          <button class="btn ghost" data-act="send-stop" ${U.stopping ? "disabled" : ""}>ביטול</button>
          ${sc ? `<button class="btn secondary" data-act="send-script-copy">העתק שוב</button>
          <button class="btn primary" data-act="send-script-go">${ICON.upload}העתק את הסקריפט ופתח את מודל</button>` : ""}` };
    }
    const pct = NM.sendPct(job);
    return { title: job.phase === "verify" ? "בדיקה מול מודל" : job.phase === "grades" ? "העלאת ציונים למודל" : "העלאה למודל", body: `
        <p class="send-line">${ICON.spin}<b>${esc(NM.sendText(job))}</b></p>
        <div class="send-bar" role="progressbar" aria-label="התקדמות ההעלאה" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}"><i style="width:${pct}%"></i></div>
        ${job.by_script ? `<p class="hint">הסקריפט רץ בלשונית של מודל: לא סוגרים אותה עד שהפס שבראשה ירוק.</p>` : ""}
        ${U.stopping ? `<p class="hint">ביקשת לעצור: ההעלאה תיעצר אחרי הקובץ הנוכחי.</p>` : ""}`,
      foot: `${job.phase === "grades" || job.phase === "verify" ? "" : `<span class="tag">${esc(job.done || 0)} מתוך ${esc(job.total)} הועלו</span>
        <button class="btn secondary" data-act="send-stop" ${U.stopping ? "disabled" : ""}>עצור אחרי הקובץ הנוכחי</button>`}
        <button class="btn ghost" data-act="modal-close">להמשיך ברקע</button>` };
  }
  const owner = NM.returnOwner(A, myName()), runBlk = NM.runBlock("upload", runsOf(A));
  const locked = owner ? ownerBanner(A, owner) : blockBanner(runBlk);
  const g = U.grades && U.grades.aid === A.id ? U.grades : null;
  if (g) {
    return { title: "אישור העלאת ציונים", body: `${locked}
        <p class="send-line"><b>${esc(g.summary)}</b></p>
        <p class="hint">אחרי האישור מקבלים סקריפט להדבקה בעמוד ההגשות במודל. הוא מביא ממודל את גיליון הציונים, המערכת ממלאת את הציונים לפי המספרים, והסקריפט מעלה אותו בחיבור שלך. לפני השמירה מודל מראה רשימה של כל השינויים, והם נשמרים רק אם הרשימה מראה בדיוק את מה שציפינו. אחרת שום ציון לא משתנה.</p>`,
      foot: `<span class="tag warn">ממתין לאישור</span>
        <button class="btn secondary" data-act="grades-cancel" ${busy ? "disabled" : ""}>ביטול</button>
        <button class="btn primary" data-act="grades-confirm" ${busy || locked ? "disabled" : ""}>${busy ? ICON.spin : ICON.upload}העלה ציונים</button>` };
  }
  const b = U.batch && U.batch.aid === A.id ? U.batch : null;
  if (b) {
    const notes = NM.batchNotes(b, seenSet(A)), noteList = notes.length ? `<ul class="report-lines send-notes">${notes.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : "";
    if (!(b.zips || []).length) {
      return { body: `<p class="send-line"><b>אין עבודות חדשות להעלאה</b></p>${noteList}`, foot: `<button class="btn secondary" data-act="send-cancel">סגור</button>` };
    }
    return { title: "אישור העלאה למודל", body: `${locked}
        <p class="send-line"><b>${esc(NM.batchLine(b))}</b></p>
        <div class="up-what"><dl class="kv">
          <div><dt>המטלה</dt><dd>${esc(b.title || A.title)}${b.assignment_id ? ` · מודל <span dir="ltr">${esc(b.assignment_id)}</span>` : ""}</dd></div>
          <div><dt>קובצי ZIP</dt><dd class="num">${b.zips.length}</dd></div>
          <div><dt>סטודנטים</dt><dd class="num">${esc(b.students)}</dd></div>
          <div><dt>קבצים</dt><dd class="num">${esc(b.files)}</dd></div>
        </dl></div>
        <ul class="send-zips" dir="ltr">${b.zips.map((z) => `<li><code>${esc(z.name)}</code><span dir="rtl">${esc(NM.zipLine(z))}</span></li>`).join("")}</ul>
        ${noteList}
        ${feedbackOnlyOf(A) ? `<p class="send-line">${esc(NM.NO_GRADES_LINE)}</p>` : ""}
        ${b.by_script ? `<p class="hint">אחרי האישור מקבלים סקריפט להדבקה בעמוד ההגשות במודל, והוא מעלה את הקבצים בחיבור שלך, ואחריהם את הציונים. בפעם הראשונה כדאי להתחיל ב"בדיקה יבשה": היא בודקת את הטופס של מודל ולא מייבאת כלום.</p>` : ""}
        <p class="send-warn">${ICON.warn}<span>${b.by_script ? "אחרי שמדביקים את הסקריפט הקבצים נכנסים למודל מיד, בלי מסך אישור נוסף." : "אחרי הלחיצה הקבצים נכנסים למודל מיד, בלי מסך אישור נוסף."}</span></p>`,
      foot: `<span class="tag warn">ממתין לאישור</span>
        <button class="btn secondary" data-act="send-cancel" ${busy ? "disabled" : ""}>ביטול</button>
        ${b.by_script ? `<button class="btn secondary" data-act="send-dry" ${busy || locked ? "disabled" : ""}>בדיקה יבשה</button>` : ""}
        <button class="btn primary" data-act="send-confirm" ${busy || locked ? "disabled" : ""}>${busy ? ICON.spin : ICON.upload}כן, להעלות</button>` };
  }
  const block = healthBlock(A, "upload");
  if (block) return { body: block, foot: `<button class="btn secondary" data-act="modal-close">סגירה</button>` };
  // what goes up: the choice, how many of each, and what each student gets
  const V = rvOf(A), seen = seenSet(A), sel = selSet(V), subs = A.subs || [];
  const sets = Object.fromEntries(["all", "seen", "sel"].map((k) => [k, NM.uploadNumbers(subs, k, seen, sel)]));
  const pick = sets[U.scope] || [], notSeen = pick.filter((id) => !seen.has(id)).length, ok = NM.uploadScopeOk(U.scope);
  const opt = (k, label, small) => `<label class="rcard" ${sets[k].length || k === U.scope ? "" : 'aria-disabled="true"'}><input type="radio" name="up-pick" data-up-pick="${k}" ${U.scope === k ? "checked" : ""} ${sets[k].length || k === U.scope ? "" : "disabled"}>
    <div><b>${label}</b><small>${small}</small></div><span class="n num">${sets[k].length}</span></label>`;
  const resume = upJobHere(A) ? NM.sendResume(job) : null;
  const stopped = upJobHere(A) && job.stopped && job.phase === "grades"
    ? `<div class="banner warn">${ICON.warn}<div><b>העלאת הציונים נעצרה.</b> ${esc(job.stopped === "needs_login" ? "צריך להתחבר שוב למודל בכרום, ואז ללחוץ שוב על כפתור ההעלאה: הוא יעלה את הציונים." : `${job.message || ""} לחיצה נוספת על כפתור ההעלאה תנסה שוב את הציונים.`)}</div></div>`
    : upJobHere(A) && job.stopped ? `<div class="banner warn">${ICON.warn}<div><b>${job.dry_run ? "הבדיקה היבשה נעצרה" : "ההעלאה הקודמת נעצרה"}: ${esc(job.done || 0)} מתוך ${esc(job.total)} ${job.dry_run ? "נבדקו" : "הועלו"}.</b> ${esc(job.stopped === "needs_login" ? `צריך להתחבר שוב למודל בכרום. אחרי ההתחברות לוחצים '${resume ? resume.label : "המשך"}'.` : job.message || "")}</div>
      ${resume ? `<button class="btn primary small" data-act="send-resume" ${busy || locked ? "disabled" : ""}>${ICON.redo}${esc(resume.label)}</button>` : ""}</div>` : "";
  const ended = U.ended && U.ended.aid === A.id ? `<div class="notice ${U.ended.warn ? "" : "ok"}">${U.ended.warn ? ICON.warn : ICON.check}<div><b>${esc(U.ended.text)}</b></div></div>` : "";
  return { body: `${locked}${ended}${stopped}
      <div class="up-pick">
        ${opt("all", "כל העבודות הבדוקות", "כולל עבודות שלא עברת עליהן")}
        ${opt("seen", "רק העבודות שעברת עליהן", 'מה שסימנת "עברתי"')}
        ${opt("sel", "רק מה שסימנת בטבלה", "תיבות הסימון בעמוד הסקירה")}
      </div>
      ${ok ? "" : `<p class="send-warn" role="status">${ICON.warn}<span>מחכה להחלטה על מודל: העלאה של חלק מהעבודות עוד לא נתמכת</span></p>`}
      <div class="up-what"><dl class="kv">
        <div><dt>עולות למודל</dt><dd>${ok && pick.length ? "עד " : ""}${plural(pick.length, "עבודה אחת", "עבודות")}${ok ? ": רק מה שחדש או השתנה מאז ההעלאה האחרונה" : ""}</dd></div>
        <div><dt>מתוכן לא עברת עליהן</dt><dd class="${notSeen ? "warn" : ""}">${notSeen ? `${notSeen} (הן יעלו כמו שהמערכת בדקה)` : pick.length ? "אין: עברת על כולן" : "אין עבודות להעלאה"}</dd></div>
        <div><dt>מה מקבל כל סטודנט</dt><dd>ה-PDF שלו עם ההערות</dd></div>
        <div><dt>הציונים</dt><dd>${feedbackOnlyOf(A) ? esc(NM.NO_GRADES_LINE) : `עולים אחרי הקבצים, באותה הדבקה${A.gradesToSend ? ` · ${esc(A.gradesToSend)} ציונים של עבודות שכבר במודל מחכים להעלאה` : ""}`}</dd></div>
        <div><dt>לאן</dt><dd>מודל · ${esc(A.title)}${A.moodleId ? ` (<span dir="ltr">${esc(A.moodleId)}</span>)` : ""}</dd></div>
      </dl></div>
      <p class="hint">"הכנת הקבצים" בונה במחשב הזה את קובצי ה-ZIP ומראה בדיוק מה יעלה. עוד לא עולה כלום.</p>`,
    foot: `<span class="hint">שום דבר לא עולה לפני "כן, להעלות".</span>
      <button class="btn secondary" data-act="modal-close">ביטול</button>
      <button class="btn secondary" data-act="verify-go" ${busy || locked || !(S.health && S.health.uploadByScript) ? "disabled" : ""} title="${esc(upLock(A) || "קורא ממודל מה יש אצל כל סטודנט ומשווה למה שנשלח. לא מעלה כלום")}">בדיקה מול מודל</button>
      ${A.gradesToSend && feedbackOnlyOf(A) ? `<button class="btn secondary" data-act="grades-flow" disabled title="${esc(NM.NO_GRADES_LINE)}">${ICON.upload}העלה ציונים</button>`
        : A.gradesToSend ? `<button class="btn secondary" data-act="grades-flow" ${busy || locked ? "disabled" : ""} title="הציונים עולים רק בלחיצה הזו, של עבודות שהקבצים הבדוקים שלהן כבר במודל">${ICON.upload}העלה ${esc(A.gradesToSend)} ציונים</button>` : ""}
      <button class="btn primary" data-act="send-prepare" ${ok && pick.length && !busy && !locked ? "" : "disabled"}>${busy ? ICON.spin : ICON.upload}${busy ? "מכין…" : "הכנת הקבצים"}</button>` };
}
function uploadModalHTML() {
  const A = upAsg();
  if (!A) return "";
  const x = uploadBody(A), c = course(A.courseId);
  return `<div class="modal" role="dialog" aria-modal="true" aria-labelledby="up-title">
    <div class="modal-head"><div><h2 id="up-title">${esc(x.title || "העלאה למודל")}</h2><p>${esc(A.title)}${c ? ` · ${esc(c.name)}` : ""}</p></div>
      <span class="end" style="display:flex;gap:8px;align-items:center;margin-inline-start:auto">${lgBtn("upload")}
      ${S.up.busy ? "" : `<button class="icon-act" data-act="modal-close" aria-label="סגירה">${ICON.close}</button>`}</span></div>
    ${lgBox("upload", true)}
    <div class="modal-body">${x.body}</div>
    <div class="modal-foot">${x.foot}</div></div>`;
}
// the review page's "העלאה למודל" (website/app.js stageButton "ret"): someone else's return is "אצל <name>" with
// "העבר אליי"; while another run of the assignment is on, it waits; my upload that runs opens its window
export function upButtonHTML(A, V) {
  const owner = NM.returnOwner(A, myName()), mine = !!(S.up.job && S.up.job.running && upJobHere(A));
  if (owner && !mine) return `<button class="btn secondary" disabled title="${esc(`ההחזרה של המטלה הזו אצל ${owner.who}`)}">${ICON.upload}אצל ${esc(owner.who)}</button>
    <button class="btn ghost small" data-act="return-take" ${S.up.taking ? "disabled" : ""}>${S.up.taking ? ICON.spin : ""}העבר אליי</button>`;
  const block = mine ? "" : NM.runBlock("upload", runsOf(A));
  const why = mayNot("upload") || (!V.finished ? "קודם לוחצים 'סיימתי'" : block);
  return `<button class="btn primary" data-act="upload-open" ${why ? `disabled title="${esc(why)}"` : ""}>${mine ? ICON.spin : ICON.upload}העלאה למודל</button>`;
}
// on the review page: the upload of this assignment, running or stopped, also with the window closed
export function uploadBanner(A) {
  const job = S.up.job;
  if (!upJobHere(A) || S.up.open) return "";
  if (job.running) return `<div class="banner">${ICON.spin}<div><b>${job.by_script && job.script_state === "paste" ? "ההעלאה למודל מחכה שתדביקו את הסקריפט בעמוד ההגשות של מודל." : esc(NM.sendText(job))}</b></div><button class="btn secondary small" data-act="upload-view">לחלון ההעלאה</button></div>`;
  if (job.stopped) return `<div class="banner warn">${ICON.warn}<div><b>${job.dry_run ? "הבדיקה היבשה מול מודל נעצרה" : job.phase === "grades" ? "העלאת הציונים נעצרה" : `ההעלאה למודל נעצרה: ${esc(job.done || 0)} מתוך ${esc(job.total)} הועלו`}.</b></div><button class="btn secondary small" data-act="upload-view">לחלון ההעלאה</button></div>`;
  return "";
}

const closeUpload = () => { if (!S.up.busy) { S.up.open = false; render(); } };
const openHere = () => { const A = cur(); if (A) openUpload(A); };

export const hooks = {
  modal: () => (S.up.open ? uploadModalHTML() : ""),
  closeWindow() {
    if (!S.up.open || S.up.busy) return false;
    closeUpload();
    return true;
  },
  moved() { if (!S.up.busy) S.up.open = false; },           // the browser's Back: the window of the page that was left does not stay over another one
  click(t) {                                                // the dimmed page around the window
    if (t.id !== "modal" || S.up.busy) return false;
    closeUpload();
    return true;
  },
  change(t) {
    if (!t.dataset.upPick) return false;
    S.up.scope = t.dataset.upPick;
    render();
    return true;
  },
  acts: {
    "upload-open": () => openHere(),
    "upload-view": () => openHere(),
    "modal-close": () => closeUpload(),
  },
};
