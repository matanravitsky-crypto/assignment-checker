// Remarks on the rubric, and a round of the committee on them.
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { esc, noteHTML, plural, pretty, when } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { render } from "../../core/router.js";
import { person } from "../../core/session.js";
import { asg, cur, S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { rmFlush, rmWaiting } from "../../parts/remark-queue.js";
import { rbDo, rbRead } from "./engine.js";
import { tbDirty, tbLoad } from "./table.js";

// POST api/new/rubric/remark, round and patches (rubric/remarks.py, rubric/rounds.py).
export const rmOpen = (r) => ((r.remarks || {}).open || []);
const rmPicked = (r) => rmOpen(r).filter((x) => !S.rm.off[x.id]).map((x) => x.id);
const rmTicks = (n) => (S.rm.ticks[n] = S.rm.ticks[n] || {});
export const rmRoundJob = (r) => (r.job && r.job.kind === "round" ? r.job : null);
function rmRoundHTML(rd, busy) {
  const left = NM.patchesLeft(rd), ticks = rmTicks(rd.n), chosen = left.filter((i) => ticks[i]).length;
  const patches = (rd.patches || []).map((p, i) => {
    const done = (rd.accepted || []).includes(i);
    return `<label class="rm-patch ${done ? "done" : ""}"><input type="checkbox" data-rm-tick="${esc(rd.n)}:${i}" ${done || ticks[i] ? "checked" : ""} ${done || busy ? "disabled" : ""}>
      <span dir="auto">${pretty(NM.patchLine(p))}</span>${done ? `<span class="tag ok">נכנס לטיוטה</span>` : ""}</label>`;
  }).join("");
  const asks = (rd.questions || []).map((q) => `<li dir="auto">${pretty(q)}</li>`).join("");
  return `<div class="dl-card rm-round" data-rm-round="${esc(rd.n)}">
    <div class="dl-head"><b>סבב ${esc(rd.n)}</b><span class="hint">${esc(rd.by || "")}${rd.at ? `, ${esc(when(rd.at))}` : ""} · ${plural((rd.remarks || []).length, "הערה אחת", "הערות")}</span></div>
    ${(rd.withoutPages || []).length ? `<p class="hint">הסבב רץ בלי העמודים של עבודות ${esc(rd.withoutPages.join(", "))}: אי אפשר לקרוא אותם במחשב הזה.</p>` : ""}
    <details data-fold="round-${esc(rd.n)}" ${S.folds[`round-${rd.n}`] ? "open" : ""}><summary>מה אמרו הקולות</summary><p class="dl-text" dir="auto" style="white-space:pre-line">${pretty(NM.voicesText(rd.voices))}</p></details>
    ${patches ? `<div class="rm-patches" role="group" aria-label="תיקונים מוצעים">${patches}</div>
      <div class="rb-acts"><button class="btn primary small" data-act="rm-apply" data-n="${esc(rd.n)}" ${busy || !chosen ? "disabled" : ""}>${S.rb.busy === "patches" ? `${ICON.spin}מחילים ובונים את ה-PDF…` : `החלת התיקונים שסומנו${chosen ? ` (${chosen})` : ""}`}</button>
        <span class="hint">רק מה שסימנתם נכנס לטיוטה, וה-PDF נבנה מחדש (כ-10 שניות).</span></div>` : `<p class="hint">הוועדה לא הציעה תיקונים לטבלה.</p>`}
    ${asks ? `<h5 style="margin:10px 0 4px">שאלות אליכם (לא תיקונים: הניקוד של סעיף משתנה רק בטבלה שלמעלה)</h5><ul class="rm-asks">${asks}</ul>` : ""}</div>`;
}
export function rbRemarksHTML(r) {
  const R = r.remarks || {}, open = rmOpen(r), job = rmRoundJob(r), running = !!(job && job.running), busy = !!S.rb.busy || running;
  const picked = rmPicked(r), why = NM.remarkCheck(S.rm.text), none = NM.noRound(r);
  const jobError = job && !job.running && job.error ? `<div class="banner warn" role="alert">${ICON.warn}<div style="white-space:pre-line">${esc(job.limit ? "המכסה של Claude נגמרה. " : "")}${esc(job.error)}</div></div>` : "";
  const list = open.map((x) => `<li class="rm-item"><label><input type="checkbox" data-rm-pick="${esc(x.id)}" ${S.rm.off[x.id] ? "" : "checked"} ${busy ? "disabled" : ""}>
      <span dir="auto">${noteHTML(x.text)}</span></label>
      <button class="icon-act" data-act="rm-del" data-id="${esc(x.id)}" ${busy ? "disabled" : ""} title="הסרת ההערה" aria-label="הסרת ההערה">${ICON.close}</button>
      <small class="muted">${esc([NM.remarkWhere(x), NM.remarkSource(x.source), x.by].filter(Boolean).join(" · "))}</small></li>`).join("");
  const rounds = (r.rounds || []).slice().reverse().filter((rd, i) => i < 3 || NM.patchesLeft(rd).length).map((rd) => rmRoundHTML(rd, busy)).join("");
  return `<div class="rm-box" role="group" aria-label="הערות על המחוון">
    <h4 style="margin:16px 0 6px">הערות על המחוון</h4>
    ${R.error ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(R.error)}</div></div>` : ""}${r.roundsError ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(r.roundsError)}</div></div>` : ""}
    ${rmWaiting(asg(S.rb.aid) || {}).length ? `<div class="banner warn" role="status">${ICON.warn}<div>${rmWaiting(asg(S.rb.aid)).length === 1 ? "הערה אחת שנכתבה בבדיקה עוד לא נשלחה" : `${rmWaiting(asg(S.rb.aid)).length} הערות שנכתבו בבדיקה עוד לא נשלחו`}:
      ${rmWaiting(asg(S.rb.aid)).map((b) => `<span dir="auto">"${esc(b.text.slice(0, 60))}"</span>`).join(", ")}
      <button class="btn secondary small" data-act="rm-flush">שליחה עכשיו</button></div></div>` : ""}
    ${running ? `<div class="banner" role="status">${ICON.spin}<div id="rb-job-line">${esc(NM.jobLine(job) || "הוועדה בסבב הערות…")}</div></div>` : ""}${jobError}
    ${open.length ? `<ul class="rm-list">${list}</ul>` : `<p class="hint">אין הערות פתוחות. הערות מגיעות מהבדיקה (עריכת ציון שמסומנת "זו הערה למחוון"), מעבודות לדוגמה, או מהתיבה כאן.</p>`}
    <div class="rm-add">
      <label class="tb-note">הערה חדשה על המחוון<textarea class="tb-in" id="rm-text" rows="2" dir="auto" maxlength="${NM.REMARK_MAX}" data-rm="text" placeholder="מה לשנות במחוון, ולמה">${esc(S.rm.text)}</textarea></label>
      <div class="row-start" style="gap:8px"><select class="tb-in" data-rm="q" aria-label="שאלה" style="max-width:220px"><option value="">כל המטלה</option>${NM.questionsToPick(cur()).map((q) => `<option value="${esc(q.label)}" ${q.label === S.rm.q ? "selected" : ""}>${esc(q.label)}</option>`).join("")}</select>
        <input class="tb-in" data-rm="letter" value="${esc(S.rm.letter)}" placeholder="סעיף" aria-label="סעיף" style="max-width:80px">
        <button class="btn secondary small" data-act="rm-add" ${busy || why ? "disabled" : ""} title="${esc(why)}">הוספת הערה</button></div></div>
    <div class="rb-acts"><button class="btn primary" data-act="rm-round" ${busy || !picked.length || none ? "disabled" : ""}>לכנס את הוועדה${picked.length ? ` (${picked.length})` : ""}</button>
      <span class="hint">${none ? esc(none) : `${esc(NM.ROUND_COST)} מהמנוי של Claude שלך. לפני הסבב תתבקשו לאשר.`}</span></div>
    ${rounds}</div>`;
}
async function rmAdd() {
  const A = cur();
  if (!A || S.rb.busy) return;
  const why = NM.remarkCheck(S.rm.text);
  if (why) { toast(why, ICON.warn); return; }
  const body = NM.remarkBody(A, S.rm, "rubric");
  await rbDo("remark", async () => { await NA.addRemark(body); S.rm.text = ""; toast("ההערה נוספה."); });
}
const rmDel = (id) => {
  if (!confirm(NM.noRound(S.rb.data) ? "להסיר את ההערה?" : "להסיר את ההערה? היא לא תגיע לוועדה.")) return;
  rbDo("remark", async (A) => { await NA.removeRemark(A, id); toast("ההערה הוסרה."); });
};
const rmRound = () => {
  const ids = rmPicked(S.rb.data || {});
  if (!ids.length || !confirm(NM.roundAsk(ids.length))) return;
  rbDo("round", async (A) => { await NA.rubricRound(A, ids); toast("הסבב התחיל. אפשר לצאת מהעמוד."); });
};
const rmApply = (n) => {
  const idx = NM.patchesLeft(((S.rb.data || {}).rounds || []).find((x) => x.n === n)).filter((i) => rmTicks(n)[i]);
  if (!idx.length) return;
  if (tbDirty()) { toast("יש שינויים שלא נשמרו בטבלה: שומרים אותם לפני שמחילים תיקונים.", ICON.warn); return; }
  const card = () => document.querySelector(`[data-rm-round="${n}"]`), was = card() && card().getBoundingClientRect().top;
  rbDo("patches", async (A) => {
    const got = await NA.acceptPatches(A, n, idx);
    idx.forEach((i) => delete rmTicks(n)[i]);
    await tbLoad(A);                                          // the table changed: read it again
    const lastBad = (got.lines || []).find((l) => String(l).startsWith("ה-PDF לא נבנה"));
    toast(lastBad ? `התיקונים נכנסו לטיוטה. ${lastBad}` : `${idx.length === 1 ? "תיקון אחד נכנס" : `${idx.length} תיקונים נכנסו`} לטיוטה וה-PDF נבנה מחדש.`, lastBad ? ICON.warn : undefined);
  }).then(() => { if (card() && was != null) window.scrollBy(0, card().getBoundingClientRect().top - was); });   // the rows added above push the round down: the person stays at it
};

// the new remark's box: kept as typed; the button follows with no new drawing
function rmTyped(field, text) {
  S.rm[field] = text;
  const add = document.querySelector('[data-act="rm-add"]'), why = NM.remarkCheck(S.rm.text) || NM.actDenied(person(), "rm-add");
  if (add) { add.disabled = !!why || !!S.rb.busy; add.title = why; }
}

export const hooks = {
  unsaved: () => (S.rm.text || "").trim(),
  change(t) {
    if (t.dataset.rmPick !== undefined) { S.rm.off[t.dataset.rmPick] = !t.checked; render(); return true; }
    if (t.dataset.rmTick !== undefined) {
      const [round, patch] = t.dataset.rmTick.split(":").map(Number);
      rmTicks(round)[patch] = t.checked;
      render();
      return true;
    }
    return false;
  },
  input(t) {
    if (t.dataset.rm === undefined) return false;
    rmTyped(t.dataset.rm, t.value);
    return true;
  },
  acts: {
    "rm-add": () => { rmAdd(); },
    "rm-del": (btn) => rmDel(btn.dataset.id),
    "rm-round": () => rmRound(),
    "rm-apply": (btn) => { rmApply(Number(btn.dataset.n)); },
    "rm-flush": () => { rmFlush(false).then(() => { const A = cur(); if (A) rbRead(A); }); },
  },
};
