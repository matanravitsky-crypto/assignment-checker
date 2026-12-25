// The step "מחוון חדש": how many works to build from, the build while it runs, and one that was cut in the middle.
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { $, esc } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { render } from "../../core/router.js";
import { person } from "../../core/session.js";
import { S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { readyStep } from "../../parts/ready.js";
import { rbDiscardBtn } from "./common.js";
import { rbDo } from "./engine.js";
import { rbImportZoneHTML } from "./import.js";

// ---------- start, follow, stop and resume a build (POST api/new/rubric/build and stop; rubric/build.py) ----------
// the number of works typed (or the default for this many works pulled), as typed; NM.buildY says whether it is accepted
const rbYText = (n) => (S.rb.y != null ? S.rb.y : String(NM.buildDefaultY(n)));
// why a build cannot run here now, in one line: the materials and Claude Code of this computer (start and resume both need them)
function rbRunBlock(r) {
  const m = NM.startItems(r.materials);
  if (!m.ready) return `עוד חסר: ${m.missing.join(", ")}`;
  if (readyStep().step !== "ok") return "Claude Code לא מוכן במחשב הזה (למעלה)";
  return S.rb.busy ? "רגע, הפעולה הקודמת עוד רצה" : "";
}
// why the start button is off, in one line: "" when a build may start
function rbBlock(r) {
  const n = Number((r.materials || {}).submissions) || 0;
  if (n < 5 && NM.startItems(r.materials).ready) return "צריך לפחות 5 עבודות שנמשכו";
  return rbRunBlock(r) || (NM.buildY(rbYText(n), n) == null ? `מספר העבודות הוא מספר שלם מ-5 עד ${n}` : "");
}
// after a key in the number field: the cost line and the button follow, with no new drawing (the field keeps its focus)
function rbYPaint() {
  const r = S.rb.data;
  if (!r) return;
  const n = Number((r.materials || {}).submissions) || 0, y = NM.buildY(rbYText(n), n), why = rbBlock(r);
  const cost = $("#rb-cost"), go = $('[data-act="rb-build"]');
  if (cost) cost.textContent = y == null ? "" : NM.buildCostLine(y);
  const left = $("#rb-left"); if (left) left.textContent = y == null ? "" : NM.buildLeftLine(y, n);
  const no = NM.actDenied(person(), "rb-build");                 // a person who may not build: off, whatever the number
  if (go) { go.disabled = !!why || !!no; go.title = no || why; }
  document.querySelectorAll("[data-rb-chip]").forEach((c) => c.setAttribute("aria-pressed", String(String(c.dataset.rbChip) === String(rbYText(n)).trim())));
}
const rbBuildError = (r) => {
  const j = r.job && r.job.kind === "build" && !r.job.running && r.job.error ? r.job : null;
  return j ? `<div class="banner warn" role="alert">${ICON.warn}<div style="white-space:pre-line">${esc(j.limit ? "המכסה של Claude נגמרה. " : "")}${esc(j.error)}</div></div>` : "";
};
export function rbStartHTML(r) {
  const m = NM.startItems(r.materials), n = Number((r.materials || {}).submissions) || 0;
  const rows = m.items.map((i) => `<li class="${i.ok ? "ok" : "missing"}"><span class="rb-n">${i.ok ? ICON.check : ICON.warn}</span>
      <span>${esc(i.label)}</span>${i.ok ? "" : `<a class="link" href="${i.link}">להשלים</a>`}</li>`).join("");
  const w = r.work || {}, text = rbYText(n), y = NM.buildY(text, n), why = rbBlock(r);
  const chips = NM.buildChips(n).map((c) => `<button class="chip" type="button" data-act="rb-y" data-rb-chip="${esc(c.y)}" data-y="${esc(c.y)}" aria-pressed="${String(c.y) === text.trim()}">${esc(c.label)}</button>`).join("");
  const form = n >= 5 ? `<div class="field rb-y"><label for="rb-y">כמה עבודות לתת לוועדה</label>
      <div class="row-start" style="gap:8px"><input id="rb-y" type="number" min="5" max="${esc(n)}" value="${esc(text)}" inputmode="numeric" style="width:90px"><span class="muted">מתוך ${esc(n)} שנמשכו</span>${chips}</div></div>` : "";
  return `${rbBuildError(r)}<ul class="rb-list">${rows}</ul>
    <p class="hint">${m.ready ? "הכול מוכן: אפשר להתחיל." : `עוד חסר: ${esc(m.missing.join(", "))}.`}</p>
    ${form}
    <p class="rb-cost lead-line" style="margin:8px 0 4px"><b>עלות:</b> <span id="rb-cost">${y == null ? "" : esc(NM.buildCostLine(y))}</span></p>
    <p class="hint" id="rb-left">${y == null ? "" : esc(NM.buildLeftLine(y, n))}</p>
    <div class="rb-acts"><button class="btn primary" data-act="rb-build" ${why ? "disabled" : ""} title="${esc(why)}">בניית מחוון מעבודות</button>
      ${why ? `<span class="hint" id="rb-why">${esc(why)}</span>` : ""}</div>
    <p class="hint">הבנייה רצה במחשב הזה, מהמנוי של Claude שלך, ושום דבר לא נכנס לבדיקה לפני אישור. אפשר גם לבנות בסקיל rubric-builder.</p>
    ${rbImportZoneHTML(false)}
    ${w.pages ? `<p class="hint">במחשב הזה נשארו ${esc(w.pages)} עמודים של עבודות מבנייה קודמת${w.deletesOn ? `; הם יימחקו ב-${esc(w.deletesOn)}` : ""}.</p>` : ""}`;
}
// the yes before a build: the cost first (whoever clicks pays), then the question
const rbBuild = (y, again) => {
  if (y == null || !confirm(again ? NM.resumeAsk(y) : NM.buildAsk(y))) return;
  rbDo("build", async (A) => { await NA.rubricBuild(A, y); S.rb.stopAsked = false; toast("הבנייה התחילה. אפשר לצאת מהעמוד."); });
};
const rbStop = () => rbDo("stop", async (A) => {
  const got = await NA.rubricStop(A);
  S.rb.stopAsked = !!got.stopped;
  toast(got.stopped ? "העצירה התבקשה: הבנייה נעצרת אחרי התפקיד שרץ עכשיו." : "שום בנייה לא רצה כאן.", got.stopped ? undefined : ICON.warn);
});
export function rbBuildingHTML(r) {
  const j = r.job || {}, line = NM.jobLine(j) || "הוועדה בונה את הטיוטה…";
  const bar = j.phase === "committee" && j.total ? `<progress max="${esc(j.total)}" value="${esc(j.current)}" aria-label="${esc(line)}"></progress>` : "";
  const stop = S.rb.stopAsked ? `<p class="hint">העצירה התבקשה: הבנייה נעצרת אחרי התפקיד שרץ עכשיו, ומה שהסתיים נשמר.</p>`
    : `<div class="rb-acts"><button class="btn secondary small" data-act="rb-stop" ${S.rb.busy ? "disabled" : ""}>עצירה</button></div>`;
  return `<div class="banner" role="status">${ICON.spin}<div id="rb-job-line">${esc(line)}</div></div>${bar}${stop}
    <p class="hint">אפשר לצאת מהעמוד: הבנייה ממשיכה, והדף מתעדכן כשחוזרים.</p>`;
}
export function rbInterruptedHTML(r) {
  const d = r.draft || {}, why = NM.interruptedWhy(r), y = Number(d.y) || 0, block = rbRunBlock(r);
  return `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(why)}<br><small>מה שהסתיים נשמר בטיוטה${d.by ? ` של ${esc(d.by)}` : ""}${y ? `, שנבנית מ-${esc(y)} עבודות` : ""}.</small></div></div>
    <div class="rb-acts"><button class="btn primary" data-act="rb-resume" ${block || !y ? "disabled" : ""} title="${esc(block)}">להמשיך מאיפה שנעצר</button>${rbDiscardBtn()}</div>
    ${block ? `<p class="hint">${esc(block)}</p>` : ""}
    <p class="hint">ההמשך רץ שוב רק את מה שלא הסתיים, באותו מספר עבודות${y ? ` (${esc(y)})` : ""}, מהמנוי שלך. לבנות מחדש ממספר אחר: זורקים את הטיוטה.</p>`;
}
export const rbElsewhereHTML = (r) => `<div class="banner" role="status">${ICON.warn}<div>${esc(NM.lockLine(r.lock, Date.now()))}</div></div>
  <p class="hint">ריצה אחת בכל פעם. כשהיא מסתיימת הדף מתעדכן מעצמו.</p>`;

export const hooks = {
  input(t) {
    if (t.id !== "rb-y") return false;
    S.rb.y = t.value;
    rbYPaint();
    return true;
  },
  acts: {
    "rb-y"(btn) { S.rb.y = String(btn.dataset.y); render(); },
    "rb-build"() { const n = Number(((S.rb.data || {}).materials || {}).submissions) || 0; rbBuild(NM.buildY(rbYText(n), n)); },
    "rb-resume"() { if (S.rb.data && !rbRunBlock(S.rb.data)) rbBuild(Number((S.rb.data.draft || {}).y) || null, true); },
    "rb-stop": () => { rbStop(); },
  },
};
