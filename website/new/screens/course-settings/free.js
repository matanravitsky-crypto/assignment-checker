// The second tab: the free text, and "Claude, מה הבנת?".
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { esc, plural } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { route } from "../../core/registry.js";
import { render } from "../../core/router.js";
import { courseAsgs, S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { panel } from "../../core/ui.js";
import { courseFolder, csChanged, csOf } from "./state.js";

// "במילים שלי": the text, and its lines one by one (NM.freeLines), only to read it: the grader gets the whole text
export const freeMeta = (lines) => { const qs = lines.filter((r) => r.kind === "question").length; return lines.length ? `${plural(lines.length - qs, "הגדרה אחת", "הגדרות")}${qs ? ` · ${plural(qs, "שאלה אחת", "שאלות")}` : ""}` : ""; };
export const freeRulesHTML = (lines) => (lines.length ? `<ul class="free-rules">${lines.map((r, i) => `<li class="${r.kind}">
    <span class="fr-n">${i + 1}</span>
    <div class="fr-t">${esc(r.text)}<small>${r.kind === "question"
      ? `<span class="tag warn">${ICON.q}נשמע כמו שאלה</span>הבודק יקבל אותה כמו שהיא. כדאי לכתוב מה עושים.`
      : `<span class="tag ok">${ICON.check}הגדרה</span>חל על: ${esc(r.scope)}`}</small></div></li>`).join("")}</ul>`
  : `<div class="empty slim">כשתכתבו, כאן תופיע כל שורה לחוד, כדי שיהיה קל לוודא שהיא ברורה. הבודק מקבל את הטקסט כולו, כמו שנכתב.</div>`);
export const freeCountHTML = (text) => { const n = [...text].length, max = NM.CS_MAX.freeText; return `<span class="${n > max ? "warn-text" : "muted"}" id="cs-free-n">${n} / ${max} תווים</span>`; };
export function csFreeHTML(E, c) {
  const text = E.draft.free.text, lines = NM.freeLines(text);
  return `<div class="cs-grid">
    ${panel("מה אני מגדיר, במילים שלי", `<div class="panel-body">
        <p class="lead" style="margin:0 0 12px">כתבו כאן בחופשיות מה חשוב לכם בבדיקה של ${esc(c.name)}, כמו שהייתם מסבירים לבודק חדש. כל שורה היא הגדרה. אין צורך בניסוח מיוחד.</p>
        <textarea id="cs-free" class="free-text" rows="9" aria-label="המלל החופשי" ${E.busy ? "disabled" : ""} placeholder="למשל:&#10;מי שכתב את ההסבר במילים במקום בסימונים לא מאבד נקודות.&#10;בהגשה 3 לא להוריד על סדר השורות במטריצה.&#10;מה עושים עם מי שהגיש את הדף הלא נכון?">${esc(text)}</textarea>
        <div class="free-foot">${freeCountHTML(text)}</div>
      </div>`, { lg: "csFree", cls: "full" })}
    ${panel("הטקסט, שורה אחרי שורה", `<div class="panel-body tight" id="cs-free-rules">${freeRulesHTML(lines)}</div>`, { cls: "full", meta: `<span id="cs-free-meta">${freeMeta(lines)}</span>` })}
    ${panel("Claude, מה הבנת?", `<div class="panel-body" id="cs-und">${undHTML(E)}</div>`, { lg: "understand", cls: "full" })}
  </div>`;
}

// "Claude, מה הבנת?" (NA.understand): this computer's Claude reads the text in the box (saved or not) and says what each
// line is; "להחיל" puts a setting into the form, and "שמור" saves it as always. Nothing is saved by asking
function undReady(folder) {
  if (S.undReady[folder]) return S.undReady[folder];
  const R = S.undReady[folder] = { loading: true, data: null, error: "" };
  const A = courseAsgs().find((a) => a.courseFolder === folder && !a.empty) || courseAsgs().find((a) => a.courseFolder === folder);
  if (!A) { R.loading = false; return R; }  // no assignment to ask by: the server says it when Claude is not ready
  NA.ready(A).then((d) => { R.data = d; }, (e) => { R.error = NA.describeError(e); })
    .then(() => { R.loading = false; if (route() === "course-free") render(); });
  return R;
}
// why the button is off now ("": it is on), and whether the reason is Claude Code of this computer
function undWhy(folder, text) {
  const t = text.trim();
  if (!t) return { why: "כתבו קודם משהו במלל החופשי, ואז Claude יקרא אותו." };
  if ([...t].length > NM.CS_MAX.freeText) return { why: `המלל החופשי ארוך מדי: ${[...t].length} תווים, עד ${NM.CS_MAX.freeText}.` };
  const R = undReady(folder);
  if (R.loading) return { why: "בודק אם Claude Code מותקן ומחובר במחשב הזה…", claude: true };
  const st = R.data ? NM.readyStep(R.data) : null;  // no answer (an older system, no assignment): the server says why
  return st && st.step !== "ok" ? { why: st.text, claude: true } : { why: "" };
}
export function undHTML(E) {
  const folder = courseFolder(), U = S.und[folder] || {}, text = E.draft.free.text;
  const W = undWhy(folder, text), off = !!W.why || U.busy || E.busy;
  const rows = U.rows || [];
  const list = rows.length ? `<ul class="free-rules und-rows">${rows.map((r, i) => `<li class="${r.kind}">
      <span class="fr-n">${i + 1}</span>
      <div class="fr-t">${esc(r.line)}<small><span class="tag ${r.kind === "question" ? "warn" : r.kind === "rule" ? "ok" : "info"}">${r.kind === "question" ? ICON.q : ICON.check}${esc(r.label)}</span>${r.setting ? `<b class="und-set">${esc(r.text)}</b>` : ""}${r.note ? `<span>${esc(r.note)}</span>` : ""}</small></div>
      ${r.setting ? (NM.settingIn(E.draft, r.setting) ? `<span class="tag ok und-in">${ICON.check}בטופס</span>`
        : `<button type="button" class="btn secondary small" data-act="free-apply" data-i="${i}" ${E.busy ? "disabled" : ""}>להחיל</button>`) : ""}</li>`).join("")}</ul>`
    : U.rows ? `<div class="empty slim">Claude לא מצא בטקסט שורות לסווג.</div>` : "";
  const stale = U.rows && U.asked !== text.trim() ? `<p class="hint">הטקסט השתנה מאז ש-Claude קרא אותו. אפשר לשאול שוב.</p>` : "";
  return `<div class="und-head">
      <button type="button" class="btn secondary" data-act="free-understand" ${off ? "disabled" : ""} ${W.why ? `title="${esc(W.why)}"` : ""}>${U.busy ? ICON.spin : ICON.q}${U.busy ? "Claude קורא…" : "Claude, מה הבנת?"}</button>
      <span class="muted">${W.why ? `${esc(W.why)}${W.claude && !U.busy ? ` <a class="link" href="#grade">ללוח "המחשב הזה מוכן לבדיקה"</a>` : ""}` : "Claude קורא את הטקסט שבתיבה ואומר מה כל שורה. שום דבר לא נשמר מהשאלה."}</span>
    </div>
    ${U.error ? `<div class="banner warn" role="alert">${ICON.warn}<div><b>Claude לא קרא את הטקסט.</b> ${esc(U.error)}</div></div>` : ""}
    ${stale}${list}`;
}
async function undAsk() {
  const folder = courseFolder(), E = csOf(folder);
  if (!folder || !E || !E.draft || E.busy) return;
  const U = S.und[folder] || (S.und[folder] = {}), text = E.draft.free.text.trim();
  if (U.busy || undWhy(folder, text).why) return;
  U.busy = true; U.error = ""; render();
  try {
    const r = await NA.understand(folder, text);
    U.rows = NM.understandRows(r); U.asked = text;
  } catch (e) {
    U.error = NA.describeError(e);
  } finally {
    U.busy = false; render();
  }
}
function undApply(i) {
  const folder = courseFolder(), E = csOf(folder), U = S.und[folder], r = U && U.rows && U.rows[i];
  if (!E || !E.draft || E.busy || !r || !r.setting) return;
  E.draft = NM.applySetting(E.draft, r.setting);
  csChanged(E); render();
  toast(`${r.text}: סומן בטופס. בתוקף אחרי "שמור".`);
}

export const hooks = {
  acts: {
    "free-understand": () => { undAsk(); },
    "free-apply": (btn) => undApply(Number(btn.dataset.i)),
  },
};
