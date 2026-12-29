// The statistics of the assignment (#stats): its numbers from the statistics database (stats/), never computed here.
import * as NM from "../model/index.js";
import { NA } from "../api.js";
import { lgBox, lgBtn } from "../core/help.js";
import { esc, num, pretty, when } from "../core/html.js";
import { ICON } from "../core/icons.js";
import { route } from "../core/registry.js";
import { render } from "../core/router.js";
import { person } from "../core/session.js";
import { cur, S } from "../core/state.js";
import { panel, usageHTML } from "../core/ui.js";
import { chooseView } from "../parts/choose.js";
import { reportBtn } from "../parts/report.js";

function loadStats() {
  return NA.stats().then((list) => {
    S.statsErr = null;
    const sig = JSON.stringify(list);
    if (sig === S.statsSig) return;
    S.stats = Array.isArray(list) ? list : []; S.statsSig = sig;
    if (route() === "stats") render();
  }, (e) => { S.statsErr = e; if (route() === "stats") render(); });
}
function statsDetail(A, E) {
  const k = E.counts || {}, g = E.grade || {}, bars = NM.histBars(E), most = Math.max(...bars.map((b) => b.count), 1);
  const bare = NM.noGrade(A);
  const tiles = NM.statsTiles(E, bare).map((t) => `<div class="stat ${t.warn ? "warn" : ""}"><span class="stat-l">${esc(t.label)}</span><b class="stat-v num">${esc(t.value)}</b>${t.sub ? `<span class="stat-s">${esc(t.sub)}</span>` : ""}</div>`).join("");
  const hist = `<div class="dist" role="img" aria-label="התפלגות ציונים">${bars.map((b, i) => `<div class="bar ${b.low ? "low" : ""} ${b.count ? "" : "zero"}"><span class="v num">${b.count || ""}</span><i style="height:${(b.count / most) * 100}%"></i><span class="l num">${esc(`${b.from}–${i === bars.length - 1 ? b.to : b.to - (Number.isInteger(b.to) ? 1 : 0)}`)}</span></div>`).join("")}</div>`;
  const qRows = (E.per_question || []).map((q) => bare ? `<tr><td><b>${esc(q.label || `שאלה ${q.index}`)}</b></td>
      <td><span class="track"><i style="width:${q.full_marks_pct ?? 0}%"></i></span></td><td class="num">${q.full_marks_pct == null ? "—" : `${q.full_marks_pct}%`}</td>
      <td class="num">${q.zero_pct == null ? "—" : `${q.zero_pct}%`}</td></tr>` : `<tr><td><b>${esc(q.label || `שאלה ${q.index}`)}</b></td><td class="num">${num(q.points)}</td><td class="num">${num(q.mean)}</td>
      <td><span class="track"><i style="width:${q.success_pct ?? 0}%"></i></span></td><td class="num">${q.success_pct == null ? "—" : `${q.success_pct}%`}</td>
      <td class="num">${q.unsure ? `<span class="st-warn">${q.unsure}</span>` : "0"}</td></tr>`).join("");
  const all = NM.topMistakes(E), top = all.slice(0, 15), most2 = top[0] ? top[0].count : 1;
  const qOf = (i) => { const q = (E.per_question || []).find((x) => x.index === i); return q ? q.label || `שאלה ${i}` : `שאלה ${i}`; };
  const questionsOf = (qs) => {   // "שאלה 2ב" / "שאלות 6א, 6ג, 10": a number alone is unclear
    const names = qs.map((i) => qOf(i).replace(/^שאלה\s+/, ""));
    return names.every((x) => /^\d/.test(x)) ? `${names.length > 1 ? "שאלות" : "שאלה"} ${names.join(", ")}` : qs.map(qOf).join(", ");
  };
  const mk = top.length ? `<ol class="mk-list">${top.map((m) => `<li><div class="mk-row"><span class="mk-text"><b>${pretty(m.text).replace(/`([^`]+)`/g, '<bdi dir="ltr">$1</bdi>')}</b><small>${esc(questionsOf(m.qs))}</small></span>
      <span class="track"><i style="width:${(m.count / most2) * 100}%"></i></span><span class="mk-n num">${m.count}<small>מקרים</small></span></div></li>`).join("")}</ol>
    ${all.length > top.length ? `<p class="hint">ועוד ${all.length - top.length} סוגי טעויות פחות נפוצים.</p>` : ""}` : `<p class="muted empty-line">אין טעויות רשומות.</p>`;
  return `<div class="stat-row">${tiles}</div>
    ${bare ? "" : panel("התפלגות ציונים", `<div class="panel-body">${g.n ? hist : `<p class="muted empty-line">אין ציונים.</p>`}</div>`, { meta: g.n ? `${g.n} ציונים · מינימום ${num(g.min)} · מקסימום ${num(g.max)}` : "", cls: "st-panel" })}
    ${qRows ? panel("לפי שאלה", `<div class="table-wrap"><table class="st-table"><thead><tr><th>שאלה</th>${bare ? "<th>תקין</th><th></th><th>שגוי או חסר</th>" : "<th>נקודות</th><th>ממוצע</th><th>הצלחה</th><th></th><th>לא בטוח</th>"}</tr></thead><tbody>${qRows}</tbody></table></div>`, { cls: "st-panel" }) : ""}
    ${panel("הטעויות הנפוצות", `<div class="panel-body">${mk}</div>`, { meta: "15 הנפוצות ביותר", cls: "st-panel" })}`;
}
function statsView() {
  const A = cur();
  if (!A) return chooseView();
  const head = `<div class="page-head"><div><h1>סטטיסטיקה</h1><p>${esc(A.title)}</p></div>
    <span style="margin-inline-start:auto;display:flex;gap:8px;align-items:center">${reportBtn(A)}${lgBtn("stats")}</span></div>${lgBox("stats", true)}`;
  if (!NM.sees(person(), "stats", A.courseFolder)) return `${head}<div class="banner perm-note" role="note">${ICON.warn}<div>אין לך הרשאה לראות סטטיסטיקה בקורס הזה. אפשר לבקש אותה מהאדמין או ממנהל הקורס.</div></div>`;
  if (S.stats == null) {
    if (!S.statsErr) loadStats();
    return `${head}${S.statsErr ? `<div class="banner warn" role="alert">${ICON.warn}<div>הסטטיסטיקה לא נקראה: ${esc(NA.describeError(S.statsErr))}.</div><button class="btn secondary small" data-act="stats-retry">לנסות שוב</button></div>` : `<div class="banner">${ICON.spin}<div>קורא את הסטטיסטיקה…</div></div>`}`;
  }
  const E = NM.statsOf(S.stats, A);
  if (E && E.error) return `${head}<div class="notice">${ICON.warn}<div>הסטטיסטיקה של ההגשה לא חושבה. ${esc(E.error)}</div></div>`;
  if (!E || !(E.counts && E.counts.graded)) return `${head}<section class="rv-empty">${ICON.check}<b>עוד אין עבודות בדוקות</b><p>אחרי הבדיקה הראשונה יופיעו כאן ${NM.noGrade(A) ? "כמה סעיפים היו תקינים" : "הממוצע, ההתפלגות"} והטעויות הנפוצות.</p></section>${usageHTML()}`;
  return `${head}<p class="muted">חושב ${esc(when(E.computed_at))}${E.computed_by ? ` על ידי ${esc(E.computed_by)}` : ""}</p>${statsDetail(A, E)}${usageHTML()}`;
}

export const hooks = {
  views: { stats: statsView },
  loaded() { if (route() === "stats") loadStats(); },       // recomputed after grading and approvals: read again when the folder changed
  moved(now, was) { if (now === "stats" && was !== "stats") { S.stats = null; S.statsErr = null; S.statsSig = ""; } },   // and each time the screen opens
  acts: { "stats-retry"() { S.statsErr = null; S.stats = null; render(); } },
};
