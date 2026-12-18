/* הרשאות באתר: המסך "הרשאות" של המנהל, ומה כל תפקיד רואה באתר.

   - המסך (view): רשימת האנשים, הוספה ועריכה (תפקיד, קורסים, מה מותר), הסרה, העברת הניהול, והיומן של כל שינוי.
     הכול דרך api/access, שהשרת פותח רק למנהל. שום החלטה לא מתקבלת כאן: מה שהשרת מסרב לו, לא קורה.
   - ההסתרה (routeOk, prune, nav): מי שאין לו הרשאה לא רואה את הלשונית ואת הכפתור. זו נוחות בלבד; האכיפה בשרת
     (dashboard/permissions.py), ומי שיגיע לכפתור בדרך אחרת יקבל סירוב.
   בלי רשימת הרשאות במערכת (BodekAuth.on() שקרי) שום דבר לא מוסתר והלשונית לא מופיעה. */
(function () {
  "use strict";
  const AUTH = window.BodekAuth;
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const ROLES = { admin: "מנהל", editor: "עורך", viewer: "צופה" };
  const CAN = { pull: "משיכה ממודל", grade: "בדיקה", review: "בדיקה ידנית", rubric: "מחוון ומפתח", reports: "דוחות", return: "החזרה למודל" };
  const SEES = { progress: "התקדמות", stats: "סטטיסטיקה", reports: "דוחות", works: "עבודות וציונים" };
  const ACTIONS = { init: "הקמה", add: "נוסף", change: "שונה", remove: "הוסר", transfer: "הניהול הועבר", forget_account: "חשבון אופס", first_sign_in: "כניסה ראשונה" };
  let ctx = null;                       // { api, render, toast, courseName } מ-app.js
  const S = { data: null, loading: false, error: "", edit: null, busy: false };

  // ---------- מה כל תפקיד רואה ----------
  const me = () => (AUTH.on() ? AUTH.me() : null);
  const can = (what) => { const m = me(); return !m || m.can.includes(what); };
  const sees = (what) => { const m = me(); return !m || m.sees.includes(what); };
  const staff = () => { const m = me(); return !m || m.role !== "viewer"; };
  const admin = () => me()?.role === "admin";
  const ROUTES = {
    "/pull": () => can("pull"), "/grade": () => can("grade"), "/review": () => can("review"), "/return": () => can("return"),
    "/stats": () => sees("stats"), "/runs": staff, "/settings": staff, "/access": admin,
  };
  const routeOk = (r) => (ROUTES[r] ? ROUTES[r]() : true);
  const STAGE = { pull: "pull", grade: "grade", ret: "return" };
  const ACTS = {
    "pull-full": "pull", "pull-pick-go": "pull",
    "grade-one": "grade", "grade-more": "grade", "grade-pick-go": "grade", "grade-stop": "grade", claim: "grade", "claim-next": "grade",
    release: "grade", "release-mine": "grade",
    "key-save": "rubric", "key-remove": "rubric",
    "open-upload": "return", "send-confirm": "return", "send-resume": "return", "send-stop": "return", "grades-flow": "return", "grades-confirm": "return",
  };

  function nav() {
    document.querySelectorAll(".nav a[data-route]").forEach((a) => { a.hidden = !routeOk(a.dataset.route); });
  }
  /* אחרי כל ציור של הדף: כפתורים של פעולה שאין עליה הרשאה יורדים מהדף */
  function prune(root) {
    if (!me() || admin()) return;
    root.querySelectorAll("[data-run]").forEach((b) => { if (!can(STAGE[b.dataset.run] || b.dataset.run)) b.remove(); });
    root.querySelectorAll("[data-act]").forEach((b) => { const need = ACTS[b.dataset.act]; if (need && !can(need)) b.remove(); });
    root.querySelectorAll('a[href^="#/"]').forEach((a) => { if (!routeOk(a.getAttribute("href").slice(1).split("?")[0])) a.remove(); });  // קישור למסך שאין עליו הרשאה
  }
  const denied = () => `<div class="page-head"><div><h1>אין הרשאה למסך הזה</h1>
    <p>ההרשאות שלך לא כוללות את המסך הזה. מי שמנהל את המערכת יכול להוסיף אותן.</p></div></div>`;

  // ---------- המסך של המנהל ----------
  async function load() {
    if (S.loading) return;
    S.loading = true;
    try { S.data = await ctx.api("api/access"); S.error = ""; }
    catch (e) { S.error = e.message || "לא הצלחתי לקרוא את רשימת ההרשאות."; }
    S.loading = false;
    ctx.render();
  }

  const courseList = (p) => (p.role === "admin" || !p.courses ? "כל הקורסים" : p.courses.map(ctx.courseName).map(esc).join(", ") || "אף קורס");
  function allowedList(p) {
    if (p.role === "admin") return "הכול, כולל ניהול ההרשאות";
    if (p.role === "editor") return (p.can || Object.keys(CAN)).map((c) => CAN[c]).join(", ") || "רק צפייה";
    return (p.sees || []).map((s) => SEES[s]).join(", ");
  }

  function row(p) {
    const mine = p.email === me()?.email;
    return `<tr>
      <td><b>${esc(p.name || p.email.split("@")[0])}</b>${mine ? ' <span class="muted">(אני)</span>' : ""}<span class="acc-mail" dir="ltr">${esc(p.email)}</span></td>
      <td><span class="acc-role ${p.role}">${ROLES[p.role]}</span></td>
      <td>${courseList(p)}</td>
      <td>${esc(allowedList(p))}</td>
      <td>${p.signedIn ? "נכנס כבר" : '<span class="muted">עוד לא נכנס</span>'}</td>
      <td class="acc-btns">
        <button class="btn ghost small" data-acc="edit" data-email="${esc(p.email)}">עריכה</button>
        ${!mine && p.role !== "admin" ? `<button class="btn ghost small" data-acc="transfer" data-email="${esc(p.email)}">העבר ניהול</button>` : ""}
        ${p.signedIn ? `<button class="btn ghost small" data-acc="forget" data-email="${esc(p.email)}" title="כשהכתובת עברה לחשבון Google אחר">אפס חשבון</button>` : ""}
        <button class="btn ghost small danger" data-acc="remove" data-email="${esc(p.email)}">הסר</button>
      </td></tr>`;
  }

  const checks = (name, all, on) => Object.entries(all).map(([k, label]) =>
    `<label class="acc-check"><input type="checkbox" name="${name}" value="${esc(k)}" ${on.includes(k) ? "checked" : ""}${name === "sees" && k === "progress" ? " disabled" : ""}> ${esc(label)}</label>`).join("");

  function form() {
    const e = S.edit, courses = Object.fromEntries(S.data.courses.map((c) => [c, ctx.courseName(c)]));
    return `<form class="panel acc-panel acc-form" id="acc-form" data-acc-form>
      <h2>${e.isNew ? "הוספת אדם" : "עריכה"}</h2>
      <div class="acc-fields">
        <label>מייל אוניברסיטאי<input id="acc-email" name="email" type="email" dir="ltr" value="${esc(e.email)}" ${e.isNew ? "required" : "readonly"} placeholder="name@post.bgu.ac.il"></label>
        <label>שם שיוצג<input id="acc-name" name="name" type="text" maxlength="80" value="${esc(e.name)}"></label>
        <label>תפקיד<select id="acc-role" name="role" data-acc-role>${Object.entries(ROLES).map(([k, v]) => `<option value="${k}" ${e.role === k ? "selected" : ""}>${v}</option>`).join("")}</select></label>
      </div>
      ${e.role === "admin" ? '<p class="muted">מנהל רואה ועושה הכול, בכל הקורסים, ומנהל את ההרשאות.</p>' : `
        <fieldset><legend>קורסים (בלי סימון: כל הקורסים)</legend>${checks("courses", courses, e.courses || [])}</fieldset>
        ${e.role === "editor"
          ? `<fieldset><legend>מה מותר לעשות</legend>${checks("can", CAN, e.can || Object.keys(CAN))}</fieldset><p class="muted">עורך רואה הכול בקורסים שלו.</p>`
          : `<fieldset><legend>מה רואים</legend>${checks("sees", SEES, e.sees || ["progress", "stats"])}</fieldset><p class="muted">צופה לא משנה דבר. בלי "עבודות וציונים" הוא רואה רק מספרים.</p>`}`}
      ${S.error ? `<p class="auth-note bad" role="alert">${esc(S.error)}</p>` : ""}
      <div class="acc-btns"><button class="btn primary" type="submit" ${S.busy ? "disabled" : ""}>שמירה</button>
        <button class="btn secondary" type="button" data-acc="cancel">ביטול</button></div>
    </form>`;
  }

  function logRows() {
    const when = (t) => { const d = new Date(t); return isNaN(d) ? esc(t) : d.toLocaleString("he-IL", { dateStyle: "short", timeStyle: "short" }); };
    return S.data.log.map((e) => `<tr><td>${when(e.at)}</td><td dir="ltr">${esc(e.by === "setup" ? "הקמה" : e.by)}</td>
      <td>${esc(ACTIONS[e.action] || e.action)}</td><td dir="ltr">${esc(e.email)}</td>
      <td>${e.from && e.to && e.from !== e.to ? `${ROLES[e.from]} ← ${ROLES[e.to]}` : e.to && e.action === "add" ? ROLES[e.to] : ""}</td></tr>`).join("");
  }

  function view() {
    if (!admin()) return denied();
    if (!S.data) { load(); return S.error ? `<div class="page-head"><div><h1>הרשאות</h1><p>${esc(S.error)}</p></div></div>` : '<div class="loading">טוען…</div>'; }
    return `<div class="page-head"><div><h1>הרשאות</h1>
        <p>מי נכנס למערכת ומה מותר לו. נכנסים רק עם חשבון האוניברסיטה, ורק מי שמופיע כאן. כל שינוי נרשם ביומן שלמטה.</p></div>
        ${S.edit ? "" : '<button class="btn primary" data-acc="new">הוספת אדם</button>'}</div>
      ${S.edit ? form() : S.error ? `<p class="auth-note bad" role="alert">${esc(S.error)}</p>` : ""}
      <section class="panel acc-panel"><div class="acc-scroll"><table class="acc-table">
        <thead><tr><th>מי</th><th>תפקיד</th><th>קורסים</th><th>מה מותר</th><th>כניסה</th><th></th></tr></thead>
        <tbody>${S.data.people.map(row).join("")}</tbody></table></div></section>
      <section class="panel acc-panel"><h2>יומן השינויים</h2><div class="acc-scroll"><table class="acc-table small">
        <thead><tr><th>מתי</th><th>מי שינה</th><th>מה</th><th>את מי</th><th>תפקיד</th></tr></thead>
        <tbody>${logRows()}</tbody></table></div></section>`;
  }

  function readForm() {
    const f = document.getElementById("acc-form");
    if (!f) return S.edit;
    const all = (n) => [...f.querySelectorAll(`input[name=${n}]`)], picked = (n) => all(n).filter((i) => i.checked).map((i) => i.value);
    const e = { ...S.edit, email: f.email.value.trim(), name: f.name.value.trim(), role: f.role.value };
    if (all("courses").length) e.courses = picked("courses");
    if (all("can").length) e.can = picked("can");
    if (all("sees").length) e.sees = picked("sees");
    return e;
  }

  async function send(body, done) {
    if (S.busy) return;
    S.busy = true; S.error = "";
    try { S.data = await ctx.api("api/access", body); S.edit = null; ctx.toast(done); }
    catch (e) { S.error = e.message || "השינוי לא נשמר."; }
    S.busy = false;
    ctx.render();
  }

  function save() {
    const e = (S.edit = readForm());
    const body = { action: e.isNew ? "add" : "change", email: e.email, name: e.name, role: e.role };
    if (e.role !== "admin") body.courses = e.courses?.length ? e.courses : null;
    if (e.role === "editor") body.can = e.can || [];
    if (e.role === "viewer") body.sees = e.sees || [];
    send(body, e.isNew ? "האדם נוסף לרשימה" : "השינוי נשמר");
  }

  function click(t) {
    const b = t.closest("[data-acc]");
    if (!b || !S.data) return false;
    const act = b.dataset.acc, email = b.dataset.email, p = S.data.people.find((x) => x.email === email);
    const name = p ? p.name || p.email : "";
    S.error = "";
    if (act === "new") S.edit = { isNew: true, email: "", name: "", role: "viewer" };
    else if (act === "cancel") S.edit = null;
    else if (act === "edit" && p) S.edit = { isNew: false, ...p };
    else if (act === "remove" && p) { if (confirm(`להסיר את ${name} מהמערכת? הכניסה שלו תיחסם מיד.`)) send({ action: "remove", email }, "הוסר מהרשימה"); return true; }
    else if (act === "forget" && p) { if (confirm(`לאפס את החשבון של ${name}? עושים את זה רק כשהכתובת עברה לחשבון Google אחר. הכניסה הבאה מהכתובת הזו תירשם כחשבון שלו.`)) send({ action: "forget", email }, "החשבון אופס"); return true; }
    else if (act === "transfer" && p) {
      if (confirm(`להעביר את הניהול אל ${name}?\nאחרי ההעברה ${name} יהיה המנהל, ואתה תהיה עורך. רק המנהל החדש יוכל להחזיר לך את הניהול.`)) {
        send({ action: "transfer", email }, "הניהול הועבר").then(() => location.reload());
      }
      return true;
    }
    ctx.render();
    return true;
  }

  function init(c) {
    ctx = c;
    document.addEventListener("click", (e) => { if (click(e.target)) e.preventDefault(); });
    document.addEventListener("submit", (e) => { if (e.target.matches("[data-acc-form]")) { e.preventDefault(); save(); } });
    document.addEventListener("change", (e) => { if (e.target.matches("[data-acc-role]")) { S.edit = readForm(); ctx.render(); } });
  }

  window.BodekAccess = { init, view, routeOk, prune, nav, denied, can, sees, staff, admin, forget: () => { S.data = null; } };
})();
