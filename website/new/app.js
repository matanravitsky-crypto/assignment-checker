// The new interface of בודק חכם: the prototype's screens (branch prototype-all-tas, website/prototype/proto.js), filled
// with what the system on this computer reads from the shared folder. Same shape as website/app.js: functions that
// return HTML, one state object S, one delegated listener per event. model.js (NM) holds the logic, api.js (NA) the
// talk to the server. So far: the shell, my name, my courses, a course's assignments and an assignment's dashboard.
// Read-only: the only thing written is my name (POST api/me). The stage pages say they are not connected yet.
(() => {
  const NM = window.NM, NA = window.NA;
  // api.js gives BASE "" when the system itself serves the page, so its calls go to "api/..." relative to the page:
  // right for the site at /, wrong here at /new/ (/new/api/state is a 404). Until api.js gives "/" there, its calls are
  // sent to /api/. Turns itself off once NA.BASE is not "". (Images from NA.pageUrl do not go through fetch.)
  if (NA.BASE === "") {
    const fetchPage = window.fetch.bind(window);
    window.fetch = (url, opts) => fetchPage(typeof url === "string" && url.startsWith("api/") ? `/${url}` : url, opts);
  }
  const $ = (sel, root = document) => root.querySelector(sel);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const plural = (n, one, many) => (n === 1 ? one : `${n} ${many}`);

  const PROTO = "https://raw.githack.com/matanravitsky-crypto/assignment-checker/prototype-all-tas/website/prototype/index.html";
  const SETUP = "https://bodek-hacham.vercel.app/";
  const POLL_MS = 5000;        // like CHANGES_POLL_MS in website/app.js
  const FIELD_IDLE_MS = 15000; // a focused field holds the reload only this long after it was last touched

  const ICON = {
    pull: '<svg viewBox="0 0 24 24"><path d="M12 4v11M7 10l5 5 5-5M5 20h14"/></svg>',
    grade: '<svg viewBox="0 0 24 24"><path d="M12 3l1.9 4.6L18.5 9l-4.6 1.9L12 15.5l-1.9-4.6L5.5 9l4.6-1.4z"/><path d="M18 15l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8z"/></svg>',
    check: '<svg viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>',
    chev: '<svg viewBox="0 0 24 24"><path d="M15 6l-6 6 6 6"/></svg>',
    chart: '<svg viewBox="0 0 24 24"><path d="M4 19h16M7 16V9M12 16V5M17 16v-6"/></svg>',
    dash: '<svg viewBox="0 0 24 24"><path d="M4 13h5v7H4zM10 4h5v16h-5zM16 9h4v11h-4z"/></svg>',
    grid: '<svg viewBox="0 0 24 24"><rect x="4" y="4" width="7" height="7" rx="1.5"/><rect x="13" y="4" width="7" height="7" rx="1.5"/><rect x="4" y="13" width="7" height="7" rx="1.5"/><rect x="13" y="13" width="7" height="7" rx="1.5"/></svg>',
    book: '<svg viewBox="0 0 24 24"><path d="M12 7c-2-1.6-4.5-2-8-2v12.5c3.5 0 6 .4 8 2 2-1.6 4.5-2 8-2V5c-3.5 0-6 .4-8 2zM12 7v12.5"/></svg>',
    sliders: '<svg viewBox="0 0 24 24"><path d="M4 7h10M18 7h2M4 17h4M12 17h8"/><circle cx="16" cy="7" r="2"/><circle cx="10" cy="17" r="2"/></svg>',
    clock: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><path d="M12 7v5l3 2"/></svg>',
    warn: '<svg viewBox="0 0 24 24"><path d="M12 4l9 16H3z"/><path d="M12 10v4M12 17v.5"/></svg>',
    q: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><path d="M9.6 9.4a2.5 2.5 0 1 1 3.4 2.4c-.7.3-1 .8-1 1.5v.4M12 16.6v.4"/></svg>',
    flag: '<svg viewBox="0 0 24 24"><path d="M6 21V4M6 4h11l-2 4 2 4H6"/></svg>',
    rubric: '<svg viewBox="0 0 24 24"><rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4h6v3H9zM8.5 11.5l1.5 1.5 2.5-2.5M14 12h2M8.5 16.5l1.5 1.5 2.5-2.5M14 17h2"/></svg>',
    link: '<svg viewBox="0 0 24 24"><path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/></svg>',
    eye: '<svg viewBox="0 0 24 24"><path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="2.8"/></svg>',
  };

  // ---------- "מה קורה כאן": מה כל חלון עושה באמת, במילים ----------
  const LG = {
    name: ["השם שלך", [
      "<b>השם</b> נשמר במחשב הזה, בהגדרות של המערכת שרצה בו (GRADER_NAME). אין סיסמה.",
      "לפיו הצוות רואה מי לקח איזו עבודה ומי בדק אותה. שינוי שם מעביר אליו את מה שכבר לקחת.",
      `השם מופיע בברכה למעלה ובתפריט.`]],
    offline: ["אין חיבור", [
      "הממשק הזה לא שומר שום מספר בעצמו: הוא שואל את המערכת שרצה במחשב הזה, והיא קוראת את התיקייה המשותפת ב-OneDrive.",
      "כשהמערכת לא עונה (המחשב רק עלה, היא מתעדכנת, או שעוד לא הותקנה כאן) אין מה להראות. כשהיא עולה, הדף מתחבר לבד תוך כמה שניות.",
      `<b>"להוראות החיבור"</b> פותח את האתר הנוכחי, שם כתוב בדיוק מה חסר במחשב הזה.`]],
    courses: ["הקורסים שלי", [
      "<b>כל כרטיס</b> הוא תיקיית קורס בתיקייה המשותפת. לחיצה פותחת את ההגשות שלו.",
      `השורה "עכשיו" מראה את ההגשה הראשונה שנמשכה ועוד לא הסתיימה, ומה מחכה בה. בלי הגשה כזו: האחרונה.`,
      "הפס הירוק: כמה מההגשות שנמשכו הסתיימו: כל מה שנבדק הוחזר למודל, ואף עבודה לא מחכה לאדם.",
      "המספרים באים מהתיקייה המשותפת דרך המערכת במחשב הזה, ומתעדכנים לבד כמה שניות אחרי שמשהו בתיקייה משתנה, גם כשמישהו אחר בצוות עובד."]],
    course: ["ההגשות של הקורס", [
      `שורה לכל הגשה, מהגשה 0 עד הגשה 9. הגשה שעוד אין לה תיקייה: "עוד לא נמשכה".`,
      "<b>נמשכו</b>: עבודות בתיקייה. <b>נבדקו</b>: יש להן ציון. <b>מחכות לאדם</b>: הבדיקה ביקשה שאדם יסתכל (סעיף שלא נקרא גם בהגדלה, קובץ שלא נבדק, בדיקה שנכשלה). <b>אושרו</b>: אדם אישר או ערך את הציון. <b>הוחזרו</b>: ה-PDF המסומן עלה למודל כמו שהוא עכשיו.",
      "<b>לחיצה על שורה</b> פותחת את לוח הבקרה של ההגשה.",
      `<b>"הגדרות הקורס"</b> חלות על כל ההגשות בטבלה.`]],
    pipeline: ["לוח הבקרה של ההגשה", [
      "ארבעה שלבים לפי הסדר: <b>משיכה ← מחוון ← בדיקה ← סקירה והעלאה למודל</b>.",
      "שלב מקבל ✓ כשהוא גמור: יש עבודות בתיקייה; יש מחוון (או המכוון של המרצה); כל מה שנמשך נבדק; כל מה שנבדק הוחזר ואף עבודה לא מחכה לאדם.",
      "כל ריבוע הוא עבודה. הממוצע והחציון לפי הציון של המחוון, לא לפי מה שיעלה למודל.",
      "הכפתור בתחתית כל שלב פותח את העמוד שלו. העמודים עוד לא מחוברים בממשק החדש: באתר הנוכחי הם עובדים."]],
    notYet: ["עוד לא מחובר", [
      "המסך הזה עוד לא מחובר למערכת בממשק החדש, ולכן אין בו מספרים.",
      "באב-טיפוס רואים איך הוא ייראה, עם נתוני דוגמה. בינתיים עושים את זה באתר הנוכחי."]],
  };
  const lgOpen = (k) => S.logicAll || !!S.logicOpen[k];
  const lgBtn = (k) => `<button type="button" class="lg-btn" data-logic="${k}" aria-expanded="${lgOpen(k)}">${ICON.q}מה קורה כאן</button>`;
  const lgBox = (k, loose = false) => !lgOpen(k) ? "" : `<div class="lg-box ${loose ? "loose" : ""}">
      <h4>${ICON.q}${LG[k][0]}: מה קורה כאן</h4><ul>${LG[k][1].map((t) => `<li>${t}</li>`).join("")}</ul></div>`;

  // ---------- state ----------
  const S = {
    state: null, me: null, error: null, loading: true,
    courseId: null, assignmentId: null,
    work: null, reviewed: null, settings: null,  // the review and course-settings screens (next steps)
    logicAll: false, logicOpen: {},
    naming: false, nameDraft: "", nameBusy: false, nameError: "",
  };
  let lastSig = null, lastVersion = null, loadingNow = false, touchedAt = 0;

  const courses = () => (S.state ? NM.coursesOf(S.state) : []);
  const course = (id = S.courseId) => courses().find((c) => c.id === id) || courses()[0] || null;
  const courseAsgs = (cid = S.courseId) => (course(cid) || { assignments: [] }).assignments;
  const asg = (id) => (S.state ? S.state.assignments.find((a) => a.id === id) : null);
  const pulledOf = (list) => list.filter((a) => !a.empty && NM.countsOf(a).pulled > 0);  // has works in its folder
  // the assignment a course is "at": the first pulled one not finished yet, else the last pulled, else the first slot
  const currentOf = (cid) => {
    const list = courseAsgs(cid), real = pulledOf(list);
    return real.find((a) => NM.stageOf(a).review !== "done") || real[real.length - 1] || list[0] || null;
  };
  const cur = () => asg(S.assignmentId) || currentOf(S.courseId);
  const shortTitle = (A) => String(A.title || "").split(" - ")[0];
  const when = (iso) => {
    const m = String(iso || "").match(/^(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2}))?/);
    if (!m) return "—";
    return `${Number(m[3])}/${Number(m[2])}${m[1] !== String(new Date().getFullYear()) ? `/${m[1]}` : ""}${m[4] ? ` ${m[4]}:${m[5]}` : ""}`;
  };
  const isOpen = (A) => !!A.due && new Date(A.due) > new Date();
  const initials = (name) => String(name || "").split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join("");

  function pickDefaults() {
    const list = courses();
    if (!list.length) { S.courseId = null; S.assignmentId = null; return; }
    if (!list.some((c) => c.id === S.courseId)) {
      S.courseId = (list.find((c) => pulledOf(c.assignments).length) || list[0]).id;
      S.assignmentId = null;
    }
    if (!courseAsgs().some((a) => a.id === S.assignmentId)) S.assignmentId = (currentOf(S.courseId) || {}).id || null;
  }

  // ---------- תצוגה: עזרים משותפים ----------
  const STAGES = [
    ["pull", "משיכת הגשות", "pull"],
    ["rubric", "יצירת מחוון", "rubric"],
    ["grade", "בדיקה וציון", "grade"],
    ["review", "סקירה והעלאה למודל", "review"],
  ];
  const KIND = { done: "done", now: "todo", wait: "" };  // NM.stageOf → the data-state of the site's stage card
  const panel = (title, body, { lg, meta = "", end = "", cls = "" } = {}) => `<section class="panel ${cls}">
      <div class="panel-head"><h3>${title}</h3>${meta ? `<span class="meta">${meta}</span>` : ""}<span class="end" style="display:flex;gap:8px;align-items:center">${end}${lg ? lgBtn(lg) : ""}</span></div>
      ${lg ? lgBox(lg) : ""}${body}</section>`;
  const dots = (n, on, cap = 300) => Array.from({ length: Math.min(n, cap) }, (_, i) => `<i class="d ${i < on ? "on" : "off"}"></i>`).join("");

  // ---------- לפני הממשק: השם, או אין חיבור ----------
  const BRAND = `<div class="brand"><span class="brand-mark" aria-hidden="true"><svg viewBox="0 0 32 32"><path d="M8 17l5 5 11-13" /></svg></span>
      <span class="brand-text"><strong>בודק חכם</strong><small>בדיקה אוטומטית של תרגילי בית</small></span></div>`;
  function nameHTML() {
    const renaming = S.me && S.me.set;
    return `<form class="login-card" id="name-form" autocomplete="on">${BRAND}
        <h1>${renaming ? "שינוי השם" : "איך קוראים לך?"}</h1>
        <p>השם שלך בצוות: כך רואים מי לקח איזו עבודה ומי בדק. נשמר במחשב הזה, בלי סיסמה.</p>
        <div class="field"><label for="nm-name">השם שלך</label><input id="nm-name" name="name" autocomplete="given-name" maxlength="40" required value="${esc(S.nameDraft)}"></div>
        <button class="btn primary lg" type="submit" ${S.nameBusy ? "disabled" : ""}>${S.nameBusy ? "שומר…" : "המשך"}</button>
        ${renaming ? `<button class="btn ghost gate-cancel" type="button" data-act="name-cancel">ביטול</button>` : ""}
        ${S.nameError ? `<p class="gate-error" role="alert">${ICON.warn}<span>${esc(S.nameError)}</span></p>` : ""}
        <p class="login-note">${lgBtn("name")}</p>${lgBox("name", true)}
      </form>`;
  }
  function offlineHTML() {
    const why = NA.describeError(S.error);
    return `<div class="login-card">${BRAND}
        <h1>${S.error && S.error.status === 0 ? "אין חיבור למערכת" : "משהו חסר במחשב הזה"}</h1>
        <p class="gate-why">${ICON.warn}<span>${esc(why)}${/[.!?]$/.test(why) ? "" : "."}</span></p>
        <p>המספרים של הממשק באים מהמערכת שרצה במחשב הזה. כשהיא עולה, הדף מתחבר לבד.</p>
        <div class="gate-actions"><a class="btn primary" href="${SETUP}" target="_blank" rel="noopener">${ICON.link}להוראות החיבור</a>
          <button class="btn secondary" type="button" data-act="retry">לנסות שוב</button></div>
        <p class="login-note">${lgBtn("offline")}</p>${lgBox("offline", true)}
      </div>`;
  }
  const loadingHTML = () => `<div class="login-card">${BRAND}<p class="gate-why muted">מתחבר למערכת במחשב הזה…</p></div>`;

  // ---------- הקורסים שלי ----------
  function nowLine(A) {
    if (!A) return "אין עדיין הגשות בקורס";
    const c = NM.countsOf(A), at = `עכשיו ב${esc(shortTitle(A))}: `;
    if (A.empty || !c.pulled) return `${at}עוד לא נמשכו הגשות`;
    if (A.noRubric && !c.graded) return `${at}נמשכו <b>${c.pulled}</b> · מחכה למחוון`;
    if (c.graded < c.pulled) return `${at}נבדקו <b>${c.graded}</b> מתוך ${c.pulled}`;
    if (c.review) return `${at}<b>${c.review}</b> מחכות לאדם · הוחזרו ${c.returned} מתוך ${c.graded}`;
    return `${at}הוחזרו <b>${c.returned}</b> מתוך ${c.graded}`;
  }
  function coursesView() {
    const greeting = NM.greeting(S.me && S.me.name);
    return `<div class="page-head"><div>${greeting ? `<p class="hello">${esc(greeting)}</p>` : ""}<h1>הקורסים שלי</h1><p>אלה הקורסים שלך: בוחרים קורס, ומשם הגשה.</p></div>
        <span style="margin-inline-start:auto">${lgBtn("courses")}</span></div>${lgBox("courses", true)}
      ${courses().length ? `<div class="course-cards">${courses().map((c) => {
        const real = pulledOf(c.assignments), A = currentOf(c.id), done = real.filter((a) => NM.stageOf(a).review === "done").length;
        const works = real.reduce((n, a) => n + NM.countsOf(a).pulled, 0);
        return `<a class="ccard" href="#course" data-course="${c.id}">
            <div><h2>${esc(c.name)}</h2><span class="meta">${real.length ? `${plural(real.length, "הגשה אחת", "הגשות")} בתיקייה · ${plural(works, "עבודה אחת", "עבודות")}` : "עוד אין הגשות בתיקייה"}</span></div>
            <div class="now">${ICON.clock}<span>${nowLine(A)}</span></div>
            <div class="bar" title="${done} מתוך ${real.length} הגשות הסתיימו"><i style="width:${real.length ? (100 * done) / real.length : 0}%"></i></div>
            <footer><span>${real.length ? `${done} מתוך ${real.length} הגשות הסתיימו` : "עוד לא נמשכה אף הגשה"}</span><span class="link">לקורס ←</span></footer>
          </a>`;
      }).join("")}</div>` : panel("אין קורסים", `<div class="empty"><strong>אין קורסים בתיקייה המשותפת</strong>תיקייה לכל קורס נוצרת בתוך "Exercise Checking System".</div>`)}`;
  }

  // ---------- ההגשות של קורס ----------
  function courseView() {
    const c = course(), list = courseAsgs();
    if (!c) return coursesView();
    const rbTag = (A) => (A.empty ? `<span class="tag">—</span>` : A.noRubric ? `<span class="tag warn">אין</span>` : `<span class="tag ok">יש</span>`);
    const num = (A, n) => (A.empty ? `<span class="muted">—</span>` : n);
    return `<div class="page-head"><div><h1>${esc(c.name)}</h1><p>ההגשות של הקורס, כמו שהן בתיקייה המשותפת. הגדרות הקורס חלות על כולן.</p></div>
        <a class="btn secondary" href="#course-settings" style="margin-inline-start:auto">${ICON.sliders}הגדרות הקורס</a></div>
      ${panel("ההגשות", `<div class="table-wrap"><table><thead><tr><th>הגשה</th><th>נמשכו</th><th>מחוון</th><th>נבדקו</th><th>מחכות לאדם</th><th>אושרו</th><th>הוחזרו</th><th></th></tr></thead><tbody>
        ${list.map((A) => {
          const n = NM.countsOf(A);
          return `<tr class="clickable ${A.empty ? "slot-empty" : ""}" data-asg="${A.id}">
          <td><b>${esc(A.title)}</b>${A.empty ? ` <span class="tag">עוד לא נמשכה</span>` : isOpen(A) ? ` <span class="tag ok">פתוחה</span>` : ""}</td>
          <td class="num">${num(A, n.pulled)}</td><td>${rbTag(A)}</td>
          <td class="num">${num(A, n.graded)}</td><td class="num">${num(A, n.review ? `<span class="warn-text">${n.review}</span>` : 0)}</td>
          <td class="num">${num(A, n.approved)}</td>
          <td class="num">${num(A, n.returned ? `${n.returned} ${n.returned >= n.graded ? "✓" : ""}` : 0)}</td>
          <td><span class="muted">${ICON.chev}</span></td></tr>`;
        }).join("")}
        </tbody></table></div>`, { lg: "course", meta: `${plural(pulledOf(list).length, "הגשה אחת נמשכה", "הגשות נמשכו")} · ${list.length} בסך הכול` })}`;
  }

  // ---------- לוח הבקרה של הגשה ----------
  function homeView() {
    const A = cur(), c = course();
    if (!A || !c) return coursesView();
    const n = NM.countsOf(A), st = NM.stageOf(A), rubric = A.rubric || [];
    const total = rubric.reduce((s, q) => s + (Number(q.points) || 0), 0);
    const g = NM.gradesOf(A);
    const text = {
      pull: st.pull === "done" ? `נמשכו ${when(A.pulledAt)}` : A.empty ? "עוד אין להגשה תיקייה" : "עוד לא נמשכו הגשות",
      rubric: st.rubric === "done" ? (rubric.length ? "יש מחוון" : "יש מכוון") : A.empty ? "אחרי המשיכה" : "עוד אין מחוון",
      grade: st.grade === "done" ? "הכל נבדק" : st.grade === "now" ? `${n.pulled - n.graded} מחכות לבדיקה` : n.pulled ? "מחכה למחוון" : "מחכה להגשות",
      review: st.review === "done" ? "הכל הוחזר למודל" : st.review === "now" ? (n.graded > n.returned ? `${n.graded - n.returned} עוד לא הוחזרו` : `${n.review} מחכות לאדם`) : "מחכה לבדיקה",
    };
    const body = {
      pull: `<div class="stage-count num">${n.pulled}<small>הגשות נמשכו</small></div><div class="dots" title="כל ריבוע הוא עבודה שנמשכה">${dots(n.pulled, n.pulled)}</div>`,
      rubric: A.empty ? `<div class="stage-count num">—<small>אין עדיין מחוון</small></div>`
        : A.noRubric ? `<div class="stage-count num">—<small>אין עדיין מחוון</small></div><p class="stage-note">${esc(A.noRubric)}</p>`
        : `<div class="stage-count num">${rubric.length}<small>${rubric.length ? `סעיפים · ${total} נקודות` : "המכוון של המרצה"}</small></div>`,
      grade: `<div class="stage-count num">${n.graded}<small>מתוך ${n.pulled} נבדקו</small></div><div class="dots">${dots(n.pulled, n.graded)}</div>`,
      review: `<div class="stage-count num">${n.returned}<small>מתוך ${n.graded} הוחזרו</small></div><div class="dots">${dots(n.graded, n.returned)}</div>
        ${n.review && n.graded > n.returned ? `<p class="stage-warn">${ICON.flag}${plural(n.review, "עבודה אחת מחכה", "מחכות")} לאדם</p>` : ""}`,
    };
    const go = { pull: [ICON.pull, "לעמוד המשיכה"], rubric: [ICON.rubric, "לעמוד המחוון"], grade: [ICON.grade, "לעמוד הבדיקה"], review: [ICON.eye, "לסקירה ולהעלאה"] };
    const head = A.empty ? `${esc(c.name)}. ההגשה עוד לא נמשכה: אין לה עדיין תיקייה בתיקייה המשותפת.`
      : `${esc(c.name)}. מועד הגשה ${esc(when(A.due))}. ${rubric.length ? `${rubric.length} סעיפים, ${total} נקודות.` : "עוד אין מחוון."}`;
    return `<div class="page-head"><div><h1>${esc(A.title)}</h1><p>${head}</p></div>
        <span style="margin-inline-start:auto">${lgBtn("pipeline")}</span></div>${lgBox("pipeline", true)}
      <section class="pipeline four" aria-label="מסלול הבדיקה">${STAGES.map(([k, name, href], i) => `
        <article class="stage" data-state="${KIND[st[k]]}">
          ${i ? `<span class="stage-arrow" aria-hidden="true">${ICON.chev}</span>` : ""}
          <header class="stage-top"><span class="stage-mark ${st[k] === "done" ? "done" : ""}">${st[k] === "done" ? ICON.check : i + 1}</span>
            <div><h2>${name}</h2><p class="stage-status ${KIND[st[k]]}">${esc(text[k])}</p></div></header>
          ${body[k]}
          <footer class="stage-foot"><a class="btn ${st[k] === "now" ? "primary" : "secondary"}" href="#${href}">${go[k][0]}${go[k][1]}</a></footer>
        </article>`).join("")}
      </section>
      ${n.graded ? `<a class="stats-mini" href="#review" style="margin-top:18px">
        <span class="sm-icon" aria-hidden="true">${ICON.chart}</span>
        <span class="sm-item"><b class="num">${n.graded}<i>/${n.pulled}</i></b><small>נבדקו</small></span>
        <span class="sm-item"><b class="num">${NM.mean(g) ?? "—"}</b><small>ממוצע</small></span>
        <span class="sm-item"><b class="num">${NM.median(g) ?? "—"}</b><small>חציון</small></span>
        <span class="sm-item"><b class="num">${n.review}</b><small>מחכות לאדם</small></span>
        <span class="sm-item"><b class="num">${n.approved}<i>/${n.graded}</i></b><small>אושרו</small></span>
        <span class="sm-more">לסקירה<span aria-hidden="true">${ICON.chev}</span></span></a>` : ""}`;
  }

  // ---------- עמודים שעוד לא מחוברים ----------
  function notYetView(title, desc) {
    return `<div class="page-head"><div><h1>${title}</h1><p>${desc}</p></div></div>
      ${panel(title, `<div class="panel-body"><div class="same-note">${ICON.link}<div><b>עוד לא מחובר</b><br>
        <span class="muted">המסך הזה עוד לא מחובר למערכת בממשק החדש. איך הוא ייראה, עם נתוני דוגמה:
        <a href="${PROTO}" target="_blank" rel="noopener">באב-טיפוס</a>. בינתיים הוא עובד <a href="../">באתר הנוכחי</a>.</span></div></div></div>`, { lg: "notYet" })}`;
  }
  const stagePage = (no, title, desc) => () => notYetView(title, `שלב ${no} מתוך 4${cur() ? ` · ${esc(cur().title)}` : ""}. ${desc}`);

  // ---------- ניווט ----------
  const VIEWS = {
    courses: coursesView, course: courseView, home: homeView,
    pull: stagePage(1, "משיכת הגשות", "ההגשות של מודל, ממוספרות ובלי שמות, בתיקיית הקורס."),
    rubric: stagePage(2, "יצירת מחוון", "המחוון שלפיו נבדקות כל העבודות של ההגשה."),
    grade: stagePage(3, "בדיקה וציון", "כל עבודה מקבלת ציון, הערה במקום של כל טעות ומשוב קצר."),
    review: stagePage(4, "סקירה והעלאה למודל", "עוברים על העבודות הבדוקות, ומחזירים אותן למודל."),
    "course-settings": () => notYetView("הגדרות הקורס", `${course() ? `${esc(course().name)}. ` : ""}חלות על כל ההגשות של הקורס.`),
    "course-free": () => notYetView("הגדרות הקורס: במילים שלי", `${course() ? `${esc(course().name)}. ` : ""}מה שמגדירים לבדיקה בקורס, בחופשיות.`),
  };
  const route = () => { const r = location.hash.replace(/^#/, ""); return VIEWS[r] ? r : "courses"; };

  function renderNav() {
    const A = cur(), r = route(), st = A ? NM.stageOf(A) : {}, n = A ? NM.countsOf(A) : { review: 0 };
    const item = (href, icon, text, extra = "") => `<a href="#${href}" ${r === href ? 'aria-current="page"' : ""} ${extra}>${icon}${text}</a>`;
    $("#nav").innerHTML = `${item("courses", ICON.grid, "הקורסים שלי")}
      ${A ? `${item("home", ICON.dash, "לוח בקרה")}
      <p class="nav-group">מסלול הבדיקה · ${esc(shortTitle(A))}</p>
      ${STAGES.map(([k, name, href], i) => `<a href="#${href}" class="nav-stage ${st[k] === "done" ? "done" : ""}" ${r === href ? 'aria-current="page"' : ""}>
        <span class="nav-step">${st[k] === "done" ? ICON.check : `<span>${i + 1}</span>`}</span>${name.replace(" למודל", "")}
        ${k === "review" && n.review ? `<span class="nav-badge warn" title="מחכות לאדם">${n.review}</span>` : ""}</a>`).join("")}` : ""}
      ${course() ? `<p class="nav-group">הקורס</p>
      ${item("course", ICON.book, "ההגשות של הקורס")}
      ${item("course-settings", ICON.sliders, "הגדרות הקורס", r === "course-free" ? 'aria-current="page"' : "")}` : ""}
      <p class="nav-group">מערכת</p>
      <a href="../">${ICON.chart}האתר הנוכחי</a>`;
    const name = S.me && S.me.name;
    $("#me").innerHTML = `<span class="avatar">${esc(initials(name))}</span><span class="me-text"><b>${esc(NM.greeting(name))}</b><small>בודק/ת תרגילים</small></span>
      <button type="button" class="link" data-act="rename">שינוי שם</button>`;
    const s = S.state || {};
    const conn = (ok, label, text) => `<a class="conn ${ok ? "ok" : ""}" href="../"><span class="dot ${ok ? "ok" : ""}"></span><span>${label}</span><em>${text}</em></a>`;
    $("#conn").innerHTML = `${conn(!!s.root, "OneDrive", s.root ? "התיקייה נמצאה" : "לא נמצאה")}
      ${conn(!!s.claudeVia, "Claude", s.claudeVia ? "מחובר" : "לא מחובר במחשב הזה")}
      ${conn(false, "מודל", "ידנית, לפי הפרוטוקול")}
      <p class="proto-note">ממשק חדש, בבנייה: המספרים אמיתיים, ומה שעוד לא מחובר פתוח באב-טיפוס.</p>`;
  }
  // התפריט בצד סגור תמיד, ונפתח רק בכפתור שלושת הקווים שלמעלה
  function menu(open) {
    $("#sidebar").classList.toggle("open", open);
    $("#menu-btn").setAttribute("aria-expanded", open);
    const s = $("#scrim");
    s.hidden = !open;
    requestAnimationFrame(() => s.classList.toggle("on", open));
  }
  function renderPickers() {
    const cs = $("#course-select"), as = $("#assignment-select");
    cs.innerHTML = courses().map((c) => `<option value="${c.id}" ${c.id === S.courseId ? "selected" : ""}>${esc(c.name)}</option>`).join("");
    as.innerHTML = courseAsgs().map((a) => `<option value="${a.id}" ${a.id === S.assignmentId ? "selected" : ""}>${esc(a.title)}${a.empty ? " (עוד לא נמשכה)" : ""}</option>`).join("");
  }

  let lastView = "";
  function render() {
    const gate = S.loading ? "loading" : S.error ? "offline" : (S.me && !S.me.set) || S.naming ? "name" : "";
    $("#login").hidden = !gate;
    $("#shell").hidden = !!gate;
    $("#logic-all").setAttribute("aria-pressed", S.logicAll);
    const ae = document.activeElement;
    const keep = ae && ae.id ? { id: ae.id, s: ae.selectionStart, e: ae.selectionEnd } : null;
    if (gate) {
      menu(false);
      $("#login").innerHTML = gate === "loading" ? loadingHTML() : gate === "offline" ? offlineHTML() : nameHTML();
    } else {
      pickDefaults();
      const main = $("#main");
      const view = `${route()}|${S.assignmentId}`, y = window.scrollY;
      main.innerHTML = VIEWS[route()]();
      window.scrollTo({ top: view === lastView ? y : 0, behavior: "instant" });
      lastView = view;
      renderNav();
      renderPickers();
      $("#folder-badge").hidden = !(S.state && S.state.root);
    }
    if (keep) { const el = document.getElementById(keep.id); if (el && el !== document.activeElement) { el.focus({ preventScroll: true }); try { el.setSelectionRange(keep.s, keep.e); } catch {} } }
  }

  // ---------- המערכת: טעינה, ועדכון לבד כשהתיקייה משתנה ----------
  async function load() {
    if (loadingNow) return;
    loadingNow = true;
    try {
      const next = await NA.state(NA.haveOf(S.state));
      S.state = NA.mergeState(S.state, next);
      S.me = next.me || S.me;
      S.error = null;
      pickDefaults();
    } catch (e) {
      S.error = e;
    } finally {
      loadingNow = false;
      S.loading = false;
      render();
    }
  }
  // GET api/changes ({sig, version}): api.js has no call for it, so it is asked here with the same headers
  function changes() {
    return fetch(`${NA.BASE}api/changes`, { cache: "no-store", headers: { "X-Assignment-Checker": "1" } }).then((r) => {
      if (!r.ok) throw Object.assign(new Error("changes"), { status: r.status, error: "", path: "api/changes" });
      return r.json();
    }, () => { throw Object.assign(new Error("changes"), { status: 0, error: "", path: "api/changes" }); });
  }
  const editing = () => {
    const el = document.activeElement;
    return !!el && /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName) && Date.now() - touchedAt < FIELD_IDLE_MS;
  };
  async function poll() {
    if (document.hidden || loadingNow || S.nameBusy || editing()) return;
    if (S.error || S.loading) { load(); return; }
    try {
      const c = await changes();
      if (lastVersion !== null && c.version && c.version !== lastVersion) { location.reload(); return; }
      lastVersion = c.version || lastVersion;
      if (lastSig !== null && c.sig !== lastSig) load();
      lastSig = c.sig;
    } catch (e) {
      S.error = e;
      render();
    }
  }
  const touched = (e) => { if (e.target && /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)) touchedAt = Date.now(); };

  async function saveName(name) {
    S.nameDraft = name;
    if (!name.trim()) { S.nameError = "צריך לכתוב שם."; render(); return; }
    S.nameBusy = true; S.nameError = ""; render();
    try {
      S.me = await NA.setMe(name.trim());
      S.naming = false;
      S.nameBusy = false;
      await load();
    } catch (e) {
      S.nameBusy = false;
      S.nameError = NA.describeError(e);
      render();
    }
  }

  // ---------- האזנה אחת לכל סוג אירוע ----------
  document.addEventListener("click", (e) => {
    const t = e.target;
    const lg = t.closest("[data-logic]");
    if (lg) { e.preventDefault(); const k = lg.dataset.logic; S.logicOpen[k] = !lgOpen(k); if (S.logicAll && !S.logicOpen[k]) { S.logicAll = false; Object.keys(LG).forEach((x) => (S.logicOpen[x] = x !== k)); } render(); return; }
    if (t.closest("#logic-all")) { S.logicAll = !S.logicAll; if (!S.logicAll) S.logicOpen = {}; render(); return; }
    if (t.closest("#theme-btn")) { const r = document.documentElement, dark = r.dataset.theme === "dark" || (!r.dataset.theme && matchMedia("(prefers-color-scheme: dark)").matches); r.dataset.theme = dark ? "light" : "dark"; return; }
    if (t.closest("#menu-btn")) { menu(!$("#sidebar").classList.contains("open")); return; }
    if (t.closest("#scrim")) { menu(false); return; }
    const act = t.closest("[data-act]");
    if (act && act.dataset.act === "retry") { S.loading = true; S.error = null; render(); load(); return; }
    if (act && act.dataset.act === "rename") { menu(false); S.naming = true; S.nameDraft = (S.me && S.me.name) || ""; S.nameError = ""; render(); $("#nm-name")?.focus(); return; }
    if (act && act.dataset.act === "name-cancel") { S.naming = false; S.nameError = ""; render(); return; }

    const cc = t.closest("[data-course]");
    if (cc) { S.courseId = cc.dataset.course; S.assignmentId = (currentOf(S.courseId) || {}).id || null; S.work = null; }
    const ar = t.closest("[data-asg]");
    if (ar) { S.assignmentId = ar.dataset.asg; S.work = null; location.hash = "#home"; return; }
    if (t.closest("#sidebar a, #sidebar [data-act]")) menu(false);
  });
  document.addEventListener("change", (e) => {
    const t = e.target;
    if (t.id === "course-select") { S.courseId = t.value; S.assignmentId = (currentOf(t.value) || {}).id || null; S.work = null; render(); return; }
    if (t.id === "assignment-select") { S.assignmentId = t.value; S.work = null; render(); }
  });
  document.addEventListener("pointerdown", touched);
  document.addEventListener("input", (e) => {
    touched(e);
    if (e.target.id === "nm-name") S.nameDraft = e.target.value;
  });
  document.addEventListener("submit", (e) => {
    if (e.target.id !== "name-form") return;
    e.preventDefault();
    if (!S.nameBusy) saveName($("#nm-name").value);
  });
  document.addEventListener("keydown", (e) => {
    touched(e);
    if (e.key === "Escape" && $("#sidebar").classList.contains("open")) menu(false);
  });
  document.addEventListener("visibilitychange", poll);
  window.addEventListener("hashchange", () => { S.work = null; render(); });

  render();
  load();
  setInterval(poll, POLL_MS);
})();
