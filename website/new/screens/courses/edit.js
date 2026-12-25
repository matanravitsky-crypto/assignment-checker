// The window of "עריכת קורסים".
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { lgBox, lgBtn } from "../../core/help.js";
import { $, esc } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { loadFresh } from "../../core/loading.js";
import { route } from "../../core/registry.js";
import { render } from "../../core/router.js";
import { person } from "../../core/session.js";
import { period, S, sel, setSel } from "../../core/state.js";
import { toast } from "../../core/toast.js";

// ---------- עריכת קורסים: קורס בשנים ובסמסטרים שנבחרו, ומטלות שרק גדלות (the logic is NM.edit*; it extends NM.add*) ----------
// GET api/course/options and POST api/course are the admin's on the server; the three buttons are disabled for the others
// (ACT_THING). Names are made on the server (moodle/new_folders.py): here a person picks what exists or types a new course.
// Every ticked cell is one POST api/course, sent one after another; a cell that fails does not stop the others
async function editOpen(courseName) {
  if (S.add) return;
  S.add = { opts: null, form: null, loading: true, busy: false, error: "", summary: null };
  render();
  const X = S.add;
  try {
    X.opts = await NA.courseOptions();
    X.form = NM.editInit(X.opts, period(), courseName || "");
  } catch (e) { X.error = NA.describeError(e); }
  X.loading = false;
  if (S.add === X) render();
}
function addClose() { if (S.add && !S.add.busy) { S.add = null; render(); } }
function addModalHTML() {
  const X = S.add, foot = (go) => `<span class="hint">פותח תיקיות בדרייב. שום דבר לא נמחק.</span>
    <button class="btn secondary" data-act="add-close" ${X.busy ? "disabled" : ""}>${X.summary ? "סגירה" : "ביטול"}</button>${go}`;
  const head = `<div class="modal-head"><div><h2 id="add-title">עריכת קורסים</h2><p>קורס בשנים ובסמסטרים שתבחרו, ומספר המטלות שלו</p></div>
      <span class="end" style="display:flex;gap:8px;align-items:center;margin-inline-start:auto">${lgBtn("courses-edit")}
      ${X.busy ? "" : `<button class="icon-act" data-act="add-close" aria-label="סגירה">${ICON.close}</button>`}</span></div>${lgBox("courses-edit", true)}`;
  if (X.loading || !X.form) {
    return `<div class="modal" role="dialog" aria-modal="true" aria-labelledby="add-title">${head}
      <div class="modal-body">${X.loading ? `<p class="muted">${ICON.spin} טוען…</p>` : `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(X.error)}</div></div>`}</div>
      <div class="modal-foot">${foot("")}</div></div>`;
  }
  const o = X.opts, f = NM.addResolve(X.opts, X.form), c = NM.editCheck(o, f, S.state);
  const known = o.courses.find((x) => x.name === f.course);
  const sel = (v, cur) => (v === cur ? " selected" : "");
  const max = o.maxAssignments || 15;
  const cell = (year, semester) => {
    const key = `${year}/${semester}`, have = known ? (known.counts || {})[key] ?? null : null, on = !!f.cells[key];
    return `<td><label class="edit-cell${on ? " on" : ""}"><input type="checkbox" data-cell="${key}" ${on ? "checked" : ""} ${X.busy || !f.course ? "disabled" : ""}>
      <span>${have ? `קיים · ${have} מטלות` : have === 0 ? "קיים · עוד בלי מטלות" : "עוד אין"}</span></label>
      ${on ? `<input class="edit-over" type="number" min="1" max="${max}" data-over="${key}" value="${esc((f.over || {})[key] || "")}" placeholder="${esc(f.count || "כמה")}" aria-label="כמה מטלות ב${esc(key)}" ${X.busy ? "disabled" : ""}>` : ""}</td>`;
  };
  const fresh = c.lines.some((l) => !known || !(known.counts || {})[l.key]);
  return `<div class="modal add-modal" role="dialog" aria-modal="true" aria-labelledby="add-title">${head}
    <div class="modal-body add-form">
      ${X.error ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(X.error)}</div></div>` : ""}
      <label>הקורס<select id="add-course" data-add="course" ${X.busy ? "disabled" : ""}><option value=""${sel("", f.course)} disabled>בחירת קורס…</option>
        ${o.courses.map((x) => `<option value="${esc(x.name)}"${sel(x.name, f.course)}>${esc(x.title || x.name)} (${esc(x.name)})</option>`).join("")}
        <option value="__new"${sel("__new", f.course)}>קורס חדש…</option></select></label>
      ${known ? `<p class="hint">${esc(known.title || "")} · <span dir="ltr">${esc(known.name)}</span> — שני השמות קבועים בכל השנים.</p>` : ""}
      ${f.course === "__new" ? `<div class="add-new">
        <p class="hint">קורס שכבר קיים בשנה אחרת? כותבים את שמו או בוחרים מההצעות, והשם השני יתמלא לבד.</p>
        <label>שם הקורס בעברית (כך הוא מוצג באתר)<input id="add-title-he" data-add="title" maxlength="60" autocomplete="off" list="add-titles" value="${esc(f.title)}" placeholder="למשל: חדוא 1"></label>
        <label>שם הקורס באנגלית (שם התיקייה בדרייב: אותיות, ספרות, רווח ומקף)<input id="add-name" data-add="name" maxlength="60" dir="ltr" autocomplete="off" list="add-names" value="${esc(f.name)}" placeholder="Calculus 1"></label>
        <datalist id="add-names">${o.courses.map((x) => `<option value="${esc(x.name)}">${esc(x.title || "")}</option>`).join("")}</datalist>
        <datalist id="add-titles">${o.courses.filter((x) => x.title).map((x) => `<option value="${esc(x.title)}">${esc(x.name)}</option>`).join("")}</datalist></div>` : ""}
      <fieldset class="edit-grid"><legend>באילו שנים וסמסטרים</legend><table><thead><tr><th></th>${NM.SEMESTERS.map((x) => `<th>${esc(NM.SEM_TITLE[x].replace("סמסטר ", ""))}</th>`).join("")}</tr></thead><tbody>
        ${NM.editRows(o).map((r) => `<tr><th scope="row">${esc(r.year)}${r.isNew ? " (שנה חדשה)" : ""}</th>${NM.SEMESTERS.map((x) => cell(r.year, x)).join("")}</tr>`).join("")}
      </tbody></table></fieldset>
      <div class="add-row">
        <label>כמה מטלות (סך הכול, בכל תא מסומן)
          <select id="add-count" data-add="count" ${X.busy ? "disabled" : ""}><option value=""${sel("", f.count)}>בחירה…</option>
            ${Array.from({ length: max }, (_, i) => i + 1).map((n) => `<option value="${n}"${sel(String(n), String(f.count))}>${n}</option>`).join("")}</select></label>
        ${fresh && f.course ? `<fieldset class="add-start"><legend>המספור מתחיל ב-</legend>
          ${["0", "1"].map((v) => `<label><input type="radio" name="add-start" data-add="start" value="${v}"${f.start === v ? " checked" : ""}> ${v}</label>`).join("")}</fieldset>` : ""}
      </div>
      <ul class="edit-preview" id="add-preview">${c.lines.map((l) => `<li>${esc(l.text)}</li>`).join("")}</ul>
      <ul class="edit-errs warn-text" id="add-errs">${f.course && c.lines.length ? c.errs.map((e) => `<li>${esc(e)}</li>`).join("") : ""}</ul>
      ${X.summary ? `<div class="edit-summary" role="status">${X.summary.done.map((t) => `<p>✓ ${esc(t)}</p>`).join("")}${X.summary.failed.map((t) => `<p class="warn-text">✗ ${esc(t)}</p>`).join("")}</div>` : ""}
    </div>
    <div class="modal-foot">${foot(`<button class="btn primary" id="add-go" data-act="course-edit-go" ${c.ok && !X.busy ? "" : "disabled"}>${X.busy ? ICON.spin : ICON.plus}${X.busy ? "פותח…" : "שמירה"}</button>`)}</div></div>`;
}
// a letter typed in a name: only the preview and the button change (the field keeps its caret)
function editPatch() {
  const X = S.add, c = X && X.form ? NM.editCheck(X.opts, X.form, S.state) : null;
  if (!c) return;
  const p = $("#add-preview"), e = $("#add-errs"), go = $("#add-go");
  if (p) p.innerHTML = c.lines.map((l) => `<li>${esc(l.text)}</li>`).join("");
  if (e) e.innerHTML = c.lines.length ? c.errs.map((x) => `<li>${esc(x)}</li>`).join("") : "";
  if (go) go.disabled = !c.ok || X.busy || !!NM.actDenied(person(), "course-edit-go");
}
async function editGo() {
  const X = S.add;
  if (!X || !X.form || X.busy) return;
  const form = NM.addResolve(X.opts, X.form), check = NM.editCheck(X.opts, form, S.state);
  if (!check.ok) return;
  const bodies = NM.editBodies(X.opts, form, S.state);
  X.busy = true; X.error = ""; X.summary = null;
  render();
  const results = [];
  for (let i = 0; i < bodies.length; i++) {
    const { year, semester } = bodies[i];
    try { results.push({ year, semester, res: await NA.addCourse(bodies[i]) }); }
    catch (e) { results.push({ year, semester, error: NA.describeError(e) }); }
  }
  const sum = NM.editSummary(results), ok = results.filter((r) => r.res);
  try { await loadFresh(); } catch (e) { X.error = NA.describeError(e); }
  if (!sum.failed.length && results.length === 1) {   // one course opened or grown: the pickers go to it
    S.add = null;
    setSel(NM.addLanding(S.state, sel(), ok[0].res));
    S.work = null;
    toast(NM.addToast(ok[0].res));
    if (route() === "courses") render(); else location.hash = "#course";
    return;
  }
  X.busy = false; X.summary = sum;
  if (ok.length) { X.form = { ...X.form, cells: Object.fromEntries(results.filter((r) => r.error).map((r) => [`${r.year}/${r.semester}`, true])) }; try { X.opts = await NA.courseOptions(); } catch (e) { /* the grid keeps the old counts */ } }
  if (S.add === X) render();
}

// a field of the window: a tick of the grid, a "start from" of a cell, or a field of the course itself
function addField(t) {
  const X = S.add, { add, cell, over } = t.dataset;
  let next = { ...X.form };
  if (cell) next.cells = { ...next.cells, [cell]: t.checked };
  else if (over) next.over = { ...next.over, [over]: t.value };
  else next[add] = t.value;
  if (add === "name" || add === "title") next = NM.addResolve(X.opts, next);
  if (add === "course") next = { ...next, name: "", title: "" };
  X.form = next;
  X.error = ""; X.summary = null;
  render();
}

export const hooks = {
  modal: () => (S.add ? addModalHTML() : ""),
  closeWindow() { if (!S.add) return false; addClose(); return true; },
  moved() { if (S.add && !S.add.busy) S.add = null; },
  click(t) {                                                // the dimmed page around the window
    if (t.id !== "modal" || !S.add) return false;
    addClose();
    return true;
  },
  change(t) {
    if (!(S.add && S.add.form && (t.dataset.add || t.dataset.cell || t.dataset.over))) return false;
    addField(t);
    return true;
  },
  input(t) {
    if (!(S.add && S.add.form && (t.dataset.add === "name" || t.dataset.add === "title"))) return false;
    S.add.form[t.dataset.add] = t.value;
    editPatch();
    return true;
  },
  acts: {
    "course-edit-open": (btn) => { editOpen(btn.dataset.editCourse); },
    "course-edit-go": () => { editGo(); },
    "add-close": () => addClose(),
  },
};
