// The step "5 עבודות לדוגמה": works graded by the draft, to see it at work before it is approved.
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { esc, noteHTML, num, when } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { route } from "../../core/registry.js";
import { render } from "../../core/router.js";
import { person } from "../../core/session.js";
import { cur, S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { readyStep } from "../../parts/ready.js";
import { boxStyle, pagesFrom, pagesQ, workKey } from "../../parts/works.js";
import { rbDraftHTML, rbStepFoot } from "./common.js";
import { barHeight, rbDo } from "./engine.js";
import { rmOpen } from "./remarks.js";

// GET/POST api/new/rubric/samples (rubric/samples.py).
// the results of the last run on this computer (by work number only); read when the phase shows and again when a run ends
async function smLoad(A) {
  const keep = S.sm.aid === A.id;
  S.sm = { aid: A.id, data: keep ? S.sm.data : null, error: "", loading: true, open: keep ? S.sm.open : null, text: keep ? S.sm.text : {}, run: keep && S.sm.run };
  const M = S.sm;
  try { M.data = await NA.samples(A); }
  catch (e) { M.error = NA.describeError(e); }
  finally { if (S.sm === M) { M.loading = false; if (route() === "rubric") render(); } }
}
// the pages of a sample work (GET api/pages, the submission as it is in the folder; the marked PDF stays on the computer that graded)
function smPages(A, n) {
  const key = workKey(A.id, n), known = S.pages[key];
  if (known !== undefined) return known;
  S.pages[key] = null;
  NA.pages(pagesQ(A, n)).then(
    (r) => { S.pages[key] = pagesFrom(r); },
    (e) => { S.pages[key] = { n: 0, sizes: [], v: "", error: NA.describeError(e) }; },
  ).then(() => { if (route() === "rubric" && S.sm.open === n) render(); });
  return null;
}
// why a run cannot start here now, in one line ("" = it may)
function smBlock(r, n) {
  if (!n) return "אין עבודות לבדוק: עוד לא נמשכו עבודות";
  if (readyStep().step !== "ok") return "Claude Code לא מוכן במחשב הזה (למעלה)";
  if (r.lock) return "מחשב אחר עובד עכשיו על המכוון של המטלה";
  return S.rb.busy ? "רגע, הפעולה הקודמת עוד רצה" : "";
}
export function rbSamplesHTML(r) {
  const A = cur(), M = S.sm, sv = r.samples || {}, j = r.job || {};
  const head = rbDraftHTML(r, "עבודות (קודם כול כאלה שהבנייה לא קראה) נבדקות כאן לפי הטיוטה, בדיוק כמו שהבדיקה תבדוק אותן אחרי האישור. שום ציון לא נשמר ושום דבר לא נכתב לתיקיית המטלה.");
  if (j.running && j.kind === "samples") {
    const line = j.message || "בודקים עבודות לדוגמה…";
    const bar = j.total ? `<progress max="${esc(j.total)}" value="${esc(j.current)}" aria-label="${esc(line)}"></progress>` : "";
    const stop = S.rb.stopAsked ? `<p class="hint">העצירה התבקשה: העבודות שכבר התחילו מסתיימות ונשמרות, ואחרות לא מתחילות.</p>`
      : `<div class="rb-acts"><button class="btn secondary small" data-act="sm-stop" ${S.rb.busy ? "disabled" : ""}>עצירה</button></div>`;
    return `${head}<div class="banner" role="status">${ICON.spin}<div>${esc(line)}</div></div>${bar}${stop}
      <p class="hint">אפשר לצאת מהעמוד: הבדיקה ממשיכה, והדף מתעדכן כשחוזרים.</p>`;
  }
  const data = A && M.aid === A.id ? M.data : null, results = (data && data.results) || [];
  const open = M.open && results.find((x) => x.number === M.open);
  if (open) return smWorkHTML(A, r, open);
  const rows = NM.sampleRows(results), next = sv.next || [], why = smBlock(r, next.length);
  const failed = Object.entries(sv.failed || {});
  const ran = NM.sampleRunState(sv, j);
  const notes = [
    ran === "touched" ? `<div class="banner warn" role="alert">${ICON.warn}<div><b>התוצאות נשמרו, אבל בזמן הריצה משהו שינה את קבצי הבדיקה של העבודות האלה</b> (ציון, הערות, קובץ מסומן או "לקחתי"; אולי בדיקה אמיתית שלהן, כאן או במחשב אחר). כדאי לבדוק מה השתנה, או לבדוק שוב.</div></div>` : "",
    ran === "error" ? `<div class="banner warn" role="alert">${ICON.warn}<div>הבדיקה האחרונה לא הסתיימה: ${esc(sv.error || j.error)}</div></div>` : "",
    ran === "interrupted" ? `<div class="banner warn" role="alert">${ICON.warn}<div><b>הריצה נקטעה</b> לפני שכל העבודות נבדקו (המחשב נסגר או נרדם, או שהמערכת הופעלה מחדש). מוצגות רק העבודות שנבדקו; אפשר לבדוק שוב.</div></div>` : "",
    M.error ? `<div class="banner warn" role="alert">${ICON.warn}<div>העבודות לדוגמה לא נקראו: ${esc(M.error)}</div></div>` : "",
    rows.length && sv.older ? `<div class="banner warn">${ICON.warn}<div>הטיוטה השתנתה מאז שהעבודות האלה נבדקו, ולכן הציונים כאן לפי טיוטה קודמת. אפשר לבדוק שוב.</div></div>` : "",
    failed.length ? `<p class="hint">לא נבדקו: ${failed.map(([n, e]) => `עבודה ${esc(n)} (${esc(e)})`).join(" · ")}</p>` : "",
    ran === "stopped" ? `<p class="hint">הבדיקה נעצרה לפני שכל העבודות נבדקו.</p>` : "",
  ].join("");
  const grid = M.loading && !data ? `<div class="banner">${ICON.spin}<div>קורא את העבודות לדוגמה…</div></div>`
    : rows.length ? `<div class="banner" style="margin-bottom:12px">${ICON.check}<div>בדיקת ניסיון: ${rows.length === 1 ? "עבודה אחת נבדקה" : `${rows.length} עבודות נבדקו`} לפי הטיוטה${sv.by ? `, ${esc(sv.by)}` : ""}${sv.at ? ` ב-${esc(when(sv.at))}` : ""}. לוחצים על עבודה כדי לראות אותה עם הסימונים.</div></div>
      <div class="samples">${rows.map((x) => {
        const res = results.find((y) => y.number === x.number) || {};
        return `<button type="button" class="sample" data-act="sm-open" data-n="${esc(x.number)}" aria-label="עבודה ${esc(x.number)}${NM.noGrade(cur()) ? "" : `, ציון ${esc(num(x.grade))}`}">
          <span class="sn">עבודה ${esc(x.number)}</span>${NM.noGrade(cur()) ? "" : `<span class="sg num">${esc(num(x.grade))}<small> / ${esc(num(res.max_grade ?? 100))}</small></span>`}
          <span class="ss">${x.flagged ? "⚑ " : ""}${x.notes === 1 ? "הערה אחת" : `${x.notes} הערות`} · לפתוח</span></button>`;
      }).join("")}</div>`
    : `<p class="lead-line" style="margin:0 0 6px">עוד לא נבדקו עבודות לדוגמה לפי הטיוטה הזו.</p>`;
  const run = `<div class="rb-run" style="margin-top:14px">
      ${next.length ? `<p class="hint" style="margin:0">${rows.length ? "ריצה חדשה תחליף את הקודמת. " : ""}ייבדקו ${next.length === 1 ? "עבודה" : `${next.length} עבודות`}: ${next.map((n) => `<span class="num">${esc(n)}</span>`).join(", ")}</p>
      ${NM.samplesSeenLine(sv) ? `<p class="hint">${esc(NM.samplesSeenLine(sv))}</p>` : ""}
      <p class="hint">עלות: <b><bdi>${esc(NM.SAMPLE_COST)}</bdi></b>, מהמנוי של Claude שלך (נשאלים לפני).</p>` : ""}
      <div class="rb-acts"><button class="btn ${rows.length ? "secondary" : "primary"}" data-act="sm-run" ${why ? `disabled title="${esc(why)}"` : ""}>${rows.length ? "לבדוק שוב" : `לבדוק ${next.length === 1 ? "עבודה אחת" : `${next.length} עבודות`} לדוגמה`}</button>${why ? `<span class="hint" style="margin:0">${esc(why)}</span>` : ""}</div></div>`;
  return `${head}${notes}${grid}${run}${rbStepFoot([["dilemmas", "← חזרה לדילמות"], ["approve", rows.length ? "המשך לאישור" : "דלג לאישור", !!rows.length]])}`;
}
// one sample work, read only: its pages with the marks of the draft's grading, the points per question, and under each question
// "מה לא נכון כאן?", a remark on the rubric (source "sample") that waits in the approve step for the next round
function smWorkHTML(A, r, res) {
  const M = S.sm, pg = smPages(A, res.number), qs = res.questions || [], pts = res.points || [];
  const marks = NM.sampleMarks(res), labels = qs.map((q) => q.label);
  const qName = (part) => (part && labels.includes(part) ? part : part || "בלי סעיף");
  const markHTML = (x) => `<div class="mk" style="${boxStyle(x.m)}" title="${esc(NM.mathIsolated(x.m.text))}"><b>${x.n}</b></div>`;
  const noteCard = (x) => {
    const ded = Number(x.m.deduct) || 0;
    return `<div class="note"><div class="note-top"><span class="note-n">${x.n}</span><span class="note-q">${esc(qName(x.m.part))}</span>
      ${NM.noGrade(A) ? "" : `<span class="note-ded ${ded ? "" : "zero"}">${ded ? `−${num(ded)}` : "בלי הורדה"}</span>`}</div><p>${noteHTML(x.m.text) || `<span class="muted">(בלי טקסט)</span>`}</p></div>`;
  };
  const imgOf = (p) => NA.pageUrl({ ...pagesQ(A, res.number), page: p, v: pg.v });
  const onPage = (p) => marks.filter((x) => x.page === p);
  const pagesHTML = pg === null ? `<div class="rv-page loading">${ICON.spin}טוען את העבודה…</div>`
    : pg.error ? `<div class="rv-page empty">העמודים לא נטענו: ${esc(pg.error)}</div>`
    : !pg.n ? `<div class="rv-page empty">אין בהגשה עמודים שאפשר להציג.</div>`
    : Array.from({ length: pg.n }, (_, k) => k + 1).map((p) => {
      const size = pg.sizes[p - 1];
      return `<div class="wk-page">
        <div class="paper real"><img src="${esc(imgOf(p))}" alt="עבודה ${esc(res.number)}, עמוד ${p}" ${p === 1 ? 'fetchpriority="high"' : 'loading="lazy"'} draggable="false"${size ? ` style="aspect-ratio:${size[0]} / ${size[1]}"` : ""}>
          ${onPage(p).map(markHTML).join("")}</div>
        <div class="notes">${pg.n > 1 ? `<div class="page-no">עמוד ${p} מתוך ${pg.n}</div>` : ""}${onPage(p).map(noteCard).join("") || `<div class="notes-empty">אין הערות בעמוד ${p}</div>`}</div>
      </div>`;
    }).join("");
  const stray = pg && !pg.error ? marks.filter((x) => !(x.page >= 1 && x.page <= pg.n)) : [];
  const qCards = qs.map((q, i) => {
    const t = M.text[smKey(i)] || "", why = NM.remarkCheck(t), lost = pts[i] != null && Number(pts[i]) < Number(q.points);
    const comment = (res.comments || [])[i], unsure = (res.unsure || [])[i];
    return `<div class="note" style="border-inline-start-color:${lost ? "var(--red)" : "var(--ok)"}">
      <div class="note-top"><span class="note-q"><b>${esc(q.label)}</b></span>${NM.noGrade(A) ? `<span>${(NM.LEVELS[NM.levelOf(pts[i], q.points)] || ["—"])[0]}</span>` : `<span class="num" dir="ltr">${esc(num(pts[i]))}/${esc(num(q.points))}</span>`}${unsure ? `<span class="note-who">לא בטוח</span>` : ""}</div>
      ${comment ? `<p>${noteHTML(comment)}</p>` : ""}
      ${rmOpen(S.rb.data || {}).filter((x) => x.source === "sample" && x.number === res.number && x.q === q.label).map((x) => `<p class="hint" dir="auto">${ICON.check} ההערה שלכם: ${noteHTML(x.text)}</p>`).join("")}
      <label class="tb-note">מה לא נכון כאן?<textarea class="tb-in" rows="2" dir="auto" maxlength="${NM.REMARK_MAX}" data-sm-q="${i}" placeholder="מה במכוון צריך להשתנות כדי שהסעיף ייבדק נכון, ולמה">${esc(t)}</textarea></label>
      <div class="rb-acts" style="margin-top:6px"><button class="btn secondary small" data-act="sm-remark" data-i="${i}" ${why || S.rb.busy ? "disabled" : ""} title="${esc(why)}">הוספה להערות על המכוון</button></div></div>`;
  }).join("");
  return `<div class="wk-head">
      <button type="button" class="wk-back" data-act="sm-back">${ICON.back}לכל העבודות לדוגמה</button>
      <h1>עבודה ${esc(res.number)}</h1><span class="st todo">לפי הטיוטה, לקריאה בלבד</span>
      ${NM.noGrade(A) ? "" : `<span class="num" dir="ltr" style="margin-inline-start:auto;font-weight:700">${esc(num(res.grade))} / ${esc(num(res.max_grade ?? 100))}</span>`}
    </div>
    <p class="hint" style="margin:0 0 10px">כך הבדיקה תבדוק את העבודה הזו אחרי שהטיוטה תאושר. ${NM.noGrade(A) ? "התוצאה לא נשמרת" : "הציון לא נשמר"} בשום מקום. משהו לא נכון? כותבים מתחת לסעיף, וזה נכנס להערות על המכוון שבשלב האישור.</p>
    ${res.review || res.not_graded ? `<div class="rv-issue" style="margin-bottom:10px"><span class="rv-kind">⚑ הבדיקה הייתה שולחת אותה לאדם</span><p>${esc(res.not_graded || res.review)}</p></div>` : ""}
    ${res.feedback ? `<p class="hint fb-text"><b>המשוב לסטודנט:</b>\n${noteHTML(res.feedback.trim())}</p>` : ""}
    <div class="notes" style="margin-bottom:12px">${qCards}</div>
    <div class="wk-pages">${pagesHTML}${stray.length ? `<div class="notes"><div class="page-no">הערות בלי מקום בעמודים</div>${stray.map(noteCard).join("")}</div>` : ""}</div>
    ${rbStepFoot([["approve", "המשך לאישור", true]])}`;
}
const smRun = () => {
  const r = S.rb.data || {}, next = (r.samples || {}).next || [];
  if (smBlock(r, next.length) || !confirm(NM.samplesAsk(next.length))) return;
  rbDo("samples", async (A) => { await NA.rubricSamples(A, next); S.rb.stopAsked = false; S.sm.open = null; toast("הבדיקה התחילה. אפשר לצאת מהעמוד."); });
};
const smStop = () => rbDo("stop", async (A) => {
  const got = await NA.rubricStop(A);
  S.rb.stopAsked = !!got.stopped;
  toast(got.stopped ? "העצירה התבקשה: העבודות שכבר התחילו מסתיימות ונשמרות." : "שום בדיקה לא רצה כאן.", got.stopped ? undefined : ICON.warn);
});
const smKey = (i) => `${S.sm.open}|${i}`;                             // a remark typed belongs to its work and its question
function smRemark(i) {
  const A = cur(), res = ((S.sm.data || {}).results || []).find((x) => x.number === S.sm.open), q = res && (res.questions || [])[i];
  if (!A || !res || !q || S.rb.busy) return;
  const key = smKey(i), text = S.sm.text[key] || "", why = NM.remarkCheck(text);
  if (why) { toast(why, ICON.warn); return; }
  const body = NM.remarkBody(A, { text, number: res.number, q: q.label }, "sample");
  rbDo("remark", async () => { await NA.addRemark(body); S.sm.text[key] = ""; toast("ההערה נוספה להערות על המכוון, והיא מחכה בשלב האישור."); });
}

// "מה לא נכון כאן?" under a question of a sample work: kept as typed, the button follows
function smTyped(i, text) {
  S.sm.text[smKey(i)] = text;
  const add = document.querySelector(`[data-act="sm-remark"][data-i="${i}"]`), why = NM.remarkCheck(text) || NM.actDenied(person(), "sm-remark");
  if (add) { add.disabled = !!why || !!S.rb.busy; add.title = why; }
}
// to the box of the remarks, further down the same page
function toRemarks() {
  const b = document.querySelector(".rm-box");
  if (b) window.scrollTo({ top: b.getBoundingClientRect().top + window.scrollY - barHeight() - 12, behavior: "smooth" });
}

export const hooks = {
  rubricRead(A, phase) {
    const job = (S.rb.data || {}).job, runs = !!(job && job.running && job.kind === "samples");
    if (route() === "rubric" && phase === "samples" && (S.sm.aid !== A.id || (S.sm.run && !runs))) smLoad(A);   // and again when a run ended
    if (S.sm.aid === A.id) S.sm.run = runs;
  },
  input(t) {
    if (t.dataset.smQ === undefined) return false;
    smTyped(t.dataset.smQ, t.value);
    return true;
  },
  acts: {
    "sm-run": () => { smRun(); },
    "sm-stop": () => { smStop(); },
    "sm-open"(btn) { S.sm.open = btn.dataset.n; render(); window.scrollTo(0, 0); },
    "sm-back"() { S.sm.open = null; render(); },
    "sm-remark": (btn) => { smRemark(Number(btn.dataset.i)); },
    "rm-jump": () => toRemarks(),
  },
};
