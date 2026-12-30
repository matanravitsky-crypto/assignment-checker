// "פרטי המטלה" (#details). Its state is S.det.
import * as NM from "../model/index.js";
import { NA } from "../api.js";
import { lgBox, lgBtn } from "../core/help.js";
import { $, esc, when } from "../core/html.js";
import { ICON } from "../core/icons.js";
import { loadFresh } from "../core/loading.js";
import { route } from "../core/registry.js";
import { render } from "../core/router.js";
import { mayNot, person } from "../core/session.js";
import { course, cur, S } from "../core/state.js";
import { toast } from "../core/toast.js";
import { denyBanner, panel } from "../core/ui.js";
import { chooseView } from "../parts/choose.js";

const DET_WHY = { key: NM.POINTS_KEY, table: NM.POINTS_TABLE };
const detDirty = () => !!(S.det.view && S.det.draft && (NM.detailsDirty(S.det.draft, S.det.view) || S.det.draft.confirm)) || !!S.det.busy || !!S.det.matBusy;
function detForget() { if (!detDirty()) { S.det.aid = null; } }
// every path that drops the question being asked also drops what was answered to it: a tick or an ack never outlives the sum / count it was given for
function detDrop() { S.det.prompt = null; S.det.ack = null; S.det.sumTick = false; }
function detReset(A) {
  S.det = { ...S.det, aid: A.id, view: null, mat: null, draft: null, error: "", matError: "", loading: true, busy: false, matBusy: "", prompt: null, ack: null, sumTick: false, raw: {}, sheet: { no: "", topic: "" }, pages: "" };
}
async function detLoad(A) {
  detReset(A);
  try {
    const [view, mat] = await Promise.all([NA.details(A), NA.material(A)]);
    if (S.det.aid !== A.id) return;
    S.det.view = view; S.det.mat = mat; S.det.draft = NM.detailsDraft(view);
  } catch (e) {
    if (S.det.aid === A.id) S.det.error = NA.describeError(e);
  } finally {
    if (S.det.aid === A.id) { S.det.loading = false; if (route() === "details") render(); }
  }
}
function detailsView() {
  const A = cur();
  if (!A) return chooseView();
  if (S.det.aid !== A.id) detLoad(A);
  const D = S.det, v = D.view, d = D.draft, no = mayNot("material");
  const head = `<div class="page-head"><div><h1>פרטי המטלה</h1><p>${esc(course() ? course().name : "")} · ${esc(A.title)}. מה שהבדיקה קוראת על המטלה, ודף התרגיל והפתרון הרשמי שלה.</p></div>
      <span style="margin-inline-start:auto">${lgBtn("details")}</span></div>${lgBox("details", true)}`;
  if (!v || !d) {
    return `${head}${D.error ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(D.error)}</div></div>` : `<div class="banner">${ICON.spin}<div>טוען את פרטי המטלה…</div></div>`}`;
  }
  const lockedQ = v.graded ? `כבר נבדקו ${v.graded} עבודות לפי הסעיפים האלה, ולכן הם לא משתנים.` : "";
  const qRows = d.questions.map((q, i) => `<div class="det-row">
      <label class="sr" for="det-sheet-${i}">שם הדף, שורה ${i + 1}</label>
      <input id="det-sheet-${i}" type="text" dir="auto" data-det="sheet" data-i="${i}" value="${esc(q.sheet)}" placeholder="דף קבוצות" ${lockedQ ? "disabled" : ""}>
      <label class="sr" for="det-nums-${i}">מספרי השאלות, שורה ${i + 1}</label>
      <input id="det-nums-${i}" type="text" dir="ltr" data-det="nums" data-i="${i}" value="${esc(D.raw["n" + i] ?? q.numbers.join(", "))}" placeholder="11, 12" ${lockedQ ? "disabled" : ""}>
      <button type="button" class="btn ghost small" data-act="details-del-q" data-i="${i}" ${lockedQ ? "disabled" : ""} title="הסרת הדף">${ICON.trash}</button></div>`).join("");
  const questions = panel("הסעיפים", `<div class="panel-body">${no ? denyBanner(no) : ""}
      ${lockedQ ? `<div class="banner">${ICON.warn}<div>${esc(lockedQ)} שום עבודה לא נבדקת מחדש מעצמה.</div></div>` : ""}
      <p class="hint">שורה לכל דף שאלות: שם הדף, ומספרי השאלות שנבדקות ממנו, מופרדים בפסיק. הסעיפים של כל שאלה (א, ב, ג) והניקוד שלהם נקבעים במכוון.${NM.noGrade(A) ? " בקורס הזה נותנים רק הערות, ולכן אין כאן ניקוד או ציון מרבי." : ""}</p>
      <div id="det-q">${qRows}</div>
      <div class="row-start" style="gap:8px"><button type="button" class="btn secondary small" data-act="details-add-q" ${lockedQ ? "disabled" : ""}>${ICON.plus}דף שאלות</button></div></div>`);
  const rules = panel("כללי ההגשה", `<div class="panel-body">
      <label class="sr" for="det-rules">כללי ההגשה</label>
      <textarea id="det-rules" rows="4" dir="auto" data-det="rules" style="width:100%;box-sizing:border-box">${esc(d.rules.join("\n"))}</textarea>
      <p class="hint">כלל בכל שורה. הבדיקה שולחת אותם ל-Claude עם כל עבודה.</p></div>`);
  const max = panel("ציון מרבי", `<div class="panel-body">
      <label class="sr" for="det-max">ציון מרבי</label>
      <input id="det-max" type="number" min="1" max="1000" step="any" dir="ltr" data-det="max" value="${esc(d.maxGrade)}" style="width:8em">
      <p class="hint">הציון הסופי נקבע לפי הנקודות שהתקבלו חלקי סכום הנקודות, כפול הציון המרבי. אין בונוס: אי אפשר לקבל יותר ממנו.</p></div>`);
  const bare = NM.noGrade(A), ready = NM.materialsReady(v, D.mat || {}, bare);
  const readyLine = ready.missing.length && v.pedagogyRubric ? "" : ready.missing.length ? `<div class="banner perm-note" role="note">${ICON.warn}<div>עוד חסר כדי לבנות מכוון: ${esc(ready.missing.join(", "))}.</div></div>`
    : `<div class="banner">${ICON.check}<div>${bare ? "יש דף תרגיל ופתרון רשמי." : "יש דף תרגיל, פתרון רשמי וניקוד מאושר."}</div></div>`;
  return `${head}${D.error ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(D.error)}</div></div>` : ""}${readyLine}
    <div class="split wide-first">
      <div class="stack">${questions}${rules}${bare ? "" : `${max}<div id="det-points-box">${detPointsHTML(A)}</div>`}${detSaveHTML(A)}</div>
      <div class="stack">${detSheetHTML(A)}${detSolutionHTML(A)}</div>
    </div>`;
}
// the points of each question, read-only when a key or a rubric holds them (with the server's reason)
function detPointsHTML(A) {
  const D = S.det, v = D.view, d = D.draft, why = NM.pointsLocked(v), labels = NM.labelsOf(d.questions);
  const rows = labels.map((l, i) => {
    const at = v.points.find((p) => p.label === l) || {}, src = at.from;
    const parts = (at.parts || []).map((p) => `${p.label.slice(-1)} ${p.points}`).join(" · ");
    return `<div class="det-row"><span class="rq">${esc(l)}</span>
      <label class="sr" for="det-pt-${i}">ניקוד: ${esc(l)}</label>
      <input id="det-pt-${i}" type="number" min="0.5" max="1000" step="0.5" dir="ltr" data-det="pt" data-i="${i}" value="${esc(d.points[i] ?? "")}" ${why ? "readonly" : ""} style="width:7em" placeholder="—">
      <span class="muted">נק׳</span>${parts ? `<span class="muted">לפי סעיף: ${esc(parts)}</span>` : ""}${src ? `<span class="tag">${src === "key" ? "ממכוון המרצה" : src === "table" ? "מהמכוון" : "מפרטי המטלה"}</span>` : ""}</div>`;
  }).join("");
  const by = v.pointsConfirmed ? `<span class="tag ok">הניקוד אושר${v.pointsConfirmed.by ? `: ${esc(v.pointsConfirmed.by)}` : ""}${v.pointsConfirmed.at ? `, ${esc(when(v.pointsConfirmed.at))}` : ""}</span>` : `<span class="tag">הניקוד עוד לא אושר</span>`;
  return panel("הניקוד לכל סעיף", `<div class="panel-body">
      ${why ? `<div class="banner perm-note" role="note">${ICON.warn}<div>${esc(why)}</div></div>` : ""}
      ${labels.length ? rows : `<p class="lead-line">${NM.detailsCheck(d) ? "קודם מגדירים סעיפים." : "אין סעיפים."}</p>`}
      <div id="det-sum" class="total-line">${detSumHTML()}</div>
      <label id="det-confirm" class="det-confirm" ${NM.confirmSettled(d, v) ? "hidden" : ""}><input type="checkbox" data-det="confirm" ${d.confirm ? "checked" : ""}> הניקוד נכון: מאשר/ת אותו לפי המטלה</label> ${by}</div>`);
}
function detSumHTML() {
  const d = S.det.draft, v = S.det.view;
  const all = d.points.length && d.points.every((p) => p !== "" && p != null && Number.isFinite(Number(p)));
  const sum = d.points.reduce((t, p) => t + (Number(p) || 0), 0);
  return all || sum ? `<span>סך הכל</span><span class="num">${sum} נק׳${Number(d.maxGrade) && sum !== Number(d.maxGrade) ? ` · ציון מרבי ${esc(d.maxGrade)}: הציון יחושב באופן יחסי` : ""}</span>` : "";
}
// the save bar: the first problem, and the two questions the server may ask (409)
function detSaveHTML(A) {
  const D = S.det, p = D.prompt;
  let ask = "";
  if (p && p.type === "ack") {
    ask = `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(`${p.n} עבודות נבדקו לפי הניקוד הקודם${p.approved ? ` (${p.approved} מהן אושרו, ונשארות כמו שהן)` : ""}. הן לא נבדקות מחדש מעצמן. לשמור?`)}</div>
      <button type="button" class="btn primary small" data-act="details-ack-yes">${ICON.check}כן, לשמור</button>
      <button type="button" class="btn ghost small" data-act="details-ack-no">ביטול</button></div>`;
  } else if (p && p.type === "sum") {
    ask = `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(`סכום הנקודות (${p.sum}) שונה מהציון המרבי (${p.maxGrade}): הציון יחושב באופן יחסי, הנקודות שהתקבלו חלקי ${p.sum}, כפול ${p.maxGrade}. אין בונוס מעבר ל-${p.maxGrade}.`)}
      <label class="det-confirm"><input type="checkbox" data-det="sumtick" ${D.sumTick ? "checked" : ""}> הבנתי, הציון יחושב ביחס</label></div></div>`;
  }
  return `<div id="det-save" class="stack">${ask}<div id="det-status"></div>
    <div class="row-start" style="gap:8px"><button type="button" class="btn primary" data-act="details-save">${D.busy ? ICON.spin : ICON.check}${D.busy ? "שומר…" : "שמירה"}</button>
      <button type="button" class="btn ghost" data-act="details-reset">ביטול שינויים</button></div></div>`;
}
// the status line and the buttons, with no new page (so a field keeps its focus while it is typed in)
function detPatch(points) {
  const D = S.det;
  if (!D.view || !D.draft) return;
  if (points) { const b = $("#det-points-box"); if (b) b.innerHTML = detPointsHTML(cur()); }
  const sum = $("#det-sum"); if (sum) sum.innerHTML = detSumHTML();
  const tick = $("#det-confirm"); if (tick) tick.hidden = NM.confirmSettled(D.draft, D.view);
  const bad = NM.detailsCheck(D.draft, D.view), dirty = NM.detailsDirty(D.draft, D.view) || D.draft.confirm;
  const st = $("#det-status");
  if (st) st.innerHTML = bad ? `<p class="hint" role="alert">${ICON.warn} ${esc(bad)}</p>` : "";
  const save = document.querySelector('[data-act="details-save"]');
  if (save) {
    const waits = D.prompt && (D.prompt.type === "ack" || (D.prompt.type === "sum" && !D.sumTick));
    const denied = NM.actDenied(person(), "details-save");
    save.disabled = !!(D.busy || !dirty || bad || waits || denied);
    save.title = denied || (!dirty ? "אין שינוי לשמור" : bad || (waits ? "קודם עונים על השאלה למעלה" : ""));
  }
}
// a field of the form: the draft follows each key; `final` (the field was left) re-reads the numbers and draws the points again
function detEdit(t, final) {
  const D = S.det, d = D.draft, i = Number(t.dataset.i);
  if (!d) return;
  const kind = t.dataset.det;
  if (kind === "sheet") { d.questions[i].sheet = t.value; if (final) detPatch(true); else detPatch(false); }
  else if (kind === "nums") {
    D.raw["n" + i] = t.value;
    const toks = t.value.split(/[,\s]+/).filter(Boolean);
    const nums = toks.map((x) => (/^\d+$/.test(x) ? Number(x) : NaN));
    const next = NM.detailsQuestions(d, d.questions.map((q, k) => (k === i ? { ...q, numbers: nums } : q)));
    D.draft = next;
    if (final) { delete D.raw["n" + i]; if (!nums.some(Number.isNaN)) t.value = nums.join(", "); }
    detPatch(final);
  } else if (kind === "rules") { d.rules = t.value.split("\n").map((r) => r.trim()).filter(Boolean); detPatch(false); }
  else if (kind === "max") { d.maxGrade = t.value === "" ? "" : Number(t.value); detPatch(false); }
  else if (kind === "pt") { d.points[i] = t.value === "" ? "" : Number(t.value); detPatch(false); }
  else if (kind === "confirm") { d.confirm = t.checked; detPatch(false); }
  else if (kind === "sumtick") { D.sumTick = t.checked; detPatch(false); return; }
  if (kind !== "confirm") { detDrop(); const box = $("#det-save"); if (box) { const had = box.querySelector(".banner"); if (had) { box.outerHTML = detSaveHTML(cur()); detPatch(false); } } }
}
async function detSave() {
  const A = cur(), D = S.det;
  if (!A || D.busy || !D.draft) return;
  const bad = NM.detailsCheck(D.draft, D.view);
  if (bad) { D.error = bad; render(); return; }
  D.busy = true; D.error = "";
  render();
  try {
    const body = NM.detailsBody(D.draft, D.view, D.ack, D.sumTick);
    const view = await NA.saveDetails(body);
    D.view = view; D.draft = NM.detailsDraft(view); detDrop(); D.raw = {};
    toast("פרטי המטלה נשמרו. שום עבודה לא נבדקה מחדש.");
    loadFresh();
  } catch (e) {
    const x = (e && e.data) || {};
    if (e.status === 409 && x.needsAck != null) D.prompt = { type: "ack", n: x.needsAck, approved: x.approved || 0 };
    else if (e.status === 409 && x.needsSumAck) { D.prompt = { type: "sum", sum: x.sum, maxGrade: x.maxGrade }; D.sumTick = false; }
    else D.error = NA.describeError(e);
  } finally {
    D.busy = false;
    render();
  }
}
// the exercise sheet and the official solution (POST api/new/material).
function detSheetHTML(A) {
  const D = S.det, m = D.mat || { sheets: [], solution: null, earlier: 0 }, no = mayNot("material");
  const list = m.sheets.length ? m.sheets.map((s) => `<div class="det-row"><span class="rq">דף ${esc(s.sheet)}</span><span dir="auto">${esc(s.topic)}</span><span class="muted" dir="ltr">${esc(s.file)}</span></div>`).join("") : `<p class="lead-line">עוד לא הועלה דף תרגיל.</p>`;
  return panel("דף התרגיל", `<div class="panel-body">${list}
      <div class="det-up"><label for="det-sheet-file">קובץ PDF</label><input id="det-sheet-file" type="file" accept="application/pdf,.pdf">
        <div class="det-row"><label class="sr" for="det-sheet-no">מספר הדף</label><input id="det-sheet-no" type="number" min="0" max="99" dir="ltr" data-det-mat="no" value="${esc(D.sheet.no)}" placeholder="מספר" style="width:6em">
          <label class="sr" for="det-sheet-topic">נושא הדף</label><input id="det-sheet-topic" type="text" dir="auto" data-det-mat="topic" value="${esc(D.sheet.topic)}" placeholder="נושא" ></div>
        <button type="button" class="btn secondary" data-act="material-sheet" ${D.matBusy ? "disabled" : ""}>${D.matBusy === "sheet" ? ICON.spin : ICON.upload}העלאת דף תרגיל</button></div>
      <p class="hint">דף במספר שכבר קיים מוחלף, והקודם נשמר ב-Earlier material. רק PDF.</p>
      ${D.matError && D.matKind === "sheet" ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(D.matError)}</div></div>` : ""}</div>`);
}
function detSolutionHTML(A) {
  const D = S.det, m = D.mat || { solution: null, earlier: 0 }, sol = m.solution;
  const now = sol ? `<p class="lead-line"><b dir="ltr">${esc(sol.file)}</b> · ${esc(sol.pages)} עמודים · ${esc(when(sol.at))}</p>` : `<p class="lead-line">עוד לא הועלה פתרון רשמי.</p>`;
  return panel("הפתרון הרשמי", `<div class="panel-body">${now}
      <div class="det-up"><label for="det-sol-file">קובץ PDF</label><input id="det-sol-file" type="file" accept="application/pdf,.pdf">
        <div class="det-row"><label for="det-sol-pages">עמודים</label><input id="det-sol-pages" type="text" dir="ltr" data-det-mat="pages" value="${esc(D.pages)}" placeholder="1-2, 5 (ריק: כולו)" style="width:12em"></div>
        <button type="button" class="btn secondary" data-act="material-solution" ${D.matBusy ? "disabled" : ""}>${D.matBusy === "solution" ? ICON.spin : ICON.upload}העלאת פתרון רשמי</button></div>
      <p class="hint">נשמרים רק העמודים שנבחרו. הפתרון נקרא בכל בדיקה, ולכן לא מחליפים אותו בזמן שבדיקה של המטלה רצה.${m.earlier ? ` ${esc(m.earlier)} קבצים קודמים שמורים ב-Earlier material.` : ""}</p>
      ${D.matError && D.matKind === "solution" ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(D.matError)}</div></div>` : ""}</div>`);
}
async function detUpload(kind) {
  const A = cur(), D = S.det;
  if (!A || D.matBusy) return;
  const input = $(kind === "sheet" ? "#det-sheet-file" : "#det-sol-file");
  const f = input && input.files && input.files[0];
  D.matKind = kind; D.matError = "";
  const fail = (t) => { D.matError = t; render(); };
  if (!f) return fail("בוחרים קובץ PDF.");
  if (f.size > 30_000_000) return fail("הקובץ גדול מדי (עד 30 MB)");
  const body = { course: A.courseFolder, assignment: A.folder, kind, fileName: f.name };
  if (kind === "sheet") {
    const no = Number(D.sheet.no), topic = String(D.sheet.topic || "").trim();
    if (D.sheet.no === "" || !Number.isInteger(no) || no < 0 || no > 99) return fail("מספר הדף צריך להיות מספר שלם בין 0 ל-99.");
    if (!topic) return fail("כותבים את נושא הדף.");
    Object.assign(body, { sheet: no, topic });
  } else if (String(D.pages).trim()) {
    const pages = NM.parsePages(D.pages);
    if (!pages) return fail("העמודים נכתבים כך: 1-3, 7 (מספרים מ-1, וטווח עולה).");
    body.pages = pages;
  }
  D.matBusy = kind;
  render();
  try {
    body.data = NM.b64(new Uint8Array(await f.arrayBuffer()));
    D.mat = await NA.uploadMaterial(body);
    D.matError = "";
    toast(kind === "sheet" ? "דף התרגיל נשמר." : "הפתרון הרשמי נשמר.");
  } catch (e) {
    D.matError = NA.describeError(e);
  } finally {
    D.matBusy = "";
    render();
  }
}

// the form with other rows: what was typed raw, and a question that was being asked about the old ones, are dropped
function detRows(draft) {
  S.det.draft = draft;
  S.det.raw = {};
  detDrop();
  render();
}
// the page numbers of the solution, and the number and topic of the sheet
function detMaterialField(t) {
  if (t.dataset.detMat === undefined) return false;
  if (t.dataset.detMat === "pages") S.det.pages = t.value; else S.det.sheet[t.dataset.detMat] = t.value;
  return true;
}

export const hooks = {
  views: { details: detailsView },
  drawn() { if (route() === "details") detPatch(false); },
  unsaved: () => detDirty(),
  moved(now, was) { if (now === "details" && was !== "details") detForget(); },   // read again each time the page opens, unless a draft waits
  change(t) {
    if (t.dataset.det) { detEdit(t, true); return true; }
    return detMaterialField(t);
  },
  input(t) {
    if (t.dataset.det && t.dataset.det !== "sumtick") { detEdit(t, false); return true; }
    return detMaterialField(t);
  },
  acts: {
    "details-save": () => { detSave(); },
    "details-reset"() { if (S.det.view) { S.det.error = ""; detRows(NM.detailsDraft(S.det.view)); } },
    "details-add-q"() {
      const d = S.det.draft;
      if (!d) return;
      d.questions.push({ sheet: "", numbers: [] });
      detRows(d);
      $("#det-sheet-" + (d.questions.length - 1))?.focus();
    },
    "details-del-q"(btn) {
      const d = S.det.draft, i = Number(btn.dataset.i);
      if (d) detRows(NM.detailsQuestions(d, d.questions.filter((_, k) => k !== i)));
    },
    "details-ack-yes"() { if (S.det.prompt) { const n = S.det.prompt.n; detDrop(); S.det.ack = n; detSave(); } },
    "details-ack-no"() { detDrop(); render(); },
    "material-sheet": () => { detUpload("sheet"); },
    "material-solution": () => { detUpload("solution"); },
  },
};
