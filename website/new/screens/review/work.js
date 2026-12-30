// One work of the review: the page itself, moving between works, and "סיימתי עם העבודה".
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { lgBox, lgBtn } from "../../core/help.js";
import { esc, num, plural } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { openFirst } from "../../core/registry.js";
import { render } from "../../core/router.js";
import { mayNot } from "../../core/session.js";
import { asg, myName, S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { denyBanner, levelHTML } from "../../core/ui.js";
import { gradeRunOf, otherGradeRun } from "../../parts/runs.js";
import { canPoints, editedTitle, kindTitle, maxOf, reviewedOf, seenSet, visibleWorks, workKey } from "../../parts/works.js";
import { curSub, fbOf, FRESH, heldBy } from "./draft.js";
import { firstGradeHTML, handedHTML } from "./first.js";
import { historyHTML } from "./history.js";
import { openEdit, placeNote } from "./note.js";
import { besideHTML, canChange, notesOf, waitingBar } from "./notes.js";
import { pagesFor, warmAround } from "./pages.js";
import { saveWork } from "./save.js";
import { leftHint, mapHTML } from "./sections.js";
import { insteadLine, showSwitch, shownMarked, studentHTML } from "./student.js";

export function workView() {
  const W = S.work, A = asg(W.aid), s = curSub(), rubric = A.rubric || [], max = maxOf(A), bare = NM.noGrade(A);
  const at = W.ids.indexOf(s.id), prev = W.ids[at - 1], next = at >= 0 ? W.ids[at + 1] : undefined;
  const seen = seenSet(A).has(s.id), q = s.q || [], notes = notesOf(A, s);
  const marked = shownMarked(A, s), pg = marked ? null : pagesFor(A, s.id), n = marked ? (marked.info ? marked.info.n - marked.info.first : 0) : pg ? pg.n : 0;
  const R = S.retry[workKey(A.id, s.id)];  // written only partly: nothing else is changed until it is saved again
  // no points per question yet (failed, never finished): a first grade from the form; the notes wait for it
  const first = !R && NM.firstGrade(A, s);
  const block = first || (R && NM.firstGrade(A, s)) ? "" : NM.saveBlock(A, s, q), noRv = mayNot("review");
  const canEdit = canChange(A, s), held = !!heldBy();
  const fb = fbOf(A, s), fbDirty = fb !== (s.feedback ?? ""), left = leftHint(A, s);
  const goTo = (r, i) => `<button type="button" class="q-go" data-act="sec-go" data-i="${i}" title="מעבר ל-${esc(r.label)} בעבודה">${esc(r.label)}</button>`;
  return `<div class="wk-head">
      <button type="button" class="wk-back" data-act="wk-back">${ICON.back}לכל העבודות</button>
      <h1>עבודה ${esc(s.id)}</h1>
      ${seen ? `<span class="st seen">${ICON.check}עברת עליה</span>${noRv ? "" : `<button type="button" class="link wk-undone" data-act="wk-undone" ${W.busy ? "disabled" : ""}>ביטול הסימון</button>`}` : `<span class="st todo">עוד לא עברת</span>`}
      ${s.approved ? `<span class="edited" title="${esc(editedTitle(s))}">נערכה</span>` : ""}
      ${s.status === "returned" ? `<span class="st up">${ICON.upload}עלתה למודל</span>` : ""}
      <div class="rv-steps">${prev ? `<button type="button" class="rv-arrow" data-goto="${esc(prev)}" aria-label="העבודה הקודמת">${ICON.chev}</button>` : `<span class="rv-arrow"></span>`}
        <span class="muted" style="font-size:13px">${at >= 0 ? `${at + 1} מתוך ${W.ids.length}` : ""}</span>
        ${next ? `<button type="button" class="rv-arrow next" data-goto="${esc(next)}" aria-label="העבודה הבאה">${ICON.chev}</button>` : `<span class="rv-arrow"></span>`}</div>
    </div>
    ${R ? `<div class="banner warn wk-msg" role="alert">${ICON.warn}<div><b>${bare ? "נשמר חלקית: חלק מהמקומות עוד לא עודכנו." : esc(NM.partialTitle(NM.partialSaved(R)))}</b> ${esc(R.why)}
      <div class="row" style="margin-top:8px"><button type="button" class="btn primary small" data-act="resave" ${W.busy ? "disabled" : ""}>${W.busy ? ICON.spin : ICON.check}שמור שוב</button>
      <span class="muted" style="font-size:13px">נשלחים שוב ${bare ? "" : "אותו ניקוד, "}אותו משוב ואותן הערות. הערה שכבר נשמרה לא תתווסף פעמיים.</span></div></div></div>` : ""}
    ${W.error ? `<div class="banner warn wk-msg" role="alert">${ICON.warn}<div>${esc(W.error)}</div><button type="button" class="icon-act" data-act="msg-close" aria-label="סגירת ההודעה">${ICON.close}</button></div>` : ""}
    ${W.notice ? `<div class="banner wk-msg" role="status">${ICON.warn}<div>${esc(W.notice)}</div><button type="button" class="icon-act" data-act="msg-close" aria-label="סגירת ההודעה">${ICON.close}</button></div>` : ""}
    ${denyBanner(noRv)}
    ${block ? `<div class="banner warn wk-msg">${ICON.warn}<div><b>את העבודה הזו לא משנים מכאן.</b> ${esc(block)} <a href="../#/">לאתר הנוכחי</a></div></div>` : ""}
    ${NM.needsPerson(s) ? `<div class="rv-issue ${s.reviewKind === "failed" ? "k-failed" : ""}" style="margin-bottom:10px"><span class="rv-kind ${s.reviewKind === "failed" ? "k-failed" : ""}">⚑ ${esc(kindTitle(s))}</span>${s.failed || s.review ? `<p>${esc(s.failed || s.review)}</p>` : ""}</div>`
      : NM.flagged(s) ? `<p class="hint kind-was" style="margin:0 0 10px">סומנה: ${esc(kindTitle(s))}${s.failed || s.review ? ` · ${esc(s.failed || s.review)}` : ""}</p>` : ""}
    <div class="wk-cols">
      <section class="rv-col wk-main">
        <div class="wk-top"><div class="rv-col-head"><div class="rv-col-t"><small>העבודה</small><h2>${n ? `${plural(n, "עמוד אחד", "עמודים")} · ` : ""}${plural(notes.length, "הערה אחת", "הערות")}</h2></div>
          <span style="margin-inline-start:auto;display:flex;gap:8px;align-items:center;flex-wrap:wrap">${first ? "" : showSwitch()}${lgBtn("wkNotes")}
          ${canPoints() ? `<button type="button" class="btn secondary small add-mine" data-act="place" aria-pressed="${W.placing}" ${canEdit && n && !(marked && !marked.info.boxes) ? "" : "disabled"}>${ICON.plus}${W.placing ? "לחצו על המקום בדף…" : "הערה משלי"}</button>` : ""}</span></div>
        ${mapHTML(A, s)}</div>
        ${lgBox("wkNotes")}
        <div class="wk-pages">${marked ? studentHTML(A, s, marked, notes, canEdit) : insteadLine(A, s) + besideHTML(A, s, pg, notes, canEdit)}
          ${historyHTML(A, s)}</div>
        ${waitingBar(canEdit)}
      </section>
      <aside class="rv-col wk-side">
        <div class="rv-col-head"><div class="rv-col-t"><small>${bare ? "הערות" : "ציון"}</small><h2>${bare ? "מצב הסעיפים" : "הציון של העבודה"}</h2></div><span style="margin-inline-start:auto">${lgBtn(bare ? "wkLevels" : "wkGrade")}</span></div>
        ${lgBox(bare ? "wkLevels" : "wkGrade")}
        <div class="rv-pane">
          ${first ? (noRv ? `<fieldset class="plain-set" disabled>${firstGradeHTML(A, s)}</fieldset>` : firstGradeHTML(A, s)) : `${bare ? "" : `<div class="wk-grade"><span class="big num">${num(s.score)}</span><span class="of">/ ${max}</span></div>`}
          ${rubric.length ? `<ul class="q-rows real">${rubric.map((r, i) => {
            const v = Number(q[i]), has = q[i] != null && Number.isFinite(v), lost = has && v < Number(r.points);
            if (bare) return `<li class="by-level" data-act="sec-go" data-i="${i}">${goTo(r, i)}<span>${levelHTML(q[i], r.points)} ${esc((NM.LEVELS[NM.levelOf(q[i], r.points)] || ["", ""])[1])}</span></li>`;
            return `<li class="${lost ? "lost" : ""}" data-act="sec-go" data-i="${i}">${goTo(r, i)}<span class="track"><i style="width:${has && r.points ? Math.max(0, Math.min(100, (100 * v) / r.points)) : 0}%"></i></span><span class="num">${num(q[i])} / ${num(r.points)}</span></li>`;
          }).join("")}</ul>` : ""}
          ${s.approved ? `<p class="hint" style="margin:0">${esc(editedTitle(s))}.</p>` : ""}
          ${A.coursePolicy ? handedHTML(A, s, canEdit && !held) : ""}
          <div class="wk-fb"><label for="wk-fb">משוב כללי לסטודנט (בעמוד הראשון של ה-PDF)</label><textarea id="wk-fb" rows="3" ${block || W.busy || noRv ? "disabled" : ""}>${esc(fb)}</textarea>
            ${fbDirty ? `<div class="fb-dirty"><span>המשוב השתנה ועוד לא נשמר.</span><button type="button" class="btn secondary small" data-act="fb-save" ${canEdit && !held ? "" : "disabled"}>שמור משוב</button><button type="button" class="link" data-act="fb-undo" style="background:none;border:0;padding:0">ביטול</button></div>` : ""}</div>`}
          ${NM.regradable(s, myName()) ? `<div class="wk-regrade"><button type="button" class="btn secondary" data-act="regrade-one" ${W.busy || held || R || S.grade.busy || gradeRunOf(A) || otherGradeRun(A) ? "disabled" : ""}>${ICON.grade}לבדוק שוב עם Claude</button>
            <p class="hint" style="margin:0">${bare ? "ההערות" : "הציון וההערות"} של העבודה יוחלפו בבדיקה החדשה</p></div>` : ""}
          <div class="wk-done">
            <button class="btn ${first ? "secondary" : "primary"}" data-act="wk-done" ${W.busy || held || R || noRv ? "disabled" : ""}>${W.busy ? ICON.spin : ICON.check}${seen ? "עברתי" : "סיימתי עם העבודה"}${next ? " · לבאה" : ""}</button>
            <p class="hint" style="margin:0">${R ? `קודם "שמור שוב": העבודה נשמרה רק בחלק מהמקומות.` : first ? `"סיימתי" רק רושם שעברת על העבודה. ${bare ? `הבדיקה נשמרת ב"שמור בדיקה" שלמעלה.` : `הציון נשמר ב"שמור ציון" שלמעלה.`}` : held ? esc(heldBy()) : esc(left)}</p>
          </div>
        </div>
      </aside>
    </div>`;
}

// "סיימתי עם העבודה": the feedback first (when it changed), then "עברתי" (POST api/new/reviewed), then the next work
async function workDone() {
  const W = S.work, A = asg(W.aid), s = curSub();
  if (!A || !s || W.busy) return;
  const why = heldBy();
  if (why) { toast(why, ICON.warn); return; }
  if (S.retry[workKey(A.id, s.id)]) { toast(`קודם "שמור שוב": העבודה נשמרה רק בחלק מהמקומות.`, ICON.warn); return; }
  const fb = S.fb[workKey(A.id, s.id)];
  if (fb !== undefined && fb !== (s.feedback ?? "")) {
    if (W.base == null) W.base = NM.subSig(s);
    if (!(await saveWork({ edits: {}, adds: [], feedback: fb }, "המשוב נשמר."))) return;
  }
  W.busy = true; render();
  try {
    const r = await NA.setReviewed({ course: A.courseFolder, assignment: A.folder, numbers: [s.id], seen: true });
    S.reviewed = reviewedOf(A, r);
  } catch (e) {
    W.busy = false; W.error = `"עברתי" לא נרשם: ${NA.describeError(e)}`; render();
    return;
  }
  W.busy = false;
  const next = W.ids[W.ids.indexOf(s.id) + 1];
  if (S.work !== W) { render(); return; }
  if (next) { S.work = { ...W, id: next, ...FRESH() }; toast(`עבודה ${s.id} סומנה "עברתי".`); render(); warmAround(A, W.ids, W.ids.indexOf(next)); }
  else { S.work = null; toast(`עבודה ${s.id} סומנה "עברתי". זו הייתה העבודה האחרונה ברשימה.`); render(); }
}

// "ביטול הסימון": the work was not finished after all. The sections marked one by one come back as they were
async function workUndone() {
  const W = S.work, A = asg(W.aid);
  if (!A || W.busy) return;
  W.busy = true; render();
  try { S.reviewed = reviewedOf(A, await NA.setReviewed({ course: A.courseFolder, assignment: A.folder, numbers: [W.id], seen: false })); }
  catch (e) { W.error = `הסימון לא בוטל: ${NA.describeError(e)}`; }
  W.busy = false; render();
}

// opens a work of the list (showWork: with no drawing, for whoever draws next)
export function showWork(A, id) {
  const v = visibleWorks(A).map((s) => s.id);
  S.work = { aid: A.id, id, ids: v.includes(id) ? v : NM.reviewable(A).map((s) => s.id), ...FRESH() };
  warmAround(A, S.work.ids, S.work.ids.indexOf(id));
}
export function openWork(A, id) {
  showWork(A, id);
  render();
}
// the arrows: another work of the same list
function anotherWork(id) {
  const W = S.work, why = openFirst();
  if (W.busy) return;
  if (why) { toast(why, ICON.warn); return; }
  S.work = { ...W, id, ...FRESH() };
  render();
  warmAround(asg(W.aid), W.ids, W.ids.indexOf(id));
}
// a click on a box or on its note: the note opens to be changed, and comes into view. Where nothing may be changed it is
// only marked. Words picked with the mouse (to copy them) are not a click
function pickNote(key, t) {
  if (t.closest("[data-note]") && String(getSelection() || "").trim()) return;
  const A = asg(S.work.aid), s = curSub();
  if (!canChange(A, s) || !openEdit(key)) { S.work.sel = key; render(); }
  document.querySelector(`[data-note="${key}"]`)?.scrollIntoView({ block: "nearest", behavior: "smooth" });
}
function backToList() {
  const W = S.work;
  if (!W || W.busy) return;
  const why = openFirst();
  if (why) { toast(why, ICON.warn); return; }
  S.work = null;
  render();
}

export const hooks = {
  click(t, e) {
    const W = S.work;
    if (t.closest(".rv-hist summary")) { S.histOpen = !S.histOpen; return true; }   // the details toggles by itself
    if (!W) return false;
    const arrow = t.closest("[data-goto]");
    if (arrow) { anotherWork(arrow.dataset.goto); return true; }
    const paper = t.closest("[data-paper]");
    if (paper && W.placing && !W.busy) { placeNote(paper, e); return true; }
    const mark = t.closest("[data-mark]");
    if (mark) { pickNote(mark.dataset.mark, t); return true; }
    const card = t.closest("[data-note]");
    if (card && !W.busy && !t.closest("a, button, .note-edit")) { pickNote(card.dataset.note, t); return true; }
    return false;
  },
  acts: {
    "wk-back": () => backToList(),
    "wk-done": () => { workDone(); },
    "wk-undone": () => { workUndone(); },
    "msg-close"() { const W = S.work; if (W) { W.error = ""; W.notice = ""; render(); } },
    "wk-show"(btn) { S.wkShow = btn.dataset.show; render(); },
    "fb-go"() { const t = document.querySelector("#wk-fb"); if (t) { t.scrollIntoView({ block: "center", behavior: "smooth" }); t.focus({ preventScroll: true }); } },
    "pages-retry"() { const W = S.work; if (W) { delete S.pages[workKey(W.aid, W.id)]; render(); } },
  },
};
