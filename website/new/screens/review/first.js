// The first grade of a work with no points yet, and "מה הוגש".
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { $, esc, num } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { freshState, loadFresh } from "../../core/loading.js";
import { render } from "../../core/router.js";
import { asg, S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { maxOf, workKey } from "../../parts/works.js";
import { curSub } from "./draft.js";
import { saved } from "./save.js";

// A work with no points per question yet (website/app.js: the manual check, saveReview).
// the form of a work, kept in S.first until saved: made from the work as it is (NM.firstDraft); one made on an older
// version of the work and never touched is made again
function firstOf(A, s) {
  const key = workKey(A.id, s.id), d = S.first[key];
  if (d && (d.changed || d.base === NM.subSig(s))) return d;
  return (S.first[key] = NM.firstDraft(A, s));
}
// "מה הוגש" on a graded work of an assignment whose Moodle grade is by what was handed in: the chips of the first grade
// (rv-handed), the grade that goes to Moodle, and a save through the same save as a note (saveWork -> POST api/review)
export function handedHTML(A, s, can) {
  const key = workKey(A.id, s.id), hd = S.hd[key], handed = hd ? hd.handed : NM.handedOf(A, s), groups = NM.courseGroups(A);
  if (!handed || !groups.length) return "";
  const course = hd ? NM.courseOf(A, s, hd) : s.courseGrade;
  const dis = can ? "" : "disabled";
  return `<div class="fg-handed wk-handed"><b>מה הוגש</b> <small class="muted">קובע את הציון במודל</small>
      <div class="row-start" role="group" aria-label="אילו שאלות הוגשו" style="margin-top:6px;gap:6px">${groups.map((g, gi) => {
        const n = g.at.filter((i) => handed[i]).length;
        return `<button type="button" class="btn ${n ? "secondary" : "ghost"} small" data-act="rv-handed" data-which="${gi}" aria-pressed="${n > 0}" title="${n ? "הוגשה. לחיצה מסמנת שלא הוגשה" : "לא הוגשה. לחיצה מסמנת שהוגשה"}" ${dis}>${n ? ICON.check : ICON.close}${esc(/^\d+$/.test(g.name) ? `שאלה ${g.name}` : g.name)}${n && n < g.at.length ? " (חלקית)" : ""}</button>`;
      }).join("")}<button type="button" class="link" data-act="rv-handed" data-which="all" style="background:none;border:0;padding:0" ${dis}>הכול הוגש</button></div>
      <p class="hint">הציון שיעלה למודל: <b class="num" id="wk-course">${course == null ? "—" : num(course)}</b> מתוך ${esc(maxOf(A))}${s.courseWhy && !hd ? ` · ${esc(s.courseWhy)}` : ""}.</p>
      ${hd ? `<div class="fb-dirty"><span>מה שסימנת כמוגש עוד לא נשמר.</span><button type="button" class="btn secondary small" data-act="rv-handed-save" ${dis}>שמור מה הוגש</button><button type="button" class="link" data-act="rv-handed-undo" style="background:none;border:0;padding:0" ${W_busy()}>ביטול</button></div>` : ""}</div>`;
}
const W_busy = () => (S.work && S.work.busy ? "disabled" : "");
const savesNow = (A) => (NM.noGrade(A) ? `"שמור בדיקה" שומר מיד במערכת: ההערות, ה-PDF המסומן והמשוב מתעדכנים, והעבודה נרשמת כמאושרת בשמך.`
  : `"שמור ציון" שומר מיד במערכת, כמו "שמור" בבדיקה הידנית באתר הנוכחי: הציון, ה-PDF המסומן והמשוב מתעדכנים, והציון נרשם כמאושר בשמך.`);
export function firstGradeHTML(A, s) {
  const d = firstOf(A, s), rubric = A.rubric || [], busy = S.work.busy, max = maxOf(A), bare = NM.noGrade(A);
  const course = NM.courseOf(A, s, d), groups = NM.courseGroups(A);
  const ready = !NM.firstCheck(A, d);
  const handed = A.coursePolicy && d.handed ? `<div class="fg-handed"><b>מה הוגש</b> <small class="muted">קובע את הציון במודל</small>
      <div class="row-start" role="group" aria-label="אילו שאלות הוגשו" style="margin-top:6px;gap:6px">${groups.map((g, gi) => {
        const n = g.at.filter((i) => d.handed[i]).length;
        return `<button type="button" class="btn ${n ? "secondary" : "ghost"} small" data-act="fg-handed" data-g="${gi}" aria-pressed="${n > 0}" title="${n ? "הוגשה. לחיצה מסמנת שלא הוגשה" : "לא הוגשה. לחיצה מסמנת שהוגשה"}" ${busy ? "disabled" : ""}>${n ? ICON.check : ICON.close}${esc(/^\d+$/.test(g.name) ? `שאלה ${g.name}` : g.name)}${n && n < g.at.length ? " (חלקית)" : ""}</button>`;
      }).join("")}<button type="button" class="link" data-act="fg-handed" data-g="all" style="background:none;border:0;padding:0" ${busy ? "disabled" : ""}>הכול הוגש</button></div>
      <p class="hint">הציון שיעלה למודל: <b class="num" id="fg-course">${course == null ? "—" : num(course)}</b> מתוך ${esc(max)}${s.courseWhy && !d.handedChanged ? ` · ${esc(s.courseWhy)}` : ""}. במטלה הזו הציון במודל נקבע לפי השאלות שהוגשו, לא לפי הניקוד.</p></div>` : "";
  return `<div class="first-grade" id="first-grade">
      <div class="banner wk-msg" style="margin:0 0 10px">${ICON.warn}<div>${bare ? `<b>בדיקה ידנית.</b> הבדיקה האוטומטית של העבודה הזו נכשלה או לא הסתיימה. בוחרים מצב לכל סעיף, ואפשר להוסיף הערה לכל סעיף ומשוב.` : `<b>ציון ראשון.</b> לעבודה הזו עוד אין ניקוד לכל סעיף (הבדיקה שלה נכשלה או לא הסתיימה). הציון ניתן כאן, כמו בבדיקה הידנית באתר הנוכחי: ניקוד לכל סעיף, הערה לכל סעיף ומשוב.`}</div></div>
      <div class="wk-grade" ${bare ? "hidden" : ""}><span class="big num" id="fg-total">${ready ? num(NM.gradeFor(A, d.points)) : "—"}</span><span class="of">/ ${max}</span></div>
      ${rubric.map((r, i) => `<div class="fg-q" style="padding:8px 0;border-bottom:1px solid var(--rule)">
        <div style="display:flex;align-items:center;gap:8px"><b style="flex:1">${esc(r.label)}</b>
          ${bare ? `<select data-fg-pt="${i}" aria-label="המצב של ${esc(r.label)}" ${busy ? "disabled" : ""}>${d.points[i] == null ? `<option value="" selected>בחרו מצב</option>` : ""}${Object.entries(NM.LEVELS).map(([k, [sign, name]]) =>
            `<option value="${NM.levelPoints(k, r.points, d.points[i])}" ${NM.levelOf(d.points[i], r.points) === k ? "selected" : ""}>${sign} ${name}</option>`).join("")}</select>` : `<span class="rpts"><input type="number" min="0" max="${esc(r.points)}" step="0.5" style="width:80px" data-fg-pt="${i}" aria-label="ניקוד ל${esc(r.label)}, מ-0 עד ${esc(r.points)}" value="${d.points[i] == null ? "" : esc(d.points[i])}" ${busy ? "disabled" : ""}><span>/ ${num(r.points)}</span></span>`}</div>
        <textarea rows="2" data-fg-comment="${i}" aria-label="הערה ל${esc(r.label)}" placeholder="הערה לסעיף (לא חובה)" style="margin-top:6px;width:100%;box-sizing:border-box" ${busy ? "disabled" : ""}>${esc(d.comments[i])}</textarea></div>`).join("")}
      ${handed}
      <div class="wk-fb"><label for="fg-fb">משוב כללי לסטודנט (בעמוד הראשון של ה-PDF)</label><textarea id="fg-fb" rows="3" data-fg-fb ${busy ? "disabled" : ""}>${esc(d.feedback)}</textarea></div>
      <div class="row-start" style="gap:8px">
        <button type="button" class="btn primary" data-act="fg-save" ${busy ? "disabled" : ""}>${busy ? ICON.spin : ICON.check}${busy ? "שומר…" : bare ? "שמור בדיקה" : "שמור ציון"}</button>
        <button type="button" class="link" data-act="fg-zero" style="background:none;border:0;padding:0" title="${bare ? "כל הסעיפים שגויים או חסרים" : "0 בכל הסעיפים"}${A.coursePolicy ? ", ושום שאלה לא נחשבת כמוגשת" : ""}" ${busy ? "disabled" : ""}>הגשה לא תקינה${bare ? "" : ": ציון 0"}</button></div>
      <p class="hint" id="fg-check">${esc(NM.firstCheck(A, d) || savesNow(A))}</p>
    </div>`;
}
// the parts of the form that follow a number typed, without drawing the page again (the field keeps its caret)
function firstLive(A, s, d) {
  const bad = NM.firstCheck(A, d), tot = $("#fg-total"), chk = $("#fg-check");
  if (tot) tot.textContent = bad ? "—" : num(NM.gradeFor(A, d.points));
  if (chk) chk.textContent = bad || savesNow(A);
}
// "שמור ציון": POST api/review with the form (NM.firstBody), on the work as the system has it now
async function saveFirst() {
  const W = S.work;
  if (!W || W.busy) return;
  const aid = W.aid, id = W.id, key = workKey(aid, id), d = S.first[key];
  let A = asg(aid), s = A && (A.subs || []).find((x) => x.id === id);
  if (!d || !A || !s) return;
  const bad = NM.firstCheck(A, d);
  if (bad) { W.error = `לא נשמר: ${bad}`; render(); return; }
  W.busy = true; W.error = ""; W.notice = "";
  render();
  let body = null;
  try {
    await freshState();
    A = asg(aid); s = A && (A.subs || []).find((x) => x.id === id);
    if (!s) { W.error = `עבודה ${id} כבר לא בתיקייה, ולכן שום דבר לא נשמר.`; delete S.first[key]; return; }
    if (NM.subSig(s) !== d.base || !NM.firstGrade(A, s)) {
      W.error = "העבודה השתנתה מאז שהתחלת לתת לה ציון (נבדקה, או נשמרה במחשב אחר), ולכן שום דבר לא נשמר. זו העבודה כמו שהיא עכשיו.";
      delete S.first[key];
      return;
    }
    body = NM.firstBody(A, s, d);
    const r = await NA.review(body);
    delete S.first[key];
    await saved(aid, id, body, r, "", false);
  } catch (e) {
    const why = NA.describeError(e), dot = /[.!?]$/.test(why) ? "" : ".";
    if (e.status === 0) { W.error = `לא נשמר: ${why}${dot} מה שכתבת נשאר כאן; שומרים שוב כשהמערכת עונה.`; return; }
    if (e.status === 409 && body && s) {  // written only partly: kept to save again, as a note's save
      S.retry[key] = { body, before: s, why: `${why}${dot}`, updated: (e.data && e.data.updated) || [] };
      delete S.first[key]; delete S.logs[key];
      await loadFresh();
      return;
    }
    W.error = `עבודה ${id} לא נשמרה: ${why}${dot} מה שכתבת נשאר פתוח.`;
    delete S.logs[key];
    await loadFresh();
  } finally {
    W.busy = false;
    render();
  }
}

// the form of the work that is open, or null
function firstOpen() {
  const W = S.work, A = W && asg(W.aid), s = A && curSub(), d = s && S.first[workKey(A.id, s.id)];
  return d ? { A, s, d } : null;
}
// "הציון אופס" and the chips of what was handed in
function firstSet(next) {
  const F = firstOpen();
  if (!F || S.work.busy) return false;
  S.first[workKey(F.A.id, F.s.id)] = { ...next(F.A, F.d), changed: true };
  render();
  return true;
}
const isFirstField = (t) => t.dataset.fgPt !== undefined || t.dataset.fgComment !== undefined || t.dataset.fgFb !== undefined;

export const hooks = {
  unsaved: () => Object.values(S.first).some((d) => d.changed),
  gone() { for (const k of NM.goneKeys(S.state, S.first)) delete S.first[k]; },
  // a number left: to half points within the question's points. The field shows the number kept; nothing is drawn again,
  // so the next field keeps its click
  change(t) {
    if (t.dataset.fgPt === undefined) return false;
    const F = firstOpen(), i = Number(t.dataset.fgPt);
    if (F && F.A.rubric[i]) {
      F.d.points[i] = NM.halfPoint(t.value, F.A.rubric[i].points); F.d.changed = true;
      t.value = F.d.points[i] == null ? "" : String(F.d.points[i]);
      firstLive(F.A, F.s, F.d);
    }
    return true;
  },
  // kept as typed; the total and the check follow without drawing the form again
  input(t) {
    if (!isFirstField(t)) return false;
    const F = firstOpen();
    if (!F) return true;
    if (t.dataset.fgPt !== undefined) {
      const v = t.value.trim() === "" ? null : Number(t.value);
      F.d.points[Number(t.dataset.fgPt)] = v != null && Number.isFinite(v) ? v : null;
    } else if (t.dataset.fgComment !== undefined) F.d.comments[Number(t.dataset.fgComment)] = t.value;
    else F.d.feedback = t.value;
    F.d.changed = true;
    firstLive(F.A, F.s, F.d);
    return true;
  },
  acts: {
    "fg-save": () => { saveFirst(); },
    "fg-handed": (btn) => { firstSet((A, d) => NM.handedSet(A, d, btn.dataset.g)); },
    "fg-zero"() {
      if (!firstSet((A, d) => NM.firstZero(d))) return;
      toast(`${NM.noGrade(firstOpen().A) ? "כל הסעיפים סומנו כשגויים או חסרים" : "הציון אופס"}. כדאי לכתוב במשוב הכללי למה ההגשה לא תקינה, ואז לשמור`);
      $("#fg-fb")?.focus({ preventScroll: true });
    },
  },
};
