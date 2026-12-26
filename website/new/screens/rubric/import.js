// Bringing in a rubric that exists already: the file, the import while it runs, and its text to go over.
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { $, esc } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { render } from "../../core/router.js";
import { person } from "../../core/session.js";
import { cur, S } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { readyStep } from "../../parts/ready.js";
import { rbDiscardBtn, rbJobError } from "./common.js";
import { rbDo } from "./engine.js";
import { rbRemarksHTML } from "./remarks.js";
import { impDirty, rbApproveFoot, tbLoad } from "./table.js";

// POST api/new/rubric/import and import-text (rubric/importing.py).
// the drop zone: a file is chosen (or dropped), the cost line and the yes come before anything is sent; `restart` sets a stopped draft aside
export function rbImportZoneHTML(restart, title) {
  const f = S.rb.imp && S.rb.imp.file ? S.rb.imp : null, why = f ? NM.importCheck(f.name, f.size) : "";
  const block = rbImportBlock(), off = !!S.rb.busy || !f || !!why || !!block;
  return `<div class="rb-import" role="group" aria-label="העלאת מחוון קיים"><h4 style="margin:18px 0 6px">${esc(title || "יש כבר מחוון? העלאת מחוון קיים")}</h4>
    <label class="drop ${f ? "has" : ""}" data-imp-drop="1">${ICON.upload}<span>${f ? esc(f.name) : "גוררים לכאן קובץ, או לוחצים לבחירה"}</span>
      <small><bdi dir="ltr">${esc(NM.IMPORT_ACCEPT.join(" "))}</bdi> · עד 30 MB</small>
      <input id="imp-file" type="file" accept="${esc(NM.IMPORT_ACCEPT.join(","))}"></label>
    ${why ? `<p class="warn-text" role="alert" style="margin:6px 0">${ICON.warn} ${esc(why)}</p>` : ""}
    ${f && !why ? `<p class="rb-cost lead-line" id="imp-cost" style="margin:8px 0 4px"><b>עלות:</b> ${esc(NM.importCostLine(f.name, f.size))}</p>` : ""}
    <div class="rb-acts"><button class="btn secondary" data-act="rb-import" data-restart="${restart ? 1 : 0}" ${off ? "disabled" : ""} title="${esc(block)}">תמלול המחוון והפיכתו לטיוטה</button>
      ${block ? `<span class="hint" id="imp-why">${esc(block)}</span>` : ""}</div>
    <p class="hint">Claude מתמלל את הקובץ מילה במילה, Python בודק אותו ומתאים את הניקוד לפרטי המטלה. הקובץ המקורי נשמר ונמסר יחד עם המחוון.</p></div>`;
}
// why an import cannot run here now: only Claude Code of this computer (the build's materials are not needed: the rubric is brought in)
const rbImportBlock = () => (readyStep().step !== "ok" ? "Claude Code לא מוכן במחשב הזה (למעלה)" : S.rb.busy ? "רגע, הפעולה הקודמת עוד רצה" : "");
function rbImportSet(file) {
  const A = cur();
  S.rb.imp = file ? { aid: A && A.id, file, name: file.name, size: file.size, md: null } : null;
  render();
}
function rbImport(restart) {
  const f = S.rb.imp && S.rb.imp.file;
  if (!f || NM.importCheck(f.name, f.size) || rbImportBlock() || !confirm(NM.importAsk(f.name, f.size, restart))) return;
  rbDo("import", async (A) => {
    const data = NM.b64(new Uint8Array(await f.arrayBuffer()));
    await NA.importRubric(A, f.name, data, restart);
    S.rb.imp = null; S.rb.tb = null;
    toast("הייבוא התחיל. אפשר לצאת מהעמוד.");
  });
}
// an imported rubric has no table to reopen and no round: it changes by importing again (the new file becomes a draft, the delivered one stays until it is approved)
export const rbReimportHTML = (r, asIs) => `${rbJobError(r)}<p class="hint" style="margin:0 0 8px">${esc(NM.REIMPORT_LINE)}</p>
  ${asIs ? `<div class="rb-acts"><button class="btn secondary" data-act="rb-approve-asis" ${S.rb.busy ? "disabled" : ""}>אישור כמו שהוא</button></div>` : ""}
  ${rbImportZoneHTML(true, "ייבוא מחדש")}`;
export function rbImportingHTML(r) {
  const j = r.job && r.job.kind === "import" ? r.job : null, d = r.draft || {};
  if (j && j.running) {
    const line = NM.jobLine(j) || "מתמללים את המחוון…";
    return `<div class="banner" role="status">${ICON.spin}<div id="rb-job-line">${esc(line)}</div></div><p class="hint">הריצה במחשב הזה. אפשר לצאת מהעמוד ולחזור.</p>`;
  }
  const err = j && j.error ? `<div class="banner warn" role="alert">${ICON.warn}<div style="white-space:pre-line">${esc(j.limit ? "המכסה של Claude נגמרה. " : "")}${esc(j.error)}</div></div>`
    : `<div class="banner warn" role="status">${ICON.warn}<div>הייבוא של ${esc(d.source || "הקובץ")} לא הסתיים. אפשר להעלות שוב.</div></div>`;
  return `${err}${rbImportZoneHTML(true)}<div class="rb-foot">${rbDiscardBtn()}</div>`;
}
const impSave = () => rbDo("save", async (A) => {
  const md = S.rb.imp.md;
  try { await NA.importText(A, md); S.rb.imp.md = null; toast("הטקסט נשמר."); await tbLoad(A); }
  catch (e) { toast(NA.describeError(e), ICON.warn); }
});
// the review of an imported rubric: its points against the details, the [?] list, its text and the original file
export function rbImportedHTML(r, T, head) {
  const D = T.data, rows = NM.importRows(D, D.now), imp = S.rb.imp && S.rb.imp.aid === S.rb.aid ? S.rb.imp : (S.rb.imp = { aid: S.rb.aid, md: null });
  const text = imp.md != null ? imp.md : D.markdown;
  const kindText = { same: "זהה", differs: "ניקוד שונה", unmatched: "לא מתאים לשאלה במטלה", missing: "אין במחוון", new: "ייכתב באישור" };
  const tr = rows.map((x) => `<tr class="${["same", "differs", "new"].includes(x.kind) ? "" : "bad"}"><td dir="auto">${esc(x.label)}${x.match && x.match !== x.label ? ` <small class="muted">← ${esc(x.match)}</small>` : ""}</td>
      <td class="num">${x.got == null ? "-" : esc(x.got)}</td><td class="num">${x.expected == null ? "-" : esc(x.expected)}</td>
      <td class="${x.ok ? "" : "warn-text"}">${esc(kindText[x.kind])}</td></tr>`).join("");
  const unsure = (D.unsure || []).length ? `<h5 style="margin:12px 0 4px">מה לא היה ברור ([?])</h5><ul class="rm-asks">${D.unsure.map((u) => `<li dir="auto">${esc(u)}</li>`).join("")}</ul>` : "";
  const problems = (D.problems || []).length ? `<div class="banner warn" role="alert">${ICON.warn}<div style="white-space:pre-line">${D.problems.map(esc).join("\n")}</div></div>` : "";
  const warns = (D.warnings || []).length ? `<div class="banner" role="status">${ICON.warn}<div>${D.warnings.map(esc).join("<br>")}</div></div>` : "";
  const writes = NM.importWritesLine(D), writesLine = writes ? `<div class="banner" role="status">${ICON.check}<div>${esc(writes)}</div></div>` : "";
  const diff = rows.filter((x) => x.kind === "differs");
  const diffLine = diff.length ? `<div class="banner" role="status">${ICON.warn}<div>ניקוד שונה מהפרטים (${diff.map((x) => `${esc(x.label)}: ${esc(x.got)} במקום ${esc(x.expected)}`).join("; ")}). זו לא חסימה: הניקוד משתנה באישור, אחרי שאומרים כן עם מספר העבודות שכבר נבדקו.</div></div>` : "";
  const orig = D.file ? `<a class="link" href="${esc(NA.fileUrl(D.file))}" target="_blank" rel="noopener">הקובץ המקורי (${esc(D.source || "")})</a>` : "";
  const pdf = D.pdf ? `<a class="link" href="${esc(NA.fileUrl(D.pdf) + "&v=" + (D.pdfAt || ""))}" target="_blank" rel="noopener">ה-PDF של המחוון</a>`
    : `<span class="hint">המחוון לא היה PDF: אחרי האישור אין PDF לאנשים (ה-PDF הקודם, אם יש, עובר לארכיון)</span>`;
  return `${head}${problems}${warns}${writesLine}${diffLine}
    <div class="tb-bar">${orig}${pdf}<span id="tb-dirty" class="warn-text" ${impDirty() ? "" : "hidden"}>יש שינויים שלא נשמרו<button type="button" class="btn ghost small" data-act="tb-revert">ביטול השינויים</button></span></div>
    <h4 style="margin:12px 0 6px">הניקוד במחוון מול פרטי המטלה</h4>
    <table class="tb-q" style="width:100%"><thead><tr><th>שאלה</th><th>במחוון</th><th>היום</th><th></th></tr></thead><tbody>${tr}</tbody></table>
    ${unsure}
    <label class="tb-note" style="margin-top:12px">Rubric.md (התמלול, אפשר לתקן)<textarea class="tb-in" id="imp-md" rows="16" dir="auto">${esc(text)}</textarea></label>
    <div class="rb-acts"><button class="btn secondary small" data-act="imp-save" ${S.rb.busy || !impDirty() ? "disabled" : ""}>שמירה</button>
      <span class="hint">שמירה קוראת מחדש את טבלת הניקוד שבטקסט ומסירה שמות.</span></div>
    ${rbRemarksHTML(r)}${rbApproveFoot(r, T)}`;
}

// the text of the imported rubric, typed: no new drawing (the field keeps its focus); the save and the approve follow
function impTyped(text) {
  S.rb.imp.md = text;
  const dirty = impDirty(), busy = !!S.rb.busy, me = person();
  const mark = $("#tb-dirty"), save = $('[data-act="imp-save"]'), approve = $('[data-act="rb-approve"]');
  if (mark) mark.hidden = !dirty;
  if (save) save.disabled = !dirty || busy || !!NM.actDenied(me, "imp-save");
  if (approve) {
    const gates = NM.approveGates({ ...S.rb.data, table: S.rb.tb && S.rb.tb.data });
    approve.disabled = dirty || busy || gates.some((g) => g.blocking) || !!NM.actDenied(me, "rb-approve");
  }
}
const onZone = (t) => !!(t.closest && t.closest("[data-imp-drop]"));

export const hooks = {
  drag(t, e) {
    if (!onZone(t)) return false;
    e.preventDefault();
    return true;
  },
  drop(t, e) {
    if (!onZone(t)) return false;
    e.preventDefault();
    const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (f) rbImportSet(f);
    return true;
  },
  change(t) {
    if (t.id !== "imp-file") return false;
    rbImportSet(t.files && t.files[0]);
    return true;
  },
  input(t) {
    if (t.id !== "imp-md" || !S.rb.imp) return false;
    impTyped(t.value);
    return true;
  },
  acts: {
    "rb-import": (btn) => { rbImport(btn.dataset.restart === "1"); },
    "imp-save": () => { impSave(); },
  },
};
