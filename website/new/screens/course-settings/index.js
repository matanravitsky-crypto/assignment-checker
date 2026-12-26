// "הגדרות הקורס" (#course-settings) and "במילים שלי" (#course-free): one form, saved whole.
import * as NM from "../../model/index.js";
import { NA } from "../../api.js";
import { lgBox, lgBtn } from "../../core/help.js";
import { $, esc } from "../../core/html.js";
import { ICON } from "../../core/icons.js";
import { route } from "../../core/registry.js";
import { render } from "../../core/router.js";
import { guard, mayNot } from "../../core/session.js";
import { course, courseAsgs, myName, periodText, S, sel, setSel } from "../../core/state.js";
import { toast } from "../../core/toast.js";
import { denyBanner } from "../../core/ui.js";
import { chooseView } from "../../parts/choose.js";
import { csPreviewHTML, csSettingsHTML, rangesHTML, tryOutHTML } from "./form.js";
import { csFreeHTML, freeCountHTML, freeMeta, freeRulesHTML, undHTML } from "./free.js";
import { lrnLoad } from "./rules.js";
import {
  courseFolder, CS_FIRST, CS_ROUTES, CS_SCOPE, csChanged, csDirtyAny, csDirtyOf, csForget, csFresh, csKeepOwn, csLoad, csOf,
  csOpenRule, LEARN_FIRST, numOf, SAVED, SAVED_NEXT, whenLtr,
} from "./state.js";
import { hooks as form } from "./form.js";
import { hooks as rules } from "./rules.js";
import { hooks as free } from "./free.js";

// the bar under both tabs: someone else's save since the form was read, a refusal, and "שמור"
function csBarHTML(E) {
  const no = mayNot("settings");
  if (no) return `<div class="cs-bar" id="cs-bar">${denyBanner(no)}</div>`;  // the form is read only (courseSettingsView)
  const dirty = csDirtyOf(E), C = E.conflict;
  const status = E.busy ? "שומר…" : dirty ? "יש שינויים שעוד לא נשמרו" : "אין שינויים שלא נשמרו";
  const cls = ["cs-bar", dirty && "dirty", (dirty || C || E.error || E.notice) && "stick"].filter(Boolean).join(" ");
  return `<div class="${cls}" id="cs-bar">
      ${C ? `<div class="banner warn" role="alert">${ICON.warn}<div><b>${esc(C.by || "מישהו בצוות")} שמר/ה את הגדרות הקורס${C.at ? ` ב-${esc(whenLtr(C.at))}` : ""}, אחרי שהדף נפתח.</b> השינויים שלך עוד לא נשמרו.</div>
        <div class="cs-bar-row"><button class="btn secondary small" data-act="cs-take" ${E.busy ? "disabled" : ""}>לבטל את שלי ולטעון את מה שנשמר</button><button class="btn primary small" data-act="cs-force" ${E.busy ? "disabled" : ""}>לשמור את שלי במקום</button></div></div>` : ""}
      ${E.error ? `<div class="banner warn" role="alert">${ICON.warn}<div><b>לא נשמר.</b> ${esc(E.error)}</div></div>` : ""}
      ${(E.skillsBehind || []).length ? `<div class="banner warn" role="status" id="cs-skills-behind">${ICON.warn}<div><b>${NM.skillsBehindLine(E.skillsBehind)}</b>
        ${E.skillsBehind.map((x) => `<button type="button" class="link" data-skill-rubric="${esc(x.assignment)}">${esc(x.assignment)}</button> <small class="muted">(${esc(x.changes.map(NM.skillChange).join(", "))})</small>`).join(" · ")}</div></div>` : ""}
      ${E.notice ? `<div class="banner" role="status">${ICON.warn}<div>${esc(E.notice)}</div><button type="button" class="icon-act" data-act="cs-notice-close" aria-label="סגירת ההודעה">${ICON.close}</button></div>` : ""}
      <div class="cs-bar-row"><span class="${dirty ? "warn-text" : "muted"}" role="status">${status}</span>
        ${dirty && !E.busy ? `<button class="btn ghost" data-act="cs-undo">ביטול השינויים</button>` : ""}
        <button class="btn primary" data-act="cs-save" ${dirty && !E.busy ? "" : "disabled"}>${E.busy ? ICON.spin : ICON.check}${E.busy ? "שומר…" : "שמור"}</button></div>
    </div>`;
}

function courseSettingsView() {
  const c = course(), folder = courseFolder();
  if (!c || !folder) return chooseView();
  const free = route() === "course-free";
  if (!S.csEdit[folder]) csLoad(folder);
  if (!S.lrn[folder]) lrnLoad(folder);   // also back on a form with unsaved changes (csForget keeps that form and forgets the proposals)
  const E = S.csEdit[folder], ready = !!E.draft;
  const lines = ready ? NM.freeLines(E.draft.free.text).length : 0;
  const savedBy = !ready ? "" : E.base.at
    ? `<span class="muted cs-saved">נשמר לאחרונה על ידי ${esc(E.base.by || "—")}, ${esc(whenLtr(E.base.at))}</span>`
    : `<span class="muted cs-saved">עוד לא נשמרו הגדרות לקורס הזה</span>`;
  const body = E.loading ? `<div class="banner">${ICON.spin}<div>טוען את הגדרות הקורס…</div></div>`
    : E.loadError ? `<div class="banner warn" role="alert">${ICON.warn}<div><b>ההגדרות לא נטענו.</b> ${esc(E.loadError)}.</div><button class="btn secondary small" data-act="cs-retry">לנסות שוב</button></div>`
    : `<fieldset class="plain-set" ${mayNot("settings") ? "disabled" : ""}>${free ? csFreeHTML(E, c) : csSettingsHTML(E)}</fieldset>${csBarHTML(E)}`;
  return `<div class="page-head"><div><h1>הגדרות הקורס</h1><p>${esc(c.name)}, ${esc(periodText())}. ${CS_SCOPE}</p></div>
      <span class="cs-head-side">${savedBy}${lgBtn("csScope")}</span></div>
    ${lgBox("csScope", true)}
    <div class="tabs cs-tabs" role="tablist">
      <a class="tab" role="tab" href="#course-settings" aria-selected="${!free}">${ICON.sliders}ההגדרות</a>
      <a class="tab" role="tab" href="#course-free" aria-selected="${free}">${ICON.pen}במילים שלי (מלל חופשי)<span class="c" id="cs-free-count" ${lines ? "" : "hidden"}>${lines}</span></a>
    </div>
    ${body}`;
}

// after typing (a number, the free text, a rule being written): only what depends on it, so the field keeps its caret
function csRefresh() {
  const E = csOf();
  if (!E || !E.draft) return;
  const set = (id, html) => { const el = document.getElementById(id); if (el) el.innerHTML = html; };
  const bar = $("#cs-bar");
  if (bar) bar.outerHTML = csBarHTML(E);
  set("cs-preview", csPreviewHTML(E));
  set("cs-ranges", rangesHTML(E.draft.moodle.table));
  const lines = NM.freeLines(E.draft.free.text);
  set("cs-free-rules", freeRulesHTML(lines));
  set("cs-free-meta", freeMeta(lines));
  const und = document.getElementById("cs-und");  // only on "במילים שלי" (it asks about Claude Code once drawn)
  if (und) { und.innerHTML = undHTML(E); guard(und); }
  const n = $("#cs-free-n");
  if (n) n.outerHTML = freeCountHTML(E.draft.free.text);
  const c = $("#cs-free-count");
  if (c) { c.textContent = lines.length; c.hidden = !lines.length; }
}

async function csSave(force = false) {
  const folder = courseFolder(), E = csOf(folder);
  if (!E || !E.draft || E.busy) return;
  if (csOpenRule(E)) { toast(LEARN_FIRST, ICON.warn); return; }
  const body = NM.csBody(E.draft), why = NM.csCheck(body);
  if (why) { E.error = why; render(); return; }
  E.busy = true; E.error = ""; E.notice = ""; render();
  try {
    let mine = null;  // a newer save under my name (another tab, a save whose answer was lost): mine to replace
    if (!force) {
      const now = await NA.courseSettings(folder), who = NM.csConflict(E.base, now, myName());
      csKeepOwn(folder, now);
      if (who === "theirs") { E.conflict = now; return; }
      if (who === "mine") mine = now;
    }
    const saved = await NA.saveCourseSettings(folder, body);
    E.base = saved; E.draft = NM.csDraft(saved); E.conflict = null;
    E.skillsBehind = Array.isArray(saved.skillsBehind) ? saved.skillsBehind : [];   // the grading skills that do not have these settings yet
    S.cset[folder] = { data: saved };  // the grading page's line
    if (saved.by && saved.by !== myName()) {
      E.notice = `נשמר, אבל ההגדרות ש${saved.by} שמר/ה${saved.at ? ` ב-${whenLtr(saved.at)}` : ""} חדשות יותר, ולכן הן שבתוקף ומוצגות כאן.`;
    } else if (mine) {
      E.notice = `ההגדרות נשמרו. שמרת אותן גם${mine.at ? ` ב-${whenLtr(mine.at)}` : ""} (בחלון אחר, או בשמירה שהתשובה עליה לא הגיעה), ועכשיו בתוקף מה שבטופס הזה. ${SAVED_NEXT}`;
    } else toast(SAVED);
  } catch (e) {
    E.error = NA.describeError(e);
  } finally {
    E.busy = false;
    render();
  }
}
function csUndo(E, to = E.base) {
  Object.assign(E, csFresh(to));
  render();
}

// the form that may be changed now, or null (still read, or being saved)
const openForm = () => { const E = csOf(); return E && E.draft && !E.busy ? E : null; };
// the radios and switches of the settings
function csPicked(k, t) {
  const E = openForm();
  if (!E) return;
  const d = E.draft;
  if (k === "level") d.level = t.value;
  else if (k === "mode") {
    d.moodle.mode = t.value;
    if (t.value === "table" && !d.moodle.table.length) d.moodle.table.push({ from: null, to: null });
  } else if (k === "calc" || k === "copy") d.ignore[k] = t.checked;
  csChanged(E);
  render();
}
// the numbers, the free text and a rule being written go into the form; the rest of the page that depends on them is
// drawn again, not the field (csRefresh). true: the field was one of these
function csTyped(E, t) {
  const d = E.draft;
  if (t.id === "learn-new") E.newText = t.value;
  else if (t.id === "learn-edit") E.editText = t.value;
  else {
    if (t.id === "cs-fixed") d.moodle.fixed = numOf(t.value);
    else if (t.dataset.map !== undefined) { const row = d.moodle.table[Number(t.dataset.map)]; if (row) row[t.dataset.k] = numOf(t.value); }
    else if (t.id === "cs-free") d.free.text = t.value;
    else return false;
    csChanged(E);
  }
  csRefresh();
  return true;
}

export const hooks = [{
  views: { "course-settings": courseSettingsView, "course-free": courseSettingsView },
  // an unsaved form holds every page but its own two tabs
  holds: (to) => (csDirtyAny() && !CS_ROUTES.includes(to) ? (csOpenRule(csOf()) ? LEARN_FIRST : CS_FIRST) : ""),
  unsaved: () => csDirtyAny(),
  moved(now, was) { if (CS_ROUTES.includes(now) && !CS_ROUTES.includes(was)) csForget(); },   // read again, unless a form waits
  picked() { if (CS_ROUTES.includes(route())) csForget(); },   // the other course's settings are read again, so its header is current
  // a skill that is behind: that assignment's rubric screen, where "לבנות שוב" is
  click(t) {
    const skill = t.closest("[data-skill-rubric]");
    if (!skill) return false;
    const to = courseAsgs().find((a) => a.folder === skill.dataset.skillRubric);
    if (to) { setSel(NM.chooseAssignment(S.state, sel(), to.id)); S.work = null; location.hash = "#rubric"; }
    return true;
  },
  change(t) {
    if (!t.dataset.cs) return false;
    csPicked(t.dataset.cs, t);
    return true;
  },
  input(t) {
    const E = csOf();
    if (t.id === "cs-try") {
      S.csTry = t.value;
      const out = $("#cs-try-out");
      if (E && E.draft && out) out.innerHTML = tryOutHTML(NM.csBody(E.draft), t.value);
      return true;
    }
    return !!(E && E.draft) && csTyped(E, t);
  },
  acts: {
    "cs-save": () => { csSave(); },
    "cs-force": () => { csSave(true); },
    "cs-undo"() { const E = openForm(); if (E) csUndo(E); },
    "cs-take"() {                                           // someone saved since: their settings instead of mine
      const E = csOf();
      if (E && E.conflict && !E.busy) { S.cset[courseFolder()] = { data: E.conflict }; csUndo(E, E.conflict); }
    },
    "cs-retry"() { delete S.csEdit[courseFolder()]; render(); },
    "cs-notice-close"() { const E = csOf(); if (E) { E.notice = ""; render(); } },
  },
}, form, rules, free];
