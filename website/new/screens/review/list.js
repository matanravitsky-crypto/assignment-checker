// The list of the assignment's works (#review with no work open).
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { lgBox, lgBtn } from "../../core/help.js";
import { esc } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { route } from "../../core/registry.js";
import { render } from "../../core/router.js";
import { mayNot, person } from "../../core/session.js";
import { cur, S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { denyBanner, levelHTML } from "../../core/ui.js";
import { chooseView } from "../../parts/choose.js";
import { regradeQueueHTML } from "../../parts/regrade.js";
import { editedTitle, kindTitle, maxOf, reviewedOf, rvOf, seenSet, selSet, visibleWorks, workKey } from "../../parts/works.js";
import { upButtonHTML, uploadBanner } from "./upload-window.js";
import { openWork, showWork, workView } from "./work.js";

let openAfter = null;                                       // a work asked for from the copying panel: opened once the review page is up
const withFilters = (change) => { const A = cur(); if (A) { change(rvOf(A), A); render(); } };

export const hooks = {
  views: { review: reviewView },
  // another page: no work is open on it, except the one the copying panel asked for
  moved(now) {
    const want = openAfter, A = cur();
    openAfter = null;
    S.work = null;
    if (want && now === "review" && A) showWork(A, want);
  },
  click(t, e) {
    const A = cur();
    if (!A) return false;
    const one = t.closest("[data-sel]");
    if (one) { withFilters((V) => { V.sel[one.dataset.sel] = one.checked; }); return true; }
    if (t.closest("[data-sel-all]")) {
      withFilters((V) => visibleWorks(A).slice(0, V.show).forEach((s) => { V.sel[s.id] = t.checked; }));
      return true;
    }
    const chip = t.closest("[data-filter]");
    if (chip) { withFilters((V) => { V.filter = chip.dataset.filter; V.show = 30; }); return true; }
    const suspect = t.closest("[data-copy-open]");
    if (suspect) { e.preventDefault(); openAfter = suspect.dataset.copyOpen; location.hash = "#review"; return true; }
    const row = t.closest("[data-open]");
    if (row) { openWork(A, row.dataset.open); return true; }
    return false;
  },
  // a row of the table opens from the keyboard too
  key(e) {
    if ((e.key !== "Enter" && e.key !== " ") || !e.target.matches || !e.target.matches("tr[data-open]")) return false;
    e.preventDefault();
    const A = cur();
    if (A) openWork(A, e.target.dataset.open);
    return true;
  },
  input(t) {
    if (t.id !== "rv-q") return false;
    withFilters((V) => { V.q = t.value; V.show = 30; });
    return true;
  },
  acts: {
    "reviewed-retry"() { S.reviewed = null; render(); },
    more: () => withFilters((V) => { V.show += 30; }),
    "sel-clear": () => withFilters((V) => { V.sel = {}; }),
    finish() { withFilters((V) => { V.finished = true; }); if (cur()) toast("סיימת. עכשיו אפשר לפתוח את ההעלאה למודל."); },
    unfinish: () => withFilters((V) => { V.finished = false; }),
  },
};

// the prototype's chips; "נערכו" (not "שיניתי"): an approved work may be someone else's save
const RV_FILTERS = { all: "הכל", todo: "עוד לא עברתי", seen: "עברתי", person: "המערכת התלבטה", edited: "נערכו", sel: "סימנתי" };

// "עברתי" of this assignment: GET api/new/reviewed, once per assignment, again after "סיימתי עם העבודה" and when works were
// graded again (a new grade is one nobody went over yet: moodle/reviewed.py). The marks read before stay on screen meanwhile
function loadReviewed(A) {
  const sig = NM.gradedSig(A), had = S.reviewed && S.reviewed.aid === A.id ? S.reviewed : null;
  if (had && had.sig === sig) return;
  if (!NM.sees(person(), "works", A.courseFolder)) return;  // the server would refuse it (sees:works): never asked
  const aid = A.id;
  const mine = () => S.reviewed && S.reviewed.aid === aid && S.reviewed.sig === sig;
  S.reviewed = { aid, sig, mine: had ? had.mine : new Set(), sections: had ? had.sections : null, loading: true, error: "" };
  NA.reviewed({ course: A.courseFolder, assignment: A.folder }).then(
    (r) => { S.newApi = true; if (mine()) S.reviewed = { ...reviewedOf(A, r), sig }; },
    (e) => {
      // a system without /api/new/ is main's, which saves the points of a note but not its `deduct`: no points here
      if (e.status === 404) {
        S.newApi = false;
        if (!S.oldSaid) { S.oldSaid = true; toast("צריך עדכון של המערכת במחשב הזה כדי לשנות נקודות של הערה. בינתיים אפשר לשנות כאן את הטקסט של הערה או למחוק אותה.", ICON.warn); }
      }
      if (mine()) S.reviewed = { aid, sig, mine: new Set(), sections: null, loading: false, error: NA.describeError(e) };
    },
  ).then(() => { if (route() === "review") render(); });
}

function reviewView() {
  const A = cur();
  if (!A) return chooseView();
  // a viewer who does not see works and grades: one calm line, and no call for "עברתי", pages or notes
  if (!NM.sees(person(), "works", A.courseFolder)) return `<div class="page-head"><div><h1>סקירה והעלאה למודל</h1><p>${esc(A.title)}</p></div></div>
    ${denyBanner(NM.NO_WORKS)}`;
  loadReviewed(A);
  if (S.work && S.work.aid === A.id && (A.subs || []).some((s) => s.id === S.work.id)) return workView();
  const W = NM.reviewable(A), n = NM.countsOf(A);
  if (!W.length) return `<div class="page-head"><div><h1>סקירה והעלאה למודל</h1><p>${esc(A.title)}</p></div></div>
    <section class="panel"><div class="empty"><strong>עוד אין עבודות בדוקות בהגשה הזו</strong>אחרי הבדיקה, כל העבודות יופיעו כאן${NM.noGrade(A) ? "" : " עם ממוצע וחציון"}, ותוכלו לעבור עליהן ולתקן.
      <div style="margin-top:14px;display:flex;gap:10px;justify-content:center"><a class="btn secondary" href="#home">ללוח הבקרה</a></div></div></section>`;
  loadReviewed(A);
  const V = rvOf(A), seen = seenSet(A), sel = selSet(V), R = S.reviewed, g = NM.gradesOf(A), max = maxOf(A), bare = NM.noGrade(A);
  const counts = Object.fromEntries(NM.FILTERS.map((k) => [k, NM.filterWorks(W, { filter: k, query: "", seen, sel }).length]));
  const list = visibleWorks(A), shown = list.slice(0, V.show), seenN = W.filter((s) => seen.has(s.id)).length;
  const allSel = shown.length > 0 && shown.every((s) => V.sel[s.id]);
  const rubric = A.rubric || [], short = NM.shortLabels(rubric.map((r) => r.label));
  return `<header class="rv-top"><div><h1>סקירה והעלאה למודל</h1><p>${esc(A.title)}: ${W.length === 1 ? "העבודה הבדוקה" : `כל ${W.length} העבודות הבדוקות`}. עוברים, מתקנים ומוסיפים הערות.</p></div><span style="margin-inline-start:auto">${bare ? "" : lgBtn("rvStats")}</span></header>
    ${uploadBanner(A)}
    ${regradeQueueHTML(A)}
    ${n.graded && n.returned >= n.graded ? `<div class="done-banner">${ICON.check}<div><b>כל העבודות הבדוקות הוחזרו למודל.</b>שינוי בעבודה מכאן מעדכן את ${bare ? "ההערות" : "הציון"} ואת ה-PDF במערכת, והוא יעלה למודל בהחזרה הבאה.</div></div>` : ""}
    <div class="rv-stats">
      ${bare ? "" : `<div class="stat"><span class="stat-l">ממוצע</span><span class="stat-v num">${NM.mean(g) ?? "—"}</span><span class="stat-s">מתוך ${max}</span></div>
      <div class="stat"><span class="stat-l">חציון</span><span class="stat-v num">${NM.median(g) ?? "—"}</span><span class="stat-s">מתוך ${max}</span></div>`}
      <div class="rv-progress"><div class="rv-progress-top"><b>${R.loading ? "טוען מה שעברת עליו…" : `עברת על ${seenN} מתוך ${W.length}`}</b><small>${counts.person} שהמערכת התלבטה בהן · ${counts.edited} שנערכו</small></div>
        <div class="rv-meter"><i style="width:${W.length ? (100 * seenN) / W.length : 0}%"></i></div></div>
    </div>
    ${bare ? "" : lgBox("rvStats", true)}
    ${denyBanner(mayNot("upload"))}
    ${R.error ? `<div class="banner warn" role="alert">${ICON.warn}<div><b>לא נטען על מה עברת.</b> ${esc(R.error)}. הסינונים "עברתי" ו"עוד לא עברתי" ריקים עד שזה נטען.</div><button class="btn secondary small" data-act="reviewed-retry">לנסות שוב</button></div>` : ""}
    <section class="panel">
      <div class="rv-tools">
        <label class="search">${ICON.search}<input id="rv-q" type="search" placeholder="מספר עבודה" value="${esc(V.q)}" inputmode="numeric" aria-label="חיפוש לפי מספר עבודה"></label>
        <div class="chips">${NM.FILTERS.map((k) => `<button type="button" class="chip" data-filter="${k}" aria-pressed="${V.filter === k}">${k === "person" ? "⚑ " : ""}${RV_FILTERS[k]}<span class="c">${counts[k]}</span></button>`).join("")}</div>
        <span class="end">${lgBtn("rvTable")}
          ${V.finished ? `<span class="tag ok">סיימת · <button type="button" class="link" data-act="unfinish" style="background:none;border:0;padding:0">ביטול</button></span>`
            : `<button class="btn secondary" data-act="finish">${ICON.check}סיימתי</button>`}
          ${upButtonHTML(A, V)}
          ${lgBtn("rvUpload")}</span>
      </div>
      ${lgBox("rvTable")}${lgBox("rvUpload")}
      ${sel.size ? `<div class="sel-bar">נבחרו <b>${sel.size}</b> עבודות להעלאה חלקית · <button type="button" class="link" data-act="sel-clear">ניקוי הבחירה</button></div>` : ""}
      <div class="table-wrap"><table class="rv-table"><thead><tr>
        <th class="cb"><input type="checkbox" data-sel-all ${allSel ? "checked" : ""} aria-label="סמן את כל העבודות שמוצגות"></th>
        <th>עבודה</th><th>${bare ? "סעיפים תקינים" : "ציון"}</th><th>${bare ? "סעיפים עם מה לתקן" : "סעיפים שירדו בהם נקודות"}</th><th>הערות</th><th>צריך אדם</th><th>מצב</th></tr></thead><tbody>
        ${shown.map((s) => {
          const lost = rubric.map((q, i) => (s.q && Number(s.q[i]) < Number(q.points) ? short[i] : "")).filter(Boolean);
          const part = ((R.sections && R.sections[s.id]) || []).filter((l) => rubric.some((q) => q.label === l)).length;
          const [ok, all] = NM.okSections(A, s), low = !bare && s.score != null && Number(s.score) < 0.6 * max;
          return `<tr class="clickable ${V.sel[s.id] ? "sel" : ""}" data-open="${esc(s.id)}" tabindex="0" role="button" aria-label="פתיחת עבודה ${esc(s.id)}">
            <td class="cb"><input type="checkbox" data-sel="${esc(s.id)}" ${V.sel[s.id] ? "checked" : ""} aria-label="סמן את עבודה ${esc(s.id)}"></td>
            <td class="wn">${esc(s.id)}</td>
            <td class="gr ${low ? "low" : ""} num">${s.score != null && bare ? (all ? `${ok}<small>/${all}</small>` : "—") : s.score != null ? `${esc(s.score)}<small>/${max}</small>` : `<span class="muted">—</span>`}</td>
            <td><div class="lost-qs">${lost.map((x) => `<span>${esc(x)}${bare ? ` ${levelHTML(s.q[short.indexOf(x)], rubric[short.indexOf(x)].points)}` : ""}</span>`).join("") || `<span class="muted" style="background:none;color:var(--ink-3)">—</span>`}</div></td>
            <td class="num">${(s.marks || []).length}</td>
            <td>${NM.needsPerson(s) ? `<span class="flag-i" title="${esc(s.failed || s.review || "")}">${ICON.flag}${esc(kindTitle(s))}</span>`
              : NM.flagged(s) ? `<span class="kind-was" title="${esc(s.failed || s.review || "")}">סומנה: ${esc(kindTitle(s))}</span>` : ""}</td>
            <td>${seen.has(s.id) ? `<span class="st seen">${ICON.check}עברתי</span>` : part ? `<span class="st part" title="סעיפים שסימנת &quot;נבדק&quot; בעבודה הזו">${part} מתוך ${rubric.length} סעיפים</span>` : `<span class="st todo">עוד לא</span>`}${s.status === "returned" ? ` <span class="st up" title="ה-PDF המסומן עלה למודל">${ICON.upload}עלתה</span>` : ""}${s.approved ? ` <span class="edited" title="${esc(editedTitle(s))}">· נערכה</span>` : ""}${S.retry[workKey(A.id, s.id)] ? ` <span class="tag warn" title="${esc(NM.partialTitle(NM.partialSaved(S.retry[workKey(A.id, s.id)])))} בעבודה לוחצים &quot;שמור שוב&quot;">נשמרה חלקית</span>` : ""}</td></tr>`;
        }).join("") || `<tr><td colspan="7"><div class="empty slim">אין עבודות שמתאימות לסינון.</div></td></tr>`}
      </tbody></table></div>
      ${list.length > shown.length ? `<div class="more-rows"><button class="btn secondary small" data-act="more">הצג עוד ${Math.min(30, list.length - shown.length)} (מוצגות ${shown.length} מתוך ${list.length})</button></div>` : ""}
    </section>`;
}
