// One work of the review: the page itself, moving between works, and "סיימתי עם העבודה".
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { lgBox, lgBtn } from "../../core/help.js";
import { esc, noteHTML, num, plural } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { openFirst } from "../../core/registry.js";
import { render } from "../../core/router.js";
import { mayNot } from "../../core/session.js";
import { asg, myName, S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { denyBanner, levelHTML } from "../../core/ui.js";
import { gradeRunOf, otherGradeRun } from "../../parts/runs.js";
import { boxStyle, canPoints, editedTitle, kindTitle, maxOf, pagesQ, seenSet, visibleWorks, workKey } from "../../parts/works.js";
import { curSub, fbOf, FRESH } from "./draft.js";
import { firstGradeHTML, handedHTML } from "./first.js";
import { historyHTML } from "./history.js";
import { noteEditHTML, placeNote } from "./note.js";
import { pagesFor, warmAround } from "./pages.js";
import { saveWork } from "./save.js";

// a change is open (an edit, a note being placed): leaving the work would drop it
const workBusy = () => S.work && (S.work.edit || S.work.placing || S.work.busy);

// the notes of a work, numbered by page and then from the top: the work's marks ("m<i>") and a note being placed ("new")
function notesOf(A, s) {
  const out = (s.marks || []).map((m, i) => ({ key: `m${i}`, i, m, page: Number(m.page), mine: false }));
  const e = S.work.edit, q = e && e.add && (A.rubric || [])[e.qi];
  if (e && e.add) out.push({ key: "new", m: { ...e.add, text: e.text, deduct: e.deduct, part: q ? q.label : "" }, page: e.add.page, mine: true });
  out.sort((a, b) => (a.page || 0) - (b.page || 0) || (Number(a.m.y0) || 0) - (Number(b.m.y0) || 0));
  out.forEach((x, k) => { x.n = k + 1; });
  return out;
}

export function workView() {
  const W = S.work, A = asg(W.aid), s = curSub(), rubric = A.rubric || [], short = NM.shortLabels(rubric.map((r) => r.label)), max = maxOf(A), bare = NM.noGrade(A);
  const at = W.ids.indexOf(s.id), prev = W.ids[at - 1], next = at >= 0 ? W.ids[at + 1] : undefined;
  const seen = seenSet(A).has(s.id), q = s.q || [], notes = notesOf(A, s), pg = pagesFor(A, s.id);
  const R = S.retry[workKey(A.id, s.id)];  // written only partly: nothing else is changed until it is saved again
  // no points per question yet (failed, never finished): a first grade from the form; the notes wait for it
  const first = !R && NM.firstGrade(A, s);
  const block = first || (R && NM.firstGrade(A, s)) ? "" : NM.saveBlock(A, s, q), noRv = mayNot("review");
  const canEdit = !block && !first && !W.busy && !R && !noRv;
  const fb = fbOf(A, s), fbDirty = fb !== (s.feedback ?? "");
  const qName = (part) => { const i = NM.questionOf(A, part); return i >= 0 ? rubric[i].label : (part || "בלי סעיף"); };
  const markHTML = (x) => `<div class="mk ${x.mine ? "mine" : ""} ${W.sel === x.key ? "sel" : ""}" data-mark="${x.key}" style="${boxStyle(x.m)}" title="${esc(NM.mathIsolated(x.m.text))}"><b>${x.n}</b></div>`;
  const noteCard = (x) => {
    const editing = W.edit && W.edit.key === x.key, ded = Number(x.m.deduct) || 0;
    return `<div class="note ${x.mine ? "mine" : ""} ${W.sel === x.key ? "sel" : ""}" data-note="${x.key}">
      <div class="note-top"><span class="note-n">${x.n}</span><span class="note-q">${esc(qName(x.m.part))}</span>${x.mine ? `<span class="note-who">שלך</span>` : ""}
        ${bare ? "" : `<span class="note-ded ${ded ? "" : "zero"}">${ded ? `−${num(ded)}` : "בלי הורדה"}</span>`}
        ${editing || !canEdit || W.edit ? "" : `<button type="button" class="plus" data-act="note-edit" data-key="${x.key}" title="שינוי ההערה${bare ? "" : ": טקסט ונקודות"}" aria-label="שינוי הערה ${x.n}">${ICON.plus}</button>`}</div>
      ${editing ? noteEditHTML(A, s, x) : `<p>${noteHTML(x.m.text) || `<span class="muted">(בלי טקסט)</span>`}</p>`}</div>`;
  };
  const imgOf = (p) => NA.pageUrl({ ...pagesQ(A, s.id), page: p, v: pg.v });
  const onPage = (p) => notes.filter((x) => x.page === p);
  const pagesHTML = pg === null ? `<div class="rv-page loading">${ICON.spin}טוען את העבודה…</div>`
    : pg.error ? `<div class="rv-page empty">העמודים לא נטענו: ${esc(pg.error)} <button class="btn secondary small" data-act="pages-retry">לנסות שוב</button></div>`
    : !pg.n ? `<div class="rv-page empty">אין בהגשה עמודים שאפשר להציג.</div>`
    : Array.from({ length: pg.n }, (_, k) => k + 1).map((p) => {
      const size = pg.sizes[p - 1];
      return `<div class="wk-page">
        <div class="paper real ${W.placing ? "placing" : ""}" data-paper="${p}">
          <img src="${esc(imgOf(p))}" alt="עבודה ${esc(s.id)}, עמוד ${p}" ${p === 1 ? 'fetchpriority="high"' : 'loading="lazy"'} draggable="false"${size ? ` style="aspect-ratio:${size[0]} / ${size[1]}"` : ""}>
          ${onPage(p).map(markHTML).join("")}
        </div>
        <div class="notes">${pg.n > 1 ? `<div class="page-no">עמוד ${p} מתוך ${pg.n}</div>` : ""}${onPage(p).map(noteCard).join("") || `<div class="notes-empty">אין הערות בעמוד ${p}</div>`}</div>
      </div>`;
    }).join("");
  // a mark on no page of the file (or a file that shows no pages): its note still shows, under the pages
  const stray = pg && !pg.error ? notes.filter((x) => !(x.page >= 1 && x.page <= pg.n)) : [];
  return `<div class="wk-head">
      <button type="button" class="wk-back" data-act="wk-back">${ICON.back}לכל העבודות</button>
      <h1>עבודה ${esc(s.id)}</h1>
      ${seen ? `<span class="st seen">${ICON.check}עברת עליה</span>` : `<span class="st todo">עוד לא עברת</span>`}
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
    ${rubric.length ? `<div class="rv-map" style="margin-bottom:10px"><span class="rv-map-t">סעיפים</span>${rubric.map((r, i) => {
      const c = notes.filter((x) => NM.questionOf(A, x.m.part) === i).length, lost = q[i] != null && Number(q[i]) < Number(r.points);
      return `<span class="qm ${lost ? "lost" : "full"}" title="${esc(r.label)}"><b>${esc(short[i])}</b>${bare ? levelHTML(q[i], r.points) : `<span class="num">${num(q[i])}/${num(r.points)}</span>`}${c ? `<em>${c}</em>` : ""}</span>`;
    }).join("")}</div>` : ""}
    <div class="wk-cols">
      <section class="rv-col wk-main">
        <div class="rv-col-head"><div class="rv-col-t"><small>העבודה</small><h2>${pg && pg.n ? `${plural(pg.n, "עמוד אחד", "עמודים")} · ` : ""}${plural(notes.length, "הערה אחת", "הערות")}</h2></div>
          <span style="margin-inline-start:auto;display:flex;gap:8px;align-items:center;flex-wrap:wrap">${lgBtn("wkNotes")}
          ${canPoints() ? `<button type="button" class="btn secondary small add-mine" data-act="place" aria-pressed="${W.placing}" ${canEdit && !W.edit && pg && pg.n ? "" : "disabled"}>${ICON.plus}${W.placing ? "לחצו על המקום בדף…" : "הערה משלי"}</button>` : ""}</span></div>
        ${lgBox("wkNotes")}
        <div class="wk-pages">${pagesHTML}
          ${stray.length ? `<div class="wk-page"><div class="notes-empty">${plural(stray.length, "הערה אחת שאין לה מקום", "הערות שאין להן מקום")} בעמודים שמוצגים</div><div class="notes">${stray.map(noteCard).join("")}</div></div>` : ""}
          ${historyHTML(A, s)}</div>
      </section>
      <aside class="rv-col wk-side">
        <div class="rv-col-head"><div class="rv-col-t"><small>${bare ? "הערות" : "ציון"}</small><h2>${bare ? "מצב הסעיפים" : "הציון של העבודה"}</h2></div><span style="margin-inline-start:auto">${lgBtn(bare ? "wkLevels" : "wkGrade")}</span></div>
        ${lgBox(bare ? "wkLevels" : "wkGrade")}
        <div class="rv-pane">
          ${first ? (noRv ? `<fieldset class="plain-set" disabled>${firstGradeHTML(A, s)}</fieldset>` : firstGradeHTML(A, s)) : `${bare ? "" : `<div class="wk-grade"><span class="big num">${num(s.score)}</span><span class="of">/ ${max}</span></div>`}
          ${rubric.length ? `<ul class="q-rows real">${rubric.map((r, i) => {
            const v = Number(q[i]), has = q[i] != null && Number.isFinite(v), lost = has && v < Number(r.points);
            if (bare) return `<li class="by-level"><b>${esc(r.label)}</b><span>${levelHTML(q[i], r.points)} ${esc((NM.LEVELS[NM.levelOf(q[i], r.points)] || ["", ""])[1])}</span></li>`;
            return `<li class="${lost ? "lost" : ""}"><b>${esc(r.label)}</b><span class="track"><i style="width:${has && r.points ? Math.max(0, Math.min(100, (100 * v) / r.points)) : 0}%"></i></span><span class="num">${num(q[i])} / ${num(r.points)}</span></li>`;
          }).join("")}</ul>` : ""}
          ${s.approved ? `<p class="hint" style="margin:0">${esc(editedTitle(s))}.</p>` : ""}
          ${A.coursePolicy ? handedHTML(A, s, canEdit && !W.edit && !W.placing) : ""}
          <div class="wk-fb"><label for="wk-fb">משוב כללי לסטודנט (בעמוד הראשון של ה-PDF)</label><textarea id="wk-fb" rows="3" ${block || W.busy || noRv ? "disabled" : ""}>${esc(fb)}</textarea>
            ${fbDirty ? `<div class="fb-dirty"><span>המשוב השתנה ועוד לא נשמר.</span><button type="button" class="btn secondary small" data-act="fb-save" ${canEdit && !W.edit ? "" : "disabled"}>שמור משוב</button><button type="button" class="link" data-act="fb-undo" style="background:none;border:0;padding:0">ביטול</button></div>` : ""}</div>`}
          ${NM.regradable(s, myName()) ? `<div class="wk-regrade"><button type="button" class="btn secondary" data-act="regrade-one" ${W.busy || W.edit || W.placing || R || S.grade.busy || gradeRunOf(A) || otherGradeRun(A) ? "disabled" : ""}>${ICON.grade}לבדוק שוב עם Claude</button>
            <p class="hint" style="margin:0">${bare ? "ההערות" : "הציון וההערות"} של העבודה יוחלפו בבדיקה החדשה</p></div>` : ""}
          <div class="wk-done">
            <button class="btn ${first ? "secondary" : "primary"}" data-act="wk-done" ${W.busy || W.edit || W.placing || R || noRv ? "disabled" : ""}>${W.busy ? ICON.spin : ICON.check}${seen ? "עברתי" : "סיימתי עם העבודה"}${next ? " · לבאה" : ""}</button>
            <p class="hint" style="margin:0">${R ? `קודם "שמור שוב": העבודה נשמרה רק בחלק מהמקומות.` : first ? `"סיימתי" רק רושם שעברת על העבודה. ${bare ? `הבדיקה נשמרת ב"שמור בדיקה" שלמעלה.` : `הציון נשמר ב"שמור ציון" שלמעלה.`}` : W.edit || W.placing ? "קודם שומרים או מבטלים את ההערה הפתוחה." : `"שמור" בהערה נשמר מיד במערכת. "סיימתי" רק רושם שעברת על העבודה${fbDirty ? ", ושומר קודם את המשוב" : ""}.`}</p>
          </div>
        </div>
      </aside>
    </div>`;
}

// "סיימתי עם העבודה": the feedback first (when it changed), then "עברתי" (POST api/new/reviewed), then the next work
async function workDone() {
  const W = S.work, A = asg(W.aid), s = curSub();
  if (!A || !s || workBusy()) return;
  if (S.retry[workKey(A.id, s.id)]) { toast(`קודם "שמור שוב": העבודה נשמרה רק בחלק מהמקומות.`, ICON.warn); return; }
  const fb = S.fb[workKey(A.id, s.id)];
  if (fb !== undefined && fb !== (s.feedback ?? "")) {
    if (W.base == null) W.base = NM.subSig(s);
    if (!(await saveWork({ edits: {}, adds: [], feedback: fb }, "המשוב נשמר."))) return;
  }
  W.busy = true; render();
  try {
    const r = await NA.setReviewed({ course: A.courseFolder, assignment: A.folder, numbers: [s.id], seen: true });
    S.reviewed = { aid: A.id, sig: NM.gradedSig(A), mine: new Set(r.mine || []), loading: false, error: "" };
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
function goTo(id) {
  const W = S.work, why = openFirst();
  if (W.busy) return;
  if (why) { toast(why, ICON.warn); return; }
  S.work = { ...W, id, ...FRESH() };
  render();
  warmAround(asg(W.aid), W.ids, W.ids.indexOf(id));
}
// a mark on the page: its note on the side comes into view
function showMark(key) {
  S.work.sel = key;
  render();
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
    if (arrow) { goTo(arrow.dataset.goto); return true; }
    const paper = t.closest("[data-paper]");
    if (paper && W.placing && !W.busy) { placeNote(paper, e); return true; }
    const mark = t.closest("[data-mark]");
    if (mark) { showMark(mark.dataset.mark); return true; }
    return false;
  },
  acts: {
    "wk-back": () => backToList(),
    "wk-done": () => { workDone(); },
    "msg-close"() { const W = S.work; if (W) { W.error = ""; W.notice = ""; render(); } },
    "pages-retry"() { const W = S.work; if (W) { delete S.pages[workKey(W.aid, W.id)]; render(); } },
  },
};
