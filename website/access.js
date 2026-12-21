/* הרשאות באתר: המסך "הרשאות", ומה כל תפקיד רואה באתר.
   התפקידים: אדמין (הכול, קורס חדש, מינוי מנהלי קורס), מנהל קורס (הכול בקורסים שלו, כולל הבודקים שלהם),
   בודק תרגילים (כל העבודה בקורסים שלו, בלי לתת הרשאות). "צופה" קיים בשרת ולא מוצע כאן.

   - המסך (view): כרטיס לכל אדם. לוחצים על תפקיד, קורס או פעולה והשינוי נשמר מיד, ואפשר לשנות שוב בכל רגע.
     הוספה, הסרה, העברת הניהול, והיומן של כל שינוי.
     הכול דרך api/access, שהשרת פותח רק לאדמין ולמנהל קורס (שמקבל רק את הבודקים של הקורסים שלו). שום החלטה לא מתקבלת כאן: מה שהשרת מסרב לו, לא קורה.
   - ההסתרה (routeOk, prune, nav): מי שאין לו הרשאה לא רואה את הלשונית ואת הכפתור. זו נוחות בלבד; האכיפה בשרת
     (dashboard/permissions.py), ומי שיגיע לכפתור בדרך אחרת יקבל סירוב.
   בלי רשימת הרשאות במערכת (BodekAuth.on() שקרי) שום דבר לא מוסתר והלשונית לא מופיעה. */
(function () {
  "use strict";
  const AUTH = window.BodekAuth;
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const ROLES = { admin: "אדמין", manager: "מנהל קורס", editor: "בודק תרגילים", viewer: "צופה" };
  const OFFERED = ["editor", "manager", "admin"];
  const CAN = { pull: "משיכה ממודל", grade: "בדיקה", review: "בדיקה ידנית", rubric: "מחוון ומפתח", reports: "דוחות", return: "החזרה למודל" };
  const SEES = { progress: "התקדמות", stats: "סטטיסטיקה", reports: "דוחות", works: "עבודות וציונים" };
  const ACTIONS = { init: "הקמה", add: "נוסף", change: "שונה", remove: "הוסר", transfer: "האדמין הועבר", forget_account: "חשבון אופס", first_sign_in: "כניסה ראשונה" };
  let ctx = null;                       // { api, render, toast, courseName } מ-app.js
  const S = { data: null, loading: false, error: "", busy: false, draft: { email: "", name: "", role: "editor", courses: [] },
    course: { name: "", title: "", manager: "" } };

  // ---------- מה כל תפקיד רואה ----------
  const me = () => (AUTH.on() ? AUTH.me() : null);
  const can = (what) => { const m = me(); return !m || m.can.includes(what); };
  const sees = (what) => { const m = me(); return !m || m.sees.includes(what); };
  const staff = () => { const m = me(); return !m || m.role !== "viewer"; };
  const admin = () => me()?.role === "admin";
  const manages = () => { const m = me(); return !!m && (m.role === "admin" || m.manages === true); };
  const ROUTES = {
    "/pull": () => can("pull"), "/grade": () => can("grade"), "/review": () => can("review"), "/return": () => can("return"),
    "/stats": () => sees("stats"), "/runs": staff, "/settings": staff, "/access": manages,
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
    <p>ההרשאות שלך לא כוללות את המסך הזה. האדמין או מנהל הקורס יכולים להוסיף אותן.</p></div></div>`;

  // ---------- המסך ----------
  /* כל שינוי נשמר מיד בלחיצה (תפקיד, קורס), ואפשר לשנות אותו שוב בכל רגע. אין מצב עריכה ואין "שמירה".
     אדמין רואה את כולם (S.data.full); מנהל קורס רואה רק את הבודקים של הקורסים שלו, ורק את הקורסים שלו. */
  const ROLE_TEXT = {
    editor: "עובד בקורסים שלו: משיכה, מחוון, בדיקה, דוחות והחזרה. לא נותן הרשאות.",
    manager: "כמו בודק, וגם מוסיף ומסיר בודקים בקורסים שלו.",
    admin: "הכול, בכל הקורסים: קורס חדש, מנהלי קורס, והמסך הזה כולו.",
    viewer: "רק מסתכל. תפקיד ישן: אפשר להחליף אותו בלחיצה.",
  };
  async function load() {
    if (S.loading) return;
    S.loading = true;
    try { S.data = await ctx.api("api/access"); S.error = ""; }
    catch (e) { S.error = e.message || "לא הצלחתי לקרוא את רשימת ההרשאות."; }
    S.loading = false;
    ctx.render();
  }

  const title = (c) => ctx.courseName(c);
  const chip = (act, email, value, label, on, locked = false) =>
    `<button type="button" class="acc-chip${on ? " on" : ""}" data-acc="${act}" data-email="${esc(email)}" data-value="${esc(value)}" aria-pressed="${on}"${locked ? " disabled" : ""}>${on ? "✓ " : ""}${esc(label)}</button>`;
  const seg = (act, email, current) => `<div class="acc-seg" role="group" aria-label="תפקיד">${OFFERED.map((r) =>
    `<button type="button" class="${r === current ? "on" : ""}" data-acc="${act}" data-email="${esc(email)}" data-value="${r}" aria-pressed="${r === current}">${ROLES[r]}</button>`).join("")}</div>`;

  function person(p) {
    const full = S.data.full, mine = p.email === me()?.email, all = !p.courses || p.allCourses;
    const fixed = !full && p.allCourses;   // בודק של כל הקורסים: מנהל קורס רואה אותו ולא משנה אותו
    return `<article class="panel acc-person">
      <header>
        <div class="acc-who"><b>${esc(p.name || p.email.split("@")[0])}</b>${mine ? ' <span class="muted">(אני)</span>' : ""}
          ${full || !p.elsewhere ? `<button type="button" class="acc-link" data-acc="rename" data-email="${esc(p.email)}">שינוי שם</button>` : ""}
          <span class="acc-mail" dir="ltr">${esc(p.email)}</span></div>
        <div class="acc-rolebox">${full ? seg("role", p.email, p.role) : `<b>${ROLES[p.role]}</b>`}<span class="acc-hint">${ROLE_TEXT[p.role] || ""}</span></div>
      </header>
      ${p.role === "admin" ? "" : fixed ? `<p class="muted">בודק בכל הקורסים. רק האדמין משנה אותו.</p>` : `
        <div class="acc-line"><span class="acc-label">${p.role === "manager" ? "אילו קורסים מנהל" : "באילו קורסים"}</span><div class="acc-chips">
          ${full ? chip("course", p.email, "", "כל הקורסים", all) : ""}${S.data.courses.map((c) => chip("course", p.email, c, title(c), !all && p.courses.includes(c))).join("")}</div>
          ${!full && p.elsewhere ? '<span class="acc-hint">בודק גם בקורס אחר, שלא אתה מנהל.</span>' : ""}</div>`}
      <footer>
        <span class="muted">${p.signedIn ? "כבר נכנס למערכת" : "עוד לא נכנס"}</span>
        <span class="acc-btns">
          ${full && !mine && p.role !== "admin" ? `<button type="button" class="acc-link" data-acc="transfer" data-email="${esc(p.email)}" title="האדם הזה יהיה האדמין, ואתה תהיה בודק תרגילים">העבר אליו את האדמין</button>` : ""}
          ${full && p.signedIn ? `<button type="button" class="acc-link" data-acc="forget" data-email="${esc(p.email)}" title="רק כשהכתובת עברה לחשבון Google אחר">אפס חשבון</button>` : ""}
          ${fixed ? "" : !full && p.elsewhere
            ? `<button type="button" class="btn small danger" data-acc="leave" data-email="${esc(p.email)}">הורד מהקורסים שלי</button>`
            : `<button type="button" class="btn small danger" data-acc="remove" data-email="${esc(p.email)}">הסר מהמערכת</button>`}
        </span>
      </footer>
    </article>`;
  }

  function addBox() {
    const d = S.draft, full = S.data.full, cs = S.data.courses;
    return `<form class="panel acc-add" id="acc-add" data-acc-form="person">
      <h2>${full ? "הוספת אדם" : "הוספת בודק תרגילים"}</h2>
      <div class="acc-fields">
        <label>המייל האוניברסיטאי שלו<input id="acc-email" name="email" type="email" dir="ltr" required value="${esc(d.email)}" placeholder="name@post.bgu.ac.il"></label>
        <label>שם שיוצג<input id="acc-name" name="name" type="text" maxlength="80" value="${esc(d.name)}" placeholder="למשל: נועה"></label>
      </div>
      ${full ? `<div class="acc-line"><span class="acc-label">תפקיד</span><div class="acc-rolebox">${seg("draft-role", "", d.role)}<span class="acc-hint">${ROLE_TEXT[d.role]}</span></div></div>` : ""}
      ${d.role !== "admin" && (full || cs.length > 1) ? `<div class="acc-line"><span class="acc-label">באילו קורסים</span><div class="acc-chips">
        ${cs.map((c) => chip("draft-course", "", c, title(c), d.courses.includes(c))).join("")}</div>
        ${full ? '<span class="acc-hint">בלי בחירה: כל הקורסים.</span>' : ""}</div>` : ""}
      <div class="acc-btns"><button class="btn primary" type="submit" ${S.busy ? "disabled" : ""}>הוסף</button>
        <span class="muted">הכול ניתן לשינוי בכל רגע, בכרטיס שלו למטה.</span></div>
    </form>`;
  }

  function courseBox() {
    const c = S.course;
    return `<details class="panel acc-panel"${c.name || c.title || c.manager ? " open" : ""}><summary>קורס חדש</summary>
      <form class="acc-add" data-acc-form="course">
        <div class="acc-fields">
          <label>שם הקורס בעברית<input name="title" type="text" maxlength="80" required value="${esc(c.title)}" placeholder="למשל: חדו&quot;א 1"></label>
          <label>שם התיקייה באנגלית<input name="name" type="text" dir="ltr" maxlength="60" required value="${esc(c.name)}" placeholder="Calculus 1"></label>
          <label>המייל של מנהל הקורס (אפשר גם אחר כך)<input name="manager" type="email" dir="ltr" value="${esc(c.manager)}" placeholder="name@bgu.ac.il"></label>
        </div>
        <div class="acc-btns"><button class="btn primary" type="submit" ${S.busy ? "disabled" : ""}>צור קורס</button>
          <span class="muted">נוצרת תיקייה ריקה לקורס בתיקייה המשותפת. המטלות שלו נוצרות במשיכה הראשונה.</span></div>
      </form></details>`;
  }

  function logRows() {
    const when = (t) => { const d = new Date(t); return isNaN(d) ? esc(t) : d.toLocaleString("he-IL", { dateStyle: "short", timeStyle: "short" }); };
    return S.data.log.map((e) => `<tr><td>${when(e.at)}</td><td dir="ltr">${esc(e.by === "setup" ? "הקמה" : e.by)}</td>
      <td>${esc(ACTIONS[e.action] || e.action)}</td><td dir="ltr">${esc(e.email)}</td>
      <td>${e.from && e.to && e.from !== e.to ? `${ROLES[e.from]} ← ${ROLES[e.to]}` : e.to && e.action === "add" ? ROLES[e.to] : ""}</td></tr>`).join("");
  }

  function view() {
    if (!manages()) return denied();
    if (!S.data) { load(); return S.error ? `<div class="page-head"><div><h1>הרשאות</h1><p>${esc(S.error)}</p></div></div>` : '<div class="loading">טוען…</div>'; }
    const full = S.data.full, order = { admin: 0, manager: 1, editor: 2, viewer: 3 };
    const people = [...S.data.people].sort((a, b) => order[a.role] - order[b.role]);
    return `<div class="page-head"><div><h1>הרשאות</h1>
        <p>${full ? "נכנס למערכת רק מי שמופיע כאן, עם חשבון Google של הכתובת הזאת. לוחצים על תפקיד או קורס כדי לשנות, והשינוי נשמר מיד."
                 : `הבודקים של ${S.data.courses.map((c) => esc(title(c))).join(", ")}. רק מי שמופיע כאן נכנס לקורס, עם חשבון Google של הכתובת הזאת.`}</p></div></div>
      ${S.error ? `<p class="auth-note bad" role="alert">${esc(S.error)}</p>` : ""}
      ${addBox()}
      ${full ? courseBox() : ""}
      <h2 class="acc-title">${full ? "מי במערכת" : "הבודקים שלי"} (${people.length})</h2>
      ${people.map(person).join("") || '<p class="muted">עוד אין בודקים בקורס. מוסיפים אותם למעלה.</p>'}
      ${full ? `<details class="panel acc-panel"><summary>יומן השינויים (${S.data.log.length})</summary><div class="acc-scroll"><table class="acc-table small">
        <thead><tr><th>מתי</th><th>מי שינה</th><th>מה</th><th>את מי</th><th>תפקיד</th></tr></thead>
        <tbody>${logRows()}</tbody></table></div></details>` : ""}`;
  }

  async function send(body, done, path = "api/access") {
    if (S.busy) return false;
    S.busy = true; S.error = "";
    let ok = true;
    try { S.data = await ctx.api(path, body); ctx.toast(done); }
    catch (e) { S.error = e.message || "השינוי לא נשמר."; ok = false; }
    S.busy = false;
    ctx.render();
    return ok;
  }

  function add() {
    const d = S.draft, full = S.data.full, cs = S.data.courses;
    if (!d.email.trim()) return;
    const body = { action: "add", email: d.email.trim(), name: d.name.trim(), role: full ? d.role : "editor" };
    if (body.role !== "admin") {
      const picked = cs.filter((c) => d.courses.includes(c));
      if (picked.length) body.courses = picked;
      else if (!full) {
        if (cs.length !== 1) { S.error = "צריך לבחור לפחות קורס אחד."; ctx.render(); return; }
        body.courses = cs;
      }
    }
    send(body, "נוסף למערכת").then((ok) => { if (ok) { S.draft = { email: "", name: "", role: "editor", courses: [] }; ctx.render(); } });
  }

  function addCourse() {
    const c = S.course;
    const body = { name: c.name.trim(), title: c.title.trim() };
    if (c.manager.trim()) body.manager = c.manager.trim();
    send(body, "הקורס נוצר", "api/courses").then((ok) => { if (ok) { S.course = { name: "", title: "", manager: "" }; location.reload(); } });
  }

  const toggled = (list, v) => (list.includes(v) ? list.filter((x) => x !== v) : [...list, v]);

  function click(t) {
    const b = t.closest("[data-acc]");
    if (!b || !S.data) return false;
    const act = b.dataset.acc, email = b.dataset.email, value = b.dataset.value, p = S.data.people.find((x) => x.email === email);
    const name = p ? p.name || p.email : "", mine = email === me()?.email, full = S.data.full;
    S.error = "";
    if (act === "draft-role") { S.draft.role = value; ctx.render(); return true; }
    if (act === "draft-course") { S.draft.courses = toggled(S.draft.courses, value); ctx.render(); return true; }
    if (!p) return true;
    if (act === "role") {
      if (value === p.role) return true;
      if (value === "admin" && !confirm(`להפוך את ${name} לאדמין? אדמין רואה ועושה הכול בכל הקורסים, ויכול לשנות הרשאות, גם את שלך.`)) return true;
      if (value === "manager" && !p.courses && !confirm(`${name} יהיה מנהל של כל הקורסים. אפשר לבחור לו קורסים מסוימים בכרטיס שלו. להמשיך?`)) return true;
      if (mine && !confirm("לשנות את התפקיד של עצמך? אחרי השינוי לא תוכל לחזור למסך הזה כאדמין, ורק אדמין אחר יוכל להחזיר אותך.")) return true;
      send({ action: "change", email, role: value }, `${name}: ${ROLES[value]}`).then((ok) => { if (ok && mine) location.reload(); });
    } else if (act === "course") {
      const next = value === "" ? null : p.courses && !p.allCourses ? toggled(p.courses, value) : [value];
      if (next && !next.length) {
        if (!full && p.elsewhere) return leave(p, name);
        S.error = full ? "צריך לפחות קורס אחד. כדי לתת את כולם לוחצים על \"כל הקורסים\"." : "זה הקורס האחרון שלו. כדי להוציא אותו לוחצים על \"הסר מהמערכת\".";
        ctx.render(); return true;
      }
      send({ action: "change", email, courses: next }, "נשמר");
    } else if (act === "leave") leave(p, name);
    else if (act === "rename") { const n = prompt("השם שיוצג:", p.name || ""); if (n !== null) send({ action: "change", email, name: n.trim() }, "השם שונה"); }
    else if (act === "remove") { if (confirm(`להסיר את ${name} מהמערכת? הכניסה שלו תיחסם מיד. אפשר להוסיף אותו שוב בכל רגע.`)) send({ action: "remove", email }, "הוסר מהמערכת"); }
    else if (act === "forget") { if (confirm(`לאפס את החשבון של ${name}? עושים את זה רק כשהכתובת עברה לחשבון Google אחר. הכניסה הבאה מהכתובת הזו תירשם כחשבון שלו.`)) send({ action: "forget", email }, "החשבון אופס"); }
    else if (act === "transfer") {
      if (confirm(`להעביר את האדמין אל ${name}?\nאחרי ההעברה ${name} יהיה האדמין, ואתה תהיה בודק תרגילים. רק האדמין החדש יוכל להחזיר לך את התפקיד.`)) send({ action: "transfer", email }, "האדמין הועבר").then((ok) => { if (ok) location.reload(); });
    }
    return true;
  }

  /* מנהל קורס מוריד בודק שעובד גם בקורס אחר: רק מהקורסים של המנהל. בקורס האחר הוא נשאר. */
  function leave(p, name) {
    if (confirm(`להוריד את ${name} מהקורסים שלך? בקורס האחר שלו הוא נשאר.`)) send({ action: "change", email: p.email, courses: [] }, "הורד מהקורסים שלך");
    return true;
  }

  function init(c) {
    ctx = c;
    document.addEventListener("click", (e) => { if (click(e.target)) e.preventDefault(); });
    document.addEventListener("submit", (e) => {
      const f = e.target.closest("[data-acc-form]");
      if (!f) return;
      e.preventDefault();
      if (f.dataset.accForm === "course") addCourse(); else add();
    });
    // מה שהוקלד בטפסים נשמר, כדי שציור מחדש של הדף (עדכון ברקע) לא ימחק אותו
    document.addEventListener("input", (e) => {
      const f = e.target.closest("[data-acc-form]");
      if (!f) return;
      const into = f.dataset.accForm === "course" ? S.course : S.draft;
      if (e.target.name in into) into[e.target.name] = e.target.value;
    });
  }

  window.BodekAccess = { init, view, routeOk, prune, nav, denied, can, sees, staff, admin, manages, forget: () => { S.data = null; } };
})();
