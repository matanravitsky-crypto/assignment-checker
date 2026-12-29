// The first tab: how strict, what to ignore, and the grade that goes to Moodle.
import * as NM from "../../model/index.js";
import { CS_SHARE } from "../../core/help-texts.js";
import { $, esc } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { render } from "../../core/router.js";
import { courseAsgs, S } from "../../core/state.js";
import { panel } from "../../core/ui.js";
import { csLearnedHTML, csProposalsHTML } from "./rules.js";
import { courseFolder, csChanged, csOf, nums } from "./state.js";

// the table as Moodle gets it, under the rows (NM.tableRanges)
export function rangesHTML(table) {
  const R = NM.tableRanges(table);
  if (!R.rows.length) return "";
  return `<span class="muted">כך יעלה למודל:</span><ul>${R.under != null ? `<li>מתחת ל-${nums(R.under)} ← הציון עצמו</li>` : ""}${R.rows.map((r) => `<li>${r.until == null ? `${nums(r.from)} ומעלה` : `${nums(r.from)} עד פחות מ-${nums(r.until)}`} ← <b>${nums(NM.gNum(r.to))}</b></li>`).join("")}</ul>`;
}
// "נסו ציון": what Moodle gets for the grade typed, or that it doesn't go up (NM.moodleTry)
export const tryOutHTML = (s, raw) => { const got = NM.moodleTry(s, raw); return got === null
  ? `<b class="warn-text">לא עולה למודל</b> <span class="muted">(רק ציון מ-0 עד 100)</span>` : `<b>${nums(got)}</b> במודל`; };
// the assignments of the course that keep their own Moodle policy, as the server lists them (NM.ownMoodlePolicy): no
// mode here touches them. An older server sends no list, and then nothing is said
function ownPolicyHTML() {
  const own = NM.ownMoodlePolicy(S.csOwn[courseFolder()]);
  if (!own || !own.length) return "";
  return `<p class="muted cs-own">לא חל על: ${own.map(esc).join(", ")} (${own.length === 1 ? "מדיניות ציון משלה במודל" : "לכל אחת מדיניות ציון משלה במודל"}).</p>`;
}
// a few grades and what Moodle gets for each under the form as it is; under share, what share does to works graded before
export function csPreviewHTML(E) {
  const s = NM.csBody(E.draft), m = s.moodle, own = ownPolicyHTML();
  if (m.mode === "share") return `<p class="cs-share">${ICON.warn}<span>${CS_SHARE}</span></p>${own}`;
  if (m.mode === "none") return `<p class="cs-share">${ICON.warn}<span>${noneText(E)}</span></p>${own}`;
  if (m.mode === "fixed" && m.fixed == null) return `<p class="muted cs-wait">כתבו את הציון הקבוע, וכאן יופיע מה עולה למודל.</p>${own}`;
  if (m.mode === "table" && !NM.tableRanges(m.table).rows.length) return `<p class="muted cs-wait">מלאו שורה בטבלה, וכאן יופיע מה עולה למודל.</p>${own}`;
  return `<div class="cs-samples">${NM.moodleSamples(s).map((x) => `<span class="cs-sample">${nums(x.grade)} בבדיקה ← <b>${nums(x.moodle)}</b> במודל</span>`).join("")}</div>
    <div class="example">נסו ציון: <input type="number" id="cs-try" value="${esc(S.csTry)}" min="0" max="100" step="any" aria-label="ציון לדוגמה"> בבדיקה ← <span id="cs-try-out">${tryOutHTML(s, S.csTry)}</span></div>${own}`;
}

// "רק הערות, בלי ציון" chosen: what it does, and (before it is saved) how many works already graded keep their pages
// with the grade: there is no redraw of the summary page alone, they change when they are graded again
function noneText(E) {
  const was = NM.csDraft(E.base).moodle.mode === "none";
  const n = was ? 0 : NM.gradedBefore(courseAsgs(), S.csOwn[courseFolder()]);
  const kept = n === 1 ? " עבודה אחת שכבר נבדקה בקורס שומרת את דף הסיכום שלה, עם הציון והניקוד, וכך היא תעלה למודל עד שבודקים אותה שוב."
    : n ? ` ${n} עבודות שכבר נבדקו בקורס שומרות את דף הסיכום שלהן, עם הציון והניקוד, וכך הן יעלו למודל עד שבודקים אותן שוב.` : "";
  return `שום ציון לא עולה למודל, גם של עבודות שכבר נבדקו. עבודה שנבדקת אחרי השמירה יוצאת בלי ציון ובלי נקודות.${kept}`;
}

export function csSettingsHTML(E) {
  const d = E.draft, m = d.moodle, dis = E.busy ? "disabled" : "";
  const lvl = (k, t, desc, isNew) => `<label class="rcard"><input type="radio" name="cs-level" data-cs="level" value="${k}" ${d.level === k ? "checked" : ""} ${dis}><b>${t}${isNew ? `<span class="new-badge">חדש</span>` : ""}</b><small>${desc}</small></label>`;
  const sw = (k, t, desc, label) => `<div class="switch-row"><div><b>${t}</b><small>${desc}</small></div><label class="switch"><input type="checkbox" data-cs="${k}" ${d.ignore[k] ? "checked" : ""} aria-label="${label}" ${dis}><i></i></label></div>`;
  const md = (k, t, desc, extra = "") => `<label class="rcard"><input type="radio" name="cs-md" data-cs="mode" value="${k}" ${m.mode === k ? "checked" : ""} ${dis}><div><b>${t}</b><small>${desc}</small></div>${m.mode === k ? extra : ""}</label>`;
  const fixedExtra = `<div class="md-extra">ציון במודל: <input type="number" id="cs-fixed" value="${esc(m.fixed ?? "")}" min="0" max="100" step="any" aria-label="הציון הקבוע" ${dis}> <span class="muted">(למשל 100, או 1)</span></div>`;
  const tableExtra = `<div class="map-rows">${m.table.map((r, i) => `<div class="map-row">מציון <input type="number" id="map-${i}-from" data-map="${i}" data-k="from" value="${esc(r.from ?? "")}" min="0" max="100" step="any" aria-label="מציון, שורה ${i + 1}" ${dis}> ומעלה <span class="arrow">←</span> במודל <input type="number" id="map-${i}-to" data-map="${i}" data-k="to" value="${esc(r.to ?? "")}" min="0" max="100" step="any" aria-label="הציון במודל, שורה ${i + 1}" ${dis}>
      ${m.table.length > 1 ? `<button type="button" class="icon-act del" data-act="map-del" data-i="${i}" title="הסר שורה" aria-label="הסרת שורה ${i + 1}" ${dis}>${ICON.trash}</button>` : ""}</div>`).join("")}
      <div><button type="button" class="btn ghost small" data-act="map-add" ${dis}>${ICON.plus}שורה</button></div>
      <div class="map-ranges" id="cs-ranges">${rangesHTML(m.table)}</div></div>`;
  return `<div class="cs-grid">
      ${panel("רמת הבדיקה", `<div class="panel-body"><div class="levels">
          ${lvl("lenient", "מקלה", "כל ניכוי של \"רגיל\" פחות נקודה, ולא פחות מ-0.", true)}
          ${lvl("normal", "רגילה", "כמו עמודת \"רגיל\" במחוון.")}
          ${lvl("strict", "מחמירה", "כמו עמודת \"מחמיר\": רגיל + 1.")}</div></div>`, { lg: "csLevel" })}
      ${panel("ממה להתעלם", `<div class="panel-body tight">
          ${sw("calc", "טעות חישוב", "טעות חשבון באמצע דרך נכונה לא מורידה נקודות", "להתעלם מטעות חישוב")}
          ${sw("copy", "טעות בהעתקת השאלה", "נתון שהועתק לא נכון מהשאלה: בודקים לפי מה שהסטודנט העתיק", "להתעלם מטעות בהעתקת השאלה")}
        </div>`, { lg: "csIgnore" })}
      ${panel("הציון שמתפרסם במודל", `<div class="panel-body"><div class="md-opts">
          ${md("grade", "הציון של הבדיקה", "מה שהעבודה קיבלה לפי המחוון.")}
          ${md("fixed", "ציון קבוע לכל הגשה שהציון שלה לא 0", "כל עבודה שהציון שלה מעל 0 מקבלת במודל את אותו ציון, ועבודה עם 0 מקבלת 0.", fixedExtra)}
          ${md("share", "לפי החלק שהוגש", "לכל שאלה חלק שווה מהציון, לפי החלק מהסעיפים שלה שהוגש (כמו בהגשה 0 באלגברה לינארית). עבודה מוקלדת או זהה לעבודה אחרת מקבלת 0.")}
          ${md("table", "טבלת המרה (כלל כללי)", "כל טווח של ציונים בבדיקה מקבל ציון במודל, כמו שתגדירו.", tableExtra)}
          ${md("none", "רק הערות, בלי ציון", "הסטודנטים מקבלים את העבודה המסומנת עם ההערות, בלי ציון ובלי נקודות. שום ציון לא עולה למודל. גם באתר ובסטטיסטיקה אין ציונים, רק מצב לכל סעיף (תקין, יש מה לתקן, שגוי או חסר).")}
        </div>
        <div class="cs-preview" id="cs-preview">${csPreviewHTML(E)}</div></div>`, { lg: "csMoodle", cls: "full" })}
      ${csProposalsHTML()}
      ${csLearnedHTML(E)}
    </div>`;
}

// a row of the Moodle table added or removed
function changeTable(change) {
  const E = csOf();
  if (!E || !E.draft || E.busy) return null;
  const table = E.draft.moodle.table;
  change(table);
  csChanged(E);
  render();
  return table;
}

export const hooks = {
  acts: {
    "map-add"() {
      const table = changeTable((rows) => rows.push({ from: null, to: null }));
      if (table) $(`#map-${table.length - 1}-from`)?.focus();
    },
    "map-del": (btn) => { changeTable((rows) => rows.splice(Number(btn.dataset.i), 1)); },
  },
};
