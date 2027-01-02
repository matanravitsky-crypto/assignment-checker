// The rounds of five works: the committee grades 5 by the draft, the person opens them and writes what is not right, the rubric changes by
// the remarks and the committee takes 5 more, until the person is happy and goes on to the approval (Matan, 2027-01-02).
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { esc, noteHTML, num, pretty, when } from "../../core/html.js";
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
import { rmAddHTML, rmKeep, rmListHTML, rmOpen, rmTypedNow } from "./remarks.js";

// GET/POST api/new/rubric/samples (rubric/samples.py), and next: the remarks to the committee and then the works (dashboard/new_rubric_jobs.py).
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
// what is typed under the works and was not added yet: it is a remark like the others, and goes with them
const smTypedList = () => Object.entries(S.sm.text || {}).filter(([, text]) => !NM.remarkCheck(text)).map(([key, text]) => {
  const [number, i] = key.split("|"), res = ((S.sm.data || {}).results || []).find((x) => x.number === number), q = res && (res.questions || [])[i];
  return q ? { key, number, q: q.label, text } : null;
}).filter(Boolean);
// sends them as remarks; the ids they got
export async function smKeep(A) {
  const ids = [];
  for (const x of S.sm.aid === A.id ? smTypedList() : []) {
    const got = await NA.addRemark(NM.remarkBody(A, x, "sample"));
    S.sm.text[x.key] = "";
    if (got.remark) ids.push(got.remark.id);
  }
  return ids;
}
// the remarks that go with the next round: the open ones and the typed ones (an imported rubric has no table, so none of them can)
const smWaiting = (r) => (NM.noRound(r) ? 0 : rmOpen(r).length + smTypedList().length + rmTypedNow());
const smMine = (r, n) => rmOpen(r).filter((x) => x.source === "sample" && x.number === n).length + smTypedList().filter((x) => x.number === n).length;
const listHTML = (title, lines) => (lines.length ? `<h5 style="margin:10px 0 4px">${title}</h5><ul class="rm-asks">${lines.map((l) => `<li dir="auto">${pretty(l)}</li>`).join("")}</ul>` : "");
// what the last round of remarks changed in the rubric
function changesHTML(r) {
  const c = NM.roundChanges((r.rounds || []).slice(-1)[0]);
  return c && (c.done.length || c.left.length || c.asks.length) ? `<div class="dl-card">${listHTML("מה השתנה במכוון לפי ההערות שלך", c.done)}${listHTML("לא נכנס למכוון", c.left)}${listHTML("הוועדה שואלת", c.asks)}</div>` : "";
}
// the works of the round, each a button that opens it
function gridHTML(r, rows, results) {
  const bare = NM.noGrade(cur());
  return `<div class="samples">${rows.map((x) => {
    const res = results.find((y) => y.number === x.number) || {}, mine = smMine(r, x.number);
    return `<button type="button" class="sample ${mine ? "seen" : ""}" data-act="sm-open" data-n="${esc(x.number)}" aria-label="עבודה ${esc(x.number)}${bare ? "" : `, ציון ${esc(num(x.grade))}`}">
      <span class="sn">עבודה ${esc(x.number)}</span>${bare ? "" : `<span class="sg num">${esc(num(x.grade))}<small> / ${esc(num(res.max_grade ?? 100))}</small></span>`}
      <span class="ss">${mine ? `${ICON.check}${mine === 1 ? "הערה אחת שלך" : `${mine} הערות שלך`}` : `${x.flagged ? "⚑ " : ""}${x.notes === 1 ? "הערה אחת" : `${x.notes} הערות`} · לפתוח`}</span></button>`;
  }).join("")}</div>`;
}
// what went wrong in the last round of works, if something did
function troubleHTML(sv, j, rows) {
  const ran = NM.sampleRunState(sv, j), failed = Object.entries(sv.failed || {});
  const warn = (html) => `<div class="banner warn" role="alert">${ICON.warn}<div>${html}</div></div>`;
  return [
    ran === "touched" ? warn(`<b>התוצאות נשמרו, אבל בזמן הריצה משהו שינה את קבצי הבדיקה של העבודות האלה</b> (ציון, הערות, קובץ מסומן או "לקחתי"; אולי בדיקה אמיתית שלהן, כאן או במחשב אחר). כדאי לבדוק מה השתנה.`) : "",
    ran === "error" ? warn(`הסבב לא הסתיים: ${esc(sv.error || j.error)}`) : "",
    ran === "interrupted" ? warn("<b>הריצה נקטעה</b> לפני שכל העבודות נבדקו (המחשב נסגר או נרדם, או שהמערכת הופעלה מחדש). מוצגות רק העבודות שנבדקו.") : "",
    S.sm.error ? warn(`העבודות לא נקראו: ${esc(S.sm.error)}`) : "",
    rows.length && sv.older ? `<div class="banner warn">${ICON.warn}<div>הטיוטה השתנתה מאז שהעבודות האלה נבדקו.</div></div>` : "",
    failed.length ? `<p class="hint">לא נבדקו: ${failed.map(([n, e]) => `עבודה ${esc(n)} (${esc(e)})`).join(" · ")}</p>` : "",
    ran === "stopped" ? `<p class="hint">הסבב נעצר לפני שכל העבודות נבדקו.</p>` : "",
  ].join("");
}
export function rbSamplesHTML(r) {
  const A = cur(), M = S.sm, sv = r.samples || {}, j = r.job || {}, D = r.dilemmas || {};
  if (j.running && j.kind === "samples") {
    const line = NM.jobLine(j) || "הוועדה עוברת על העבודות…";
    const bar = j.total ? `<progress max="${esc(j.total)}" value="${esc(j.current)}" aria-label="${esc(line)}"></progress>` : "";
    const stop = S.rb.stopAsked ? `<p class="hint">העצירה התבקשה: מה שכבר התחיל מסתיים ונשמר.</p>`
      : `<div class="rb-acts"><button class="btn secondary small" data-act="sm-stop" ${S.rb.busy ? "disabled" : ""}>עצירה</button></div>`;
    return `<div class="banner" role="status">${ICON.spin}<div>${esc(line)}</div></div>${bar}${stop}<p class="hint">אפשר לצאת מהעמוד.</p>`;
  }
  const data = A && M.aid === A.id ? M.data : null, results = (data && data.results) || [];
  const open = M.open && results.find((x) => x.number === M.open);
  if (open) return smWorkHTML(A, r, open, results);
  const rows = NM.sampleRows(results), next = sv.next || [], why = smBlock(r, next.length), remarks = smWaiting(r), seen = NM.samplesSeenLine(sv);
  const head = rbDraftHTML(r, rows.length ? "פותחים עבודה וכותבים מה לא נכון. המכוון משתנה לפי ההערות, והוועדה עוברת על עבודות אחרות, עד שהתוצאה טובה." : "הוועדה עוד לא עברה על עבודות לפי הטיוטה הזו.");
  const grid = M.loading && !data ? `<div class="banner">${ICON.spin}<div>קורא את העבודות…</div></div>` : rows.length ? gridHTML(r, rows, results) : "";
  const count = Number(sv.over) > rows.length && rows.length ? `<p class="hint">עד עכשיו עברה הוועדה על ${esc(sv.over)} עבודות.</p>` : "";
  const run = `<div class="rb-run" style="margin-top:14px">
      <div class="rb-acts"><button class="btn ${remarks || !rows.length ? "primary" : "secondary"}" data-act="sm-run" ${why ? `disabled title="${esc(why)}"` : ""}>${esc(NM.roundLabel(!!rows.length, next.length, remarks))}</button><span class="hint" style="margin:0">${why ? esc(why) : `<bdi>${esc(NM.SAMPLE_COST)}</bdi>, מהמנוי של Claude שלך`}</span></div>
      ${next.length && seen ? `<p class="hint">${esc(seen)}</p>` : ""}${NM.noRound(r) ? `<p class="hint">${esc(NM.noRound(r))}</p>` : ""}</div>`;
  const asked = D.open || D.decided ? [["dilemmas", D.open ? `לשאלות של הוועדה (${esc(D.open)})` : "לשאלות של הוועדה"]] : [];
  return `${head}${troubleHTML(sv, j, rows)}${changesHTML(r)}${grid}${count}
    ${rows.length ? `<div class="rm-box" role="group" aria-label="ההערות שלך">${rmListHTML(r)}${rmAddHTML(!!S.rb.busy)}</div>` : ""}
    ${run}${rbStepFoot([...asked, ["approve", rows.length ? "התוצאה טובה, לאישור" : "דלג לאישור", !!rows.length && !remarks]])}`;
}
// one sample work, read only: its pages with the marks of the draft's grading, the points per question, and under each question
// "מה לא נכון כאן?", a remark on the rubric (source "sample") that goes to the committee with the next round
function smWorkHTML(A, r, res, results) {
  const after = results[results.indexOf(res) + 1];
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
      <div class="rb-acts" style="margin-top:6px"><button class="btn secondary small" data-act="sm-remark" data-i="${i}" ${why || S.rb.busy ? "disabled" : ""} title="${esc(why)}">הוספת ההערה</button></div></div>`;
  }).join("");
  return `<div class="wk-head">
      <button type="button" class="wk-back" data-act="sm-back">${ICON.back}לכל העבודות</button>
      <h1>עבודה ${esc(res.number)}</h1><span class="st todo">לפי הטיוטה</span>
      ${NM.noGrade(A) ? "" : `<span class="num" dir="ltr" style="margin-inline-start:auto;font-weight:700">${esc(num(res.grade))} / ${esc(num(res.max_grade ?? 100))}</span>`}
    </div>
    ${res.review || res.not_graded ? `<div class="rv-issue" style="margin-bottom:10px"><span class="rv-kind">⚑ הבדיקה הייתה שולחת אותה לאדם</span><p>${esc(res.not_graded || res.review)}</p></div>` : ""}
    ${res.feedback ? `<p class="hint fb-text"><b>המשוב לסטודנט:</b>\n${noteHTML(res.feedback.trim())}</p>` : ""}
    <div class="notes" style="margin-bottom:12px">${qCards}</div>
    <div class="wk-pages">${pagesHTML}${stray.length ? `<div class="notes"><div class="page-no">הערות בלי מקום בעמודים</div>${stray.map(noteCard).join("")}</div>` : ""}</div>
    <div class="rb-foot"><span></span><div class="rb-acts" style="margin:0">${after ? `<button class="btn ghost" data-act="sm-back">לכל העבודות</button><button class="btn primary" data-act="sm-open" data-n="${esc(after.number)}">לעבודה הבאה ←</button>`
      : `<button class="btn primary" data-act="sm-back">לכל העבודות</button>`}</div></div>`;
}
const smRun = () => {
  const r = S.rb.data || {}, next = (r.samples || {}).next || [];
  if (smBlock(r, next.length) || !confirm(NM.samplesAsk(next.length, smWaiting(r)))) return;
  rbDo("samples", async (A) => {
    const typed = [...await smKeep(A), ...await rmKeep(A)], ids = NM.noRound(r) ? [] : [...rmOpen(r).map((x) => x.id), ...typed];
    if (ids.length) await NA.rubricNext(A, ids);                       // the committee reads the remarks, the draft changes, then the works
    else await NA.rubricSamples(A, next);
    S.rb.stopAsked = false; S.sm.open = null;
    toast("הסבב התחיל. אפשר לצאת מהעמוד.");
  });
};
const smStop = () => rbDo("stop", async (A) => {
  const got = await NA.rubricStop(A);
  S.rb.stopAsked = !!got.stopped;
  toast(got.stopped ? "העצירה התבקשה: מה שכבר התחיל מסתיים ונשמר." : "שום בדיקה לא רצה כאן.", got.stopped ? undefined : ICON.warn);
});
const smKey = (i) => `${S.sm.open}|${i}`;                             // a remark typed belongs to its work and its question
function smRemark(i) {
  const A = cur(), res = ((S.sm.data || {}).results || []).find((x) => x.number === S.sm.open), q = res && (res.questions || [])[i];
  if (!A || !res || !q || S.rb.busy) return;
  const key = smKey(i), text = S.sm.text[key] || "", why = NM.remarkCheck(text);
  if (why) { toast(why, ICON.warn); return; }
  const body = NM.remarkBody(A, { text, number: res.number, q: q.label }, "sample");
  rbDo("remark", async () => { await NA.addRemark(body); S.sm.text[key] = ""; toast("ההערה נוספה. היא תגיע לוועדה בסבב הבא."); });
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
