/* התחברות: מסך הכניסה של האתר, כשבמערכת יש רשימת הרשאות (moodle/access.py, dashboard/auth.py).

   בלי רשימת הרשאות הקובץ הזה לא עושה דבר והאתר עובד כמו תמיד. כשיש רשימה:
   - האתר שואל את המערכת שבמחשב מי מחובר (api/auth). אם אף אחד, מסך הכניסה מכסה את הכול.
   - "כניסה באמצעות Google" הוא הכפתור של Google עצמו (Google Identity Services). הסיסמה מוקלדת רק אצל
     Google. האתר מקבל ממנו אישור חתום, ומעביר אותו כמו שהוא למערכת שבמחשב, שבודקת אותו ואת רשימת ההרשאות.
   - המערכת מחזירה מפתח זמני (24 שעות). הוא נשמר בדפדפן הזה, ומצורף לכל בקשה (headers, withKey).
   האתר לא מחליט מי נכנס: כל ההחלטות בשרת. כאן רק מציגים. */
(function () {
  "use strict";
  const STORE = "ac:session";
  const GSI = "https://accounts.google.com/gsi/client";
  const ROLES = { admin: "אדמין", manager: "מנהל קורס", editor: "בודק תרגילים", viewer: "צופה" };
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  let base = "";
  let view = null;      // התשובה האחרונה של api/auth: { on, clientId, me, problem }
  let gate = null;      // מסך הכניסה, כשהוא מוצג
  let waiting = null;   // מי שמחכה שההתחברות תסתיים (ensure)
  let message = null;   // למה ההתחברות האחרונה נדחתה

  // ---------- המפתח של הכניסה ----------
  function saved() {
    try {
      const s = JSON.parse(localStorage.getItem(STORE) || "null");
      return s && typeof s.key === "string" && s.until * 1000 > Date.now() ? s : null;
    } catch { return null; }
  }
  const key = () => saved()?.key || "";
  const headers = () => (key() ? { "X-Session": key() } : {});
  // לתמונות ולקבצים שהדפדפן מבקש בעצמו (img, קישור להורדה) אי אפשר לצרף כותרת, אז המפתח בכתובת
  const withKey = (url) => (key() ? `${url}${url.includes("?") ? "&" : "?"}s=${encodeURIComponent(key())}` : url);
  function forget() { try { localStorage.removeItem(STORE); } catch { /* מצב פרטי */ } }

  async function ask(path, body) {
    const r = await fetch(base + path, {
      cache: "no-store", method: body ? "POST" : "GET", body: body ? JSON.stringify(body) : undefined,
      headers: { "Content-Type": "application/json", "X-Assignment-Checker": "1", ...headers() },
    });
    return { ok: r.ok, status: r.status, data: await r.json().catch(() => ({})) };
  }

  // ---------- מסך הכניסה ----------
  function loadGoogle() {
    return new Promise((ok, no) => {
      if (window.google?.accounts?.id) return ok();
      const s = document.createElement("script");
      s.src = GSI; s.async = true; s.onload = () => ok(); s.onerror = () => no(new Error("gsi"));
      document.head.appendChild(s);
    });
  }

  function body() {
    if (view?.problem) {
      return `<p class="auth-note bad">${esc(view.problem)}</p>
        <p class="auth-small">הקובץ נמצא בתיקייה המשותפת, בתיקייה Access. אחרי התיקון לוחצים "נסה שוב".</p>
        <button class="btn secondary" data-auth="retry">נסה שוב</button>`;
    }
    if (!view?.clientId) {
      return `<p class="auth-note">ההתחברות עוד לא הוגדרה במערכת: חסר הרישום של בודק חכם ב-Google.</p>
        <p class="auth-small">עד שהרישום נעשה אי אפשר להיכנס. מי שמנהל את המערכת יודע מה חסר.</p>
        <button class="btn secondary" data-auth="retry">נסה שוב</button>`;
    }
    return `<div id="auth-google" class="auth-google"></div>
      ${message ? `<p class="auth-note bad" role="alert">${esc(message)}</p>` : ""}
      <p class="auth-small">הסיסמה מוקלדת רק בדף של Google. המערכת מקבלת ממנו רק שם וכתובת מייל,
        ונכנס רק מי שנוסף לרשימת ההרשאות.</p>`;
  }

  async function draw() {
    if (!gate) {
      gate = document.createElement("div");
      gate.id = "auth-gate";
      gate.setAttribute("role", "dialog");
      gate.setAttribute("aria-modal", "true");
      gate.setAttribute("aria-labelledby", "auth-title");
      gate.addEventListener("click", (e) => { if (e.target.closest("[data-auth=retry]")) retry(); });
      document.body.appendChild(gate);
    }
    gate.innerHTML = `<div class="auth-card">
      <div class="auth-mark" aria-hidden="true"><svg viewBox="0 0 32 32"><rect width="32" height="32" rx="7"/><path d="M9 17l5 5 9-12"/></svg></div>
      <h1 id="auth-title">בודק חכם</h1>
      <p class="auth-lead">כדי להמשיך מתחברים עם חשבון Google שנוסף לרשימת ההרשאות.</p>
      ${body()}
    </div>`;
    const slot = gate.querySelector("#auth-google");
    if (!slot) return;
    try {
      await loadGoogle();
      window.google.accounts.id.initialize({ client_id: view.clientId, callback: onGoogle, auto_select: true, ux_mode: "popup" });
      window.google.accounts.id.renderButton(slot, { theme: "filled_blue", size: "large", shape: "pill", text: "signin_with", locale: "he", width: 300 });
    } catch {
      slot.innerHTML = `<p class="auth-note bad">הכפתור של Google לא נטען. בודקים את החיבור לאינטרנט, ואז "נסה שוב".</p>
        <button class="btn secondary" data-auth="retry">נסה שוב</button>`;
    }
  }

  async function onGoogle(answer) {
    message = null;
    const r = await ask("api/auth/login", { credential: answer?.credential || "" }).catch(() => null);
    if (r?.ok && r.data.key) {
      try { localStorage.setItem(STORE, JSON.stringify({ key: r.data.key, until: r.data.until })); } catch { /* מצב פרטי */ }
      view = { ...view, me: r.data.me };
      return done();
    }
    message = r ? (r.data.error || "ההתחברות נדחתה.") : "אין חיבור למערכת שבמחשב.";
    window.google?.accounts?.id?.disableAutoSelect?.();  // שלא ינסה שוב לבד עם אותו חשבון
    draw();
  }

  async function retry() {
    message = null;
    await check();
    if (!view?.on || view.me) done(); else draw();
  }

  function done() {
    gate?.remove();
    gate = null;
    chip();
    const go = waiting;
    waiting = null;
    go?.(view?.me || null);
  }

  // ---------- מי מחובר, בסרגל העליון ----------
  function chip() {
    document.getElementById("auth-chip")?.remove();
    const me = view?.on ? view.me : null;
    const anchor = document.getElementById("theme-btn");
    if (!me || !anchor) return;
    const el = document.createElement("span");
    el.id = "auth-chip";
    el.className = "auth-chip";
    el.innerHTML = `<span class="auth-who" title="${esc(me.email)}"><b>${esc(me.name)}</b> · ${esc(ROLES[me.role] || me.role)}</span>
      <button class="btn ghost small" type="button">התנתקות</button>`;
    el.querySelector("button").addEventListener("click", signOut);
    anchor.before(el);
  }

  async function signOut() {
    await ask("api/auth/logout", {}).catch(() => null);
    forget();
    window.google?.accounts?.id?.disableAutoSelect?.();
    location.reload();
  }

  // ---------- מה שהאתר קורא לו ----------
  async function check() {
    const r = await ask("api/auth").catch(() => null);
    view = r?.ok ? r.data : { on: false };
    if (view.on && !view.me) forget();
    return view;
  }

  /* נקרא כשהאתר התחבר למערכת שבמחשב, לפני שהוא טוען נתונים. בלי רשימת הרשאות חוזר מיד עם null. עם רשימה: חוזר
     עם מי שמחובר, ואם אף אחד לא מחובר מציג את מסך הכניסה וחוזר רק אחרי התחברות. */
  async function ensure(baseUrl) {
    base = baseUrl;
    await check();
    if (!view.on) { chip(); return null; }
    if (view.me) { chip(); return view.me; }
    return new Promise((ok) => { waiting = ok; draw(); });
  }

  /* השרת ענה 401 באמצע העבודה (הכניסה פגה, או שהמנהל הסיר את האדם): חוזרים למסך הכניסה, והדף נטען מחדש אחריו. */
  function expired() {
    if (gate || !view?.on) return;
    forget();
    view = { ...view, me: null };
    document.getElementById("auth-chip")?.remove();
    waiting = () => location.reload();
    draw();
  }

  window.BodekAuth = { ensure, expired, headers, withKey, signOut, key, me: () => (view?.on ? view.me : null), on: () => !!view?.on };
})();
