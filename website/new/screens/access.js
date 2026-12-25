// The permissions page (#access). Its state is its own (ACC): no other screen reads it.
import * as NM from "../model/index.js";
import { NA } from "../api.js";
import { esc } from "../core/html.js";
import { ICON } from "../core/icons.js";
import { route } from "../core/registry.js";
import { render } from "../core/router.js";
import { person } from "../core/session.js";
import { courses, period } from "../core/state.js";
import { toast } from "../core/toast.js";

// ---------- הרשאות: website/access.js in /new's look ----------
// The same calls and bodies (NA.access / accessChange / newCourse, built by NM.acc*), the same questions before a
// change. Every click saves at once: no edit mode, no "save". The server decides (permissions.MANAGE, moodle/access.py):
// the admin sees everyone, a course manager only the graders of their courses; what the server refuses, does not happen.
const ACC = { data: null, loading: false, error: "", busy: false, open: {},
  draft: { email: "", name: "", role: "editor", courses: [] }, course: { name: "", title: "", manager: "" } };
// the permissions list holds course NAMES ("Linear Algebra", every semester): its Hebrew name from any semester's folder
const accTitle = (name) => (courses().find((c) => NM.courseName(c.folder) === name) || {}).name || name;
async function accLoad() {
  if (ACC.loading) return;
  ACC.loading = true;
  try { ACC.data = await NA.access(); ACC.error = ""; }
  catch (e) { ACC.error = e.message || "לא הצלחתי לקרוא את רשימת ההרשאות."; }
  ACC.loading = false;
  if (route() === "access") render();
}
const accChip = (act, email, value, label, on) => `<button type="button" class="acc-chip${on ? " on" : ""}" data-acc="${act}" data-email="${esc(email)}" data-value="${esc(value)}" aria-pressed="${on}">${on ? "✓ " : ""}${esc(label)}</button>`;
const accSeg = (act, email, current) => `<div class="acc-seg" role="group" aria-label="תפקיד">${NM.ACC_OFFERED.map((r) =>
  `<button type="button" class="${r === current ? "on" : ""}" data-acc="${act}" data-email="${esc(email)}" data-value="${r}" aria-pressed="${r === current}">${NM.ROLE_NAMES[r]}</button>`).join("")}</div>`;

function accPersonHTML(p) {
  const d = ACC.data, c = NM.accCard(p, d, person()), mail = esc(p.email);
  return `<article class="panel acc-person">
    <header>
      <div class="acc-who"><b>${esc(c.name)}</b>${c.mine ? ' <span class="muted">(אני)</span>' : ""}
        ${c.rename ? `<button type="button" class="acc-link" data-acc="rename" data-email="${mail}">שינוי שם</button>` : ""}
        <span class="acc-mail" dir="ltr">${mail}</span></div>
      <div class="acc-rolebox">${c.roles ? accSeg("role", p.email, p.role) : `<b>${NM.ROLE_NAMES[p.role]}</b>`}<span class="acc-hint">${NM.ACC_ROLE_TEXT[p.role] || ""}</span></div>
    </header>
    ${p.role === "admin" ? "" : c.fixed ? '<p class="muted">בודק בכל הקורסים. רק האדמין משנה אותו.</p>' : `
      <div class="acc-line"><span class="acc-label">${p.role === "manager" ? "אילו קורסים מנהל" : "באילו קורסים"}</span><div class="acc-chips">
        ${c.full ? accChip("course", p.email, "", "כל הקורסים", c.all) : ""}${d.courses.map((x) => accChip("course", p.email, x, accTitle(x), !c.all && p.courses.includes(x))).join("")}</div>
        ${!c.full && p.elsewhere ? '<span class="acc-hint">בודק גם בקורס אחר, שלא אתה מנהל.</span>' : ""}</div>`}
    <footer>
      <span class="muted">${p.signedIn ? "כבר נכנס למערכת" : "עוד לא נכנס"}</span>
      <span class="acc-btns">
        ${c.transfer ? `<button type="button" class="acc-link" data-acc="transfer" data-email="${mail}" title="האדם הזה יהיה האדמין, ואתה תהיה בודק תרגילים">העבר אליו את האדמין</button>` : ""}
        ${c.forget ? `<button type="button" class="acc-link" data-acc="forget" data-email="${mail}" title="רק כשהכתובת עברה לחשבון Google אחר">אפס חשבון</button>` : ""}
        ${c.out === "leave" ? `<button type="button" class="btn small danger" data-acc="leave" data-email="${mail}">הורד מהקורסים שלי</button>`
          : c.out === "remove" ? `<button type="button" class="btn small danger" data-acc="remove" data-email="${mail}">הסר מהמערכת</button>` : ""}
      </span>
    </footer>
  </article>`;
}
function accAddHTML() {
  const d = ACC.draft, full = ACC.data.full, cs = ACC.data.courses;
  return `<form class="panel acc-add" id="acc-add" data-acc-form="person">
    <h2>${full ? "הוספת אדם" : "הוספת בודק תרגילים"}</h2>
    <div class="acc-fields">
      <label>המייל האוניברסיטאי שלו<input id="acc-email" name="email" type="email" dir="ltr" required value="${esc(d.email)}" placeholder="name@post.bgu.ac.il"></label>
      <label>שם שיוצג<input id="acc-name" name="name" type="text" maxlength="80" value="${esc(d.name)}" placeholder="למשל: נועה"></label>
    </div>
    ${full ? `<div class="acc-line"><span class="acc-label">תפקיד</span><div class="acc-rolebox">${accSeg("draft-role", "", d.role)}<span class="acc-hint">${NM.ACC_ROLE_TEXT[d.role]}</span></div></div>` : ""}
    ${d.role !== "admin" && (full || cs.length > 1) ? `<div class="acc-line"><span class="acc-label">באילו קורסים</span><div class="acc-chips">
      ${cs.map((c) => accChip("draft-course", "", c, accTitle(c), d.courses.includes(c))).join("")}</div>
      ${full ? '<span class="acc-hint">בלי בחירה: כל הקורסים.</span>' : ""}</div>` : ""}
    <div class="acc-btns"><button class="btn primary" type="submit" ${ACC.busy ? "disabled" : ""}>הוסף</button>
      <span class="muted">הכול ניתן לשינוי בכל רגע, בכרטיס שלו למטה.</span></div>
  </form>`;
}
function accCourseHTML() {
  const c = ACC.course, open = ACC.open.course || c.name || c.title || c.manager;
  return `<details class="panel acc-panel" data-acc-open="course"${open ? " open" : ""}><summary>קורס חדש</summary>
    <form class="acc-add" data-acc-form="course">
      <div class="acc-fields">
        <label>שם הקורס בעברית<input id="acc-c-title" name="title" type="text" maxlength="80" required value="${esc(c.title)}" placeholder="למשל: חדו&quot;א 1"></label>
        <label>שם התיקייה באנגלית<input id="acc-c-name" name="name" type="text" dir="ltr" maxlength="60" required value="${esc(c.name)}" placeholder="Calculus 1"></label>
        <label>המייל של מנהל הקורס (אפשר גם אחר כך)<input id="acc-c-manager" name="manager" type="email" dir="ltr" value="${esc(c.manager)}" placeholder="name@bgu.ac.il"></label>
      </div>
      <div class="acc-btns"><button class="btn primary" type="submit" ${ACC.busy ? "disabled" : ""}>צור קורס</button>
        <span class="muted">נוצרת תיקייה ריקה לקורס בתיקייה המשותפת. המטלות שלו נוצרות במשיכה הראשונה.</span></div>
    </form></details>`;
}
function accLogRows() {
  const when = (t) => { const d = new Date(t); return isNaN(d) ? esc(t) : d.toLocaleString("he-IL", { dateStyle: "short", timeStyle: "short" }); };
  return ACC.data.log.map((e) => `<tr><td>${when(e.at)}</td><td dir="ltr">${esc(e.by === "setup" ? "הקמה" : e.by)}</td>
    <td>${esc(NM.ACC_ACTIONS[e.action] || e.action)}</td><td dir="ltr">${esc(e.email)}</td><td>${esc(NM.accLogRole(e))}</td></tr>`).join("");
}
function accessView() {
  if (!NM.accManages(person())) return `<div class="page-head"><div><h1>אין הרשאה למסך הזה</h1>
    <p>ההרשאות שלך לא כוללות את המסך הזה. האדמין או מנהל הקורס יכולים להוסיף אותן.</p></div></div>`;
  if (!ACC.data) {
    if (ACC.error) return `<div class="page-head"><div><h1>הרשאות</h1><p>${esc(ACC.error)}</p></div></div>
      <button type="button" class="btn secondary" data-acc="reload">${ICON.redo}נסה שוב</button>`;
    accLoad();
    return '<div class="loading">טוען…</div>';
  }
  const d = ACC.data, full = d.full, people = NM.accPeople(d);
  return `<div class="page-head"><div><h1>הרשאות</h1>
      <p>${full ? "נכנס למערכת רק מי שמופיע כאן, עם חשבון Google של הכתובת הזאת. לוחצים על תפקיד או קורס כדי לשנות, והשינוי נשמר מיד."
               : `הבודקים של ${d.courses.map((c) => esc(accTitle(c))).join(", ")}. רק מי שמופיע כאן נכנס לקורס, עם חשבון Google של הכתובת הזאת.`}</p></div></div>
    ${ACC.error ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(ACC.error)}</div></div>` : ""}
    ${accAddHTML()}
    ${full ? accCourseHTML() : ""}
    <h2 class="acc-title">${full ? "מי במערכת" : "הבודקים שלי"} (${people.length})</h2>
    ${people.map(accPersonHTML).join("") || '<p class="muted">עוד אין בודקים בקורס. מוסיפים אותם למעלה.</p>'}
    ${full ? `<details class="panel acc-panel" data-acc-open="log"${ACC.open.log ? " open" : ""}><summary>יומן השינויים (${d.log.length})</summary><div class="acc-scroll"><table class="acc-table small">
      <thead><tr><th>מתי</th><th>מי שינה</th><th>מה</th><th>את מי</th><th>תפקיד</th></tr></thead>
      <tbody>${accLogRows()}</tbody></table></div></details>` : ""}`;
}
async function accSend(body, done, newCourse = false) {
  if (ACC.busy) return false;
  ACC.busy = true; ACC.error = "";
  let ok = true;
  try { ACC.data = await (newCourse ? NA.newCourse(body) : NA.accessChange(body)); toast(done); }
  catch (e) { ACC.error = e.message || "השינוי לא נשמר."; ok = false; }
  ACC.busy = false;
  render();
  return ok;
}
function accLeave(p, name) {
  if (confirm(NM.accAsk.leave(name))) accSend(NM.accBody.leave(p.email), "הורד מהקורסים שלך");
  return true;
}
// a click on the page: true when it was one of its controls
function accClick(t) {
  const sm = t.closest("details[data-acc-open] > summary");  // an open "קורס חדש" or log stays open on the next drawing
  if (sm) { ACC.open[sm.parentElement.dataset.accOpen] = !sm.parentElement.open; return false; }
  const b = t.closest("[data-acc]");
  if (!b) return false;
  const act = b.dataset.acc;
  if (act === "reload") { ACC.error = ""; ACC.data = null; render(); return true; }
  if (!ACC.data) return true;
  const email = b.dataset.email, value = b.dataset.value, p = ACC.data.people.find((x) => x.email === email);
  const me = person(), name = p ? p.name || p.email : "", mine = !!me && email === me.email, full = ACC.data.full;
  ACC.error = "";
  if (act === "draft-role") { ACC.draft.role = value; render(); return true; }
  if (act === "draft-course") { ACC.draft.courses = NM.accToggled(ACC.draft.courses, value); render(); return true; }
  if (!p) return true;
  if (act === "role") {
    const asks = NM.accRoleAsks(p, value, mine, name);
    if (!asks || !asks.every((q) => confirm(q))) return true;
    accSend(NM.accBody.role(email, value), `${name}: ${NM.ROLE_NAMES[value]}`).then((ok) => { if (ok && mine) location.reload(); });
  } else if (act === "course") {
    const r = NM.accCourseClick(p, value, full);
    if (r.leave) return accLeave(p, name);
    if (r.error) { ACC.error = r.error; render(); return true; }
    accSend(r.body, "נשמר");
  } else if (act === "leave") accLeave(p, name);
  else if (act === "rename") { const n = prompt("השם שיוצג:", p.name || ""); if (n !== null) accSend(NM.accBody.rename(email, n.trim()), "השם שונה"); }
  else if (act === "remove") { if (confirm(NM.accAsk.remove(name))) accSend(NM.accBody.remove(email), "הוסר מהמערכת"); }
  else if (act === "forget") { if (confirm(NM.accAsk.forget(name))) accSend(NM.accBody.forget(email), "החשבון אופס"); }
  else if (act === "transfer") {
    if (confirm(NM.accAsk.transfer(name))) accSend(NM.accBody.transfer(email), "האדמין הועבר").then((ok) => { if (ok) location.reload(); });
  }
  return true;
}
function accSubmit(f) {
  if (f.dataset.accForm === "course") {
    accSend(NM.accCourseBody(ACC.course, period()), "הקורס נוצר", true).then((ok) => { if (ok) { ACC.course = { name: "", title: "", manager: "" }; location.reload(); } });
    return;
  }
  const r = NM.accAddBody(ACC.draft, ACC.data || {});
  if (!r) return;
  if (r.error) { ACC.error = r.error; render(); return; }
  accSend(r.body, "נוסף למערכת").then((ok) => { if (ok) { ACC.draft = { email: "", name: "", role: "editor", courses: [] }; render(); } });
}

export const hooks = {
  views: { access: accessView },
  moved(now, was) { if (now === "access" && was !== "access") { ACC.data = null; ACC.error = ""; } },   // read again each time the page opens
  click(t, e) {
    if (route() !== "access" || !accClick(t)) return false;
    e.preventDefault();
    return true;
  },
  input(t) {
    const form = t.closest("[data-acc-form]");
    if (!form) return false;
    const into = form.dataset.accForm === "course" ? ACC.course : ACC.draft;
    if (t.name in into) into[t.name] = t.value;
    return true;
  },
  submit(f, e) {
    const form = f.closest("[data-acc-form]");
    if (!form) return false;
    e.preventDefault();
    accSubmit(form);
    return true;
  },
};
