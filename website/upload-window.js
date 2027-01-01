/* חלון ההעלאה למודל: אחד, לשני הממשקים, ונפתח מעל העמוד שבו לוחצים (אורי, 2027-01-01: "ללחוץ, לראות בר וכמה זמן
   נשאר, ולקבל כפתור שמעתיק את הסקריפט"). עד אז האישור והסקריפט הופיעו רק בתחתית עמוד ההחזרה, ומי שלחץ בלוח הבקרה
   לא ראה כלום; ורענון באמצע ההכנה איבד אותה.
   כל המצב בשרת: ההכנה (GET api/upload/preparing) וההעלאה (GET api/upload). החלון רק מצייר אותו, ולכן רענון, סגירה
   ולחיצה שנייה לא מאבדים ולא מתחילים כלום מחדש.
   שום דבר לא עולה לפני הלחיצה על "העתק את הסקריפט ופתח את מודל" (היא האישור, ומעליה כתוב מה יעלה) וההדבקה. */
(function () {
  "use strict";
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const num = (n) => Number(n || 0).toLocaleString("en-US");
  const many = (n, one, some) => (Number(n) === 1 ? one : `${num(n)} ${some}`);
  const left = (s) => (s == null ? "" : s < 10 ? "עוד כמה שניות" : s < 60 ? `נשארו בערך ${Math.round(s / 5) * 5} שניות`
    : s < 90 ? "נשארה בערך דקה" : `נשארו בערך ${Math.round(s / 60)} דקות`);
  const list = (a, max = 20) => (a.length > max ? `${a.slice(0, max).join(", ")} ועוד ${a.length - max}` : a.join(", "));
  const IS_MAC = /Mac/.test((globalThis.navigator && navigator.platform) || "");
  const RESUMABLE = ["needs_login", "user", "error"];  // "mismatch" ו-"stale": אדם בודק במודל ומכינים מחדש (tests/moodle/test_send_run.py)
  const same = (j, c) => !!(j && c && j.course === c.course && j.assignment === c.assignment);

  /* המסך לפי המצב בלבד: {prep, job, script, busy, error, grades, popup}. פונקציה בלי דפדפן, נבדקת ב-tests/website */
  function screenOf(s) {
    const j = s.job;
    if (j && j.running) return j.by_script && j.script_state === "paste" ? "paste" : "running";
    if (s.ended && j) return j.stopped ? "stopped" : "done";
    if (s.error) return "error";
    if (s.grades) return "grades";
    if (s.prep && s.prep.running) return "preparing";
    if (s.prep && s.prep.error) return "error";
    const b = s.prep && s.prep.batch;
    if (b) return b.zips.length ? "ready" : b.grades ? "grades" : "nothing";
    return "preparing";
  }
  const STEP = { preparing: 0, error: 0, ready: 1, grades: 1, paste: 1, running: 2, stopped: 2, done: 3, nothing: 3 };
  function runningOf(j) {
    const total = j.total || 1, done = Math.min(j.done || 0, total), dry = j.dry_run ? "בדיקה יבשה: " : "";
    if (j.phase === "verify") return { title: "בודק מול מודל שהכול הגיע", sub: left(j.eta_s) || "קורא ממודל מה יש אצל כל סטודנט. לא משנה כלום.", pct: j.percent ?? null };
    if (j.phase === "grades") return { title: `${dry}מעלה את הציונים`, sub: "הקבצים כבר במודל.", pct: null };
    return { title: `${dry}מעלה קובץ ${Math.min(done + 1, total)} מתוך ${total}`, sub: left(j.eta_s) || "מחשב כמה זמן נשאר…", pct: Math.round(100 * done / total) };
  }
  const bar = (pct) => `<div class="uw-bar ${pct == null ? "indet" : ""}" role="progressbar" aria-valuemin="0" aria-valuemax="100" ${pct == null ? "" : `aria-valuenow="${pct}"`}><i style="width:${pct == null ? 30 : pct}%"></i></div>`;
  const btn = (act, text, kind = "secondary", off = false) => `<button class="btn ${kind}" data-uw="${act}" ${off ? "disabled" : ""}>${text}</button>`;
  const PASTE = `<ol class="uw-steps">
      <li>עוברים ללשונית של <b>מודל</b> שנפתחה</li>
      <li>לוחצים <span dir="ltr">${IS_MAC ? "<kbd>Option</kbd> + <kbd>Cmd</kbd> + <kbd>J</kbd>" : "<kbd>F12</kbd>"}</span> ובוחרים למעלה <b dir="ltr">Console</b></li>
      <li>מדביקים עם <span dir="ltr">${IS_MAC ? "<kbd>Cmd</kbd> + <kbd>V</kbd>" : "<kbd>Ctrl</kbd> + <kbd>V</kbd>"}</span> ולוחצים <kbd>Enter</kbd></li>
    </ol>
    <p class="uw-hint">Chrome לא נותן להדביק? מקלידים <code dir="ltr">allow pasting</code>, לוחצים <kbd>Enter</kbd> ומדביקים שוב.</p>`;
  const notesOf = (b) => [
    b.zeros && b.zeros.length ? `יקבלו 0 בלי שאדם אישר: ${list(b.zeros)}. כדאי לפתוח אותן לפני שמעלים.` : "",
    b.too_big && b.too_big.length ? `גדולות מדי ולא יעלו: ${list(b.too_big)}` : "",
    b.resubmitted && b.resubmitted.length ? `הוגשו מחדש אחרי הבדיקה ולא יעלו: ${list(b.resubmitted)}` : "",
    b.not_approved && b.not_approved.length ? `על ${many(b.not_approved.length, "עבודה אחת", "עבודות")} עוד אף אדם לא עבר. הן יעלו כמו שהמערכת בדקה.` : "",
  ].filter(Boolean);
  const GO = (s) => btn("go", s.busy ? "רגע…" : "העתק את הסקריפט ופתח את מודל", "primary lg", s.busy);

  /* {title, body, foot} של המסך */
  function view(s) {
    const scr = screenOf(s), j = s.job || {}, b = (s.prep && s.prep.batch) || {};
    if (scr === "preparing") {
      const p = s.prep || {}, pct = p.percent || 0;
      return { scr, title: "מכין את הקבצים", body: `<p class="uw-big num">${pct}%</p>${bar(pct)}<p class="uw-sub" role="status">${left(p.eta_s) || "מתחיל…"}</p>
        <p class="uw-hint">אפשר לסגור את החלון, ההכנה ממשיכה. עוד לא עולה כלום.</p>`, foot: "" };
    }
    if (scr === "ready") {
      const notes = notesOf(b);
      return { scr, title: "מוכן להעלאה", body: `<div class="uw-what"><div><b class="num">${num(b.files)}</b><span>${b.files === 1 ? "עבודה בדוקה" : "עבודות בדוקות"}</span></div>
          <div><b class="num">${num(b.grades)}</b><span>${b.grades === 1 ? "ציון" : "ציונים"}</span></div></div>
        ${b.grades ? "" : `<p class="uw-hint">בהעלאה הזו עולים הקבצים עם ההערות, בלי ציונים.</p>`}
        ${notes.length ? `<ul class="uw-notes">${notes.map((n) => `<li>${esc(n)}</li>`).join("")}</ul>` : ""}
        <p class="uw-sub">לחיצה אחת מעתיקה את הסקריפט ופותחת את מודל. שם רק מדביקים, והכול עולה.</p>
        ${GO(s)}
        <details class="uw-more"><summary>הקבצים שיעלו ובדיקות</summary>
          <ul dir="ltr">${b.zips.map((z) => `<li><code>${esc(z.name)}</code><span dir="rtl">${many(z.count, "קובץ אחד", "קבצים")}, ${esc(z.mb)} MB</span></li>`).join("")}</ul>
          <p class="uw-hint">בדיקה יבשה בודקת את הטופס של מודל ולא מעלה כלום. בדיקה מול מודל קוראת מה כבר הגיע לסטודנטים.</p>${btn("dry", "בדיקה יבשה", "secondary small", s.busy)} ${btn("verify", "בדיקה מול מודל", "secondary small", s.busy)}</details>`, foot: "" };
    }
    if (scr === "grades") {
      const n = s.grades ? s.grades.count : b.grades;
      return { scr, title: "מוכן להעלאה", body: `<div class="uw-what"><div><b class="num">${num(n)}</b><span>${n === 1 ? "ציון" : "ציונים"}</span></div></div>
        ${notesOf(b).length ? `<ul class="uw-notes">${notesOf(b).map((n) => `<li>${esc(n)}</li>`).join("")}</ul>` : ""}
        <p class="uw-sub">${s.grades ? "עולים ציונים בלבד, של עבודות שהקבצים שלהן כבר במודל." : "כל העבודות הבדוקות כבר במודל. עולים רק הציונים."}</p>${GO(s)}`, foot: "" };
    }
    if (scr === "nothing") return { scr, title: "הכול כבר במודל", body: `<p class="uw-sub">אין קבצים או ציונים חדשים להעלאה.</p>${notesOf(b).length ? `<ul class="uw-notes">${notesOf(b).map((n) => `<li>${esc(n)}</li>`).join("")}</ul>` : ""}`, foot: btn("close", "סגירה", "primary") + btn("verify", "בדיקה מול מודל", "secondary", s.busy) };
    if (scr === "paste") {
      return { scr, title: s.popup ? "Chrome חסם את פתיחת מודל" : s.copied ? "הסקריפט הועתק. עכשיו מדביקים במודל" : "הסקריפט מחכה להדבקה",
        body: `${s.popup || !s.copied ? "" : PASTE}${s.popup || !s.copied ? `<p class="uw-sub">${s.popup ? "הסקריפט כבר הועתק. לוחצים כאן כדי לפתוח את מודל:" : "ההעלאה כבר אושרה ומחכה. לוחצים כדי להעתיק שוב ולפתוח את מודל:"}</p>${btn(s.popup ? "open" : "again", s.popup ? "פתח את מודל" : "העתק את הסקריפט ופתח את מודל", "primary lg", s.busy)}` : `<p class="uw-wait" role="status"><i></i>מחכה שתדביקו. החלון יתקדם לבד.</p>`}`,
        foot: `${s.copied && !s.popup ? btn("again", "העתק ופתח שוב", "secondary", s.busy) : ""}${btn("stop", "ביטול", "ghost", s.stopping)}` };
    }
    if (scr === "running") {
      const r = runningOf(j);
      return { scr, title: r.title, body: `${r.pct == null ? "" : `<p class="uw-big num">${r.pct}%</p>`}${bar(r.pct)}<p class="uw-sub" role="status">${esc(r.sub)}</p>
        <p class="uw-hint">${s.stopping ? "ביקשת לעצור: זה ייעצר אחרי הקובץ הנוכחי." : "לא סוגרים את הלשונית של מודל ואת הלשונית הזו. את החלון אפשר לסגור."}</p>`,
      foot: j.phase === "files" ? btn("stop", "עצור אחרי הקובץ הנוכחי", "ghost", s.stopping) : "" };
    }
    if (scr === "done") {
      const v = j.verify, bad = v && !(v.ok && v.complete);
      const only = j.phase === "verify" && !j.batch_id && !j.grades_status;  // כל העלאה נגמרת בבדיקה: "הבדיקה עברה" רק כשביקשו בדיקה לבד
      return { scr, warn: bad, title: only ? (bad ? "הבדיקה מול מודל מצאה הבדלים" : "הבדיקה מול מודל עברה") : j.dry_run ? "הבדיקה היבשה עברה" : bad ? "ההעלאה הסתיימה, ויש מה לבדוק" : "הכול במודל", body: `<p class="uw-mark ${bad ? "warn" : ""}">${bad ? "!" : "✓"}</p><p class="uw-sub">${esc(j.message || "ההעלאה הסתיימה.")}</p>`,
        foot: j.dry_run ? btn("retry", "להעלאה עצמה", "primary") : btn("close", "סגירה", "primary") };
    }
    if (scr === "stopped") {
      const login = j.stopped === "needs_login", can = RESUMABLE.includes(j.stopped), files = j.phase === "files" || !j.phase;
      return { scr, warn: true, title: files && !j.dry_run ? `ההעלאה נעצרה: ${j.done || 0} מתוך ${j.total} קובצי ZIP כבר במודל` : "ההעלאה נעצרה",
        body: `<p class="uw-sub">${login ? "מודל ביקש להתחבר מחדש. מתחברים למודל ב-Chrome, וממשיכים מכאן." : esc(j.message || "")}</p>
        ${can && files ? `<p class="uw-hint">ממשיכים מהמקום שבו נעצר. מה שכבר עלה לא עולה שוב.</p>` : ""}`,
        foot: `${can && files && j.batch_id ? btn("resume", "המשך", "primary", s.busy) : btn("retry", "הכנה מחדש", can ? "primary" : "secondary", s.busy)}${btn("close", "סגירה", "ghost")}` };
    }
    return { scr, warn: true, title: "לא הצלחתי להכין את ההעלאה", body: `<p class="uw-sub">${esc(s.error || (s.prep && s.prep.error) || "")}</p>`, foot: `${btn("retry", "נסה שוב", "primary", s.busy)}${btn("close", "סגירה", "ghost")}` };
  }
  function html(s, c) {
    const v = view(s), at = STEP[v.scr];
    return `<div class="uw" role="dialog" aria-modal="true" aria-labelledby="uw-title" data-screen="${v.scr}">
      <header><p>${esc(c.title)}${c.courseTitle ? ` · ${esc(c.courseTitle)}` : ""}</p><button class="uw-x" data-uw="close" aria-label="סגירה">×</button></header>
      <ol class="uw-track">${["הכנה", "הדבקה במודל", "העלאה ובדיקה"].map((t, i) => `<li class="${i < at ? "done" : i === at ? "on" : ""}" ${i === at ? 'aria-current="step"' : ""}>${t}</li>`).join("")}</ol>
      <div class="uw-body ${v.warn ? "warn" : ""}"><h2 id="uw-title" tabindex="-1">${v.title}</h2>${v.body}</div>
      ${v.foot ? `<footer>${v.foot}</footer>` : ""}</div>`;
  }

  // ---------- החלון בדפדפן ----------
  const KEY = "ac:uploadWindow";
  let root = null, c = null, s = null, run = 0, shown = "", back = null;
  const body = () => ({ course: c.course, assignment: c.assignment });
  const post = (p, more = {}) => c.api(p, { method: "POST", body: JSON.stringify({ ...body(), ...more }) });
  const remember = (on) => { try { on ? sessionStorage.setItem(KEY, `${c.course}|${c.assignment}`) : sessionStorage.removeItem(KEY); } catch (e) { /* בלי אחסון: רק לא ייפתח לבד אחרי רענון */ } };
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));

  function draw() {
    if (!root) return;
    const next = html(s, c);
    if (next === shown) return;
    const scr = screenOf(s), same_ = root.firstElementChild && root.firstElementChild.dataset.screen === scr;
    const open = same_ && root.querySelector("details[open]"), act = same_ && document.activeElement && document.activeElement.dataset.uw;
    shown = next;
    root.innerHTML = next;
    if (open) root.querySelector("details").open = true;
    const f = act ? root.querySelector(`[data-uw="${act}"]:not([disabled])`) : null;
    (f || (same_ ? null : root.querySelector("#uw-title")))?.focus({ preventScroll: true });
  }
  function close() {
    run++;
    if (!root) return;
    root.remove(); root = null;
    document.removeEventListener("keydown", onKey);
    if (s.prep && !s.prep.running && !(s.job && s.job.running)) remember(false);
    back?.focus?.({ preventScroll: true });
  }
  function onKey(e) {
    if (e.key === "Escape") { close(); return; }
    if (e.key !== "Tab" || !root) return;
    const all = [...root.querySelectorAll("button:not([disabled]), summary")];
    if (!all.length) return;
    const i = all.indexOf(document.activeElement);
    if (e.shiftKey && i <= 0) { e.preventDefault(); all[all.length - 1].focus(); }
    else if (!e.shiftKey && i === all.length - 1) { e.preventDefault(); all[0].focus(); }
  }

  // עוקב אחרי מה שרץ בשרת כל עוד החלון פתוח, עד שאין מה לחכות לו
  async function follow() {
    const me = ++run;
    let fails = 0;
    for (;;) {
      const scr = screenOf(s);
      const idle = ["ready", "grades"].includes(scr);  // מחכה ללחיצה, אבל אולי לוחצים בלשונית אחרת של האתר
      if (!idle && !["preparing", "paste", "running"].includes(scr) || s.busy && scr !== "preparing") return;
      await wait(scr === "preparing" ? 500 : idle ? 3000 : 1500);
      if (me !== run || !root) return;
      try {
        if (scr === "preparing") s.prep = await c.api("api/upload/preparing");
        else {
          const j = await c.api("api/upload");
          if (idle && (s.busy || me !== run)) return;
          if (idle && !(j.running && same(j, c))) { fails = 0; continue; }
          if (s.job && s.job.running && !j.running) s.ended = true;
          s.job = j;
        }
        fails = 0;
      } catch (e) {
        if (++fails < 6) continue;
        if (me === run && root) { c.toast(`אין קשר עם המערכת במחשב: ${e.message}`); close(); }
        return;
      }
      if (me !== run || !root) return;
      draw();
    }
  }
  async function prepare() {
    Object.assign(s, { ended: false, error: "", grades: null, popup: false, copied: false, script: null, stopping: false, prep: { running: true, percent: 0 } });
    draw();
    try { s.prep = await post("api/upload/prepare/start"); } catch (e) { s.prep = null; s.error = e.message; }
    draw(); follow();
  }
  // מעתיק ופותח. קודם מעתיקים: אחרי שהלשונית החדשה נפתחת העמוד הזה כבר לא בפוקוס ו-Chrome לא נותן להעתיק
  async function hand() {
    s.copied = await c.copy(s.script.script);
    if (!s.copied) { c.toast("ההעתקה נכשלה. לוחצים שוב על הכפתור."); return; }
    openMoodle();
  }
  function openMoodle() { s.popup = !window.open(s.script.url, "_blank"); }  // בלי noopener: הסקריפט במודל שואל את המערכת דרך הלשונית הזו
  async function start(path, more) {
    if (s.busy) return;
    s.busy = true; draw();
    try {
      const rep = await post(path, more);
      s.script = rep.script ? { script: rep.script, url: rep.url } : null;
      delete rep.script;
      Object.assign(s, { job: rep, ended: false, error: "", stopping: false });
      remember(true);
      c.started(rep);
      if (s.script) await hand();
    } catch (e) {
      s.busy = false;
      if (e.status === 409 && /להכין/.test(e.message)) { prepare(); return; }  // הקבצים השתנו מאז ההכנה
      c.toast(e.message);
    } finally { s.busy = false; draw(); }
    follow();
  }
  const ACTS = {
    close, retry: prepare,
    go() {
      if (s.grades || !s.prep.batch.zips.length) return start("api/grades/start", { byScript: true });
      return start("api/upload/start", { batchId: s.prep.batch.id, byScript: true, dryRun: false });
    },
    dry: () => start("api/upload/start", { batchId: s.prep.batch.id, byScript: true, dryRun: true }),
    verify: () => start("api/upload/verify/start"),
    resume: () => start("api/upload/start", { batchId: s.job.batch_id, byScript: true, dryRun: !!s.job.dry_run }),
    open() { openMoodle(); draw(); },
    async again() {
      if (s.busy) return;
      s.busy = true; draw();
      try { s.script = await post("api/upload/paste"); await hand(); } catch (e) { c.toast(e.message); } finally { s.busy = false; draw(); follow(); }
    },
    async stop() {
      s.stopping = true; draw();
      try { await c.api("api/upload/stop", { method: "POST" }); } catch (e) { s.stopping = false; draw(); c.toast(e.message); }
    },
  };

  /* ctx: {api, copy, toast, started(job), course, assignment, title, courseTitle}. only: "grades" (הציונים לבד) או "" */
  async function open(ctx, only = "") {
    if (root) { if (same(ctx, c)) return; close(); }
    c = ctx; back = document.activeElement; shown = "";
    s = { prep: { running: true, percent: 0 }, job: null, ended: false, error: "", grades: null, busy: false, stopping: false, script: null, copied: false, popup: false };
    root = document.createElement("div");
    root.className = "uw-overlay";
    root.addEventListener("click", (e) => { const a = e.target.closest("[data-uw]"); if (a && !a.disabled) ACTS[a.dataset.uw](); });
    root.addEventListener("mousedown", (e) => { if (e.target === root) close(); });
    document.addEventListener("keydown", onKey);
    document.body.appendChild(root);
    remember(true);
    draw();
    const me = ++run;
    try {
      const j = await ctx.api("api/upload");
      if (me !== run || !root) return;
      if (j.running && !same(j, ctx)) { s.prep = null; s.error = "העלאה של מטלה אחרת רצה עכשיו. אפשר להכין את זו כשהיא תסתיים."; draw(); return; }
      // נעצרה באמצע ואפשר להמשיך: מציעים להמשיך, ולא מכינים הכול מחדש
      if (j.running || (same(j, ctx) && !only && !j.dry_run && RESUMABLE.includes(j.stopped) && j.batch_id && j.phase === "files" && j.done)) { s.job = j; s.ended = !j.running; draw(); follow(); return; }
      if (only === "grades") {
        const g = await ctx.api(`api/grades?course=${encodeURIComponent(ctx.course)}&assignment=${encodeURIComponent(ctx.assignment)}`);
        if (me !== run || !root) return;
        s.prep = null;
        if (g.uploading) s.error = `${g.uploading} מעלה את המטלה הזו עכשיו.`;
        else if (!g.count) s.prep = { batch: { zips: [], grades: 0 } };
        else s.grades = g;
        draw(); follow(); return;
      }
    } catch (e) { s.prep = null; s.error = e.message; draw(); return; }
    prepare();
  }
  /* אחרי רענון: החלון שהיה פתוח בלשונית הזו חוזר, אם מה שהוא הראה עוד חי */
  function wasOpen(course, assignment) { try { return sessionStorage.getItem(KEY) === `${course}|${assignment}`; } catch (e) { return false; } }

  globalThis.BodekUpload = { open, close, wasOpen, screenOf, view, html, left, isOpen: () => !!root };
})();
