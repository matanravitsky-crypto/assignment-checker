// The new interface of בודק חכם: the prototype's screens (branch prototype-all-tas, website/prototype/proto.js), filled
// with what the system on this computer reads from the shared folder. Same shape as website/app.js: functions that
// return HTML, one state object S, one delegated listener per event. model.js (NM) holds the logic, api.js (NA) the
// talk to the server. So far: the shell, my name, my courses, a course's assignments and an assignment's dashboard, and
// the review: all works of an assignment and one work with its pages and notes. What is written: my name (POST api/me),
// a note's text and points and a note of my own (POST api/review, as "ערוך ציון" in website/app.js: every save is an
// approval) and "עברתי" (POST api/new/reviewed). The other stage pages say they are not connected yet.
(() => {
  const NM = window.NM, NA = window.NA;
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
    upload: '<svg viewBox="0 0 24 24"><path d="M12 16V5M7 10l5-5 5 5M5 19h14"/></svg>',
    spin: '<svg class="spin" viewBox="0 0 24 24"><path d="M12 3a9 9 0 1 0 9 9"/></svg>',
    close: '<svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg>',
    back: '<svg viewBox="0 0 24 24" style="transform:scaleX(-1)"><path d="M15 6l-6 6 6 6"/></svg>',
    plus: '<svg viewBox="0 0 24 24"><path d="M12 5v14M5 12h14"/></svg>',
    trash: '<svg viewBox="0 0 24 24"><path d="M5 7h14M10 7V5h4v2M7 7l1 13h8l1-13"/></svg>',
    search: '<svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/></svg>',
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
      "הפס הירוק: כמה מההגשות שנמשכו הסתיימו. הגשה הסתיימה כשכל השלבים שלה הסתיימו: יש לה מחוון, כל העבודות שבתיקייה נבדקו, אף עבודה לא מחכה לאדם, וכל מה שנבדק הוחזר למודל. עבודות שנמשכו אחרי זה פותחות אותה שוב.",
      "המספרים באים מהתיקייה המשותפת דרך המערכת במחשב הזה, ומתעדכנים לבד כמה שניות אחרי שמשהו בתיקייה משתנה, גם כשמישהו אחר בצוות עובד."]],
    course: ["ההגשות של הקורס", [
      `שורה לכל הגשה, מהגשה 0 עד הגשה 9. הגשה שעוד אין לה תיקייה: "עוד לא נמשכה".`,
      "<b>נמשכו</b>: עבודות בתיקייה. <b>נבדקו</b>: יש להן ציון. <b>מחכות לאדם</b>: הבדיקה ביקשה שאדם יסתכל (סעיף שלא נקרא גם בהגדלה, קובץ שלא נבדק, בדיקה שנכשלה), ואף אחד עוד לא שמר אותן. <b>אושרו</b>: אדם אישר או ערך את הציון. <b>הוחזרו</b>: ה-PDF המסומן עלה למודל כמו שהוא עכשיו.",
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
    rvStats: ["ממוצע וחציון", [
      "לפי הציון של המחוון (הציון שבטבלה), לא לפי הציון שיופיע במודל.",
      "מתעדכנים אחרי כל שמירה בעבודה, ולבד כשמישהו אחר בצוות משנה ציון.",
      `<b>"עברת על"</b> סופר את העבודות שלחצת בהן "סיימתי עם העבודה". זה לא אישור, והוא לא משנה ציון.`]],
    rvTable: ["כל העבודות הבדוקות", [
      "<b>לחיצה על שורה</b> פותחת את העבודה: הדפים עם ההערות, והציון בצד.",
      "<b>סינון</b>: עוד לא עברתי, עברתי, המערכת התלבטה (⚑: חלק שלא נקרא, קובץ שלא נבדק או בדיקה שנכשלה, ואף אחד עוד לא שמר את העבודה), נערכו (אדם שמר בהן שינוי: את/ה או מישהו אחר בצוות), מה שסימנתי.",
      "<b>תיבת הסימון</b> בוחרת עבודות, להעלאה של חלק מהן. הבחירה נשמרת רק בדף הזה.",
      `"עברתי" נרשם כשלוחצים "סיימתי עם העבודה" בתוך עבודה, בקובץ משלך בתיקייה המשותפת (Who reviewed what). הוא לא משנה ציון ולא נועל קבצים.`]],
    rvUpload: ["סיימתי והעלאה למודל", [
      `<b>"סיימתי"</b> → נפתח כפתור ההעלאה. אפשר ללחוץ גם בלי לעבור על אף עבודה. נשמר רק בדף הזה.`,
      `<b>"העלאה למודל"</b> עוד לא מחוברת בממשק החדש, ושום דבר לא עולה מכאן. בינתיים מחזירים לפי הפרוטוקול הידני, או באתר הנוכחי.`]],
    wkNotes: ["ההערות על העבודה", [
      "<b>+ ליד הערה</b> → עורכים את הטקסט ואת הנקודות שירדו בגללה, או מוחקים אותה (הנקודות חוזרות לסעיף).",
      `<b>"הערה משלי"</b> → לוחצים על המקום בדף, כותבים, ובוחרים סעיף ונקודות (0 = הערה בלי הורדה).`,
      "כשההורדות של ההערות בסעיף מצטברות ליותר מהנקודות שלו, הסעיף נשאר על 0, עד שהן שוב פחות מהנקודות שלו.",
      `<b>"שמור"</b> שומר מיד במערכת, כמו "ערוך ציון" באתר הנוכחי: הציון, ההערות וה-PDF המסומן שהסטודנט יקבל מתעדכנים, והציון נרשם כמאושר בשמך (Grades by &lt;שם&gt;.csv).`,
      "אם העבודה השתנתה מאז שהתחלת לשנות אותה (נבדקה מחדש, או נשמרה במחשב אחר), שום דבר לא נשמר: הדף אומר את זה וטוען את העבודה כמו שהיא עכשיו.",
      `<b>"נשמר חלקית"</b>: חלק מהמקומות נכתבו (למשל ההערות) והציון עוד לא. <b>"שמור שוב"</b> שולח שוב את אותו ניקוד ומשלים, בלי להוסיף הערה פעמיים.`]],
    wkGrade: ["הציון", [
      "הציון הוא סכום הסעיפים לפי המחוון, כמו שהמערכת שמרה אותו. בזמן שעורכים הערה רואים מה יהיה הציון אחרי השמירה.",
      `<b>"סיימתי עם העבודה"</b> → מסמן "עברתי" ועובר לעבודה הבאה ברשימה (לפי הסינון). הוא לא משנה ציון. משוב שנכתב ולא נשמר נשמר קודם.`,
      "מתחת לדפים: היסטוריית הציון, כל בדיקה ועריכה של העבודה, מי ומתי."]],
  };
  const lgOpen = (k) => S.logicAll || !!S.logicOpen[k];
  const lgBtn = (k) => `<button type="button" class="lg-btn" data-logic="${k}" aria-expanded="${lgOpen(k)}">${ICON.q}מה קורה כאן</button>`;
  const lgBox = (k, loose = false) => !lgOpen(k) ? "" : `<div class="lg-box ${loose ? "loose" : ""}">
      <h4>${ICON.q}${LG[k][0]}: מה קורה כאן</h4><ul>${LG[k][1].map((t) => `<li>${t}</li>`).join("")}</ul></div>`;

  // ---------- state ----------
  const S = {
    state: null, me: null, error: null, loading: true,
    courseId: null, assignmentId: null,
    work: null, reviewed: null, settings: null,  // the review (S.work: one work, S.reviewed: "עברתי"); course settings next
    rv: {}, pages: {}, logs: {}, fb: {}, histOpen: false,  // per assignment / work: the table's filters, pages, history, feedback
    retry: {},  // per work: a save that was written only partly (409), {body, before, why}, to save again
    newApi: null, oldSaid: false,  // the system here has /api/new/ (and so knows `deduct` and notes of my own): true / false / not known yet
    logicAll: false, logicOpen: {},
    naming: false, nameDraft: "", nameBusy: false, nameError: "", nameErrorNet: false,
  };
  let lastSig = null, lastVersion = null, touchedAt = 0;

  const courses = () => (S.state ? NM.coursesOf(S.state) : []);
  const course = (id = S.courseId) => courses().find((c) => c.id === id) || courses()[0] || null;
  const courseAsgs = (cid = S.courseId) => (course(cid) || { assignments: [] }).assignments;
  const asg = (id) => (S.state ? S.state.assignments.find((a) => a.id === id) : null);
  const pulledOf = NM.pulledOf;  // has works in its folder
  // the assignment a course is "at" (NM.currentOf: the first pulled one not finished yet, else the last pulled, else the first slot)
  const currentOf = (cid) => NM.currentOf(courseAsgs(cid));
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
        const real = pulledOf(c.assignments), A = currentOf(c.id), done = real.filter(NM.finished).length;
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

  function toast(msg, icon = ICON.check) {
    const el = document.createElement("div");
    el.className = "toast";
    el.innerHTML = `${icon}<span>${esc(msg)}</span>`;
    $("#toasts").append(el);
    setTimeout(() => el.remove(), 3600);
  }

  // ---------- שלב 4: הסקירה, כל העבודות של ההגשה ----------
  // why the grading asked for a person (website/app.js REVIEW_KIND, the titles)
  const REVIEW_KIND = {
    missing_question: "חסר תרגיל או סעיף", missing_page: "חסר עמוד", other_assignment: "הגשה של מטלה אחרת",
    unreadable_file: "עמוד שאי אפשר לקרוא", unreadable: "כתב יד לא קריא", missing: "חסרים עמודים או שאלות",
    uncertain: "ניקוד לא ודאי", format: "לא לפי כללי ההגשה", failed: "הבדיקה האוטומטית נכשלה", other: "מקרה מיוחד אחר",
  };
  const kindTitle = (s) => REVIEW_KIND[s.reviewKind] || REVIEW_KIND.other;
  // the prototype's chips; "נערכו" (not "שיניתי"): an approved work may be someone else's save
  const RV_FILTERS = { all: "הכל", todo: "עוד לא עברתי", seen: "עברתי", person: "המערכת התלבטה", edited: "נערכו", sel: "סימנתי" };
  const rvOf = (A) => (S.rv[A.id] ||= { filter: "all", q: "", show: 30, sel: {}, finished: false });
  const selSet = (V) => new Set(Object.keys(V.sel).filter((k) => V.sel[k]));
  const seenSet = (A) => (S.reviewed && S.reviewed.aid === A.id ? S.reviewed.mine : new Set());
  const visibleWorks = (A) => {
    const V = rvOf(A);
    return NM.filterWorks(NM.reviewable(A), { filter: V.filter, query: V.q, seen: seenSet(A), sel: selSet(V) });
  };
  const maxOf = (A) => Number(A.maxGrade) || 100;
  const num = (x) => (x == null || x === "" || !Number.isFinite(Number(x)) ? "—" : String(Number(x)));
  // a person saved the work. Not "שינית": who saved it is recorded as this computer's user ("PC (DESKTOP-…)", moodle/lock.me),
  // not as the team name, so the page can't tell my save from a teammate's; the title says who
  const editedTitle = (s) => (s.reviewedBy ? `נשמרה בידי ${s.reviewedBy}` : "נשמרה בידי אדם");
  const workKey = (aid, id) => `${aid}:${id}`;

  // "עברתי" of this assignment: GET api/new/reviewed, once per assignment (and again after "סיימתי עם העבודה")
  function loadReviewed(A) {
    if (S.reviewed && S.reviewed.aid === A.id) return;
    const aid = A.id;
    S.reviewed = { aid, mine: new Set(), loading: true, error: "" };
    NA.reviewed({ course: A.courseFolder, assignment: A.folder }).then(
      (r) => { S.newApi = true; if (S.reviewed && S.reviewed.aid === aid) S.reviewed = { aid, mine: new Set(r.mine || []), loading: false, error: "" }; },
      (e) => {
        // a system without /api/new/ is main's, which saves the points of a note but not its `deduct`: no points here
        if (e.status === 404) {
          S.newApi = false;
          if (!S.oldSaid) { S.oldSaid = true; toast("צריך עדכון של המערכת במחשב הזה כדי לשנות נקודות של הערה. בינתיים אפשר לשנות כאן את הטקסט של הערה או למחוק אותה.", ICON.warn); }
        }
        if (S.reviewed && S.reviewed.aid === aid) S.reviewed = { aid, mine: new Set(), loading: false, error: NA.describeError(e) };
      },
    ).then(() => { if (route() === "review") render(); });
  }

  // notes' points (a deduct, a note of my own) only where the system knows them (see loadReviewed)
  const canPoints = () => S.newApi === true;

  function reviewView() {
    const A = cur();
    if (!A) return coursesView();
    loadReviewed(A);
    if (S.work && S.work.aid === A.id && (A.subs || []).some((s) => s.id === S.work.id)) return workView();
    const W = NM.reviewable(A), n = NM.countsOf(A);
    if (!W.length) return `<div class="page-head"><div><h1>סקירה והעלאה למודל</h1><p>${esc(A.title)}</p></div></div>
      <section class="panel"><div class="empty"><strong>עוד אין עבודות בדוקות בהגשה הזו</strong>אחרי הבדיקה, כל העבודות יופיעו כאן עם ממוצע וחציון, ותוכלו לעבור עליהן ולתקן.
        <div style="margin-top:14px;display:flex;gap:10px;justify-content:center"><a class="btn secondary" href="#home">ללוח הבקרה</a></div></div></section>`;
    loadReviewed(A);
    const V = rvOf(A), seen = seenSet(A), sel = selSet(V), R = S.reviewed, g = NM.gradesOf(A), max = maxOf(A);
    const counts = Object.fromEntries(NM.FILTERS.map((k) => [k, NM.filterWorks(W, { filter: k, query: "", seen, sel }).length]));
    const list = visibleWorks(A), shown = list.slice(0, V.show), seenN = W.filter((s) => seen.has(s.id)).length;
    const allSel = shown.length > 0 && shown.every((s) => V.sel[s.id]);
    const rubric = A.rubric || [];
    return `<header class="rv-top"><div><h1>סקירה והעלאה למודל</h1><p>${esc(A.title)}: ${W.length === 1 ? "העבודה הבדוקה" : `כל ${W.length} העבודות הבדוקות`}. עוברים, מתקנים ומוסיפים הערות.</p></div><span style="margin-inline-start:auto">${lgBtn("rvStats")}</span></header>
      ${n.graded && n.returned >= n.graded ? `<div class="done-banner">${ICON.check}<div><b>כל העבודות הבדוקות הוחזרו למודל.</b>שינוי בעבודה מכאן מעדכן את הציון ואת ה-PDF במערכת, והוא יעלה למודל בהחזרה הבאה.</div></div>` : ""}
      <div class="rv-stats">
        <div class="stat"><span class="stat-l">ממוצע</span><span class="stat-v num">${NM.mean(g) ?? "—"}</span><span class="stat-s">מתוך ${max}</span></div>
        <div class="stat"><span class="stat-l">חציון</span><span class="stat-v num">${NM.median(g) ?? "—"}</span><span class="stat-s">מתוך ${max}</span></div>
        <div class="rv-progress"><div class="rv-progress-top"><b>${R.loading ? "טוען מה שעברת עליו…" : `עברת על ${seenN} מתוך ${W.length}`}</b><small>${counts.person} שהמערכת התלבטה בהן · ${counts.edited} שנערכו</small></div>
          <div class="rv-meter"><i style="width:${W.length ? (100 * seenN) / W.length : 0}%"></i></div></div>
      </div>
      ${lgBox("rvStats", true)}
      ${R.error ? `<div class="banner warn" role="alert">${ICON.warn}<div><b>לא נטען על מה עברת.</b> ${esc(R.error)}. הסינונים "עברתי" ו"עוד לא עברתי" ריקים עד שזה נטען.</div><button class="btn secondary small" data-act="reviewed-retry">לנסות שוב</button></div>` : ""}
      <section class="panel">
        <div class="rv-tools">
          <label class="search">${ICON.search}<input id="rv-q" type="search" placeholder="מספר עבודה" value="${esc(V.q)}" inputmode="numeric" aria-label="חיפוש לפי מספר עבודה"></label>
          <div class="chips">${NM.FILTERS.map((k) => `<button type="button" class="chip" data-filter="${k}" aria-pressed="${V.filter === k}">${k === "person" ? "⚑ " : ""}${RV_FILTERS[k]}<span class="c">${counts[k]}</span></button>`).join("")}</div>
          <span class="end">${lgBtn("rvTable")}
            ${V.finished ? `<span class="tag ok">סיימת · <button type="button" class="link" data-act="unfinish" style="background:none;border:0;padding:0">ביטול</button></span>`
              : `<button class="btn secondary" data-act="finish">${ICON.check}סיימתי</button>`}
            <button class="btn primary" data-act="upload-open" ${V.finished ? "" : `disabled title="קודם לוחצים 'סיימתי'"`}>${ICON.upload}העלאה למודל</button>
            ${lgBtn("rvUpload")}</span>
        </div>
        ${lgBox("rvTable")}${lgBox("rvUpload")}
        ${sel.size ? `<div class="sel-bar">נבחרו <b>${sel.size}</b> עבודות להעלאה חלקית · <button type="button" class="link" data-act="sel-clear">ניקוי הבחירה</button></div>` : ""}
        <div class="table-wrap"><table class="rv-table"><thead><tr>
          <th class="cb"><input type="checkbox" data-sel-all ${allSel ? "checked" : ""} aria-label="סמן את כל העבודות שמוצגות"></th>
          <th>עבודה</th><th>ציון</th><th>סעיפים שירדו בהם נקודות</th><th>הערות</th><th>צריך אדם</th><th>מצב</th></tr></thead><tbody>
          ${shown.map((s) => {
            const lost = rubric.filter((q, i) => s.q && Number(s.q[i]) < Number(q.points)).map((q) => q.label);
            const low = s.score != null && Number(s.score) < 0.6 * max;
            return `<tr class="clickable ${V.sel[s.id] ? "sel" : ""}" data-open="${esc(s.id)}" tabindex="0" role="button" aria-label="פתיחת עבודה ${esc(s.id)}">
              <td class="cb"><input type="checkbox" data-sel="${esc(s.id)}" ${V.sel[s.id] ? "checked" : ""} aria-label="סמן את עבודה ${esc(s.id)}"></td>
              <td class="wn">${esc(s.id)}</td>
              <td class="gr ${low ? "low" : ""} num">${s.score != null ? `${esc(s.score)}<small>/${max}</small>` : `<span class="muted">—</span>`}</td>
              <td><div class="lost-qs">${lost.map((x) => `<span>${esc(x)}</span>`).join("") || `<span class="muted" style="background:none;color:var(--ink-3)">—</span>`}</div></td>
              <td class="num">${(s.marks || []).length}</td>
              <td>${NM.needsPerson(s) ? `<span class="flag-i" title="${esc(s.failed || s.review || "")}">${ICON.flag}${esc(kindTitle(s))}</span>`
                : NM.flagged(s) ? `<span class="kind-was" title="${esc(s.failed || s.review || "")}">סומנה: ${esc(kindTitle(s))}</span>` : ""}</td>
              <td>${seen.has(s.id) ? `<span class="st seen">${ICON.check}עברתי</span>` : `<span class="st todo">עוד לא</span>`}${s.status === "returned" ? ` <span class="st up" title="ה-PDF המסומן עלה למודל">${ICON.upload}עלתה</span>` : ""}${s.approved ? ` <span class="edited" title="${esc(editedTitle(s))}">· נערכה</span>` : ""}${S.retry[workKey(A.id, s.id)] ? ` <span class="tag warn" title="הציון עוד לא נשמר: בעבודה לוחצים &quot;שמור שוב&quot;">נשמרה חלקית</span>` : ""}</td></tr>`;
          }).join("") || `<tr><td colspan="7"><div class="empty slim">אין עבודות שמתאימות לסינון.</div></td></tr>`}
        </tbody></table></div>
        ${list.length > shown.length ? `<div class="more-rows"><button class="btn secondary small" data-act="more">הצג עוד ${Math.min(30, list.length - shown.length)} (מוצגות ${shown.length} מתוך ${list.length})</button></div>` : ""}
      </section>`;
  }

  // ---------- עבודה אחת: הדפים עם הסימונים, ההערות ליד כל דף, והציון בצד ----------
  // S.work: {aid, id, ids (the filtered list it was opened from), edit, placing, sel, busy, error, notice, base}
  // edit: the note being edited, {key: "m<i>", i, text, deduct} or a note of my own {key: "new", add: {page, x0..y1}, text, qi, deduct}
  // base: NM.subSig of the work when a change began. A save goes out only while the work is still that work.
  const FRESH = () => ({ edit: null, placing: false, sel: null, busy: false, error: "", notice: "", base: null });
  const curSub = () => { const A = S.work && asg(S.work.aid); return (A && (A.subs || []).find((s) => s.id === S.work.id)) || null; };
  const fbOf = (A, s) => S.fb[workKey(A.id, s.id)] ?? (s.feedback ?? "");
  const boxStyle = (b) => `left:${b.x0 / 10}%;top:${b.y0 / 10}%;width:${(b.x1 - b.x0) / 10}%;height:${(b.y1 - b.y0) / 10}%`;  // website/app.js
  const pagesFrom = (r) => ({ n: r.pages || 0, sizes: r.sizes || [], v: r.v || "" });  // website/app.js
  const pagesQ = (A, id) => ({ course: A.courseFolder, assignment: A.folder, number: id });

  function openWork(A, id) {
    const v = visibleWorks(A).map((s) => s.id);
    S.work = { aid: A.id, id, ids: v.includes(id) ? v : NM.reviewable(A).map((s) => s.id), ...FRESH() };
    render();
    warmAround(A, S.work.ids, S.work.ids.indexOf(id));
  }
  // a change is open (an edit, a note being placed): leaving the work would drop it
  const workBusy = () => S.work && (S.work.edit || S.work.placing || S.work.busy);

  // the pages of a work (GET api/pages), once per work: null while it loads
  function pagesFor(A, id) {
    const key = workKey(A.id, id), known = S.pages[key];
    if (known !== undefined) return known;
    S.pages[key] = null;
    NA.pages(pagesQ(A, id)).then(
      (r) => { S.pages[key] = pagesFrom(r); },
      (e) => { S.pages[key] = { n: 0, sizes: [], v: "", error: NA.describeError(e) }; },
    ).then(() => { if (S.work && workKey(S.work.aid, S.work.id) === key) render(); });
    return null;
  }
  // the next works' pages load in the background, one by one, so moving on doesn't wait (website/app.js warmAround)
  const WARM_AHEAD = 3, WARM_BEHIND = 1, WARM_KEEP = 10, WARM_WAIT_MS = 700;
  const warmed = new Map();
  let warmRun = 0;
  function warmAround(A, list, at) {
    const mine = ++warmRun;
    const targets = [...list.slice(at + 1, at + 1 + WARM_AHEAD), ...list.slice(Math.max(0, at - WARM_BEHIND), at).reverse()];
    const live = () => mine === warmRun && S.work && S.work.aid === A.id && !S.error;
    (async () => {
      await new Promise((res) => setTimeout(res, WARM_WAIT_MS));
      for (const id of targets) {
        if (!live()) return;
        const key = workKey(A.id, id);
        if (S.pages[key] === undefined) {
          S.pages[key] = null;
          try { S.pages[key] = pagesFrom(await NA.pages({ ...pagesQ(A, id), ahead: true })); } catch { delete S.pages[key]; continue; }
          if (S.work && workKey(S.work.aid, S.work.id) === key) render();
        }
        const pg = S.pages[key];
        if (!pg || !pg.v) continue;
        const imgs = warmed.get(key) || [];
        warmed.delete(key); warmed.set(key, imgs);
        while (warmed.size > WARM_KEEP) warmed.delete(warmed.keys().next().value);
        for (let p = imgs.length + 1; p <= pg.n; p++) {
          if (!live()) return;
          await new Promise((res) => { const im = new Image(); im.onload = im.onerror = res; im.src = NA.pageUrl({ ...pagesQ(A, id), page: p, v: pg.v }); imgs.push(im); });
        }
      }
    })();
  }

  // the history of the grade (GET api/grade-log): every grading and edit, who and when (website/app.js histLine)
  function gradeLogOf(A, id) {
    const key = workKey(A.id, id), known = S.logs[key];
    if (known !== undefined) return known;
    S.logs[key] = null;
    NA.gradeLog(pagesQ(A, id)).then(
      (r) => { S.logs[key] = r.history && r.history.length ? r.history : (r.entries || []); },
      (e) => { S.logs[key] = { error: NA.describeError(e) }; },
    ).then(() => { if (S.work && workKey(S.work.aid, S.work.id) === key) render(); });
    return null;
  }
  const KIND_TEXT = { edit: "עריכה", review: "אישור מהבדיקה הידנית", first: "ציון ראשון" };
  function histLine(e) {
    const who = `${esc(e.by || "")} · ${esc(when(e.at))}`;
    if (e.action === "grade_set") return `<div class="rv-hist-top"><b class="num">${esc(e.grade)}</b><span>בדיקה אוטומטית · ${who}</span></div>`;
    if (e.action === "grade_failed") return `<div class="rv-hist-top"><b class="num">—</b><span>הבדיקה נכשלה · ${who}</span></div>
        <p class="rv-hist-err">${esc(e.error || "")}</p>`;
    if (e.action === "grade_replayed") return `<div class="rv-hist-top"><b class="num">${esc(e.grade)}</b><span>שוחזר מהיומן · ${who}</span></div>`;
    return `<div class="rv-hist-top"><b class="num">${e.from == null ? "—" : esc(e.from)} ← ${esc(e.to)}</b>
          <span>${esc(KIND_TEXT[e.kind] || "")} · ${who}</span></div>
        ${e.reason ? `<p>${esc(e.reason)}</p>` : ""}
        ${e.action === "grade_edit_failed" ? `<p class="rv-hist-err">לא הגיע לכל המקומות: ${esc(e.error || "")}</p>` : ""}`;
  }
  function historyHTML(A, s) {
    const log = gradeLogOf(A, s.id);
    if (log === null) return `<div class="wk-hist"><p class="muted">${ICON.spin}טוען את היסטוריית הציון…</p></div>`;
    if (!Array.isArray(log)) return `<div class="wk-hist"><p class="muted">היסטוריית הציון לא נטענה: ${esc(log.error)}</p></div>`;
    const list = log.filter((e) => e.action !== "grade_edit_intent");
    if (!list.length) return `<div class="wk-hist"><p class="muted">אין עדיין היסטוריה לציון של העבודה הזו.</p></div>`;
    return `<div class="wk-hist"><details class="rv-hist" ${S.histOpen ? "open" : ""}><summary>היסטוריית הציון (${list.length})</summary><ol>${list.slice().reverse().map((e) => `
      <li class="${["grade_edit_failed", "grade_failed"].includes(e.action) ? "failed" : ""}">${histLine(e)}</li>`).join("")}</ol></details></div>`;
  }

  // the notes of a work, numbered by page and then from the top: the work's marks ("m<i>") and a note being placed ("new")
  function notesOf(A, s) {
    const out = (s.marks || []).map((m, i) => ({ key: `m${i}`, i, m, page: Number(m.page), mine: false }));
    const e = S.work.edit, q = e && e.add && (A.rubric || [])[e.qi];
    if (e && e.add) out.push({ key: "new", m: { ...e.add, text: e.text, deduct: e.deduct, part: q ? q.label : "" }, page: e.add.page, mine: true });
    out.sort((a, b) => (a.page || 0) - (b.page || 0) || (Number(a.m.y0) || 0) - (Number(b.m.y0) || 0));
    out.forEach((x, k) => { x.n = k + 1; });
    return out;
  }
  // the change of the open edit as a draft for NM.reviewBody (and the feedback written so far)
  function draftOf(A, s, e) {
    const rubric = A.rubric || [];
    const base = e.add ? { edits: {}, adds: [{ ...e.add, text: e.text, part: rubric[e.qi] ? rubric[e.qi].label : "", deduct: e.deduct }] }
      : { edits: { [e.i]: e.remove ? { remove: true } : { text: e.text, deduct: e.deduct } }, adds: [] };
    return { ...base, feedback: fbOf(A, s) };
  }
  // the question a note is on, and its points: an edit of a note on no question changes its text only
  const questionOfEdit = (A, s, e) => (e.add ? e.qi : NM.questionOf(A, ((s.marks || [])[e.i] || {}).part));

  function noteEditHTML(A, s, x) {
    const e = S.work.edit, rubric = A.rubric || [], busy = S.work.busy, qi = questionOfEdit(A, s, e), q = rubric[qi];
    let after = "";
    if (q) {
      const pts = NM.pointsAfterEdits(A, s, NM.draftEdits(s, draftOf(A, s, e))), was = Number((s.q || [])[qi]) || 0;
      const grade = NM.gradeFor(A, pts);
      after = pts[qi] !== was || (s.score != null && grade !== Number(s.score))
        ? `אחרי השמירה: ${esc(q.label)} <b class="num">${num(was)} ← ${num(pts[qi])}</b> מתוך ${num(q.points)} · הציון <b class="num">${num(s.score)} ← ${grade}</b>`
        : "הציון לא משתנה.";
    }
    return `<div class="note-edit">
      <label for="ne-text">טקסט ההערה (כך יופיע על העבודה)</label>
      <textarea id="ne-text" rows="3" placeholder="מה הסטודנט צריך לדעת" ${busy ? "disabled" : ""}>${esc(e.text)}</textarea>
      ${e.add ? `<label for="ne-q">סעיף</label><select id="ne-q" ${busy ? "disabled" : ""}>${qi < 0 ? `<option value="-1" selected>בחרו סעיף</option>` : ""}${rubric.map((r, i) => `<option value="${i}" ${i === qi ? "selected" : ""}>${esc(r.label)}</option>`).join("")}</select>` : ""}
      <label>נקודות שירדו בגלל ההערה</label>
      ${q && !canPoints() ? `<p class="ne-after"><b class="num">${num(e.deduct)}</b> מתוך ${num(q.points)}. נקודות של הערה משנים אחרי עדכון של המערכת במחשב הזה; כאן אפשר לשנות את הטקסט או למחוק את ההערה.</p>`
        : q ? `<div class="pts-row"><span class="stepper"><button type="button" id="ne-minus" data-act="pts" data-d="-0.5" aria-label="פחות" ${busy || e.deduct <= 0 ? "disabled" : ""}>−</button><span id="ne-pts" class="num">${num(e.deduct)}</span><button type="button" id="ne-plus" data-act="pts" data-d="0.5" aria-label="יותר" ${busy || e.deduct >= Number(q.points) ? "disabled" : ""}>+</button></span>
        <small>מתוך ${num(q.points)} בסעיף. 0 = הערה בלי הורדה</small></div>`
        : e.add ? `<p class="ne-after">קודם בוחרים סעיף, ואז נקודות.</p>`
        : `<p class="ne-after">הסעיף של ההערה (${esc(x.m.part || "—")}) לא נמצא במחוון, ולכן כאן משנים רק את הטקסט.</p>`}
      ${after ? `<p class="ne-after">${after}</p>` : ""}
      <div class="row"><button class="btn primary small" data-act="note-save" ${busy ? "disabled" : ""}>${busy ? ICON.spin : ICON.check}${busy ? "שומר…" : "שמור"}</button>
        <button class="btn ghost small" data-act="note-cancel" ${busy ? "disabled" : ""}>ביטול</button>
        ${e.add ? "" : `<button class="btn ghost small del" data-act="note-del" ${busy ? "disabled" : ""}>${ICON.trash}מחק הערה</button>`}</div>
    </div>`;
  }

  function workView() {
    const W = S.work, A = asg(W.aid), s = curSub(), rubric = A.rubric || [], max = maxOf(A);
    const at = W.ids.indexOf(s.id), prev = W.ids[at - 1], next = at >= 0 ? W.ids[at + 1] : undefined;
    const seen = seenSet(A).has(s.id), q = s.q || [], notes = notesOf(A, s), pg = pagesFor(A, s.id);
    const R = S.retry[workKey(A.id, s.id)];  // written only partly: nothing else is changed until it is saved again
    const block = NM.saveBlock(A, s, q), canEdit = !block && !W.busy && !R;
    const fb = fbOf(A, s), fbDirty = fb !== (s.feedback ?? "");
    const qName = (part) => { const i = NM.questionOf(A, part); return i >= 0 ? rubric[i].label : (part || "בלי סעיף"); };
    const markHTML = (x) => `<div class="mk ${x.mine ? "mine" : ""} ${W.sel === x.key ? "sel" : ""}" data-mark="${x.key}" style="${boxStyle(x.m)}" title="${esc(x.m.text)}"><b>${x.n}</b></div>`;
    const noteCard = (x) => {
      const editing = W.edit && W.edit.key === x.key, ded = Number(x.m.deduct) || 0;
      return `<div class="note ${x.mine ? "mine" : ""} ${W.sel === x.key ? "sel" : ""}" data-note="${x.key}">
        <div class="note-top"><span class="note-n">${x.n}</span><span class="note-q">${esc(qName(x.m.part))}</span>${x.mine ? `<span class="note-who">שלך</span>` : ""}
          <span class="note-ded ${ded ? "" : "zero"}">${ded ? `−${num(ded)}` : "בלי הורדה"}</span>
          ${editing || !canEdit || W.edit ? "" : `<button type="button" class="plus" data-act="note-edit" data-key="${x.key}" title="שינוי ההערה: טקסט ונקודות" aria-label="שינוי הערה ${x.n}">${ICON.plus}</button>`}</div>
        ${editing ? noteEditHTML(A, s, x) : `<p>${esc(x.m.text) || `<span class="muted">(בלי טקסט)</span>`}</p>`}</div>`;
    };
    const imgOf = (p) => NA.pageUrl({ ...pagesQ(A, s.id), page: p, v: pg.v });
    const onPage = (p) => notes.filter((x) => x.page === p);
    const pagesHTML = pg === null ? `<div class="rv-page loading">${ICON.spin}טוען את העבודה…</div>`
      : pg.error ? `<div class="rv-page empty">העמודים לא נטענו: ${esc(pg.error)} <button class="btn secondary small" data-act="pages-retry">לנסות שוב</button></div>`
      : !pg.n ? `<div class="rv-page empty">אין בהגשה עמודים שאפשר להציג.</div>`
      : Array.from({ length: pg.n }, (_, k) => k + 1).map((p) => {
        const size = pg.sizes[p - 1];
        return `<div class="wk-page">
          <div class="paper real ${W.placing ? "placing" : ""}" data-paper="${p}">
            <img src="${esc(imgOf(p))}" alt="עבודה ${esc(s.id)}, עמוד ${p}" ${p === 1 ? 'fetchpriority="high"' : 'loading="lazy"'} draggable="false"${size ? ` style="aspect-ratio:${size[0]} / ${size[1]}"` : ""}>
            ${onPage(p).map(markHTML).join("")}
          </div>
          <div class="notes">${pg.n > 1 ? `<div class="page-no">עמוד ${p} מתוך ${pg.n}</div>` : ""}${onPage(p).map(noteCard).join("") || `<div class="notes-empty">אין הערות בעמוד ${p}</div>`}</div>
        </div>`;
      }).join("");
    // a mark on no page of the file (or a file that shows no pages): its note still shows, under the pages
    const stray = pg && !pg.error ? notes.filter((x) => !(x.page >= 1 && x.page <= pg.n)) : [];
    return `<div class="wk-head">
        <button type="button" class="wk-back" data-act="wk-back">${ICON.back}לכל העבודות</button>
        <h1>עבודה ${esc(s.id)}</h1>
        ${seen ? `<span class="st seen">${ICON.check}עברת עליה</span>` : `<span class="st todo">עוד לא עברת</span>`}
        ${s.approved ? `<span class="edited" title="${esc(editedTitle(s))}">נערכה</span>` : ""}
        ${s.status === "returned" ? `<span class="st up">${ICON.upload}עלתה למודל</span>` : ""}
        <div class="rv-steps">${prev ? `<button type="button" class="rv-arrow" data-goto="${esc(prev)}" aria-label="העבודה הקודמת">${ICON.chev}</button>` : `<span class="rv-arrow"></span>`}
          <span class="muted" style="font-size:13px">${at >= 0 ? `${at + 1} מתוך ${W.ids.length}` : ""}</span>
          ${next ? `<button type="button" class="rv-arrow next" data-goto="${esc(next)}" aria-label="העבודה הבאה">${ICON.chev}</button>` : `<span class="rv-arrow"></span>`}</div>
      </div>
      ${R ? `<div class="banner warn wk-msg" role="alert">${ICON.warn}<div><b>נשמר חלקית: הציון עוד לא נשמר.</b> ${esc(R.why)}
        <div class="row" style="margin-top:8px"><button type="button" class="btn primary small" data-act="resave" ${W.busy ? "disabled" : ""}>${W.busy ? ICON.spin : ICON.check}שמור שוב</button>
        <span class="muted" style="font-size:13px">נשלח שוב אותו ניקוד, אותו משוב ואותן הערות. הערה שכבר נשמרה לא תתווסף פעמיים.</span></div></div></div>` : ""}
      ${W.error ? `<div class="banner warn wk-msg" role="alert">${ICON.warn}<div>${esc(W.error)}</div><button type="button" class="icon-act" data-act="msg-close" aria-label="סגירת ההודעה">${ICON.close}</button></div>` : ""}
      ${W.notice ? `<div class="banner wk-msg" role="status">${ICON.warn}<div>${esc(W.notice)}</div><button type="button" class="icon-act" data-act="msg-close" aria-label="סגירת ההודעה">${ICON.close}</button></div>` : ""}
      ${block ? `<div class="banner warn wk-msg">${ICON.warn}<div><b>את העבודה הזו לא משנים מכאן.</b> ${esc(block)} <a href="../">לאתר הנוכחי</a></div></div>` : ""}
      ${NM.needsPerson(s) ? `<div class="rv-issue ${s.reviewKind === "failed" ? "k-failed" : ""}" style="margin-bottom:10px"><span class="rv-kind ${s.reviewKind === "failed" ? "k-failed" : ""}">⚑ ${esc(kindTitle(s))}</span>${s.failed || s.review ? `<p>${esc(s.failed || s.review)}</p>` : ""}</div>`
        : NM.flagged(s) ? `<p class="hint kind-was" style="margin:0 0 10px">סומנה: ${esc(kindTitle(s))}${s.failed || s.review ? ` · ${esc(s.failed || s.review)}` : ""}</p>` : ""}
      ${rubric.length ? `<div class="rv-map" style="margin-bottom:10px"><span class="rv-map-t">סעיפים</span>${rubric.map((r, i) => {
        const c = notes.filter((x) => NM.questionOf(A, x.m.part) === i).length, lost = q[i] != null && Number(q[i]) < Number(r.points);
        return `<span class="qm ${lost ? "lost" : "full"}"><b>${esc(r.label)}</b><span class="num">${num(q[i])}/${num(r.points)}</span>${c ? `<em>${c}</em>` : ""}</span>`;
      }).join("")}</div>` : ""}
      <div class="wk-cols">
        <section class="rv-col wk-main">
          <div class="rv-col-head"><div class="rv-col-t"><small>העבודה</small><h2>${pg && pg.n ? `${plural(pg.n, "עמוד אחד", "עמודים")} · ` : ""}${plural(notes.length, "הערה אחת", "הערות")}</h2></div>
            <span style="margin-inline-start:auto;display:flex;gap:8px;align-items:center;flex-wrap:wrap">${lgBtn("wkNotes")}
            ${canPoints() ? `<button type="button" class="btn secondary small add-mine" data-act="place" aria-pressed="${W.placing}" ${canEdit && !W.edit && pg && pg.n ? "" : "disabled"}>${ICON.plus}${W.placing ? "לחצו על המקום בדף…" : "הערה משלי"}</button>` : ""}</span></div>
          ${lgBox("wkNotes")}
          <div class="wk-pages">${pagesHTML}
            ${stray.length ? `<div class="wk-page"><div class="notes-empty">${plural(stray.length, "הערה אחת שאין לה מקום", "הערות שאין להן מקום")} בעמודים שמוצגים</div><div class="notes">${stray.map(noteCard).join("")}</div></div>` : ""}
            ${historyHTML(A, s)}</div>
        </section>
        <aside class="rv-col wk-side">
          <div class="rv-col-head"><div class="rv-col-t"><small>ציון</small><h2>הציון של העבודה</h2></div><span style="margin-inline-start:auto">${lgBtn("wkGrade")}</span></div>
          ${lgBox("wkGrade")}
          <div class="rv-pane">
            <div class="wk-grade"><span class="big num">${num(s.score)}</span><span class="of">/ ${max}</span></div>
            ${rubric.length ? `<ul class="q-rows real">${rubric.map((r, i) => {
              const v = Number(q[i]), has = q[i] != null && Number.isFinite(v), lost = has && v < Number(r.points);
              return `<li class="${lost ? "lost" : ""}"><b>${esc(r.label)}</b><span class="track"><i style="width:${has && r.points ? Math.max(0, Math.min(100, (100 * v) / r.points)) : 0}%"></i></span><span class="num">${num(q[i])} / ${num(r.points)}</span></li>`;
            }).join("")}</ul>` : ""}
            ${s.approved ? `<p class="hint" style="margin:0">${esc(editedTitle(s))}.</p>` : ""}
            <div class="wk-fb"><label for="wk-fb">משוב כללי לסטודנט (בעמוד הראשון של ה-PDF)</label><textarea id="wk-fb" rows="3" ${block || W.busy ? "disabled" : ""}>${esc(fb)}</textarea>
              ${fbDirty ? `<div class="fb-dirty"><span>המשוב השתנה ועוד לא נשמר.</span><button type="button" class="btn secondary small" data-act="fb-save" ${canEdit && !W.edit ? "" : "disabled"}>שמור משוב</button><button type="button" class="link" data-act="fb-undo" style="background:none;border:0;padding:0">ביטול</button></div>` : ""}</div>
            <div class="wk-done">
              <button class="btn primary" data-act="wk-done" ${W.busy || W.edit || W.placing || R ? "disabled" : ""}>${W.busy ? ICON.spin : ICON.check}${seen ? "עברתי" : "סיימתי עם העבודה"}${next ? " · לבאה" : ""}</button>
              <p class="hint" style="margin:0">${R ? `קודם "שמור שוב": העבודה נשמרה רק בחלק מהמקומות.` : W.edit || W.placing ? "קודם שומרים או מבטלים את ההערה הפתוחה." : `"שמור" בהערה נשמר מיד במערכת. "סיימתי" רק רושם שעברת על העבודה${fbDirty ? ", ושומר קודם את המשוב" : ""}.`}</p>
            </div>
          </div>
        </aside>
      </div>`;
  }

  // ---------- שמירה (POST api/review) ----------
  let loadP = null, meGen = 0;  // the load in flight; meGen: a name saved here since a load began makes that load's `me` old
  const settle = async () => { while (loadP) await loadP; };
  // a load that begins after now: one already running may have read the folder before what this page just changed
  const loadFresh = async () => { await settle(); return load(); };
  // api/changes, in order: an answer older than one already taken (the calls overlapped) is dropped, as null
  let changesSeq = 0, changesTaken = 0;
  async function askChanges() {
    const seq = ++changesSeq, c = await NA.changes();
    if (seq < changesTaken) return null;
    changesTaken = seq;
    return c;
  }

  // The work right now, as the system has it: this page may show an older one (the state reloads every few seconds).
  // A change made on another work (regraded, saved somewhere else) is refused here, and the server refuses a mark that
  // moved since (`was`, website/app.js movedMarks). Returns true when saved.
  // the state as the system has it now: a round of the poll that began before this save first, then this save's own ask
  async function freshState() {
    await pollP;
    await settle();
    const c = await askChanges();
    if (!c || c.sig !== lastSig) { await loadFresh(); if (c) lastSig = c.sig; }
  }
  async function saveWork(d, okMsg) {
    const W = S.work, aid = W.aid, id = W.id, key = workKey(aid, id);
    W.busy = true; W.error = ""; W.notice = "";
    render();
    let body = null, s = null;
    try {
      await freshState();
      const A = asg(aid);
      s = A && (A.subs || []).find((x) => x.id === id);
      if (!s) { W.error = `עבודה ${id} כבר לא בתיקייה, ולכן שום דבר לא נשמר.`; W.edit = null; W.placing = false; W.base = null; return false; }
      if (W.base != null && NM.subSig(s) !== W.base) {
        W.error = "העבודה השתנתה מאז שהתחלת לשנות אותה (נבדקה מחדש, או נשמרה במחשב אחר), ולכן שום דבר לא נשמר: "
          + "ההערה שערכת אולי כבר לא אותה הערה. זו העבודה כמו שהיא עכשיו; אפשר לשנות שוב.";
        W.edit = null; W.placing = false; W.base = null;
        return false;
      }
      body = NM.reviewBody(A, s, d);
      const block = NM.saveBlock(A, s, body.points);
      if (block) { W.error = block; return false; }
      if (!canPoints() && body.marks.some((m) => m.add || m.deduct !== undefined)) {
        W.error = "צריך עדכון של המערכת במחשב הזה כדי לשנות נקודות של הערה, ולכן שום דבר לא נשמר.";
        return false;
      }
      const r = await NA.review(body);
      await saved(aid, id, body, r, okMsg, false);
      W.edit = null; W.placing = false; W.base = null;
      return true;
    } catch (e) {
      const why = NA.describeError(e), dot = /[.!?]$/.test(why) ? "" : ".";
      if (e.status === 0) { W.error = `לא נשמר: ${why}${dot} מה שכתבת נשאר כאן; שומרים שוב כשהמערכת עונה.`; return false; }
      if (e.status === 409 && body && s) {
        // grade_edit.EditIncomplete: the places before the failed one were written (the notes come before the grade).
        // What was sent is kept, to save again (NM.resendBody); nothing else changes on this work until then
        S.retry[key] = { body, before: s, why: `${why}${dot}` };
        if (S.fb[key] === body.feedback) delete S.fb[key];
        delete S.logs[key];
        W.edit = null; W.placing = false; W.base = null;
        await loadFresh();
        return false;
      }
      W.error = `עבודה ${id} לא נשמרה: ${why}${dot}`;
      delete S.logs[key];  // a failed edit is in the log too
      await loadFresh();
      const now = (asg(aid) && asg(aid).subs.find((x) => x.id === id)) || null;
      if (!now || W.base == null || NM.subSig(now) !== W.base) {
        W.edit = null; W.placing = false; W.base = null;
        W.error += " העבודה נטענה מחדש, כמו שהיא עכשיו.";
      } else W.error += " מה שכתבת נשאר פתוח.";
      return false;
    } finally {
      W.busy = false;
      render();
    }
  }

  // a save the system answered: the toasts, and the work's row from the answer (website/app.js saveReview)
  async function saved(aid, id, body, r, okMsg, again) {
    const A = asg(aid), key = workKey(aid, id);
    const short = again ? "" : NM.marksShort(body.marks.length, r);
    if (short === "old") toast("הציון נשמר, אבל המערכת במחשב הזה ישנה ולא שמרה את השינויים בהערות. היא מתעדכנת לבד תוך שעה.", ICON.warn);
    else if (short) toast(`הציון נשמר, אבל המערכת במחשב הזה שמרה רק ${r.marks_moved} מתוך ${body.marks.length} השינויים בהערות (אולי היא ישנה; היא מתעדכנת לבד תוך שעה). כדאי לפתוח את העבודה ולבדוק את ההערות.`, ICON.warn);
    // by submission: the grade that goes to Moodle is the course grade, not the rubric's
    const course = A && A.coursePolicy ? (r.course_grade ?? (r.sub ? r.sub.courseGrade : null)) : null;
    toast((r.from != null && String(r.from) !== String(r.grade) ? `עבודה ${id}: הציון שונה מ-${r.from} ל-${r.grade}.` : `עבודה ${id} נשמרה: ${r.grade}.`)
      + (course != null ? ` למודל עולה ${num(course)}.` : "")
      + (okMsg ? ` ${okMsg}` : "") + (r.not_updated && r.not_updated.length ? ` לא עודכן עכשיו: ${r.not_updated.join(", ")} (יתעדכן בפעם הבאה).` : ""));
    if (r.sub && A) A.subs = A.subs.map((x) => (x.id === id ? r.sub : x)); else await load();
    if (S.fb[key] === body.feedback) delete S.fb[key];
    delete S.logs[key];
    delete S.retry[key];
  }

  // "שמור שוב" after a partial save: what was sent, as NM.resendBody makes it from the work as it is now
  async function resave() {
    const W = S.work, key = W && workKey(W.aid, W.id), R = W && S.retry[key];
    if (!R || W.busy) return;
    const aid = W.aid, id = W.id;
    W.busy = true; W.error = ""; W.notice = "";
    render();
    try {
      await freshState();
      const A = asg(aid), now = A && (A.subs || []).find((x) => x.id === id), body = NM.resendBody(R.body, R.before, now);
      if (!body) {
        delete S.retry[key];
        W.error = `עבודה ${id} לא נשמרה שוב: היא השתנתה מאז השמירה החלקית (נבדקה מחדש, או נשמרה במחשב אחר), ולכן שום דבר לא נשלח. זו העבודה כמו שהיא עכשיו; כדאי לבדוק את הציון ואת ההערות שלה.`;
        return;
      }
      const r = await NA.review(body);
      await saved(aid, id, body, r, "נשמר הכול.", true);
    } catch (e) {
      const why = NA.describeError(e), dot = /[.!?]$/.test(why) ? "" : ".";
      if (e.status === 0) { W.error = `לא נשמר: ${why}${dot} לוחצים "שמור שוב" כשהמערכת עונה.`; return; }
      if (e.status === 409) { R.why = `${why}${dot}`; delete S.logs[key]; await loadFresh(); return; }  // still partly: again
      delete S.retry[key]; delete S.logs[key];
      W.error = `עבודה ${id} לא נשמרה: ${why}${dot} העבודה נטענה מחדש, כמו שהיא עכשיו.`;
      await loadFresh();
    } finally {
      W.busy = false;
      render();
    }
  }

  // "סיימתי עם העבודה": the feedback first (when it changed), then "עברתי" (POST api/new/reviewed), then the next work
  async function workDone() {
    const W = S.work, A = asg(W.aid), s = curSub();
    if (!A || !s || workBusy()) return;
    if (S.retry[workKey(A.id, s.id)]) { toast(`קודם "שמור שוב": העבודה נשמרה רק בחלק מהמקומות.`, ICON.warn); return; }
    const fb = S.fb[workKey(A.id, s.id)];
    if (fb !== undefined && fb !== (s.feedback ?? "")) {
      if (W.base == null) W.base = NM.subSig(s);
      if (!(await saveWork({ edits: {}, adds: [], feedback: fb }, "המשוב נשמר."))) return;
    }
    W.busy = true; render();
    try {
      const r = await NA.setReviewed({ course: A.courseFolder, assignment: A.folder, numbers: [s.id], seen: true });
      S.reviewed = { aid: A.id, mine: new Set(r.mine || []), loading: false, error: "" };
    } catch (e) {
      W.busy = false; W.error = `"עברתי" לא נרשם: ${NA.describeError(e)}`; render();
      return;
    }
    W.busy = false;
    const next = W.ids[W.ids.indexOf(s.id) + 1];
    if (S.work !== W) { render(); return; }
    if (next) { S.work = { ...W, id: next, ...FRESH() }; toast(`עבודה ${s.id} סומנה "עברתי".`); render(); warmAround(A, W.ids, W.ids.indexOf(next)); }
    else { S.work = null; toast(`עבודה ${s.id} סומנה "עברתי". זו הייתה העבודה האחרונה ברשימה.`); render(); }
  }

  // when a change begins: the work it was made on (see saveWork)
  const touchBase = () => { const s = curSub(); if (S.work && S.work.base == null && s) S.work.base = NM.subSig(s); };
  // the state reloaded while a change was open, and the work is another one now: what was open is closed, unsaved
  function syncWork() {
    const W = S.work;
    if (!W || W.busy || W.base == null) return;
    const s = curSub();
    if (s && NM.subSig(s) === W.base) return;
    const key = workKey(W.aid, W.id), fb = S.fb[key];
    if (W.edit || W.placing || fb !== undefined) {
      W.notice = "העבודה השתנתה במערכת בזמן ששינית אותה (נבדקה מחדש, או נשמרה במחשב אחר), ולכן מה שהיה פתוח נסגר בלי לשמור. זו העבודה כמו שהיא עכשיו."
        + (fb !== undefined ? ` המשוב שכתבת ולא נשמר: "${fb}"` : "");
    }
    delete S.fb[key];
    W.edit = null; W.placing = false; W.base = null;
  }
  // nothing open and no unsaved feedback: the next change begins from the work as it is then
  const releaseBase = () => {
    const W = S.work, A = W && asg(W.aid), s = curSub();
    if (W && !W.edit && !W.placing && !(A && s && fbOf(A, s) !== (s.feedback ?? ""))) W.base = null;
  };
  const OPEN_FIRST = "קודם שומרים או מבטלים את ההערה הפתוחה.";
  // what holds the page on this work: a note open or being placed, or feedback not saved ("" = nothing)
  const openFirst = () => {
    const W = S.work;
    if (!W) return "";
    if (W.edit || W.placing) return OPEN_FIRST;
    return S.fb[workKey(W.aid, W.id)] !== undefined ? "קודם שומרים או מבטלים את המשוב שכתבת." : "";
  };

  function openEdit(key) {
    const W = S.work, s = curSub(), i = Number(String(key).slice(1)), m = s && (s.marks || [])[i];
    if (!W || W.busy || W.edit || !m) return;
    touchBase();
    W.edit = { key, i, text: String(m.text ?? ""), deduct: Number(m.deduct) || 0 };
    W.sel = key; W.placing = false;
    render();
    $("#ne-text")?.focus();
  }
  // "הערה משלי": the click's place in thousandths of the page; the question of the nearest note on that page, if any
  function placeNote(paper, ev) {
    const W = S.work, A = asg(W.aid), s = curSub(), at = NM.pointAt(paper.getBoundingClientRect(), ev.clientX, ev.clientY);
    if (!s || !at || !canPoints()) return;
    const { x, y } = at, page = Number(paper.dataset.paper);
    const mid = (m) => (Number(m.y0) + Number(m.y1)) / 2;
    const near = (s.marks || []).filter((m) => Number(m.page) === page).sort((a, b) => Math.abs(mid(a) - y) - Math.abs(mid(b) - y))[0];
    W.edit = { key: "new", add: { page, ...NM.newBox(x, y) }, text: "", qi: near ? NM.questionOf(A, near.part) : -1, deduct: 0 };
    W.placing = false; W.sel = "new";
    render();
    $("#ne-text")?.focus();
  }
  function stepPoints(by) {
    const W = S.work, A = W && asg(W.aid), s = curSub(), e = W && W.edit;
    if (!e || W.busy || !s || !canPoints()) return;
    const q = (A.rubric || [])[questionOfEdit(A, s, e)];
    if (!q) return;
    e.deduct = NM.stepDeduct(e.deduct, by, q.points);
    render();
  }
  function saveNote() {
    const W = S.work, A = W && asg(W.aid), s = curSub(), e = W && W.edit;
    if (!e || W.busy || !s) return;
    if (!String(e.text || "").trim()) {
      toast(e.add ? "כתבו מה ההערה אומרת." : "הטקסט ריק. כדי להוריד את ההערה לוחצים \"מחק הערה\".", ICON.warn);
      $("#ne-text")?.focus();
      return;
    }
    if (e.add && !(A.rubric || [])[e.qi]) { toast("בחרו לאיזה סעיף ההערה שייכת.", ICON.warn); $("#ne-q")?.focus(); return; }
    const d = draftOf(A, s, e);
    if (!NM.isChanged(s, d)) { W.edit = null; W.sel = null; releaseBase(); render(); toast("לא השתנה כלום, ולכן אין מה לשמור."); return; }
    const m = e.add ? null : s.marks[e.i];
    saveWork(d, e.add ? "ההערה שלך נוספה לעבודה." : (Number(m.deduct) || 0) !== e.deduct
      ? `ההורדה שונתה מ-${num(Number(m.deduct) || 0)} ל-${num(e.deduct)}.` : "ההערה עודכנה.");
  }
  function deleteNote() {
    const W = S.work, A = W && asg(W.aid), s = curSub(), e = W && W.edit;
    if (!e || e.add || W.busy || !s) return;
    const ded = Number(s.marks[e.i].deduct) || 0;
    saveWork(draftOf(A, s, { ...e, remove: true }), `ההערה נמחקה${ded ? `, ו-${num(ded)} הנקודות חזרו לסעיף` : ""}.`);
  }
  function saveFeedback() {
    const W = S.work, A = W && asg(W.aid), s = curSub();
    if (!W || W.busy || W.edit || !s) return;
    touchBase();
    saveWork({ edits: {}, adds: [], feedback: fbOf(A, s) }, "המשוב נשמר.");
  }

  // ---------- ניווט ----------
  const VIEWS = {
    courses: coursesView, course: courseView, home: homeView,
    pull: stagePage(1, "משיכת הגשות", "ההגשות של מודל, ממוספרות ובלי שמות, בתיקיית הקורס."),
    rubric: stagePage(2, "יצירת מחוון", "המחוון שלפיו נבדקות כל העבודות של ההגשה."),
    grade: stagePage(3, "בדיקה וציון", "כל עבודה מקבלת ציון, הערה במקום של כל טעות ומשוב קצר."),
    review: reviewView,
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
      syncWork();
      const main = $("#main");
      const view = `${route()}|${S.assignmentId}|${S.work ? S.work.id : ""}`, y = window.scrollY;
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
  // one load at a time: a second call while one runs gets that one (settle() waits for it). Never throws.
  function load() {
    if (loadP) return loadP;
    const gen = meGen;
    loadP = (async () => {
      try {
        const next = await NA.state(NA.haveOf(S.state));
        S.state = NA.mergeState(S.state, next);
        if (gen === meGen) S.me = next.me || S.me;  // a name saved while this load ran stays (loadFresh brings it)
        S.error = null;
        changesFailed = 0;
        if (S.nameErrorNet) { S.nameError = ""; S.nameErrorNet = false; }  // "no connection" from a name save: there is one now
        pickDefaults();
      } catch (e) {
        S.error = e;
      } finally {
        loadP = null;
        S.loading = false;
        render();
      }
    })();
    return loadP;
  }
  // every 5 s while the page is visible: NA.changes() gives {sig, version}; a new sig reloads the state, a new version the page
  const editing = () => {
    const el = document.activeElement;
    return !!el && /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName) && Date.now() - touchedAt < FIELD_IDLE_MS;
  };
  // something typed and not saved, that reloading the page would lose (website/app.js dirtyDrafts): a name being typed,
  // a note being edited or placed, a save under way, feedback not saved
  const dirtyDrafts = () => !!(S.naming || S.nameBusy || (S.me && !S.me.set && S.nameDraft.trim())
    || (S.work && (S.work.edit || S.work.placing || S.work.busy)) || Object.keys(S.fb).length || Object.keys(S.retry).length);
  // one api/changes call at a time (website/app.js changesBusy): the interval, the page coming back into view and a save
  // (which waits for this one first) all ask. pollP: the round in flight
  let pollP = null, changesFailed = 0, reloading = false;
  function poll() {
    if (pollP || reloading || document.hidden || loadP || S.nameBusy || editing() || (S.work && S.work.busy)) return pollP;
    if (S.error || S.loading) { load(); return null; }
    pollP = pollRound().finally(() => { pollP = null; });
    return pollP;
  }
  async function pollRound() {
    try {
      const c = await askChanges();
      changesFailed = 0;
      if (!c) return;  // a newer answer was already taken
      // the system updated itself (dashboard/updater.py) and came back: the page too, never over what was not saved.
      // While a draft is open, lastVersion stays (the next round asks again once it is saved or dropped) and the state
      // still reloads below
      if (lastVersion !== null && c.version && c.version !== lastVersion) {
        if (!dirtyDrafts()) {
          reloading = true;
          toast("המערכת התעדכנה לגרסה חדשה. טוען מחדש…");
          setTimeout(() => location.reload(), 1500);
          return;
        }
      } else lastVersion = c.version || lastVersion;
      const changed = lastSig !== null && c.sig !== lastSig;
      lastSig = c.sig;
      if (changed) await load();
    } catch (e) {
      // one answer that did not come is not "no connection" (website/app.js tries again next round); two in a row are
      if (++changesFailed >= 2) { S.error = e; render(); }
    }
  }
  const touched = (e) => { if (e.target && /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)) touchedAt = Date.now(); };

  async function saveName(name) {
    S.nameDraft = name;
    if (!name.trim()) { S.nameError = "צריך לכתוב שם."; S.nameErrorNet = false; render(); return; }
    S.nameBusy = true; S.nameError = ""; S.nameErrorNet = false; render();
    try {
      S.me = await NA.setMe(name.trim());
      meGen++;
      S.naming = false;
      S.nameBusy = false;
      await loadFresh();  // a load a poll began before the save would bring the old name back
    } catch (e) {
      S.nameBusy = false;
      S.nameError = NA.describeError(e);
      S.nameErrorNet = e.status === 0;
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
    if (t.closest("#nav a")) {
      const why = openFirst();
      if (why) { e.preventDefault(); toast(why, ICON.warn); return; }
      S.work = null;
    }
    if (t.closest("#sidebar a, #sidebar [data-act]")) menu(false);

    // the review: choosing, filtering, opening a work
    const A = cur(), W = S.work;
    const selBox = t.closest("[data-sel]");
    if (selBox && A) { rvOf(A).sel[selBox.dataset.sel] = selBox.checked; render(); return; }
    if (t.closest("[data-sel-all]") && A) { const V = rvOf(A), on = t.checked; visibleWorks(A).slice(0, V.show).forEach((s) => { V.sel[s.id] = on; }); render(); return; }
    const fl = t.closest("[data-filter]");
    if (fl && A) { const V = rvOf(A); V.filter = fl.dataset.filter; V.show = 30; render(); return; }
    const row = t.closest("[data-open]");
    if (row && A) { openWork(A, row.dataset.open); return; }
    // one work: the arrows, the history, a note placed on the page, a mark
    const go = t.closest("[data-goto]");
    if (go && W) {
      if (W.busy) return;
      const why = openFirst();
      if (why) { toast(why, ICON.warn); return; }
      S.work = { ...W, id: go.dataset.goto, ...FRESH() };
      render();
      warmAround(asg(W.aid), W.ids, W.ids.indexOf(go.dataset.goto));
      return;
    }
    if (t.closest(".rv-hist summary")) { S.histOpen = !S.histOpen; return; }  // the details toggles by itself
    const paper = t.closest("[data-paper]");
    if (paper && W && W.placing && !W.busy) { placeNote(paper, e); return; }
    const mk = t.closest("[data-mark]");
    if (mk && W) { W.sel = mk.dataset.mark; render(); document.querySelector(`[data-note="${mk.dataset.mark}"]`)?.scrollIntoView({ block: "nearest", behavior: "smooth" }); return; }

    const btn = t.closest("[data-act]");
    if (!btn || btn.disabled) return;
    switch (btn.dataset.act) {
      case "reviewed-retry": S.reviewed = null; render(); return;
      case "more": if (A) { rvOf(A).show += 30; render(); } return;
      case "sel-clear": if (A) { rvOf(A).sel = {}; render(); } return;
      case "finish": if (A) { rvOf(A).finished = true; render(); toast("סיימת. עכשיו אפשר לפתוח את ההעלאה למודל."); } return;
      case "unfinish": if (A) { rvOf(A).finished = false; render(); } return;
      case "upload-open":
        toast("ההעלאה למודל עוד לא מחוברת בממשק החדש, ושום דבר לא עלה. בינתיים מחזירים לפי הפרוטוקול הידני, או באתר הנוכחי.", ICON.warn);
        return;
      case "wk-back":
        if (!W || W.busy) return;
        if (openFirst()) { toast(openFirst(), ICON.warn); return; }
        S.work = null; render();
        return;
      case "wk-done": workDone(); return;
      case "resave": resave(); return;
      case "msg-close": if (W) { W.error = ""; W.notice = ""; render(); } return;
      case "pages-retry": if (W) { delete S.pages[workKey(W.aid, W.id)]; render(); } return;
      case "place": if (W && !W.busy && !W.edit) { W.placing = !W.placing; if (W.placing) touchBase(); else releaseBase(); render(); } return;
      case "note-edit": openEdit(btn.dataset.key); return;
      case "pts": stepPoints(Number(btn.dataset.d)); return;
      case "note-save": saveNote(); return;
      case "note-cancel": if (W && !W.busy) { W.edit = null; W.sel = null; releaseBase(); render(); } return;
      case "note-del": deleteNote(); return;
      case "fb-save": saveFeedback(); return;
      case "fb-undo": if (W && !W.busy) { delete S.fb[workKey(W.aid, W.id)]; releaseBase(); render(); } return;
      default:
    }
  });
  document.addEventListener("change", (e) => {
    const t = e.target;
    if ((t.id === "course-select" || t.id === "assignment-select") && openFirst()) { toast(openFirst(), ICON.warn); renderPickers(); return; }
    if (t.id === "course-select") { S.courseId = t.value; S.assignmentId = (currentOf(t.value) || {}).id || null; S.work = null; render(); return; }
    if (t.id === "assignment-select") { S.assignmentId = t.value; S.work = null; render(); return; }
    if (t.id === "ne-q" && S.work && S.work.edit) {
      const e = S.work.edit, A = asg(S.work.aid), q = (A.rubric || [])[Number(t.value)];
      e.qi = q ? Number(t.value) : -1;
      if (q) e.deduct = Math.min(e.deduct, Number(q.points));
      render();
    }
  });
  document.addEventListener("pointerdown", touched);
  document.addEventListener("input", (e) => {
    touched(e);
    const t = e.target;
    if (t.id === "nm-name") S.nameDraft = t.value;
    if (t.id === "rv-q") { const A = cur(); if (A) { const V = rvOf(A); V.q = t.value; V.show = 30; render(); } }
    if (t.id === "ne-text" && S.work && S.work.edit) S.work.edit.text = t.value;
    if (t.id === "wk-fb" && S.work) {
      // the feedback is kept per work until it is saved; the bar "שמור משוב" shows once it differs
      const A = asg(S.work.aid), s = curSub();
      if (!A || !s) return;
      const key = workKey(A.id, s.id), was = fbOf(A, s) !== (s.feedback ?? "");
      if (t.value === (s.feedback ?? "")) delete S.fb[key]; else { touchBase(); S.fb[key] = t.value; }
      if ((fbOf(A, s) !== (s.feedback ?? "")) !== was) { releaseBase(); render(); }
    }
  });
  document.addEventListener("submit", (e) => {
    if (e.target.id !== "name-form") return;
    e.preventDefault();
    if (!S.nameBusy) saveName($("#nm-name").value);
  });
  document.addEventListener("keydown", (e) => {
    touched(e);
    // a row of the table opens from the keyboard too
    if ((e.key === "Enter" || e.key === " ") && e.target.matches && e.target.matches("tr[data-open]")) {
      e.preventDefault();
      const A = cur();
      if (A) openWork(A, e.target.dataset.open);
      return;
    }
    if (e.key === "Escape" && $("#sidebar").classList.contains("open")) menu(false);
    else if (e.key === "Escape" && S.work && S.work.placing) { S.work.placing = false; releaseBase(); render(); }
  });
  document.addEventListener("visibilitychange", poll);
  // back, forward or a typed address: refused like the menu while a note or feedback is open on this work
  let lastHash = location.hash;
  window.addEventListener("hashchange", () => {
    const why = openFirst();
    if (why) { history.replaceState(null, "", lastHash || location.pathname + location.search); toast(why, ICON.warn); return; }
    lastHash = location.hash;
    S.work = null; render();
  });

  render();
  load();
  setInterval(poll, POLL_MS);
})();
