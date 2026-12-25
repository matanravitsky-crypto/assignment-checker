// The board's copying check. A suspected work opens in the review (data-copy-open, screens/review/list.js).
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { esc, when } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { loadFresh } from "../../core/loading.js";
import { route } from "../../core/registry.js";
import { quietRender, render } from "../../core/router.js";
import { mayNot } from "../../core/session.js";
import { cur, S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { panel } from "../../core/ui.js";
import { sleep } from "../../core/wait.js";

// ---------- העתקות: לחצן, אף פעם לא אוטומטי (copying/check.py, GET/POST api/copying) ----------
// a pair's number is a link to its work when that work can be opened on the review page (graded, or waiting for a person)
export function copyingHTML(A) {
  const C = S.copy, sj = S.state && S.state.copyCheck;
  if (sj && sj.running && !C.follow) { C.job = sj; setTimeout(followCopying, 0); }  // a check already running when the page opened
  const v = NM.copyingView(A, C.job), rep = A.copying, no = mayNot("grade");
  const openIds = new Set(NM.reviewable(A).map((x) => x.id));
  const num = (id) => (openIds.has(id) ? `<a class="link num" href="#review" data-copy-open="${esc(id)}">${esc(id)}</a>` : `<span class="num">${esc(id)}</span>`);
  const elsewhere = C.job && C.job.running && v.state !== "running";
  const busy = v.state === "running" || C.busy || elsewhere;
  const why = elsewhere ? ` title="בדיקת העתקות רצה עכשיו במטלה אחרת. אפשר להמשיך כשהיא תסתיים."` : "";
  const err = C.job && !C.job.running && C.job.error && C.job.course === A.courseFolder && C.job.assignment === A.folder ? C.job.error : "";
  const strong = v.pairs.filter((p) => p.strong).length;
  const pairs = v.pairs.length ? `<ul class="copy-pairs">${v.pairs.map((p) => `<li><span class="tag ${p.strong ? "warn" : ""}">${p.strong ? "חשד חזק" : "חשד חלש"}</span>
      ${num(p.a)} ו-${num(p.b)} <small class="muted">${esc(p.why)}</small></li>`).join("")}</ul>`
    : "";
  const warn = v.warnPolicy ? `<div class="banner warn" role="note">${ICON.warn}<div>במטלה הזו עבודה זהה לאחרת מקבלת 0 במודל, ובדיקת ההעתקות ${rep ? "לא כוללת הגשות שהגיעו מאז" : "לא רצה"}: אף עבודה לא מאופסת בגלל העתקה עד שבודקים.</div></div>` : "";
  const meta = rep && rep.checkedAt ? `נבדק ${esc(when(rep.checkedAt))}${rep.by ? ` על ידי ${esc(rep.by)}` : ""}` : "";
  return `<div style="margin-top:18px">${panel("העתקות", `<div class="panel-body">${warn}
      ${err ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(err)}</div></div>` : ""}
      <p class="lead-line" style="margin:0 0 10px" ${v.state === "running" ? `aria-live="polite"` : ""}>${esc(v.text)}</p>${pairs}
      <div class="row-start"><button class="btn ${v.state === "never" || v.state === "stale" ? "primary" : "secondary"}" data-act="copying-go" ${busy ? "disabled" : ""}${why}>${v.state === "running" ? ICON.spin : ICON.eye}${v.state === "never" ? "בדוק העתקות" : "בדוק העתקות שוב"}</button>
        ${strong ? `<span class="hint">זוג חשוד הוא סיבה לבדוק, לא הוכחה.</span>` : ""}</div></div>`,
    { lg: "copying", meta })}</div>`;
}
async function copyingGo() {
  const A = cur(), C = S.copy;
  if (!A || C.busy || (C.job && C.job.running)) return;
  C.busy = true; render();
  try {
    C.job = await NA.copyingStart(A);
    followCopying();
  } catch (e) {
    toast(NA.describeError(e), ICON.warn);
  } finally {
    C.busy = false; render();
  }
}
async function followCopying() {
  const C = S.copy;
  if (C.follow) return;
  C.follow = true;
  let job = C.job, failures = 0;
  try {
    while (job && job.running) {
      await sleep(COPY_POLL_MS);
      try { job = await NA.copyingStatus(); failures = 0; } catch (e) { if (++failures >= 3) throw e; continue; }
      C.job = job;
      if (route() === "home") quietRender();
    }
  } catch (e) {
    toast(`אי אפשר לקבל את מצב בדיקת ההעתקות: ${NA.describeError(e)}`, ICON.warn);
    C.job = null; job = null;
  } finally {
    C.follow = false;
  }
  await loadFresh();
  if (job && !job.running) toast(job.error || job.summary || "בדיקת ההעתקות הסתיימה", job.error ? ICON.warn : ICON.check);
}

const COPY_POLL_MS = 2000;

export const hooks = { acts: { "copying-go": () => copyingGo() } };
