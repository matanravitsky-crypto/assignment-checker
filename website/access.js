/* הרשאות באתר: המסך "הרשאות" של המנהל, ומה כל תפקיד רואה באתר.

   - המסך (view): כרטיס לכל אדם. לוחצים על תפקיד, קורס או פעולה והשינוי נשמר מיד, ואפשר לשנות שוב בכל רגע.
     הוספה, הסרה, העברת הניהול, והיומן של כל שינוי.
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
  const S = { data: null, loading: false, error: "", busy: false, draft: { email: "", name: "", role: "viewer" } };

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
  /* כל שינוי נשמר מיד בלחיצה (תפקיד, קורס, מה מותר), ואפשר לשנות אותו שוב בכל רגע. אין מצב עריכה ואין "שמירה". */
  const ROLE_TEXT = {
    viewer: "רק מסתכל. לא משנה דבר.",
    editor: "עובד במערכת: רק הפעולות שסומנו לו.",
    admin: "הכול, כולל המסך הזה.",
  };
  async function load() {
    if (S.loading) return;
    S.loading = true;
    try { S.data = await ctx.api("api/access"); S.error = ""; }
    catch (e) { S.error = e.message || "לא הצלחתי לקרוא את רשימת ההרשאות."; }
    S.loading = false;
    ctx.render();
  }

  const chip = (act, email, value, label, on, locked = false) =>
    `<button type="button" class="acc-chip${on ? " on" : ""}" data-acc="${act}" data-email="${esc(email)}" data-value="${esc(value)}" aria-pressed="${on}"${locked ? " disabled" : ""}>${on ? "✓ " : ""}${esc(label)}</button>`;
  const seg = (act, email, current) => `<div class="acc-seg" role="group" aria-label="תפקיד">${["viewer", "editor", "admin"].map((r) =>
    `<button type="button" class="${r === current ? "on" : ""}" data-acc="${act}" data-email="${esc(email)}" data-value="${r}" aria-pressed="${r === current}">${ROLES[r]}</button>`).join("")}</div>`;

  function person(p) {
    const mine = p.email === me()?.email, all = !p.courses;
    const canNow = p.can || Object.keys(CAN), seesNow = p.sees || [];
    return `<article class="panel acc-person">
      <header>
        <div class="acc-who"><b>${esc(p.name || p.email.split("@")[0])}</b>${mine ? ' <span class="muted">(אני)</span>' : ""}
          <button type="button" class="acc-link" data-acc="rename" data-email="${esc(p.email)}">שינוי שם</button>
          <span class="acc-mail" dir="ltr">${esc(p.email)}</span></div>
        <div class="acc-rolebox">${seg("role", p.email, p.role)}<span class="acc-hint">${ROLE_TEXT[p.role]}</span></div>
      </header>
      ${p.role === "admin" ? "" : `
        <div class="acc-line"><span class="acc-label">באילו קורסים</span><div class="acc-chips">
          ${chip("course", p.email, "", "כל הקורסים", all)}${S.data.courses.map((c) => chip("course", p.email, c, ctx.courseName(c), !all && p.courses.includes(c))).join("")}</div></div>
        ${p.role === "editor"
          ? `<div class="acc-line"><span class="acc-label">מה מותר לעשות</span><div class="acc-chips">${Object.entries(CAN).map(([k, v]) => chip("can", p.email, k, v, canNow.includes(k))).join("")}</div></div>`
          : `<div class="acc-line"><span class="acc-label">מה רואה</span><div class="acc-chips">${Object.entries(SEES).map(([k, v]) => chip("sees", p.email, k, v, seesNow.includes(k), k === "progress")).join("")}</div></div>`}`}
      <footer>
        <span class="muted">${p.signedIn ? "כבר נכנס למערכת" : "עוד לא נכנס"}</span>
        <span class="acc-btns">
          ${!mine && p.role !== "admin" ? `<button type="button" class="acc-link" data-acc="transfer" data-email="${esc(p.email)}" title="האדם הזה יהיה המנהל, ואתה תהיה עורך">העבר אליו את הניהול</button>` : ""}
          ${p.signedIn ? `<button type="button" class="acc-link" data-acc="forget" data-email="${esc(p.email)}" title="רק כשהכתובת עברה לחשבון Google אחר">אפס חשבון</button>` : ""}
          <button type="button" class="btn small danger" data-acc="remove" data-email="${esc(p.email)}">הסר מהמערכת</button>
        </span>
      </footer>
    </article>`;
  }

  function addBox() {
    const d = S.draft;
    return `<form class="panel acc-add" id="acc-add" data-acc-form>
      <h2>הוספת אדם</h2>
      <div class="acc-fields">
        <label>המייל האוניברסיטאי שלו<input id="acc-email" name="email" type="email" dir="ltr" required value="${esc(d.email)}" placeholder="name@post.bgu.ac.il"></label>
        <label>שם שיוצג<input id="acc-name" name="name" type="text" maxlength="80" value="${esc(d.name)}" placeholder="למשל: נועה"></label>
      </div>
      <div class="acc-line"><span class="acc-label">תפקיד</span><div class="acc-rolebox">${seg("draft-role", "", d.role)}<span class="acc-hint">${ROLE_TEXT[d.role]}</span></div></div>
      <div class="acc-btns"><button class="btn primary" type="submit" ${S.busy ? "disabled" : ""}>הוסף</button>
        <span class="muted">אחרי ההוספה בוחרים קורסים ומה מותר, בכרטיס שלו למטה. הכול ניתן לשינוי בכל רגע.</span></div>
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
    const order = { admin: 0, editor: 1, viewer: 2 };
    const people = [...S.data.people].sort((a, b) => order[a.role] - order[b.role]);
    return `<div class="page-head"><div><h1>הרשאות</h1>
        <p>נכנס למערכת רק מי שמופיע כאן, עם חשבון האוניברסיטה שלו. לוחצים על תפקיד, קורס או פעולה כדי לשנות, והשינוי נשמר מיד.</p></div></div>
      ${S.error ? `<p class="auth-note bad" role="alert">${esc(S.error)}</p>` : ""}
      ${addBox()}
      <h2 class="acc-title">מי במערכת (${people.length})</h2>
      ${people.map(person).join("")}
      <details class="panel acc-panel"><summary>יומן השינויים (${S.data.log.length})</summary><div class="acc-scroll"><table class="acc-table small">
        <thead><tr><th>מתי</th><th>מי שינה</th><th>מה</th><th>את מי</th><th>תפקיד</th></tr></thead>
        <tbody>${logRows()}</tbody></table></div></details>`;
  }

  async function send(body, done) {
    if (S.busy) return false;
    S.busy = true; S.error = "";
    let ok = true;
    try { S.data = await ctx.api("api/access", body); ctx.toast(done); }
    catch (e) { S.error = e.message || "השינוי לא נשמר."; ok = false; }
    S.busy = false;
    ctx.render();
    return ok;
  }

  function add() {
    const d = S.draft;
    if (!d.email.trim()) return;
    send({ action: "add", email: d.email.trim(), name: d.name.trim(), role: d.role }, "נוסף. עכשיו אפשר לבחור לו קורסים ומה מותר")
      .then((ok) => { if (ok) { S.draft = { email: "", name: "", role: "viewer" }; ctx.render(); } });
  }

  const toggled = (list, v) => (list.includes(v) ? list.filter((x) => x !== v) : [...list, v]);

  function click(t) {
    const b = t.closest("[data-acc]");
    if (!b || !S.data) return false;
    const act = b.dataset.acc, email = b.dataset.email, value = b.dataset.value, p = S.data.people.find((x) => x.email === email);
    const name = p ? p.name || p.email : "", mine = email === me()?.email;
    S.error = "";
    if (act === "draft-role") { S.draft.role = value; ctx.render(); return true; }
    if (!p) return true;
    if (act === "role") {
      if (value === p.role) return true;
      if (value === "admin" && !confirm(`להפוך את ${name} למנהל? מנהל רואה ועושה הכול, ויכול לשנות הרשאות, גם את שלך.`)) return true;
      if (mine && !confirm("לשנות את התפקיד של עצמך? אחרי השינוי לא תוכל לחזור למסך הזה, ורק מנהל אחר יוכל להחזיר אותך.")) return true;
      send({ action: "change", email, role: value }, `${name}: ${ROLES[value]}`).then((ok) => { if (ok && mine) location.reload(); });
    } else if (act === "course") {
      let next = value === "" ? null : p.courses ? toggled(p.courses, value) : [value];
      if (next && !next.length) { S.error = "צריך לפחות קורס אחד. כדי לתת את כולם לוחצים על \"כל הקורסים\"."; ctx.render(); return true; }
      send({ action: "change", email, courses: next }, "נשמר");
    } else if (act === "can") send({ action: "change", email, can: toggled(p.can || Object.keys(CAN), value) }, "נשמר");
    else if (act === "sees") send({ action: "change", email, sees: toggled(p.sees || [], value) }, "נשמר");
    else if (act === "rename") { const n = prompt("השם שיוצג:", p.name || ""); if (n !== null) send({ action: "change", email, name: n.trim() }, "השם שונה"); }
    else if (act === "remove") { if (confirm(`להסיר את ${name} מהמערכת? הכניסה שלו תיחסם מיד. אפשר להוסיף אותו שוב בכל רגע.`)) send({ action: "remove", email }, "הוסר מהמערכת"); }
    else if (act === "forget") { if (confirm(`לאפס את החשבון של ${name}? עושים את זה רק כשהכתובת עברה לחשבון Google אחר. הכניסה הבאה מהכתובת הזו תירשם כחשבון שלו.`)) send({ action: "forget", email }, "החשבון אופס"); }
    else if (act === "transfer") {
      if (confirm(`להעביר את הניהול אל ${name}?\nאחרי ההעברה ${name} יהיה המנהל, ואתה תהיה עורך. רק המנהל החדש יוכל להחזיר לך את הניהול.`)) send({ action: "transfer", email }, "הניהול הועבר").then((ok) => { if (ok) location.reload(); });
    }
    return true;
  }

  function init(c) {
    ctx = c;
    document.addEventListener("click", (e) => { if (click(e.target)) e.preventDefault(); });
    document.addEventListener("submit", (e) => { if (e.target.matches("[data-acc-form]")) { e.preventDefault(); add(); } });
    // מה שהוקלד בטופס ההוספה נשמר, כדי שציור מחדש של הדף (עדכון ברקע) לא ימחק אותו
    document.addEventListener("input", (e) => { if (e.target.closest("[data-acc-form]") && e.target.name in S.draft) S.draft[e.target.name] = e.target.value; });
  }

  window.BodekAccess = { init, view, routeOk, prune, nav, denied, can, sees, staff, admin, forget: () => { S.data = null; } };
})();
