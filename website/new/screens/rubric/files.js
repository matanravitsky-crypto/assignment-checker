// The panels beside the rubric: its PDF, the lecturer's official key, the instructions and Claude's settings.
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { $, esc, when } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { loadFresh } from "../../core/loading.js";
import { render } from "../../core/router.js";
import { mayNot } from "../../core/session.js";
import { asg, cur, S } from "../../core/state.js";
import { store } from "../../core/store.js";
import { toast } from "../../core/toast.js";
import { denyBanner, panel } from "../../core/ui.js";

export function rubricFileHTML(A) {
  const r = A.rubricFile || {};
  if (!r.pdf) return panel("המכוון (PDF)", `<div class="panel-body"><p class="lead-line" style="margin:0">עוד אין PDF של מכוון למטלה הזו.${r.md === "council" ? ` יש בתיקייה "פדגוגי" Rubric.md ישן, והבדיקה עובדת לפיו בינתיים.` : ""}</p></div>`,
    { end: `<span class="tag warn">אין PDF</span>` });
  const url = NA.fileUrl(r.path);
  const bot = r.md === "rendered" ? "הבדיקה הולכת לפי אותו מכוון (Rubric.md מיוצר מאותו מקור)."
    : r.md === "council" ? "שימו לב: Rubric.md של הבדיקה ישן ולא מאותו מקור." : "אין Rubric.md לבדיקה.";
  return panel("המכוון (PDF)", `<div class="panel-body">
      <p class="lead-line" style="margin:0 0 8px">נבנה ${esc(when(r.pdfAt))}${r.rounds ? (Number(r.rounds) === 1 ? ", אחרי סבב ועדה אחד" : `, אחרי ${esc(r.rounds)} סבבי ועדה`) : ""}. ${bot}</p>
      <a class="btn secondary small" href="${esc(url)}" target="_blank" rel="noopener">${ICON.link}פתח את ה-PDF</a></div>`,
    { end: `<span class="tag ${r.approved ? "ok" : "warn"}">${r.approved ? "מאושר" : "ממתין לאישור"}</span>` });
}
// the official key's draft of an assignment: kept in S.key until saved or removed (a draft counts in dirtyDrafts)
// (one never touched follows the key the system has, which someone else may change meanwhile)
const keyDraftOf = (A) => (S.key[A.id] && S.key[A.id].changed ? S.key[A.id] : (S.key[A.id] = NM.keyDraft(A)));
export function keyPanel(A) {
  const k = A.officialKey, d = keyDraftOf(A), qs = NM.keyQuestions(A), busy = S.keyBusy === A.id, no = mayNot("key");
  const files = ((k && k.files) || []).map((f) => (f.path
    ? `<a class="btn secondary small" href="${esc(NA.fileUrl(f.path))}" target="_blank" rel="noopener">${ICON.link}${esc(f.name)}</a>`
    : `<span class="tag">${esc(f.name)}</span>`)).join(" ");
  return panel("מכוון המרצה", `<div class="panel-body" id="official-key">
      <p class="lead-line" style="margin:0 0 10px">${k
        ? `הועלה${k.by ? ` על ידי ${esc(k.by)}` : ""}${k.at ? ` ב-${esc(when(k.at))}` : ""}. כל לחיצה על "בדוק" שולחת אותו ל-Claude עם כל עבודה, והוא גובר על המכוון ועל הפתרון.`
        : "כשמכוון המרצה מגיע, מעלים אותו כאן (PDF, תמונה, Word או טקסט) או מדביקים את הטקסט שלו. מאותו רגע כל בדיקה הולכת לפיו."}</p>
      ${files ? `<div class="row-start" style="margin-bottom:10px;flex-wrap:wrap;gap:6px">${files}</div>` : ""}
      <fieldset class="plain-set" ${no ? "disabled" : ""}>
      <div class="field"><label for="ok-file">${k ? "להחליף בקובץ אחר" : "קובץ מכוון המרצה"}</label>
        <input id="ok-file" type="file" accept="${NM.KEY_ACCEPT}" data-key-file>
        ${d.file ? `<p class="hint">נבחר: <b>${esc(d.file.name)}</b> (${Math.ceil(d.file.size / 1024)} KB). יישמר בלחיצה על "שמור".</p>` : ""}
        <p class="hint">PDF ותמונות נשלחים ל-Claude כמו שהם. מ-Word נשלח הטקסט (נוסחאות מורכבות עדיף לשמור כ-PDF).</p></div>
      <div class="field"><label for="ok-text">טקסט מכוון המרצה${k && k.files && k.files.length ? " (לא חובה, נוסף לקובץ)" : ""}</label>
        <textarea id="ok-text" rows="6" data-key-text placeholder="אפשר להדביק כאן את מכוון המרצה, או הערות נוספות של המרצה לבדיקה">${esc(d.text)}</textarea></div>
      ${NM.noGrade(A) ? "" : `<div class="field"><label>ניקוד לכל שאלה לפי מכוון המרצה</label>
        ${qs.length ? qs.map((q) => `<div class="rubric-row">
            <span>${esc(q.label)}${q.points ? `<small class="muted" style="display:block">עכשיו: ${esc(q.points)} נק׳</small>` : ""}</span>
            <span class="rpts"><input type="number" min="0" step="0.5" style="width:80px" data-key-pt="${esc(q.label)}" aria-label="ניקוד ל${esc(q.label)}" value="${esc(d.points[q.label] ?? "")}" placeholder="${esc(q.points || "")}"><span>נק׳</span></span>
          </div>`).join("") : `<p class="muted">למטלה עוד אין רשימת שאלות.</p>`}
        <p class="hint" id="key-hint">${esc(NM.keyHint(A, d))}</p></div>`}
      </fieldset>
      ${no ? denyBanner(no) : `<div class="row-start" style="gap:8px">
        <button class="btn primary small" data-act="key-save" ${busy ? "disabled" : ""}>${busy ? ICON.spin : ICON.check}${k ? "שמור שינויים" : "שמור את מכוון המרצה"}</button>
        ${k ? `<button class="btn ghost small" data-act="key-remove" ${busy ? "disabled" : ""}>הוצא את מכוון המרצה מהבדיקה</button>` : ""}
      </div>`}</div>`, { end: `<span class="tag ${k ? "ok" : "warn"}">${k ? "פעיל: הבדיקה לפיו" : "עוד לא הועלה"}</span>` });
}
// the grading instructions, in this browser under the current site's key (ac:instr.grade): the two sites read each other's
export function instrPanel() {
  const saved = store.get("instr.grade", null), text = saved != null ? saved : NM.GRADE_INSTR;
  return panel("הנחיות לבדיקה", `<div class="panel-body">
      <p class="lead-line">ההנחיות הכלליות שנשלחות ל-Claude עם כל עבודה, יחד עם המכוון. כדאי לכתוב כאן כל מה שהייתם אומרים למתרגל חדש לפני שהוא מתחיל לבדוק. הן נשמרות בדפדפן הזה, באותו מקום שהאתר הנוכחי שומר אותן, ונשלחות בכל לחיצה על "בדוק".</p>
      <label class="sr" for="instr-grade">הנחיות לבדיקה</label>
      <textarea id="instr-grade" data-instr="grade" rows="9" class="instr-text" style="width:100%;box-sizing:border-box">${esc(text)}</textarea>
      <div class="row-end"><button class="btn ghost small" data-act="instr-reset">החזר לברירת המחדל</button></div></div>`,
    { end: `<span class="muted" id="saved-grade">${saved != null ? "נשמר בדפדפן הזה" : "ברירת המחדל"}</span>` });
}
// the model, how many in parallel and the official solution, in this browser under the current site's key (ac:claude)
export function claudePanel(A) {
  const c = NM.claudeOf(store.get("claude", null));
  return panel("Claude", `<div class="panel-body">
      <div class="field"><label for="c-model">מודל</label>
        <select id="c-model" dir="ltr" data-claude="model">${NM.GRADE_MODELS.map((m) => `<option ${c.model === m ? "selected" : ""}>${esc(m)}</option>`).join("")}</select>
        <p class="hint">Opus לבדיקה מעמיקה של הוכחות. Haiku לבדיקות מהירות וזולות.</p></div>
      <div class="field"><label for="c-par">עבודות במקביל</label><input id="c-par" type="number" min="1" max="20" value="${esc(c.parallel)}" data-claude="parallel"></div>
      <div class="switch-row"><div><b id="c-sol-l">לצרף את הפתרון הרשמי</b><small>Claude משווה כל עבודה ל-Official solution.pdf של המטלה, אם יש. ${A.solution ? "למטלה הזו יש." : "למטלה הזו עוד אין."}</small></div>
        <span class="switch"><input type="checkbox" id="c-sol" ${c.sendSolution === false ? "" : "checked"} aria-labelledby="c-sol-l" data-claude="sendSolution"><i></i></span></div>
      <p class="hint">נשמר בדפדפן הזה, באותו מקום שהאתר הנוכחי שומר אותו ("חיבור ל-Claude"), ונשלח בכל לחיצה על "בדוק".</p></div>`);
}
// "שמור את מכוון המרצה" / "הוצא את מכוון המרצה מהבדיקה": POST api/official-key, as website/app.js saveOfficialKey (the same body,
// the same question before a removal, the same words after)
async function saveKey(remove) {
  const A = cur();
  if (!A || S.keyBusy) return;
  const d = keyDraftOf(A);
  if (remove && !confirm(NM.KEY_REMOVE_CONFIRM)) return;
  S.keyBusy = A.id;
  render();
  try {
    const file = !remove && d.file ? { name: d.file.name, data: NM.b64(new Uint8Array(await d.file.arrayBuffer())) } : null;
    await NA.officialKey(NM.keyBody(A, d, { remove, file }));
    delete S.key[A.id];
    await loadFresh();
    toast(remove ? "מכוון המרצה הוצא מהבדיקה." : "מכוון המרצה נשמר. מעכשיו כל בדיקה הולכת לפיו.");
  } catch (e) {
    toast(`${remove ? "מכוון המרצה לא הוצא" : "מכוון המרצה לא נשמר"}: ${NA.describeError(e)}`, ICON.warn);
  } finally {
    S.keyBusy = null;
    render();
  }
}

const keyDirtyAny = () => Object.entries(S.key).some(([aid, d]) => d.changed && NM.keyDirty(asg(aid), d)) || !!S.keyBusy;
// a change of the key's draft on this assignment
function keyChange(change) {
  const A = cur(), d = A && keyDraftOf(A);
  if (d) { change(d); d.changed = true; }
}
const saveClaude = (field, value) => store.set("claude", NM.claudeWith(store.get("claude", null), field, value));

export const hooks = {
  unsaved: () => keyDirtyAny(),
  gone() { for (const k of NM.goneAssignments(S.state, S.key)) delete S.key[k]; },   // a draft for an assignment that left can never be saved
  change(t) {
    if (t.matches("[data-key-file]")) { keyChange((d) => { d.file = (t.files && t.files[0]) || null; }); render(); return true; }
    if (t.dataset.keyPt !== undefined) {                    // "חסר ניקוד" follows when the field is left (not drawn again: the next field keeps its click)
      const A = cur(), hint = $("#key-hint");
      if (A && hint) hint.textContent = NM.keyHint(A, keyDraftOf(A));
      return true;
    }
    if (t.dataset.claude && (t.type === "checkbox" || t.tagName === "SELECT")) {
      saveClaude(t.dataset.claude, t.type === "checkbox" ? t.checked : t.value);
      return true;
    }
    return false;
  },
  // the key's draft, and what the current site keeps in this browser (the same keys, website/app.js)
  input(t) {
    if (t.matches("[data-key-text]")) { keyChange((d) => { d.text = t.value; }); return true; }
    if (t.dataset.keyPt !== undefined) { keyChange((d) => { d.points[t.dataset.keyPt] = t.value; }); return true; }
    if (t.dataset.instr === "grade") {
      store.set("instr.grade", t.value);
      const saved = $("#saved-grade");
      if (saved) saved.textContent = "נשמר בדפדפן הזה";
      return true;
    }
    if (t.dataset.claude === "parallel") {
      if (t.value.trim() !== "") saveClaude("parallel", NM.parallelOf(t.value));
      return true;
    }
    return false;
  },
  acts: {
    "key-save": () => { saveKey(false); },
    "key-remove": () => { saveKey(true); },
    "instr-reset"() { store.set("instr.grade", NM.GRADE_INSTR); render(); toast("ההנחיות חזרו לברירת המחדל"); },
  },
};
