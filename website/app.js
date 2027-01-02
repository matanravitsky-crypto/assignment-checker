(() => {
  // כל מה שהאתר מציג אמיתי: הנתונים מגיעים מהמערכת שרצה במחשב (start.bat, dashboard/web_server.py),
  // שקוראת את תיקיית OneDrive של הקורס. בלי המערכת אין מספרים במסך
  // stats: מסד הנתונים הסטטיסטי (stats/, api/stats): רשומה לכל מטלה, מספרים בלבד
  const D = { courses: [], periods: [], assignments: [], rubrics: {}, runs: [], usage: null, stats: [], integrity: [] };
  // באתר הציבורי (Vercel) פונים למערכת שבמחשב. כשהאתר נפתח מהמערכת עצמה, לאותה כתובת
  const ON_LOCAL_HOST = ["localhost", "127.0.0.1"].includes(location.hostname);
  const BASE = ON_LOCAL_HOST ? "" : "http://127.0.0.1:8765/";
  // התחברות והרשאות (auth.js). בלי רשימת הרשאות במערכת הוא לא מוסיף דבר: בלי כותרת, בלי מפתח בכתובת, בלי מסך כניסה
  const AUTH = window.BodekAuth;
  const ACCESS = window.BodekAccess;  // המסך "הרשאות" של המנהל, ומה כל תפקיד רואה (access.js)
  // אותו אתר, ישירות מהמערכת: עובד בלי הרשאת "גישה למכשיר" של כרום
  const LOCAL_SITE = "http://localhost:8765/";
  // הממשק החדש (website/new/). הקישור אליו מופיע רק כשהמערכת במחשב כבר מכירה אותו (newSite ב-api/health): האתר
  // הציבורי מתעדכן מיד, והמערכת במחשב רק בעדכון העצמי. true: הוא הדף הראשי. מי שפותח את האתר בלי עמוד עובר אליו,
  // וקישור לעמוד (#/return, או "האתר הנוכחי" של הממשק החדש: #/) נשאר כאן
  const NEW_IS_MAIN = false;
  const REPO_URL = "https://github.com/matanravitsky-crypto/assignment-checker";
  // מחבר מחשב של מישהו מהצוות בפקודה אחת (website/connect.ps1, וב-Mac website/connect.sh; מתפרסמים עם האתר).
  // עד 2026-11-19 היה רק ל-Windows, ואף אחד עם Mac לא הצליח להתחבר
  const IS_MAC = /mac/i.test(navigator.userAgentData?.platform || navigator.platform || navigator.userAgent);
  const CONNECT_COMMANDS = {
    win: "irm https://bodek-hacham.vercel.app/connect.ps1 | iex",
    mac: "curl -fsSL https://bodek-hacham.vercel.app/connect.sh | bash",
  };
  const CONNECT_COMMAND = IS_MAC ? CONNECT_COMMANDS.mac : CONNECT_COMMANDS.win;
  const START_FILE = IS_MAC ? "start.sh" : "start.bat";  // מפעיל את המערכת ביד
  const AUTOSTART_FILE = IS_MAC ? "install-autostart.sh" : "install-autostart.bat";
  const DEFAULT_GRADE_INSTR = [
    "לבדוק כל שאלה בנפרד, לפי המכוון ולפי הפתרון הרשמי.",
    "פתרון נכון בדרך אחרת מקבל ניקוד מלא.",
    "טענה בלי הוכחה או נימוק לא מקבלת ניקוד.",
    "לסמן על גבי העבודה את המקום המדויק של כל טעות, ולכתוב לידו הערה קצרה.",
    "אם כתב היד לא קריא או שהביטחון בציון נמוך, לסמן את העבודה לבדיקה ידנית.",
    "משוב בעברית, ענייני ומעודד. לפתוח במה שנעשה טוב.",
  ].join("\n");
  // הכלל, כמו RUBRIC_RULE ב-grading/grade.py: ניקוד רק לפי המכוון. האתר אף פעם לא מחלק ניקוד בעצמו
  const RUBRIC_RULE = "הניקוד ניתן אך ורק לפי המכוון של המטלה: לכל שאלה הניקוד שלה במכוון, ולא יותר. המערכת לא מחלקת ניקוד בעצמה, ובלי מכוון אין ציונים.";
  // המערכת במחשב: האם היא עונה, ומה היא יודעת
  const LOCAL = {
    on: false, health: null, report: null,
    raw: {},           // המטלות כמו שהגיעו מ-api/state, לפי id: מה שלא השתנה לא מגיע שוב (loadLocal)
    batch: null,       // ההעלאה שהוכנה וממתינה ל"כן" של אדם: {...תשובת api/upload/prepare, assignmentId}
    sending: null,     // מצב ההעלאה למודל כפי שהשרת מדווח (GET api/upload)
    polling: false, starting: false, stopping: false,
    rd: null,          // מוכנות המחשב להעלאה (Claude Code, התחברות, כרום ומודל), למטלה הנוכחית
    probing: false,    // מנסים עכשיו להתחבר למערכת במחשב
    me: null,          // השם שלי בצוות: {name, set}. set=false עד שבחרו שם באתר (אז זה שם המשתמש במחשב)
    syncing: false, syncedAt: null,  // הכפתור "סנכרון": רץ עכשיו, ומתי סונכרן לאחרונה
    access: null,      // באתר הציבורי: מה כרום אומר על הגישה למערכת שבמחשב ("granted" / "prompt" / "denied")
  };
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const store = {
    get(k, d) { try { const v = localStorage.getItem("ac:" + k); return v == null ? d : JSON.parse(v); } catch { return d; } },
    set(k, v) { try { localStorage.setItem("ac:" + k, JSON.stringify(v)); } catch {} },
  };

  // האתר הציבורי (Vercel) עובד ישירות מול המערכת שבמחשב (BASE), והכתובת למעלה נשארת bodek-hacham.vercel.app
  // (מתן, 2026-11-03). כרום שואל פעם אחת בכל מחשב אם לאפשר לאתר לגשת לאפליקציות ולשירותים במכשיר: לוחצים "אפשר".
  // עד אז מי שלחץ פעם "פתח את המערכת" הועבר בכל כניסה ל-localhost:8765 (openLocal), ומי שהמערכת שלו לא רצה באותו רגע
  // קיבל שגיאה של כרום בלי שום הסבר. אין יותר מעבר, ו-openLocal הישן לא נקרא. localhost:8765 עדיין עובד גם ישירות

  // ---------- State ----------
  const state = {
    courseId: null,
    assignmentId: null,
    year: null, semester: null,   // השנה והסמסטר שמוצגים בבוררים
    memory: null,                 // הקורס והמטלה האחרונים שהיו פתוחים, לחזרה אליהם כשחוזרים לתקופה שיש בה אותם
    picking: false,               // עברנו לשנה או לסמסטר שאין בהם את מה שנבחר: הבוררים מבקשים "יש לבחור…" ולא מנחשים
    tab: { pull: "list", grade: "list", ret: "list" },
    filter: "all",
    query: { pull: "", grade: "", ret: "" },
    keyDraft: {},     // assignmentId -> מכוון המרצה שעוד לא נשמר: { file, text, points: {שאלה: ניקוד} }
    moodleDraft: {},  // assignmentId -> מה שהוקלד בשדה "מזהה המטלה במודל" של הגשה שעוד לא נמשכה
    run: {},          // assignmentId -> { stage, steps[] }
    seenDone: {},     // assignmentId:stage -> true, כדי להנפיש את ה-V רק ברגע ההשלמה
    openId: null,
    instr: { grade: store.get("instr.grade", DEFAULT_GRADE_INSTR) },  // נשלחות ל-Claude עם כל בדיקה
    claude: store.get("claude", { model: "claude-opus-5-5", parallel: 5, sendSolution: true }),
    loading: false,
    pullScript: null,  // הסקריפט להדבקה ב-console של מודל, אחרי "משוך": { assignmentId, script, url, full, limit, started }
    pullPick: null,  // מזהה המטלה שחלונית "כמה הגשות למשוך" פתוחה בה
    pullBelow: false,  // "משוך" נלחץ בכפתור שליד שדה הקישור (ולא בראש העמוד): הסקריפט וההתקדמות נפתחים מתחתיו
    pullLimit: 0,  // כמה הגשות למשוך (0 = את כולן). לא נשמר בין ביקורים: הגבלה ששכחו הייתה מפתיעה את המשיכה הבאה
    teamCount: store.get("teamCount", 20),  // כמה עבודות פנויות לוקחים בלחיצה אחת
    gradePick: null,  // assignmentId שהחלונית "כמה לבדוק" של כפתור הבדיקה פתוחה בו
    gradeCount: store.get("gradeCount", 100),  // כמה עבודות בודקים בלחיצה אחת
    nameDraft: null,  // מה שהוקלד בשדה "השם שלך"
    renaming: false,
    // לוח הבקרה: טעות נפוצה שנפתחה
    mistakeOpen: null,
    // הבדיקה הידנית: העבודה שפתוחה, סינון לפי סוג הבעיה, מה מוצג (מסומנת/מקורית) והטיוטה של כל עבודה עד השמירה
    review: { id: null, edits: {}, pages: {}, marks: true, fbOpen: false, log: {}, wide: true,
      sel: null, shown: null, ref: {}, qi: null, refEdit: null, editing: new Set(), noteEdit: null, issueOpen: false },  // sel: הסימון שנבחר בעבודה; ref: השאלות והפתרונות לכל מטלה; qi: הסעיף שפתוח עכשיו (השאלה, הפתרון והניקוד שלו)
    // חלונות מתקפלים: מה פתוח (מפתח → true/false). בלי מפתח: ברירת המחדל של החלון
    fold: store.get("fold", {}),
  };

  // מה כל שלב עושה באמת (moodle/ingest.py, grading/grade.py, moodle/send.py)
  const STAGES = {
    pull: {
      no: 1, route: "/pull", name: "משיכת הגשות",
      desc: "מדביקים סקריפט בעמוד ההגשות במודל, בדפדפן שלך, והוא מוריד את ההגשות של המטלה בחלקים. המערכת קולטת אותן: שומרת אותן רק במחשב שמשך, נותנת לכל סטודנט מספר קבוע ומעתיקה את ההגשות הממוספרות לתיקיית OneDrive, בלי שמות.",
      steps: ["הורדה ממודל (סקריפט בדפדפן שלך)", "בדיקה שה-ZIP שלם", "חילוץ ה-ZIP (במחשב הזה בלבד)", "מספור ההגשות ועדכון טבלת המפתח"],
      tabs: [["list", "ההגשות שנמשכו"], ["instr", "מה קורה במשיכה"], ["conn", "חיבור למודל"]],
    },
    grade: {
      no: 2, route: "/grade", name: "בדיקה וציון",
      desc: "כל הגשה ממוספרת נשלחת ל-Claude כתמונות של העמודים, עם השאלות, המכוון, ההנחיות והפתרון הרשמי. Claude נותן ניקוד ומשפט לכל שאלה, כותב משוב ומסמן כל טעות במקום שלה. המערכת מחשבת את הציון, מציירת את ההערות על ה-PDF ושומרת אותו ב-\"2 - Graded with comments\", ואת הציון בקובץ הציונים של הבודק. אפשר לחלק את העבודות בין חברי הצוות: כל אחד לוקח עבודות, וכולם רואים מי בודק מה. עבודה ש-Claude לא בטוח בה מסומנת לבדיקה ידנית.",
      steps: ["קריאת השאלות, המכוון וההנחיות", "שליחת ההגשות ל-Claude", "סימון ההערות על ה-PDF", "שמירת הציונים"],
      tabs: [["list", "העבודות"], ["instr", "מכוון והנחיות לבדיקה"], ["conn", "חיבור ל-Claude"]],
    },
    ret: {
      no: 3, route: "/return", name: "החזרה לאוניברסיטה",
      desc: "העבודות המסומנות עולות למודל כקובצי משוב. המערכת אורזת רק מה שחדש או השתנה מאז ההעלאה הקודמת, ואחרי אישור שלך נותנת סקריפט שמדביקים בעמוד ההגשות במודל, בדפדפן שלך: הוא מעלה כל קובץ ZIP לטופס \"העלאת מספר קובצי משוב\". אחרי כל קובץ המערכת בודקת שמודל קלט בדיוק את מספר העבודות שבו, ורושמת אותן ביומן ההעלאה.",
      steps: ["הכנת קובצי ZIP", "העלאה למודל (סקריפט בדפדפן שלך)", "אימות מול מודל"],
      tabs: [["list", "העבודות להעלאה"], ["instr", "מה עולה למודל"], ["conn", "חיבור למודל"]],
    },
  };
  const ROUTE_STAGE = { "/pull": "pull", "/grade": "grade", "/return": "ret" };
  const RET_LOCAL_STEPS = STAGES.ret.steps;
  const stepsOf = (stage) => STAGES[stage].steps;
  const moodleGradingUrl = (A) => `https://moodle.bgu.ac.il/moodle/mod/assign/view.php?id=${encodeURIComponent(A.practiceOf || A.moodleId || "")}&action=grading`;
  // הגשה שעוד לא נמשכה אין לה מזהה מודל, אז אין לאן לקשר
  const moodleLink = (A, cls = "") => A.moodleId ? `<a class="btn secondary ${cls}" href="${moodleGradingUrl(A)}" target="_blank" rel="noopener">פתח את ההגשות במודל</a>` : "";
  // "https://moodle.bgu.ac.il/moodle/mod/assign/view.php?id=3438636&action=grading" או "3438636" → "3438636"
  const parseMoodleId = (text) => ((text || "").match(/[?&]id=(\d+)/) || (text || "").trim().match(/^(\d+)$/) || [])[1] || null;

  const NO_KEY = "אין חיבור ל-Claude, ולכן אי אפשר לבדוק. הדרך הפשוטה: מחברים את Claude Code במחשב (כמו להעלאה למודל, ברשימת המוכנות של שלב 3, או claude auth login). אפשר גם מפתח API: שורה ANTHROPIC_API_KEY=... בקובץ .env שבתיקיית הריפו, ומפעילים מחדש את " + START_FILE + ".";
  const STATUS = { pulled: "ממתינה לבדיקה", grading: "בבדיקה", graded: "נבדקה", returned: "הוחזרה", error: "דורשת טיפול" };

  const ICON = {
    pull: '<svg viewBox="0 0 24 24"><path d="M12 4v11M7 10l5 5 5-5M5 20h14"/></svg>',
    grade: '<svg viewBox="0 0 24 24"><path d="M12 3l1.9 4.6L18.5 9l-4.6 1.9L12 15.5l-1.9-4.6L5.5 9l4.6-1.4z"/><path d="M18 15l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8z"/></svg>',
    ret: '<svg viewBox="0 0 24 24"><path d="M12 20V9M7 14l5-5 5 5M5 4h14"/></svg>',
    spin: '<svg class="spin" viewBox="0 0 24 24"><path d="M12 3a9 9 0 1 0 9 9"/></svg>',
    check: '<svg viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>',
    close: '<svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg>',
    chev: '<svg viewBox="0 0 24 24"><path d="M15 6l-6 6 6 6"/></svg>',
    chart: '<svg viewBox="0 0 24 24"><path d="M4 19h16M7 16V9M12 16V5M17 16v-6"/></svg>',
    file: '<svg viewBox="0 0 24 24"><path d="M6 3h9l4 4v14H6z"/><path d="M14 3v5h5"/></svg>',
    img: '<svg viewBox="0 0 24 24"><rect x="4" y="5" width="16" height="14" rx="2"/><circle cx="9" cy="10" r="1.6"/><path d="M5 17l5-4 3 2.5 2.5-2 3.5 3"/></svg>',
    redo: '<svg viewBox="0 0 24 24"><path d="M4 12a8 8 0 1 0 2.3-5.6M4 4v4h4"/></svg>',
    pen: '<svg viewBox="0 0 24 24"><path d="M4 20l4-1 11-11-3-3L5 16z"/></svg>',
    warn: '<svg viewBox="0 0 24 24"><path d="M12 4l9 16H3z"/><path d="M12 10v4M12 17v.5"/></svg>',
    clock: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><path d="M12 7v5l3 2"/></svg>',
    stop: '<svg viewBox="0 0 24 24"><rect x="6.5" y="6.5" width="11" height="11" rx="2"/></svg>',
    download: '<svg viewBox="0 0 24 24"><path d="M12 4v11M7 10l5 5 5-5M5 20h14"/></svg>',
    book: '<svg viewBox="0 0 24 24"><path d="M12 7c-2-1.6-4.5-2-8-2v12.5c3.5 0 6 .4 8 2 2-1.6 4.5-2 8-2V5c-3.5 0-6 .4-8 2zM12 7v12.5"/></svg>',
    eye: '<svg viewBox="0 0 24 24"><path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="2.8"/></svg>',
    hand: '<svg viewBox="0 0 24 24"><path d="M5 19c2-1 3-3 3-5V7a1.5 1.5 0 0 1 3 0v4m0-6a1.5 1.5 0 0 1 3 0v6m0-5a1.5 1.5 0 0 1 3 0v6m0-3a1.5 1.5 0 0 1 3 0v4c0 4-3 7-7 7h-2"/></svg>',
    expand: '<svg viewBox="0 0 24 24"><path d="M14 4h6v6M10 20H4v-6M20 4l-7 7M4 20l7-7"/></svg>',
    lock: '<svg viewBox="0 0 24 24"><rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/></svg>',
    upload: '<svg viewBox="0 0 24 24"><path d="M12 16V5M7 10l5-5 5 5M5 19h14"/></svg>',
    search: '<svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/></svg>',
    folder: '<svg viewBox="0 0 24 24"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>',
  };
  // סימן V שמצויר (stroke-dashoffset) כששלב מסתיים
  const CHECK_DRAW = '<svg class="check-draw" viewBox="0 0 24 24"><path pathLength="1" d="M5 12.5l4.5 4.5L19 7.5"/></svg>';

  // ---------- Helpers ----------
  const course = () => D.courses.find((c) => c.id === state.courseId);
  const cur = () => D.assignments.find((a) => a.id === state.assignmentId);
  const rubric = () => (LOCAL.on && cur()?.rubricQ) || D.rubrics[state.courseId];
  // למה אין ציונים במטלה (אין מכוון עם ניקוד לכל שאלה). ריק = יש מכוון
  const noRubric = () => rubric().missing || "";
  // שאלות שהניקוד בהן עובר את המכוון: נבדקו לפי חלוקה אחרת, ואסור לאשר אותן ככה
  const overRubric = (points) => rubric().questions.map((q, i) => ({ q, i, p: points?.[i] })).filter((x) => x.p > x.q.pts);
  // "רק הערות, בלי ציון" (הגדרות הקורס, feedbackOnly מהשרת): שום מסך של המטלה לא מראה ציון, ממוצע או נקודות. לכל סעיף יש
  // רמה (תקין / יש מה לתקן / שגוי או חסר), כמו ה-✓ וה-✗ שעל העבודה (check_kind ב-grading/grade.py). הניקוד הפנימי רק מאחוריה
  const noGrade = (A = cur()) => !!A?.feedbackOnly;
  const LEVELS = { full: ["✓", "תקין"], half: ["✓✗", "יש מה לתקן"], zero: ["✗", "שגוי או חסר"] };
  const levelOf = (p, max) => (p == null || !Number.isFinite(Number(p)) ? null : Number(p) >= max && max > 0 ? "full" : Number(p) <= 0 ? "zero" : "half");
  const levelHTML = (p, max) => { const l = levelOf(p, max); return l ? `<span class="lvl ${l}" title="${LEVELS[l][1]}"><span aria-hidden="true">${LEVELS[l][0]}</span><span class="sr">${LEVELS[l][1]}</span></span>` : `<span class="muted">·</span>`; };
  // כמה סעיפים תקינים בעבודה, במקום הציון
  const okCount = (s) => (s.q || []).filter((v, i) => levelOf(v, rubric().questions[i]?.pts) === "full").length;
  const okText = (s) => (s.q?.length ? `${okCount(s)} מתוך ${s.q.length} סעיפים תקינים` : "נבדקה");
  // מה השלב עושה: בקורס של "רק הערות, בלי ציון" הבדיקה לא נותנת ציון
  const stageDesc = (stage, A = cur()) => (stage === "grade" && noGrade(A) ? STAGES.grade.desc
    .replace("Claude נותן ניקוד ומשפט לכל שאלה, כותב", "Claude כותב משפט על כל סעיף וקובע אם הוא תקין, יש בו מה לתקן או שהוא שגוי או חסר, כותב")
    .replace("המערכת מחשבת את הציון, מציירת", "המערכת מציירת").replace(", ואת הציון בקובץ הציונים של הבודק", "") : STAGES[stage].desc);
  const stageName = (stage, A = cur()) => (stage === "grade" && noGrade(A) ? "בדיקה והערות" : STAGES[stage].name);
  const rubricNoticeHTML = () => noGrade() ? `<div class="notice rule-notice">${ICON.warn}<div><b>עוד אין מכוון הערות.</b> ${esc(noRubric())}
    <span class="muted" style="display:block">בקורס הזה נותנים רק הערות, בלי ציון, ולכן לא צריך טבלת ניקוד.</span></div></div>` : `<div class="notice rule-notice">${ICON.warn}<div><b>אין ציונים בלי מכוון.</b> ${esc(noRubric())}
    <span class="muted" style="display:block">כדי לתת ציונים, שמים בתיקייה "פדגוגי" שבתיקיית המטלה את המכוון (Rubric.md) עם טבלת ניקוד לכל שאלה.</span></div></div>`;
  const pad = (n) => String(n).padStart(2, "0");
  const hhmm = (d) => `${pad(d.getHours())}:${pad(d.getMinutes())}`;
  function when(iso) {
    if (!iso) return "";
    const d = new Date(iso), t = new Date();
    const day = (x) => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime();
    const diff = (day(t) - day(d)) / 864e5;
    if (diff === 0) return `היום ב-${hhmm(d)}`;
    if (diff === 1) return `אתמול ב-${hhmm(d)}`;
    return `${d.toLocaleDateString("he-IL", { day: "numeric", month: "short" })}, ${hhmm(d)}`;
  }
  const dueText = (A) => (A.due ? new Date(A.due).toLocaleString("he-IL", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" }) : "לא נקבע");
  const avg = (arr) => (arr.length ? Math.round(arr.reduce((a, b) => a + b, 0) / arr.length) : null);
  const plural = (n, one, many) => (n === 1 ? one : `${n} ${many}`);
  const median = (arr) => { if (!arr.length) return null; const s = [...arr].sort((a, b) => a - b), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
  const half = (x) => Math.round(x * 2) / 2;
  const fmt = (x) => (x == null ? "—" : String(Math.round(x * 10) / 10));

  // ---------- קבצים, בדיקה ידנית וטעויות ----------
  const fileUrl = (f, download = false) => AUTH.withKey(`${BASE}api/file?path=${encodeURIComponent(f.path)}${download ? "&download=1" : ""}`);
  const origFiles = (s) => s.files.filter((f) => !f.marked);
  const markedFiles = (s) => s.files.filter((f) => f.marked);
  // עבודה בתור הבדיקה הידנית: Claude ביקש שאדם יבדוק, או שהבדיקה האוטומטית נכשלה. יוצאת מהתור כשמישהו מאשר
  // בדיקה שנכשלה (למשל נגמרו הטוקנים) היא לא מקרה לאדם: היא עדיין "ממתינה לבדיקה", ו"בדוק" ינסה אותה שוב
  const needsReview = (s) => !s.approved && !!s.review;
  const gradingFailed = (s) => !!s.failed && s.score == null;
  const wasReviewed = (s) => s.approved && (!!s.review || !!s.reviewedBy);

  // מה בדק את העבודה (Grading notes): "opus-5-5 · Claude Code · מאמץ high · מתן · היום ב-14:02"
  const EFFORT_HE = { low: "נמוך", medium: "בינוני", high: "גבוה", xhigh: "גבוה מאוד", max: "מקסימלי" };
  function gradedWithHTML(s) {
    const w = s.gradedWith;
    if (!w) return "";
    const parts = [`<b dir="ltr">${esc(w.model.replace(/^claude-/, ""))}</b>`,
      w.via ? (w.via === "api" ? "מפתח API" : "Claude Code") : "",
      w.effort ? `מאמץ ${esc(EFFORT_HE[w.effort] || w.effort)}` : "",
      s.gradedBy ? esc(s.gradedBy) : "", w.at ? esc(when(w.at)) : ""].filter(Boolean);
    return `<p class="graded-with" title="המודל, הדרך והמאמץ שבהם Claude בדק את העבודה, מי הריץ ומתי">${ICON.grade}<span>נבדקה ב: ${parts.join(" · ")}</span></p>`;
  }
  // מקרים מיוחדים: רק הם מגיעים לאדם (grading.SPECIAL_CASES, הסקיל "קשיחות והחלטות"), ועוד סוגים מבדיקות ישנות
  const REVIEW_KIND = {
    missing_question: ["חסר תרגיל או סעיף", "שאלה שלמה או סעיף שלם לא נמצאו בהגשה"],
    missing_page: ["חסר עמוד", "המספור קופץ, תשובה נקטעת, או עמוד חתוך"],
    other_assignment: ["הגשה של מטלה אחרת", "ההגשה עונה על שאלות של מטלה אחרת"],
    unreadable_file: ["עמוד שאי אפשר לקרוא", "עמוד ריק, שחור או מטושטש, או קובץ שאי אפשר לבדוק"],
    unreadable: ["כתב יד לא קריא", "Claude לא הצליח לקרוא חלק מהעבודה"],
    missing: ["חסרים עמודים או שאלות", "שאלה או עמוד לא נמצאו בהגשה"],
    uncertain: ["ניקוד לא ודאי", "Claude לא בטוח בניקוד של שאלה"],
    format: ["לא לפי כללי ההגשה", "ההגשה לא בפורמט שנדרש"],
    failed: ["הבדיקה האוטומטית נכשלה", "צריך לבדוק ידנית או לנסות שוב"],
    other: ["מקרה מיוחד אחר", "משהו שלא קשור לבדיקה עצמה"],
  };
  const kindOf = (s) => s.reviewKind || (s.failed ? "failed" : "other");

  // טעויות נפוצות במטלה: כל טעות ש-Claude (או מתרגל) רשם לשאלה, כמה עבודות עשו אותה, ובכמה בדרך כלל מורידים עליה
  function mistakeStats(A = cur()) {
    const qs = rubric().questions;
    const withNotes = A.subs.filter((s) => s.score != null && Array.isArray(s.mistakes) && s.mistakes.length);
    const map = new Map();
    withNotes.forEach((s) => s.mistakes.forEach((ms, qi) => ms.forEach((text) => {
      const k = `${qi}|${text}`;
      const e = map.get(k) || { q: qi, text, ids: [], losses: [] };
      e.ids.push(s.id);
      if (ms.length === 1 && s.q && qs[qi]) e.losses.push(qs[qi].pts - s.q[qi]);  // הטעות היחידה בשאלה: כל מה שירד הוא בגללה
      map.set(k, e);
    })));
    return [...map.values()].map((e) => {
      const known = (qs[e.q]?.deductions || []).find((d) => d.text === e.text);
      const typical = e.losses.length ? half(median(e.losses)) : null;
      return { ...e, count: e.ids.length, pct: withNotes.length ? Math.round((100 * e.ids.length) / withNotes.length) : 0, ded: known ? known.points : typical };
    }).sort((a, b) => b.count - a.count || a.q - b.q);
  }

  // חלוקה בצוות (moodle/claims.py): s.claim = {who, at} של מי שלקח את העבודה, או null
  const myName = () => LOCAL.me?.name || "";
  const isMine = (s) => !!s.claim && s.claim.who === myName();

  function info(A = cur()) {
    const subs = A.subs;
    const ok = subs.filter((s) => s.status !== "error");
    const graded = ok.filter((s) => s.status === "graded" || s.status === "returned");
    const returned = ok.filter((s) => s.status === "returned");
    const toGrade = ok.filter((s) => s.status === "pulled");
    // ברגע שמישהו לקח עבודה, "בדוק" בודק רק את מה שלי. בלי חלוקה: את כל מה שמחכה, כמו קודם
    const teamMode = subs.some((s) => s.claim);
    const myLeft = toGrade.filter(isMine).map((s) => s.id), free = toGrade.filter((s) => !s.claim).length;
    return {
      subs, ok, graded, returned, teamMode, myLeft, free,
      gradeIds: (teamMode ? toGrade.filter(isMine) : toGrade).map((s) => s.id),
      canTake: myLeft.length + free,  // מה שאני יכול לבדוק: מה שכבר שלי ועוד לא נבדק, ועוד הפנויות
      issues: subs.length - ok.length,
      files: subs.reduce((a, s) => a + s.files.length, 0),
      late: subs.filter((s) => s.late).length,
      toGrade,
      toReturn: ok.filter((s) => s.status === "graded"),
      gradesToSend: A.gradesToSend || 0,  // ציונים של עבודות שהקבצים שלהן כבר במודל (moodle/send_grades.py)
      done: {
        pull: !!A.pulledAt,
        grade: ok.length > 0 && graded.length === ok.length,
        ret: ok.length > 0 && returned.length === ok.length && !A.gradesToSend,
      },
    };
  }

  function toast(msg, icon = ICON.check) {
    const el = document.createElement("div");
    el.className = "toast";
    el.innerHTML = icon + `<span>${esc(msg)}</span>`;
    $("#toasts").append(el);
    setTimeout(() => el.remove(), 3400);
  }

  // LaTeX בתוך טקסט: $...$ בשורה, $$...$$ כתצוגה
  function tex(str) {
    return String(str).split(/(\$\$[\s\S]+?\$\$|\$[^$]+?\$)/g).map((part) => {
      const display = part.startsWith("$$");
      if (!(display || (part.startsWith("$") && part.length > 1))) return esc(part);
      const src = part.slice(display ? 2 : 1, display ? -2 : -1);
      if (!window.katex) return `<code dir="ltr">${esc(src)}</code>`;
      return window.katex.renderToString(src, { displayMode: display, throwOnError: false });
    }).join("");
  }

  // ---------- Pipeline runs ----------
  // כל כפתור מפעיל את הקוד האמיתי במחשב. המספרים מתעדכנים רק ממה שנכתב בתיקייה
  function runStage(stage) {
    if (!LOCAL.on || !cur()) return;
    if (stage === "pull") {
      // הגשה שעוד לא נמשכה ועוד אין לה קישור: ההודעה "קודם מדביקים את הקישור" באה מיד, בלי חלונית
      if (cur().empty && !parseMoodleId(state.moodleDraft[cur().id])) { runLocalPull(); return; }
      state.pullPick = state.pullPick === cur().id ? null : cur().id;
      state.pullLimit = 0;
      render();
      return;
    }
    if (stage === "grade") { state.gradePick = state.gradePick === cur().id ? null : cur().id; render(); $("#grade-count")?.select(); }
    if (stage === "ret") startSendFlow();
  }

  // החלונית שנפתחת מתחת ל"בדוק": כמה עבודות לבדוק עכשיו. קודם משלימים מהפנויות (באקראי, בשרת) ומסמנים אותן עליי,
  // ורק אז בודקים, ורק את מה שעליי. כך אף אחד לא צריך לבדוק הכל, ושני בודקים לא בודקים את אותה עבודה
  function gradePickHTML() {
    const A = cur(), I = info(A);
    if (state.gradePick !== A.id || state.run[A.id] || !I.canTake) return "";
    const max = I.canTake, n = Math.max(1, Math.min(state.gradeCount || 1, max)), mine = I.myLeft.length;
    const more = Math.max(0, n - mine), others = I.toGrade.length - max;
    const chips = [...new Set([25, 50, 100, max].filter((c) => c <= max))];
    const plan = more
      ? `${mine ? `${plural(mine, "עבודה אחת כבר שלך", "עבודות כבר שלך")}, ו-` : ""}${plural(more, "עבודה פנויה אחת תסומן", "עבודות פנויות ייבחרו באקראי ויסומנו")} עליך לפני שהבדיקה מתחילה.`
      : `ייבדקו ${n === 1 ? "עבודה אחת" : `${n} עבודות`} מתוך ${mine} שכבר שלך. לא נלקחות עבודות חדשות.`;
    return `<div class="grade-pick" role="dialog" aria-label="כמה עבודות לבדוק">
      <label class="team-count">כמה לבדוק עכשיו? <input type="number" id="grade-count" data-grade-count min="1" max="${max}" value="${n}"></label>
      <div class="chips">${chips.map((c) => `<button class="chip" data-grade-chip="${c}" aria-pressed="${c === n}">${c === max ? `הכל (${c})` : c}</button>`).join("")}</div>
      <p class="hint">${plan} ${others > 0 ? `${others} עבודות שמישהו אחר לקח לא ייבדקו כאן.` : ""} מי שבודק במחשב אחר רואה את הסימון תוך כמה שניות, ולא יבדוק אותן.</p>
      <div class="gp-act">
        <button class="btn primary small" data-act="grade-pick-go">${ICON.grade}בדוק ${n}</button>
        <button class="btn ghost small" data-act="grade-pick-close">ביטול</button>
      </div>
    </div>`;
  }

  async function gradePicked() {
    const A = cur(), I = info(A);
    const n = Math.max(1, Math.min(state.gradeCount || 1, I.canTake));
    state.gradePick = null;
    try {
      let ids = I.myLeft;
      if (n > ids.length) {
        // השרת קורא את הסימונים מהתיקייה עכשיו, ולוקח רק פנויות. מה שמישהו לקח בינתיים לא נלקח
        const rep = await api("api/claims", { method: "POST", body: JSON.stringify({ course: A.courseFolder, assignment: A.folder, next: n - ids.length }) });
        applyClaims(A, rep);
        ids = info(A).myLeft;
      }
      ids = ids.slice(0, n);
      if (ids.length < n) toast(`רק ${ids.length} עבודות היו פנויות. בודק אותן.`, ICON.warn);
      await runLocalGrade(ids);
    } catch (e) {
      render();
      toast(e.message, ICON.warn);
    }
  }

  // ---------- Stage pieces ----------
  // "העלה ציונים": רק בלחיצה. מעלה את הציונים של עבודות שהקבצים שלהן כבר במודל (moodle/send_grades.py)
  function gradesButton({ big = false } = {}) {
    const A = cur();
    if (!LOCAL.on || !A || A.empty) return "";
    const I = info(A), n = I.gradesToSend, S = LOCAL.sending;
    const here = S?.running && sendingHere() && S.phase === "grades";
    const checking = LOCAL.rd?.flow && LOCAL.rd.then === "grades" && LOCAL.rd.assignmentId === A.id;
    const owner = ownerOf(A, "ret");
    const theirs = owner && owner.who !== myName();
    const disabled = !n || S?.running || LOCAL.starting || checking || theirs || !!state.run[A.id];
    const text = here ? "מעלה ציונים…" : checking ? "בודק שהמחשב מוכן…" : theirs ? `אצל ${owner.who}`
      : n ? `העלה ${n} ציונים` : "אין ציונים להעלאה";
    return `<button class="btn ${n && !I.toReturn.length ? "primary" : "secondary"} ${big ? "lg" : ""}" data-act="grades-flow" ${disabled ? "disabled" : ""}
      title="הציונים עולים רק בלחיצה הזו, של עבודות שהקבצים הבדוקים שלהן כבר במודל">${here || checking ? ICON.spin : ICON.upload}${text}</button>`;
  }

  function stageButton(stage, { big = false } = {}) {
    const A = cur(), I = info(A), run = state.run[A.id];
    const busy = !!run, mine = run?.stage === stage;
    let label, n = 0, primary = false;
    if (stage === "pull") { label = "משוך הגשות"; primary = !I.subs.length; }
    if (stage === "grade") {
      n = I.canTake;
      label = n ? `בדוק עבודות (${n} זמינות) ▾` : I.toGrade.length ? "כל העבודות שנשארו נלקחו" : "הכל נבדק";
      primary = n > 0;
    }
    if (stage === "ret") { n = I.toReturn.length || I.gradesToSend; label = I.toReturn.length ? `החזר ${n} עבודות` : I.gradesToSend ? `העלה ${I.gradesToSend} ציונים` : I.done.ret ? "הכל הוחזר" : "אין מה להחזיר"; primary = n > 0 && !I.toGrade.length; }
    let disabled = busy || (stage !== "pull" && !n);
    if (LOCAL.on && stage === "grade" && !LOCAL.health?.claude) {
      // בלי מפתח אי אפשר לבדוק. ההסבר מופיע בלשונית "חיבור ל-Claude"
      label = "צריך מפתח Claude";
      disabled = true;
      primary = false;
    }
    let text = mine ? (run.progress || "רץ עכשיו…") : label, spinning = mine;
    if (LOCAL.on && stage === "ret") {
      if (!mine) text = I.toReturn.length ? `העלה ${I.toReturn.length} למודל` : I.gradesToSend ? `העלה ${I.gradesToSend} ציונים למודל` : I.done.ret ? "הכל הועלה" : "אין עבודות להעלאה";
      if (LOCAL.sending?.running || LOCAL.starting) disabled = true;  // העלאה אחת בכל פעם, גם אם היא של מטלה אחרת
      if (LOCAL.sending?.running && sendingHere()) { text = sendProgressText(); spinning = true; }
      if (uploadWindow() && sendingHere()) disabled = false;  // לחיצה פותחת את החלון
      if (LOCAL.rd?.flow && LOCAL.rd.then === "send" && LOCAL.rd.assignmentId === A.id && !mine) { text = "בודק שהמחשב מוכן…"; spinning = true; disabled = true; }
    }
    if (LOCAL.on && stage === "pull" && LOCAL.rd?.flow && LOCAL.rd.then === "pull" && LOCAL.rd.assignmentId === A.id && !mine) {
      text = "מחבר את המחשב ל-Claude…"; spinning = true; disabled = true;
    }
    // החזרה שמישהו אחר בצוות לקח: הכפתור אצלו. אפשר להעביר אליך מלוח המשימות. משיכה: כל אחד יכול למשוך, גם כשהיא
    // רשומה על מישהו אחר (רק המשיכה הלילית נשארת שלו); הבדיקה שבסוף כל משיכה (moodle/pull_check.py) מוודאת ששום דבר לא אבד
    const owner = ownerOf(A, stage);
    if (stage !== "pull" && owner && owner.who !== myName() && !spinning) { text = `אצל ${owner.who}`; disabled = true; primary = false; }
    const icon = spinning ? ICON.spin : ICON[stage === "ret" ? "ret" : stage];
    const why = LOCAL.on && stage === "grade" && !LOCAL.health?.claude ? ` title="${esc(NO_KEY)}"` : "";
    // בזמן בדיקה: כפתור עצירה. מה שכבר נשלח ל-Claude מסתיים ונשמר, והשאר נשאר "ממתינה לבדיקה"
    const stopBtn = mine && stage === "grade" ? `<button class="btn danger ${big ? "lg" : ""}" data-act="grade-stop" ${run.stopping ? "disabled" : ""}
      title="העבודות שכבר נשלחו ל-Claude יסתיימו ויישמרו. השאר יחכו ללחיצה הבאה על 'בדוק'">${run.stopping ? ICON.spin : ICON.stop}${run.stopping ? "עוצר…" : "עצור בדיקה"}</button>` : "";
    const btn = `<button class="btn ${primary ? "primary" : "secondary"} ${big ? "lg" : ""}" data-run="${stage}" ${disabled ? "disabled" : ""}${why}
      ${stage === "grade" ? `aria-expanded="${state.gradePick === A.id}"` : ""}${stage === "pull" && LOCAL.on ? `aria-expanded="${state.pullPick === A.id}" aria-haspopup="dialog"` : ""}>${icon}${text}${stage === "pull" && LOCAL.on && !spinning ? `<span class="caret" aria-hidden="true">▾</span>` : ""}</button>${stopBtn}`;
    if (stage === "pull" && LOCAL.on) return `<span class="pick-wrap">${btn}${disabled ? "" : pullPickHTML()}</span>`;
    return stage === "grade" ? `<span class="pick-wrap">${btn}${disabled ? "" : gradePickHTML()}</span>` : btn;
  }

  // "כמה הגשות למשוך": חלונית שנפתחת מתחת לכפתור המשיכה, כמו "כמה לבדוק". המשיכה לוקחת את ההגשות הראשונות בטבלת
  // ההגשות במודל שיש להן הגשה; משיכה בלי מספר מביאה אחר כך את כל השאר, והמספרים של מי שכבר נמשך נשמרים
  const PULL_CHIPS = [10, 25, 50, 100];
  const pullGoLabel = () => (state.pullLimit > 0 ? `משוך ${state.pullLimit}` : "משוך הכול");
  function pullPickHTML() {
    const A = cur(), n = state.pullLimit > 0 ? state.pullLimit : 0;
    if (state.pullPick !== A.id || state.run[A.id]) return "";
    const known = n && !PULL_CHIPS.includes(n);
    const chip = (v, label) => `<button type="button" class="chip" data-pull-chip="${v}" aria-pressed="${n === v}">${label}</button>`;
    const again = A.pulledAt
      ? "המשיכה הזו כבר נעשתה פעם: נמשכים רק מי שההגשה שלו השתנתה מאז, ובתוכם לא יותר מהמספר שבחרת."
      : "נמשכות ההגשות הראשונות בטבלת ההגשות במודל. משיכה בלי מספר מביאה אחר כך את כל השאר, והמספרים של מי שכבר נמשך נשמרים.";
    return `<div class="grade-pick pull-pick" role="dialog" aria-label="כמה הגשות למשוך">
      <div class="pp-title">כמה הגשות למשוך?</div>
      <div class="chips pp-chips">${PULL_CHIPS.map((c) => chip(c, c)).join("")}${chip(0, "הכול")}</div>
      <label class="team-count pp-custom">או מספר אחר
        <input type="number" id="pull-limit" data-pull-limit min="1" step="1" inputmode="numeric" placeholder="למשל 30" value="${known ? n : ""}"></label>
      <p class="hint">${again}</p>
      <div class="gp-act">
        <button class="btn primary small" data-act="pull-pick-go">${ICON.pull}<span data-pull-go>${pullGoLabel()}</span></button>
        <button class="btn ghost small" data-act="pull-pick-close">ביטול</button>
      </div>
    </div>`;
  }

  function stageState(stage) {
    const A = cur(), I = info(A), run = state.run[A.id];
    if (run?.stage === stage) {
      const i = run.steps.findIndex((s) => s === "running");
      return { kind: "running", text: `${stepsOf(stage)[Math.max(i, 0)]}…` };
    }
    if (LOCAL.on && stage === "ret" && sendingHere()) return { kind: "running", text: sendProgressText() };
    if (I.done[stage]) {
      const at = { pull: A.pulledAt, grade: A.gradedAt, ret: A.returnedAt }[stage];
      return { kind: "done", text: at ? `הושלם ${when(at)}` : "הושלם" };
    }
    if (stage === "pull") return { kind: "todo", text: "עוד לא נמשכו הגשות" };
    if (stage === "grade") return I.ok.length ? { kind: "todo", text: `${I.toGrade.length} ממתינות לבדיקה` } : { kind: "idle", text: "מחכה למשיכה" };
    return I.toReturn.length ? { kind: "todo", text: `${I.toReturn.length} מוכנות להחזרה` } : { kind: "idle", text: I.ok.length ? "מחכה לבדיקה" : "מחכה למשיכה" };
  }

  function stageMark(stage, cls = "") {
    const A = cur(), done = info(A).done[stage];
    if (state.run[A.id]?.stage === stage || (LOCAL.on && stage === "ret" && sendingHere())) return `<span class="stage-mark ${cls} running">${ICON.spin}</span>`;
    const key = `${A.id}:${stage}`;
    const fresh = done && state.seenDone[key] === false;
    return `<span class="stage-mark ${cls} ${done ? "done" : ""} ${fresh ? "just-done" : ""}">${done ? CHECK_DRAW : STAGES[stage].no}</span>`;
  }

  function dotsFor(stage, I) {
    let list;
    if (stage === "pull") list = I.subs.map((s) => (s.status === "error" ? "warn" : "on"));
    if (stage === "grade") list = I.ok.map((s) => (s.status === "grading" ? "busy" : s.status === "pulled" ? "off" : "on"));
    if (stage === "ret") list = I.ok.map((s) => (s.status === "returned" ? "on" : "off"));
    const subs = stage === "pull" ? I.subs : I.ok;
    return list.map((k, i) => {
      const s = subs[i], f = dotFile(stage, s);
      const what = f?.marked ? "העבודה הבדוקה" : "ההגשה";
      return `<i class="d ${k} ${s.fresh ? "pop" : ""}" ${f ? `data-dl="${s.id}" data-stage="${stage}"` : ""}
        title="עבודה ${esc(s.id)}${s.score != null && !noGrade() ? ` · ${s.score}` : ""}${f ? `\nלחיצה כפולה מורידה את ${what}` : ""}"></i>`;
    }).join("");
  }

  // מה ריבוע מוריד: במשיכה את ההגשה, בבדיקה ובהחזרה את העבודה הבדוקה (ואם עוד אין, את ההגשה)
  function dotFile(stage, s) {
    const marked = markedFiles(s)[0], orig = origFiles(s)[0];
    return stage === "pull" ? orig : marked || orig;
  }
  function downloadDot(el) {
    const s = cur()?.subs.find((x) => x.id === el.dataset.dl), f = s && dotFile(el.dataset.stage, s);
    if (!f) return;
    const a = document.createElement("a");
    a.href = fileUrl(f, true);
    a.download = "";
    document.body.append(a);
    a.click();
    a.remove();
    toast(`מוריד את עבודה ${s.id}${f.marked ? " (בדוקה)" : ""}`, ICON.download);
  }

  function pipelineHTML() {
    const A = cur(), I = info(A);
    const nums = {
      pull: [I.subs.length, "הגשות נמשכו", I.issues ? `${I.issues} דורשות טיפול` : ""],
      grade: [I.graded.length, `מתוך ${I.ok.length} נבדקו`, (() => {
        const n = I.subs.filter(gradingFailed).length;
        return n ? `${plural(n, "בדיקה אחת נכשלה", "בדיקות נכשלו")}. "בדוק" ינסה שוב` : "";
      })()],
      ret: [I.returned.length, `מתוך ${I.ok.length} הוחזרו`, ""],
    };
    return `
      <section class="pipeline" aria-label="מסלול הבדיקה">
        ${["pull", "grade", "ret"].map((st, idx) => {
          const S = STAGES[st], ss = stageState(st);
          return `
          <article class="stage" data-state="${ss.kind}">
            ${idx ? `<span class="stage-arrow" aria-hidden="true">${ICON.chev}</span>` : ""}
            <header class="stage-top">
              ${stageMark(st)}
              <div>
                <h2>${stageName(st)}</h2>
                <p class="stage-status ${ss.kind}">${ss.kind === "running" ? ICON.spin : ""}${esc(ss.text)}</p>
              </div>
            </header>
            <div class="stage-count num">${nums[st][0]}<small>${nums[st][1]}</small></div>
            <div class="dots" aria-label="כל ריבוע הוא עבודה. לחיצה כפולה מורידה אותה">${dotsFor(st, I)}</div>
            ${st === "pull" ? pullBarHTML(true) : ""}
            ${nums[st][2] ? `<p class="stage-warn">${ICON.warn}${nums[st][2]}</p>` : ""}
            <footer class="stage-foot">
              ${stageButton(st)}
              <a class="link" href="#${S.route}">הנחיות והגדרות</a>
            </footer>
          </article>`;
        }).join("")}
      </section>`;
  }

  // ההורדות של עבודה אחת: הקבצים המקוריים שהסטודנט הגיש והעבודה אחרי הבדיקה, עם ההערות
  function downloadsHTML(s) {
    const orig = origFiles(s), marked = markedFiles(s);
    const link = (f, label) => `<a class="btn secondary small" href="${fileUrl(f, true)}" download>${ICON.download}${esc(label)}</a>`;
    return `<div class="dl-group">
        <span class="dl-label">ההגשה</span>
        ${orig.map((f) => link(f, orig.length > 1 ? `הגשה (${f.name})` : "הורד את ההגשה")).join("") || `<span class="muted">אין קובץ</span>`}
      </div>
      <div class="dl-group">
        <span class="dl-label">אחרי בדיקה</span>
        ${marked.map((f) => link(f, marked.length > 1 ? `בדוקה (${f.name})` : "הורד את העבודה הבדוקה")).join("")
          || `<span class="btn secondary small" aria-disabled="true">${ICON.clock}${s.score != null ? "אין עבודה מסומנת" : "עוד לא נבדקה"}</span>`}
      </div>`;
  }

  function runStepsHTML(stage) {
    const A = cur(), I = info(A), run = state.run[A.id];
    const S = { ...STAGES[stage], steps: stepsOf(stage) };
    const live = run?.stage === stage ? run.steps : LOCAL.on && stage === "ret" && sendingHere() ? ["done", "running", "pending"] : null;
    const done = I.done[stage] || (stage === "pull" && A.pulledAt);
    const gradedNow = I.graded.length;
    const marks = I.graded.reduce((a, s) => a + (s.q || []).filter((v, i) => v < rubric().questions[i]?.pts).length, 0);
    const results = {
      pull: [`ZIP מ-${when(A.pulledAt)}`, "ה-ZIP שלם ונשמר במחשב שמשך", `${I.files} קבצים`, `${I.subs.length} הגשות, לכל הגשה מספר קבוע`],
      grade: noGrade(A) ? [`${rubric().questions.length} סעיפים`, `${gradedNow} עבודות`, `${marks} סעיפים עם מה לתקן`, `${gradedNow} עבודות עם הערות`]
        : [`${rubric().questions.length} שאלות, ${A.maxGrade || 100} נקודות`, `${gradedNow} עבודות`, `${marks} הורדות ניקוד`, `ממוצע ${avg(I.graded.map((s) => s.score)) ?? "—"}`],
      ret: [`${I.returned.length} עבודות מסומנות`, `${I.returned.length} עבודות עלו`, "מודל קלט את אותו מספר קבצים"],
    }[stage];
    return `
      <ol class="run-steps" aria-label="שלבי הריצה">
        ${S.steps.map((name, i) => {
          const st = live ? live[i] : done ? "done" : "pending";
          return `<li class="${st}">
            <span class="rs-icon">${st === "done" ? ICON.check : st === "running" ? ICON.spin : `<span>${i + 1}</span>`}</span>
            <span class="rs-text"><b>${stage === "grade" && noGrade(A) && i === 3 ? "שמירת ההערות" : name}</b><small>${st === "done" ? esc(live && stage === "pull" ? run.notes?.[i] || "הושלם" : results[i])
              : st === "running" ? esc(stage === "pull" && run?.stage === "pull" ? pullView(run.pull).text : "רץ עכשיו…") : "ממתין"}</small></span>
          </li>`;
        }).join("")}
      </ol>`;
  }

  function stageHeroHTML(stage) {
    const S = STAGES[stage], ss = stageState(stage);
    return `
      <section class="stage-hero" data-state="${ss.kind}">
        ${stageMark(stage, "lg")}
        <div class="sh-text">
          <p class="sh-kicker">שלב ${S.no} מתוך 3</p>
          <h1>${stageName(stage)}</h1>
          <p>${stageDesc(stage)}</p>
        </div>
        <div class="sh-side">
          <span class="stage-status ${ss.kind}">${ss.kind === "running" ? ICON.spin : ss.kind === "done" ? ICON.check : ""}${esc(ss.text)}</span>
          ${stageButton(stage, { big: true })}
        </div>
      </section>
      ${stage === "pull" ? `${readyPanelHTML("pull")}${pullBelow() ? "" : pullBarHTML()}` : ""}
      ${runStepsHTML(stage)}`;
  }

  // ---------- מד ההתקדמות של המשיכה ----------
  // השרת אומר באיזה שלב המשיכה (GET /api/pull, dashboard/actions.py PullProgress), וכאן הופכים את זה לאחוזים:
  // הורדה 0-60 (לפי גודל ההורדה הקודמת, אם יש), בדיקת ה-ZIP 60-70, חילוץ 70-90, מספור 90-100
  // בין שני סימני כיוון (LRI…PDI), כדי ש-"600 MB" לא יתהפך בתוך משפט בעברית
  const size = (b) => `⁦${b >= 1e9 ? `${(b / 1e9).toFixed(1)} GB` : `${Math.round(b / 1e6)} MB`}⁩`;
  const LONG_WAIT = "לא סוגרים את כרום ולא מכבים את המחשב. ZIP גדול ממודל יכול לקחת כמה דקות.";
  const HERE = "מכאן הכול קורה במחשב הזה, בלי מודל. אפשר לעבור לחלון אחר.";
  // כמה זמן נשאר, מ-eta_s שהשרת מחשב לפי הקצב של השלב עד עכשיו. אחרי ההורדה יש עוד חילוץ ומספור, בערך דקה
  const left = (sec) => (sec == null ? "" : sec < 50 ? "נשארה פחות מדקה" : `נשארו בערך ${Math.round(sec / 60)} דקות`);
  function pullView(p = {}) {
    const v = pullPhase(p), eta = left(p.eta_s);
    if (!eta) return v;
    const tail = v.step === 0 ? ` להורדה, ואחריה עוד כדקה במחשב` : "";
    return { ...v, text: `${v.text} · ${eta}${tail}`, soon: p.eta_s < 50 ? "פחות מדקה" : `עוד ${Math.round(p.eta_s / 60)} דק'` };
  }
  function pullPhase(p) {
    // האחוז מבודד גם הוא: אחרי "ZIP" הדפדפן היה מצמיד אותו למילה האנגלית ומזיז אותו
    const f = p.total ? Math.min(p.done / p.total, 1) : 0, pct = `⁦${Math.round(100 * f)}%⁩`;
    switch (p.phase) {
      case "paste": return { step: 0, pct: null, short: "מחכה להדבקה במודל…", text: "מחכה שתדביקו את הסקריפט בעמוד ההגשות במודל", hint: "ההורדה מתחילה ברגע שמדביקים, והחלקים נספרים כאן לבד. אחרי 10 דקות בלי הדבקה ההמתנה נגמרת." };
      case "connect": return { step: 0, pct: null, short: "בודק חיבור למודל…", text: "בודק שהתוסף של Claude בכרום מחובר ושכרום מחובר למודל (בדרך כלל עד דקה)…", hint: LONG_WAIT };
      case "claude": return { step: 0, pct: null, short: "Claude פותח את מודל…", text: "Claude פותח את מודל בכרום ומכין את ההורדה (בדרך כלל עד דקה)…", hint: LONG_WAIT };
      case "download": return {
        step: 0, pct: p.total ? Math.round(Math.min(58, 60 * f)) : null, short: "מוריד ממודל…",
        text: p.total ? `מוריד ממודל: ${size(p.done)} מתוך כ-${size(p.total)}` : `מוריד ממודל: ${size(p.done)} עד עכשיו`,
        hint: p.total ? LONG_WAIT : `${LONG_WAIT} זו ההורדה הראשונה של המטלה, אז עוד לא ידוע כמה גדול ה-ZIP.`,
      };
      // הורדה בחלקים (moodle/download_parts.js): כל חלק נשמר בהורדות כשהוא מגיע, והשרת סופר כמה כבר הגיעו
      case "parts": return {
        step: 0, pct: p.total ? Math.round(Math.min(58, 60 * f)) : null, short: "מוריד ממודל…",
        text: p.total ? `מוריד ממודל בחלקים: ${p.done} מתוך ${p.total} חלקים הגיעו` : `מוריד ממודל בחלקים: ${p.done} חלקים הגיעו עד עכשיו`,
        hint: LONG_WAIT,
      };
      case "check": return { step: 1, pct: Math.round(60 + 10 * f), short: "בודק את ה-ZIP…", text: `בודק שה-ZIP שלם: ${pct}%`, hint: HERE };
      case "extract": return { step: 2, pct: Math.round(70 + 20 * f), short: "מחלץ…", text: `מחלץ את ה-ZIP: ${pct}%`, hint: HERE };
      case "worksheet": return { step: 3, pct: 99, short: "מוריד את גיליון הציונים…", text: "מוריד ממודל את גיליון הציונים (בדרך כלל עד דקה)…", hint: LONG_WAIT };
      case "number": return { step: 3, pct: Math.round(90 + 10 * f), short: "ממספר הגשות…", text: `ממספר הגשות: ${p.done} מתוך ${p.total}`, hint: HERE };
      default: return { step: 0, pct: 1, short: "מתחיל…", text: "מתחיל משיכה ממודל…", hint: LONG_WAIT };
    }
  }
  function elapsed(since) {
    const sec = Math.max(0, Math.round((Date.now() - since) / 1000));
    return `${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, "0")}`;
  }
  // מה שהשרת אמר עכשיו → השלבים, הטקסט על הכפתור והמד
  function showPull(run, p) {
    run.pull = p;
    const v = pullView(p);
    run.steps = STAGES.pull.steps.map((_, i) => (i < v.step ? "done" : i === v.step ? "running" : "pending"));
    run.notes = ["הורד ממודל"];
    run.progress = [v.short, v.pct == null ? "" : `${v.pct}%`, v.soon ? `· ${v.soon}` : ""].filter(Boolean).join(" ");
  }
  // "משוך" בסקריפט: מה עושים בעמוד של מודל, צעד אחרי צעד. הלחיצה על הכפתור מעתיקה, פותחת את העמוד ומתחילה לחכות
  // המקשים ב-Chrome: ב-Mac אין F12 לכלי המפתחים (Option+Cmd+J פותח ישר את ה-Console), ומדביקים ב-Cmd+V
  const OPEN_CONSOLE = IS_MAC
    ? "בלשונית של מודל שנפתחה: לוחצים <kbd>Option</kbd>+<kbd>Cmd</kbd>+<kbd>J</kbd>. נפתחת הלשונית <b>Console</b>."
    : "בלשונית של מודל שנפתחה: לוחצים <kbd>F12</kbd> ובוחרים בלשונית <b>Console</b>.";
  const PASTE_KEYS = IS_MAC ? "<kbd>Cmd</kbd>+<kbd>V</kbd>" : "<kbd>Ctrl</kbd>+<kbd>V</kbd>";
  const PASTE_STEPS = `<ol class="paste-steps">
      <li>${OPEN_CONSOLE}</li>
      <li>מדביקים (${PASTE_KEYS}) ולוחצים <kbd>Enter</kbd>. בפעם הראשונה Chrome מבקש להקליד <span class="ltr">allow pasting</span> ואז <kbd>Enter</kbd>, ומדביקים שוב.</li>
      <li>אם Chrome שואל אם לאפשר לאתר להוריד כמה קבצים: מאשרים.</li>
      <li>פס בראש העמוד של מודל מראה את ההתקדמות. לא סוגרים את הלשונית עד שהוא ירוק. כאן הכול ממשיך לבד.</li>
    </ol>`;
  // איפה נפתחים הסקריפט וההתקדמות (אורי, 2026-12-28: "לחצתי והכול נפתח מתחתיי"): מי שלחץ "משוך" בכפתור שליד שדה
  // הקישור, בתחתית העמוד של מטלה שעוד אין בה הגשות, רואה אותם מתחת לכפתור הזה. עד אז הם נפתחו רק בראש העמוד,
  // מחוץ למסך, ונראה שהלחיצה לא עשתה כלום. מי שלחץ בכפתור שבראש העמוד רואה אותם שם, כמו קודם
  const pullBelow = () => state.pullBelow && route() === "/pull" && state.tab.pull === "list" && !!cur() && !info(cur()).subs.length;
  const showPullPanel = () => requestAnimationFrame(() => $(".pull-script, .pull-progress:not(.compact)")?.scrollIntoView({ block: "nearest", behavior: "smooth" }));
  function pullScriptHTML() {
    const A = cur(), s = state.pullScript;
    if (!A || !s || s.assignmentId !== A.id || s.started) return "";
    const what = s.since ? "רק הגשות שהשתנו מאז המשיכה הקודמת" : "את כל ההגשות";
    return `<section class="panel report send-panel pull-script" aria-live="polite">
      <div class="panel-head"><h3>משיכה ממודל: הסקריפט מוכן</h3><span class="meta">יוריד ${what}${s.limit ? `, עד ${s.limit} סטודנטים` : ""}</span></div>
      <div class="panel-body">
        <p class="send-line"><b>לחיצה אחת מעתיקה את הסקריפט ופותחת את עמוד ההגשות במודל. אחריה:</b></p>
        ${PASTE_STEPS}
        <div class="gp-act">
          <button class="btn primary" data-act="pull-script-go">${ICON.pull}העתק את הסקריפט ופתח את מודל</button>
          <button class="btn ghost" data-act="pull-script-close">ביטול</button>
        </div>
        <p class="hint">הסקריפט רק מוריד, בחיבור שלך למודל. הוא לא משנה ציון, הגשה או הגדרה, ו-Claude לא פותח את מודל.</p>
      </div>
    </section>`;
  }
  function pullBarHTML(compact = false) {
    const A = cur(), run = A && state.run[A.id];
    if (run?.stage !== "pull") return compact ? "" : pullScriptHTML();
    const v = pullView(run.pull), known = v.pct != null;
    const paste = run.pull?.phase === "paste" && state.pullScript?.assignmentId === A.id ? `${PASTE_STEPS}
        <div class="gp-act">
          <button class="btn small" data-act="pull-script-copy">העתק שוב</button>
          <a class="btn small" href="${esc(state.pullScript.url)}" target="_blank" rel="noopener">פתח שוב את מודל</a>
          <button class="btn ghost small" data-act="pull-script-cancel">ביטול</button>
        </div>` : "";
    const bar = `<div class="send-bar ${known ? "" : "indet"}" role="progressbar" aria-label="התקדמות המשיכה" aria-valuemin="0" aria-valuemax="100"
      ${known ? `aria-valuenow="${v.pct}"` : ""}><i style="width:${known ? v.pct : 30}%"></i></div>`;
    if (compact) return `<div class="pull-progress compact">${bar}<p>${known ? `<b class="num">${v.pct}%</b>` : ""}${esc(v.text)}</p></div>`;
    return `<section class="panel report send-panel pull-progress" aria-live="polite">
      <div class="panel-head"><h3>המשיכה רצה${known ? ` · <span class="num">${v.pct}%</span>` : ""}</h3><span class="meta num">עברו ${elapsed(run.startedAt)} דקות</span></div>
      <div class="panel-body">
        <p class="send-line">${ICON.spin}<b>${esc(v.text)}</b></p>
        ${bar}
        ${paste}
        <p class="hint">${esc(v.hint)}</p>
      </div>
    </section>`;
  }

  function tabsHTML(stage) {
    return `<div class="tabs" role="tablist">
      ${STAGES[stage].tabs.map(([k, label]) => `<button role="tab" class="tab" id="tab-${stage}-${k}" aria-selected="${state.tab[stage] === k}" data-tab="${stage}:${k}">${label}</button>`).join("")}
    </div>`;
  }

  // ---------- לוח המשימות: השלב הזה בכל המטלות של הקורס, כמו שהוא בתיקיית OneDrive ----------
  // משיכה והחזרה הולכות לפי מטלה: לכל אחת אחראי/ת (A.owners, moodle/claims.py). בדיקה הולכת לפי עבודה (s.claim)
  const TASK_STAGE = { pull: "pull", ret: "return" };
  const ownerOf = (A, stage) => (TASK_STAGE[stage] && A.owners?.[TASK_STAGE[stage]]) || null;

  function ownerCell(A, stage) {
    const o = ownerOf(A, stage), mine = !!o && o.who === myName(), can = LOCAL.me?.set;
    const btn = (act, label, kind) => `<button class="btn ${kind} small" data-act="${act}" data-id="${A.id}" data-stage="${stage}">${label}</button>`;
    if (o) {
      return `<span class="claim ${mine ? "mine" : ""}" title="${esc(`לקח/ה ${when(o.at)}`)}">${mine ? "שלך" : esc(o.who)}</span>`
        + (can ? (mine ? btn("task-release", "שחרר", "ghost") : btn("task-take", "העבר אליי", "ghost")) : "");
    }
    return can ? btn("task-take", "קח", "secondary") : `<span class="muted">—</span>`;
  }

  // מי בודק כמה במטלה: "מתן 12 · אורי 8"
  function peopleHTML(A) {
    const by = {};
    A.subs.forEach((s) => { if (s.claim) by[s.claim.who] = (by[s.claim.who] || 0) + 1; });
    const list = Object.entries(by).sort((x, y) => y[1] - x[1]);
    if (!list.length) return `<span class="muted">אף אחד עוד לא לקח</span>`;
    return list.map(([who, c]) => `<span class="claim ${who === myName() ? "mine" : ""}">${who === myName() ? "שלך" : esc(who)} <b class="num">${c}</b></span>`).join(" ");
  }

  function progressHTML(done, total) {
    const pct = total ? Math.round((100 * done) / total) : 0;
    return `<span class="prog"><span class="track"><i style="width:${pct}%"></i></span><b class="num">${done}<small>/${total}</small></b></span>`;
  }

  function boardHTML(stage) {
    if (!LOCAL.on) return "";
    const all = D.assignments.filter((a) => a.courseId === state.courseId);
    const list = stage === "pull" ? all : all.filter((A) => A.subs.length);
    const bare = list.length > 0 && list.every(noGrade);   // קורס של "רק הערות": בלי עמודת ממוצע
    const rows = list.map((A) => {
      const I = info(A), sel = A.id === state.assignmentId;
      const busy = (A.warnings || []).find((w) => w.startsWith(stage === "ret" ? "העלאה בתהליך" : "משיכה בתהליך"));
      let cells;
      if (stage === "pull") {
        cells = `<td>${A.empty ? `<span class="muted">עוד לא נמשכה</span>` : `<b class="num">${I.subs.length}</b> הגשות<small class="sub">נמשכה ${esc(when(A.pulledAt))}</small>`}
            ${busy ? `<span class="flag">${esc(busy)}</span>` : ""}</td>
          <td class="claim-cell">${ownerCell(A, stage)}</td>`;
      } else if (stage === "grade") {
        const free = I.toGrade.filter((s) => !s.claim).length;
        const St = statOfAssignment(A);
        cells = `<td>${progressHTML(I.graded.length, I.ok.length)}</td>
          ${bare ? "" : `<td class="num">${St?.counts?.graded && !noGrade(A) ? fmt(St.grade.mean) : `<span class="muted">—</span>`}</td>`}
          <td class="col-hide-sm">${peopleHTML(A)}</td>
          <td>${free ? `<b class="num">${free}</b> פנויות` : `<span class="muted">${I.toGrade.length ? "הכל נלקח" : "הכל נבדק"}</span>`}</td>`;
      } else {
        cells = `<td>${I.toReturn.length ? `<b class="num">${I.toReturn.length}</b> מוכנות` : `<span class="muted">${I.graded.length ? "אין חדשות" : "עוד לא נבדקו"}</span>`}
            ${busy ? `<span class="flag">${esc(busy)}</span>` : ""}</td>
          <td class="col-hide-sm">${progressHTML(I.returned.length, I.ok.length)}</td>
          <td class="claim-cell">${ownerCell(A, stage)}</td>`;
      }
      return `<tr class="clickable ${sel ? "sel" : ""}" data-assign="${A.id}" tabindex="0" ${sel ? 'aria-current="true"' : ""}><td><b>${esc(A.title)}</b></td>${cells}</tr>`;
    }).join("");
    const head = {
      pull: "<th>בתיקייה</th><th>אחראי/ת</th>",
      grade: `<th>נבדקו</th>${bare ? "" : "<th>ממוצע</th>"}<th class="col-hide-sm">מי בודק</th><th>מה נשאר לקחת</th>`,
      ret: `<th>להעלאה</th><th class="col-hide-sm">הוחזרו</th><th>אחראי/ת</th>`,
    }[stage];
    // מה עוד יש לעשות בשלב הזה, בכל הקורס
    const todo = {
      pull: () => {
        const notYet = all.filter((A) => A.empty).length, noOwner = all.filter((A) => !ownerOf(A, "pull")).length;
        return [`${notYet} עוד לא נמשכו`, `${noOwner} בלי אחראי/ת`];
      },
      grade: () => {
        const free = list.reduce((n, A) => n + info(A).toGrade.filter((s) => !s.claim).length, 0);
        const mine = list.reduce((n, A) => n + info(A).toGrade.filter(isMine).length, 0);
        return [`${free} עבודות פנויות לקחת`, `${mine} שלך מחכות לבדיקה`];
      },
      ret: () => {
        const ready = list.reduce((n, A) => n + info(A).toReturn.length, 0);
        return [`${ready} עבודות מוכנות להעלאה`, `${list.filter((A) => info(A).toReturn.length && !ownerOf(A, "ret")).length} מטלות בלי אחראי/ת`];
      },
    }[stage]();
    const empty = `<tr><td colspan="4"><div class="empty slim">${stage === "pull" ? "אין מטלות בקורס." : "עוד אין מטלות שנמשכו בקורס הזה."}</div></td></tr>`;
    return `<section class="panel board" aria-label="${esc(stageName(stage))} בכל המטלות">
      <div class="panel-head">
        <h2>${esc(stageName(stage))} בכל המטלות</h2>
        <div class="stats">${todo.map((t) => `<span>${esc(t)}</span>`).join("")}</div>
        <span class="meta end">מתעדכן לבד מתיקיית OneDrive · לחיצה על שורה בוחרת מטלה</span>
      </div>
      ${LOCAL.me && !LOCAL.me.set && stage !== "grade" ? `<p class="board-note">כדי לקחת משימות צריך שם: בוחרים אותו בשלב "${stageName("grade")}".</p>` : ""}
      <div class="table-wrap"><table class="board-table">
        <thead><tr><th>מטלה</th>${head}</tr></thead>
        <tbody>${rows || empty}</tbody>
      </table></div>
    </section>`;
  }

  // ---------- Tables ----------
  function statusPill(s) { return `<span class="status ${s.status}">${STATUS[s.status]}</span>`; }
  function who(s) {
    // אין שמות: רק מספר ההגשה, כמו בתיקייה
    return `<div class="who"><span class="ini num">${esc(String(s.id).slice(-2))}</span><div><b>${esc(s.name)}</b></div></div>`;
  }
  function scoreHTML(s) {
    if (noGrade()) return s.score == null ? `<span class="score none">—</span>` : `<span class="ok-count num" title="${okText(s)}">${s.q?.length ? `${okCount(s)}<small>/${s.q.length}</small>` : "נבדקה"}</span>`;
    if (s.score == null) return `<span class="score none">—</span>`;
    return `<span class="score ${s.score < 60 ? "low" : ""}">${s.score}</span>`;
  }
  function searchBox(stage) {
    return `<label class="search">${ICON.search}<span class="sr">חיפוש הגשה</span><input type="search" id="q-${stage}" data-query="${stage}" value="${esc(state.query[stage])}" placeholder="חיפוש לפי מספר הגשה"></label>`;
  }
  const matches = (s, q) => !q.trim() || s.name.includes(q.trim()) || s.studentId.includes(q.trim());

  function emptyPulled() {
    const A = cur();
    const idField = A.empty ? `
      <div class="field moodle-id"><label for="moodle-id">הקישור למטלה במודל, או רק המספר שאחרי <span dir="ltr">id=</span></label>
        <input id="moodle-id" dir="ltr" inputmode="url" autocomplete="off" data-moodle-id="${A.id}" value="${esc(state.moodleDraft[A.id] || "")}" placeholder="https://moodle.bgu.ac.il/moodle/mod/assign/view.php?id=…"></div>` : "";
    const lead = A.empty
      ? `${esc(A.title)} עוד לא נמשכה. בפעם הראשונה המערכת צריכה לדעת איזו מטלה במודל זו: מדביקים כאן את הקישור לעמוד המטלה. מהפעם הבאה הוא כבר שמור.`
      : "";
    // מה עושים, בשלוש שורות: מי שנכנס בפעם הראשונה צריך לדעת רק את זה
    const byScript = !!LOCAL.health?.pullByScript;  // Claude לא פותח את מודל: האדם מדביק סקריפט בעמוד ההגשות
    const how = `<ol class="how-to">
        <li>${byScript ? "כרום פתוח ומחובר למודל" : "כרום פתוח, עם התוסף Claude in Chrome. ההתחברות למודל קורית לבד"}</li>
        <li>לוחצים "משוך הגשות" פעם אחת${A.empty ? ", אחרי שהדבקתם את הקישור" : ""}${byScript ? ". ההוראות והסקריפט נפתחים כאן למטה" : ""}</li>
        <li>מחכים לבר: הוא מראה כמה נשאר. ההגשות נכנסות לתיקייה המשותפת ומופיעות כאן לכל הצוות</li>
      </ol>`;
    return `<div class="empty"><strong>עוד אין הגשות במטלה הזו</strong>${lead}${how}${idField}
      <div class="empty-act">${stageButton("pull")}${moodleLink(A)}<button class="btn secondary" data-act="open-inbox">${ICON.folder}פתח את תיקיית ההורדות</button></div></div>`;
  }

  // מה קרה במשיכה האחרונה (בגרסה המחוברת)
  function pullReportHTML() {
    // אזהרות מהתיקייה: משיכה שרצה עכשיו אצל מישהו אחר, או עותק כפול של טבלת המפתח
    const warnings = (LOCAL.on && cur()?.warnings) || [];
    const rule = warnings.length ? `<div class="banner warn">${ICON.warn}<div>${warnings.map((w) => `<div>${esc(w)}</div>`).join("")}</div></div>` : "";
    const r = LOCAL.report;
    if (!LOCAL.on || !r || r.assignmentId !== state.assignmentId) return rule;
    const lines = [...(r.notes || []), ...(r.result?.problems || []).map((p) => `דורשת טיפול: ${p}`)];
    return `<section class="panel report">
      <div class="panel-head"><h3>המשיכה האחרונה</h3><span class="meta">${when(r.pulled_at)}</span><span class="end tag ${r.result?.total ? "ok" : ""}">${esc(r.summary)}</span></div>
      ${lines.length ? `<ul class="report-lines">${lines.map((l) => `<li>${esc(l)}</li>`).join("")}</ul>` : ""}
    </section>${rule}`;
  }

  // ---------- שלב 3 בגרסה המחוברת: העלאה למודל ----------
  // ההעלאה עצמה (Claude in Chrome) רצה בשרת, ברקע. כאן: חלון אישור, התקדמות, עצירה והמשך
  const sendHere = () => {
    const A = cur(), S = LOCAL.sending;
    return !!(A && S && S.course === A.courseFolder && S.assignment === A.folder);
  };
  const sendingHere = () => sendHere() && !!LOCAL.sending.running;
  function sendProgressText() {
    const S = LOCAL.sending;
    if (S.by_script && S.script_state === "paste") return "מחכה להדבקה במודל";
    if (S.phase === "verify") return "בודק מול מודל…";
    if (S.phase === "grades") return "מעלה את הציונים למודל…";
    return `מעלה קובץ ${Math.min((S.done || 0) + 1, S.total || 1)} מתוך ${S.total}…`;
  }
  const numList = (items, max = 20) => (items.length > max ? `${items.slice(0, max).join(", ")} ועוד ${items.length - max}` : items.join(", "));
  // "mismatch" (Moodle imported, the numbers are off) and "stale" are not here on purpose: a person checks Moodle
  // and prepares again, so nothing is imported twice by one click (tests/moodle/test_send_run.py checks this list)
  const RESUMABLE = ["needs_login", "user", "error"];

  // חלון ההעלאה (upload-window.js): נפתח מעל העמוד שבו לחצו. מערכת במחשב שעוד לא מכינה ברקע (עד שתתעדכן) מעלה כמו
  // קודם, בלוח שבתחתית עמוד ההחזרה (sendPanelHTML)
  const uploadWindow = () => !!(LOCAL.health?.uploadWindow && window.BodekUpload);
  function openUploadWindow(A, only = "") {
    window.BodekUpload.open({
      api, copy: copyText, toast: (m) => toast(m, ICON.warn), course: A.courseFolder, assignment: A.folder, title: A.title,
      courseTitle: D.courses.find((c) => c.id === A.courseId)?.name || "",
      started(job) { LOCAL.sending = job; LOCAL.stopping = false; render(); followSend(); },
    }, only);
  }
  // אחרי רענון: החלון שהיה פתוח בלשונית הזו חוזר, כל עוד ההכנה או ההעלאה שלו חיות
  function reopenUpload(data) {
    if (!uploadWindow() || window.BodekUpload.isOpen()) return;
    const live = [data.preparing, data.sending].find((j) => j?.running || j?.batch);
    const A = live && D.assignments.find((a) => a.courseFolder === live.course && a.folder === live.assignment);
    if (A && window.BodekUpload.wasOpen(A.courseFolder, A.folder)) openUploadWindow(A);
  }

  function sendPanelHTML() {
    if (!LOCAL.on || uploadWindow()) return "";
    const A = cur(), S = LOCAL.sending, b = LOCAL.batch;
    if (S?.running) {
      if (!sendHere()) return `<div class="banner">${ICON.spin}<div>העלאה למודל רצה עכשיו במטלה אחרת. אפשר להכין העלאה חדשה כשהיא תסתיים.</div></div>`;
      const pct = S.total ? Math.round((100 * (S.done || 0)) / S.total) : 0;
      if (S.by_script && S.script_state === "paste") {
        const sc = LOCAL.sendScript?.batchId === (S.batch_id || "") ? LOCAL.sendScript : null;
        return `<section class="panel report send-panel" aria-live="polite">
        <div class="panel-head"><h3>${S.dry_run ? "בדיקה יבשה מול מודל" : S.phase === "grades" ? "העלאת ציונים למודל" : "העלאה למודל"}: הסקריפט מוכן</h3><span class="end tag warn">מחכה שתדביקו</span></div>
        <div class="panel-body">
          <p class="send-line">${ICON.spin}<b>${sc ? "לחיצה אחת מעתיקה את הסקריפט ופותחת את עמוד ההגשות במודל. אחריה:" : "ההעלאה מחכה לסקריפט, אבל העמוד נטען מחדש והסקריפט כבר לא כאן. מבטלים ולוחצים שוב על כפתור ההעלאה."}</b></p>
          ${sc ? UPLOAD_PASTE_STEPS : ""}
          <div class="gp-act">
            ${sc ? `<button class="btn primary" data-act="send-script-go">${ICON.upload}העתק את הסקריפט ופתח את מודל</button>
            <button class="btn small" data-act="send-script-copy">העתק שוב</button>` : ""}
            <button class="btn ghost" data-act="send-stop" ${LOCAL.stopping ? "disabled" : ""}>ביטול</button>
          </div>
          <p class="hint">${S.dry_run ? "בבדיקה יבשה הסקריפט בודק את הטופס של מודל ומצרף את הקובץ הראשון, בלי לייבא. שום דבר לא משתנה במודל." : "הסקריפט מעלה רק את מה שאישרת (קובצי ה-ZIP, ואחריהם הציונים), למטלה הזו בלבד, בחיבור שלך למודל. הוא לא משנה שום הגדרה, ו-Claude לא פותח את מודל."} אחרי 10 דקות בלי הדבקה ההמתנה נגמרת, ושום דבר לא עולה.</p>
        </div>
      </section>`;
      }
      return `<section class="panel report send-panel" aria-live="polite">
        <div class="panel-head"><h3>${S.phase === "grades" ? "העלאת ציונים למודל" : "העלאה למודל"}</h3>${S.phase === "grades" ? "" : `<span class="end tag">${S.done || 0} מתוך ${S.total} הועלו</span>`}</div>
        <div class="panel-body">
          <p class="send-line">${ICON.spin}<b>${sendProgressText()}</b></p>
          <div class="send-bar" role="progressbar" aria-label="התקדמות ההעלאה" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}"><i style="width:${pct}%"></i></div>
          ${S.by_script ? `<p class="hint">הסקריפט רץ בלשונית של מודל: לא סוגרים אותה עד שהפס שבראשה ירוק.</p>` : ""}
          ${LOCAL.stopping ? `<p class="hint">ביקשת לעצור: ההעלאה תיעצר אחרי הקובץ הנוכחי.</p>` : ""}
          ${S.phase === "grades" ? "" : `<div class="send-actions"><button class="btn secondary" data-act="send-stop" ${LOCAL.stopping ? "disabled" : ""}>עצור אחרי הקובץ הנוכחי</button></div>`}
        </div>
      </section>`;
    }
    if (b && b.assignmentId === A.id) {
      const notes = [];
      if (b.not_approved?.length) notes.push(`לידיעה: ${b.not_approved.length} מהן עוד לא סומנו כמאושרות${noGrade(A) ? "" : " בקובצי הציונים"}.`);
      if (b.too_big?.length) notes.push(`גדולות מדי ולא ייכללו: ${numList(b.too_big)}`);
      if (b.resubmitted?.length) notes.push(`הוגשו מחדש אחרי הבדיקה ולא ייכללו: ${numList(b.resubmitted)}`);
      const noteList = notes.length ? `<ul class="report-lines send-notes">${notes.map((n) => `<li>${esc(n)}</li>`).join("")}</ul>` : "";
      if (!b.zips?.length) {
        return `<section class="panel report send-panel">
          <div class="panel-head"><h3>העלאה למודל</h3></div>
          <div class="panel-body"><p class="send-line"><b>אין עבודות חדשות להעלאה</b></p>${noteList}
            <div class="send-actions"><button class="btn secondary" data-act="send-cancel">סגור</button></div></div>
        </section>`;
      }
      return `<section class="panel report send-panel">
        <div class="panel-head"><h3>אישור העלאה למודל</h3><span class="end tag warn">ממתין לאישור</span></div>
        <div class="panel-body">
          <p class="send-line"><b>${esc(b.summary)}</b></p>
          <ul class="send-zips" dir="ltr">${b.zips.map((z) => `<li><code>${esc(z.name)}</code><span>${z.count} files, ${z.mb} MB</span></li>`).join("")}</ul>
          ${noteList}
          ${b.by_script ? `<p class="hint">אחרי האישור מקבלים סקריפט להדבקה בעמוד ההגשות במודל, והוא מעלה את הקבצים בחיבור שלך. בפעם הראשונה כדאי להתחיל ב"בדיקה יבשה": היא בודקת את הטופס של מודל ולא מייבאת כלום.</p>` : ""}
          ${b.grades ? `<p class="hint">אחרי הקבצים עולים גם ${b.grades} ציונים: ${b.by_script ? "הסקריפט מביא" : "Claude מוריד"} ממודל גיליון ציונים טרי, המערכת ממלאת אותו לפי מזהה המשתתף מאותם ציונים שב-"Grades for Moodle.csv", ומודל שומר אותם רק אם רשימת השינויים שלו תואמת בדיוק. אחרת שום ציון לא משתנה.</p>` : ""}
          <p class="send-warn">${ICON.warn}<span>${b.by_script ? "אחרי שמדביקים את הסקריפט הקבצים נכנסים למודל מיד, בלי מסך אישור נוסף." : "אחרי הלחיצה הקבצים נכנסים למודל מיד, בלי מסך אישור נוסף."}</span></p>
          <div class="send-actions">
            <button class="btn primary" data-act="send-confirm" ${LOCAL.starting ? "disabled" : ""}>${LOCAL.starting ? ICON.spin : ICON.upload}העלה למודל</button>
            ${b.by_script ? `<button class="btn secondary" data-act="send-dry" ${LOCAL.starting ? "disabled" : ""}>בדיקה יבשה</button>` : ""}
            <button class="btn secondary" data-act="send-cancel" ${LOCAL.starting ? "disabled" : ""}>ביטול</button>
          </div>
        </div>
      </section>`;
    }
    const g = LOCAL.gradesAsk;
    if (g && g.assignmentId === A.id) {
      return `<section class="panel report send-panel">
        <div class="panel-head"><h3>אישור העלאת ציונים</h3><span class="end tag warn">ממתין לאישור</span></div>
        <div class="panel-body">
          <p class="send-line"><b>${esc(g.summary)}</b></p>
          <p class="hint">${byScriptUpload() ? "אחרי האישור מקבלים סקריפט להדבקה בעמוד ההגשות במודל. הוא מביא ממודל את גיליון הציונים, המערכת ממלאת את הציונים לפי המספרים, והסקריפט מעלה אותו בחיבור שלך." : "Claude מוריד ממודל את גיליון הציונים, המערכת ממלאת את הציונים לפי המספרים, ו-Claude מעלה אותו."} לפני השמירה מודל מראה רשימה של כל השינויים, והם נשמרים רק אם הרשימה מראה בדיוק את מה שציפינו. אחרת שום ציון לא משתנה.</p>
          <div class="send-actions">
            <button class="btn primary" data-act="grades-confirm" ${LOCAL.starting ? "disabled" : ""}>${LOCAL.starting ? ICON.spin : ICON.upload}העלה ציונים</button>
            <button class="btn secondary" data-act="grades-cancel" ${LOCAL.starting ? "disabled" : ""}>ביטול</button>
          </div>
        </div>
      </section>`;
    }
    if (sendHere() && S.stopped && S.phase === "grades") {
      const message = S.stopped === "needs_login" ? "צריך להתחבר שוב למודל בכרום, ואז ללחוץ שוב על כפתור ההעלאה: הוא יעלה את הציונים." : `${S.message} לחיצה נוספת על כפתור ההעלאה תנסה שוב את הציונים.`;
      return `<section class="panel report send-panel">
        <div class="panel-head"><h3>העלאת הציונים נעצרה</h3></div>
        <div class="panel-body"><p class="send-line">${ICON.warn}<span>${esc(message)}</span></p></div>
      </section>`;
    }
    if (sendHere() && S.stopped) {
      const message = S.stopped === "needs_login" ? "צריך להתחבר שוב למודל בכרום. אחרי ההתחברות לוחצים 'המשך'." : S.message;
      return `<section class="panel report send-panel">
        <div class="panel-head"><h3>ההעלאה נעצרה</h3><span class="end tag warn">${S.done || 0} מתוך ${S.total} הועלו</span></div>
        <div class="panel-body">
          <p class="send-line">${ICON.warn}<span>${esc(message)}</span></p>
          ${RESUMABLE.includes(S.stopped) ? `<div class="send-actions"><button class="btn primary" data-act="send-resume" ${LOCAL.starting ? "disabled" : ""}>${ICON.redo}המשך</button></div>` : ""}
        </div>
      </section>`;
    }
    return "";
  }

  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  // העלאה בסקריפט שהאדם מדביק בעמוד של מודל (Claude לא פותח את מודל). מערכת ישנה שעוד לא יודעת מעלה כמו קודם
  const byScriptUpload = () => !!LOCAL.health?.uploadByScript;
  const UPLOAD_PASTE_STEPS = `<ol class="paste-steps">
      <li>${OPEN_CONSOLE}</li>
      <li>מדביקים (${PASTE_KEYS}) ולוחצים <kbd>Enter</kbd>. בפעם הראשונה Chrome מבקש להקליד <span class="ltr">allow pasting</span> ואז <kbd>Enter</kbd>, ומדביקים שוב.</li>
      <li>אם Chrome שואל אם לאפשר למודל גישה לרשת המקומית או לאפליקציות במחשב הזה: מאשרים. כך הסקריפט מקבל את הקבצים מהמערכת שבמחשב.</li>
      <li>פס בראש העמוד של מודל מראה את ההתקדמות. לא סוגרים את הלשונית עד שהוא ירוק. כאן הכול ממשיך לבד.</li>
    </ol>`;
  async function sendScriptCopy() {
    const sc = LOCAL.sendScript;
    if (!sc) return false;
    const ok = await copyText(sc.script);
    toast(ok ? "הסקריפט הועתק. מדביקים ב-Console של מודל." : "ההעתקה נכשלה. לוחצים שוב על הכפתור.", ok ? ICON.check : ICON.warn);
    return ok;
  }
  async function sendScriptGo() {
    const sc = LOCAL.sendScript;
    if (!sc || !(await sendScriptCopy())) return;
    window.open(sc.url, "_blank");  // בלי noopener: הסקריפט במודל שואל את המערכת דרך הלשונית הזו
  }
  // מודל לא מרשה לעמוד שלו להתחבר למחשב (Content-Security-Policy), אז הסקריפט שם שואל דרך הלשונית הזו:
  // רק מהעמוד של מודל, רק ארבע הכתובות של ההעלאה בסקריפט, והשרת בודק את האסימון של הריצה
  window.addEventListener("message", async (e) => {
    const d = e.data;
    if (!d || typeof d.bodekAsk !== "number" || typeof d.path !== "string" || !e.source) return;
    if (e.origin !== (LOCAL.health?.moodleOrigin || "https://moodle.bgu.ac.il")) return;
    if (!/^(next|zip|result|worksheet)\?[\w%.=&~+()-]*$/.test(d.path)) return;
    const out = { bodekReply: d.bodekAsk, ok: false, status: 0 };
    try {
      const post = d.method === "POST";
      const r = await fetch(BASE + "api/upload/script/" + d.path, { method: post ? "POST" : "GET", cache: "no-store",
        ...(post ? { body: d.body, headers: { "Content-Type": "text/plain" } } : {}) });
      out.ok = r.ok;
      out.status = r.status;
      out.body = await r.arrayBuffer();
    } catch (err) { /* המערכת לא ענתה: הסקריפט ינסה שוב */ }
    e.source.postMessage(out, e.origin, out.body ? [out.body] : []);
  });

  // "העלה N למודל": רק מכינים אצווה ומראים חלון אישור. שום דבר לא עולה לפני ה"כן"
  async function prepareLocalSend() {
    const A = cur();
    if (!A || state.run[A.id] || LOCAL.sending?.running) return;
    const run = (state.run[A.id] = { stage: "ret", steps: RET_LOCAL_STEPS.map(() => "pending"), progress: "מכין את הקבצים…" });
    run.steps[0] = "running";
    LOCAL.batch = null;
    render();
    try {
      const rep = await api("api/upload/prepare", { method: "POST", body: JSON.stringify({ course: A.courseFolder, assignment: A.folder, byScript: byScriptUpload() }) });
      if (!rep.zips?.length && rep.grades) LOCAL.gradesAsk = { count: rep.grades, assignmentId: A.id, summary: `כל העבודות הבדוקות כבר במודל. ${rep.grades} ציונים יעלו עכשיו.` };
      else LOCAL.batch = { ...rep, assignmentId: A.id };
      delete state.run[A.id];
      render();
    } catch (e) {
      delete state.run[A.id];
      render();
      toast(e.message, ICON.warn);
    }
  }

  // "העלה ציונים": שואלים את השרת כמה ציונים יעלו ומראים חלון אישור. שום ציון לא עולה לפני ה"כן"
  async function prepareLocalGrades() {
    const A = cur();
    if (!A) return;
    try {
      const g = await api(`api/grades?course=${encodeURIComponent(A.courseFolder)}&assignment=${encodeURIComponent(A.folder)}`);
      if (g.uploading) toast(`${g.uploading} מעלה את המטלה הזו עכשיו.`, ICON.warn);
      else if (!g.count) toast("אין ציונים חדשים להעלאה.", ICON.check);
      else LOCAL.gradesAsk = { ...g, assignmentId: A.id };
    } catch (e) {
      toast(e.message, ICON.warn);
    }
    render();
  }

  async function startLocalGrades() {
    const A = cur();
    if (!A || LOCAL.starting || LOCAL.sending?.running) return;
    LOCAL.starting = true;
    render();
    try {
      const rep = await api("api/grades/start", { method: "POST", body: JSON.stringify({ course: A.courseFolder, assignment: A.folder, byScript: byScriptUpload() }) });
      LOCAL.sendScript = rep.script ? { script: rep.script, url: rep.url, batchId: "" } : null;
      delete rep.script;
      LOCAL.sending = rep;
      LOCAL.stopping = false;
      LOCAL.gradesAsk = null;
      render();
      followSend();
    } catch (e) {
      toast(e.message, ICON.warn);
    } finally {
      LOCAL.starting = false;
      render();
    }
  }

  // אחרי ה"כן" (או "המשך"): מתחילים, ושואלים את השרת על המצב כל 2 שניות, כמו בבדיקה
  async function startLocalSend(batchId, dryRun = false) {
    const A = cur();
    if (!A || !batchId || LOCAL.starting || LOCAL.sending?.running) return;
    LOCAL.starting = true;
    render();
    try {
      const byScript = byScriptUpload();
      const rep = await api("api/upload/start", { method: "POST", body: JSON.stringify({ course: A.courseFolder, assignment: A.folder, batchId, byScript, dryRun: byScript && dryRun }) });
      LOCAL.sendScript = rep.script ? { script: rep.script, url: rep.url, batchId } : null;
      delete rep.script;
      LOCAL.sending = rep;
      if (!dryRun) LOCAL.batch = null;  // אחרי בדיקה יבשה חלון האישור נשאר, להעלאה עצמה
      LOCAL.stopping = false;
      render();
      followSend();
    } catch (e) {
      toast(e.message, ICON.warn);
    } finally {
      LOCAL.starting = false;
      render();
    }
  }

  async function followSend() {
    if (LOCAL.polling) return;
    LOCAL.polling = true;
    let S = LOCAL.sending, shown = S?.done, failures = 0;
    try {
      while (S?.running) {
        await sleep(2000);
        try { S = await api("api/upload"); failures = 0; } catch (e) { if (++failures >= 3) throw e; continue; }
        LOCAL.sending = S;
        render();
        if (S.done !== shown) { shown = S.done; await loadLocal(); }  // כל ZIP שעלה מסמן את העבודות שלו "הוחזרה"
      }
    } catch (e) {
      toast(`אי אפשר לקבל את מצב ההעלאה: ${e.message}`, ICON.warn);
    } finally {
      LOCAL.polling = false;
      LOCAL.stopping = false;
    }
    await loadLocal();
    if (S && !S.running && !window.BodekUpload?.isOpen()) toast(S.message || (S.stopped ? "ההעלאה נעצרה" : "ההעלאה הסתיימה"), S.stopped ? ICON.warn : ICON.check);
  }

  async function stopLocalSend() {
    if (!LOCAL.sending?.running || LOCAL.stopping) return;
    LOCAL.stopping = true;
    render();
    try {
      const S = await api("api/upload/stop", { method: "POST" });
      if (!LOCAL.polling) LOCAL.sending = S;
    } catch (e) {
      LOCAL.stopping = false;
      render();
      toast(e.message, ICON.warn);
    }
  }

  // ---------- מוכנות המחשב להעלאה ----------
  // כל אחד בצוות מעלה מהמחשב שלו. "העלה N למודל" בודק קודם שהמחשב הזה מוכן (Claude Code מותקן, מחובר לחשבון שלך,
  // והכרום והמודל מחוברים), מחבר אוטומטית מה שאפשר, ורק אז עובר לחלון האישור. אותה רשימה מופיעה גם בלשונית "חיבור למודל".
  const READY_POLL_MS = 3000;
  const MOODLE_LOGIN_URL = "https://moodle.bgu.ac.il/moodle/login/index.php";
  const CHROME_EXT_URL = "https://claude.ai/chrome";
  const readyUrl = (A) => `api/ready?course=${encodeURIComponent(A.courseFolder)}&assignment=${encodeURIComponent(A.folder)}`;
  const readyAssignment = (rd) => D.assignments.find((a) => a.id === rd.assignmentId);
  const allReady = (d) => !!d && d.installed && d.logged_in && d.chrome === true && d.moodle === true;
  const newReady = (A, flow, then = "send") => ({
    assignmentId: A.id, flow, then, data: null, looping: false, fetchedAt: 0, checking: false, checkTried: false, checkError: "",
    loginTried: false, loginError: "", installAsk: false, installTried: false, installError: "",
  });

  // הלחיצה על "העלה N למודל". אם הכול כבר מוכן (גם לפי הזיכרון של 30 הדקות), ממשיכים ישר להכנה
  async function startSendFlow(then = "send") {
    const A = cur();
    if (A && uploadWindow() && sendingHere()) { openUploadWindow(A); return; }  // כבר רצה: רואים אותה
    if (!A || state.run[A.id] || LOCAL.sending?.running || LOCAL.starting || (LOCAL.rd?.flow && LOCAL.rd.assignmentId === A.id)) return;
    LOCAL.batch = null;
    LOCAL.gradesAsk = null;
    if (uploadWindow()) { openUploadWindow(A, then === "grades" ? "grades" : ""); return; }
    if (byScriptUpload()) { then === "grades" ? prepareLocalGrades() : prepareLocalSend(); return; }  // בסקריפט אין מה לבדוק ב-Claude ובכרום
    const rd = (LOCAL.rd = newReady(A, true, then));
    // הציונים: כפתור משלהם מראה "בודק שהמחשב מוכן…", וכפתור הקבצים לא מסתובב
    if (then === "send") state.run[A.id] = { stage: "ret", steps: RET_LOCAL_STEPS.map(() => "pending"), progress: "בודק שהמחשב מוכן…" };
    render();
    try {
      rd.data = await api(readyUrl(A));
    } catch (e) {
      delete state.run[A.id];
      LOCAL.rd = null;
      render();
      toast(e.message, ICON.warn);
      return;
    }
    delete state.run[A.id];
    if (allReady(rd.data)) { readyDone(rd); return; }
    render();
    readyLoop(rd);
  }

  // שואל את השרת על המוכנות כל 3 שניות כל עוד משהו קורה (התקנה, התחברות, בדיקה). בזרימה, גם מחבר את מה שחסר
  async function readyLoop(rd) {
    if (rd.looping) return;
    rd.looping = true;
    try {
      while (LOCAL.rd === rd && rd.assignmentId === state.assignmentId) {
        rd.fetchedAt = Date.now();
        const d = (rd.data = await api(readyUrl(readyAssignment(rd))));
        let acted = false;
        if (rd.flow) {
          if (allReady(d)) { readyDone(rd); break; }
          if (d.installed && !d.logged_in && !d.login_running && !rd.loginTried) { acted = true; await startReadyLogin(rd, false); }
          if (d.installed && d.logged_in && d.chrome == null && !rd.checking && !rd.checkTried) { acted = true; rd.checkTried = true; checkReady(rd); }
        }
        render();
        // עוד סיבוב אחרי שהתחברות או התקנה נגמרו: ככה רואים את התוצאה שלהן גם אם הסטטוס התעדכן באיחור
        const running = !!(d.installing || d.login_running);
        const justEnded = rd.wasRunning && !running;
        rd.wasRunning = running;
        if (!(acted || running || rd.checking || justEnded)) break;
        await sleep(READY_POLL_MS);
      }
    } catch (e) {
      rd.flow = false;
      toast(e.message, ICON.warn);
    } finally {
      rd.looping = false;
      if (rd.assignmentId !== state.assignmentId) rd.flow = false;  // עברו למטלה אחרת באמצע: לא משאירים זרימה תקועה
      render();
    }
  }

  // פותח התחברות ל-Claude בדפדפן (השרת מריץ `claude auth login`). restart: "נסה שוב"
  async function startReadyLogin(rd, restart) {
    rd.loginTried = true;
    rd.loginError = "";
    try {
      const r = await api("api/claude/login", { method: "POST", body: JSON.stringify({ restart }) });
      if (!r.started && !r.running) rd.loginError = r.message;
      if (r.running && rd.data) rd.data = { ...rd.data, login_running: true };  // עד התשובה הבאה של השרת
    } catch (e) {
      rd.loginError = e.message;
    }
    render();
    readyLoop(rd);
  }

  // רק אחרי שהאדם אישר בלחיצה
  async function startReadyInstall(rd) {
    rd.installAsk = false;
    rd.installTried = true;
    rd.installError = "";
    try {
      const r = await api("api/claude/install", { method: "POST", body: "{}" });
      if (!r.started && !r.running) rd.installError = r.message;
      if (r.running && rd.data) rd.data = { ...rd.data, installing: true };
    } catch (e) {
      rd.installError = e.message;
    }
    render();
    readyLoop(rd);
  }

  // בדיקת כרום ומודל: ריצה קצרה של Claude (כחצי דקה), בלי להעלות כלום
  async function checkReady(rd) {
    if (rd.checking) return;
    rd.checking = true;
    rd.checkError = "";
    render();
    readyLoop(rd);
    try {
      const A = readyAssignment(rd);
      rd.data = await api("api/ready/check", { method: "POST", body: JSON.stringify({ course: A.courseFolder, assignment: A.folder }) });
      if (rd.data.check_error) rd.checkError = rd.data.check_error;  // הבדיקה לא נענתה (זמן קצוב, שגיאה): מציגים את ההודעה שלה
    } catch (e) {
      rd.checkError = e.message;
    } finally {
      rd.checking = false;
      render();
    }
    readyLoop(rd);
  }

  // בלשונית "חיבור למודל": מצב המוכנות של המטלה הנוכחית, בלי לחבר שום דבר לבד
  function ensureReady() {
    const A = cur();
    let rd = LOCAL.rd;
    if (!rd || rd.assignmentId !== A.id) rd = LOCAL.rd = newReady(A, false);
    if (!rd.looping && Date.now() - rd.fetchedAt > 20000) readyLoop(rd);
    return rd;
  }

  // ---------- משיכה דרך ה-Claude של מי שלוחץ ----------
  // "משוך" עובר באותה רשימת מוכנות כמו ההעלאה: כל אחד בצוות שלוחץ מושך דרך Claude Code שמותקן ומחובר במחשב שלו,
  // והתוסף Claude in Chrome בכרום שלו. מה שחסר מותקן או מתחבר כאן (התחברות נפתחת לבד; התקנה רק אחרי "כן"),
  // וכשהכול ✓ המשיכה מתחילה בלי לחיצה נוספת. בדיקה מ-30 הדקות האחרונות מספיקה, אז במחשב מחובר זה מיידי.
  // הגשה שעוד אין לה תיקייה (הגשה ריקה, משיכה ראשונה) הולכת ישר לשרת, וגם שם require_moodle בודק את כרום ומודל
  // "משוך" (אורי, 2026-12-18): Claude לא פותח את מודל. השרת נותן את הסקריפט של המטלה ואת הכתובת של עמוד ההגשות,
  // האדם מדביק אותו ב-console שם, והמשיכה (runLocalPull, byScript) מחכה לחלקים בתיקיית ההורדות וקולטת אותם.
  // מערכת ישנה שעוד לא יודעת (אין pullByScript ב-/api/health) מושכת כמו קודם, דרך Claude בכרום
  function draftMoodleId(A) {
    const moodleId = A.empty ? parseMoodleId(state.moodleDraft[A.id]) : null;
    if (A.empty && !moodleId) {
      toast("קודם מדביקים את הקישור למטלה במודל (או את המספר שאחרי id=), ואז מושכים.", ICON.warn);
      if (route() !== "/pull") location.hash = "#/pull";  // השדה נמצא בעמוד המשיכה
      setTimeout(() => $("#moodle-id")?.focus(), 50);
      return undefined;
    }
    return moodleId;
  }
  async function startPullFlow({ full = false, limit = 0 } = {}) {
    const A = cur();
    if (!A || state.run[A.id] || !LOCAL.health?.root) return;
    if (!LOCAL.health.pullByScript) { startClaudePullFlow({ full, limit }); return; }
    const moodleId = draftMoodleId(A);
    if (moodleId === undefined) return;
    try {
      const s = await api("api/pull", { method: "POST", body: JSON.stringify({ course: A.courseFolder, assignment: A.folder, script: true, ...(moodleId && { moodleId }), ...(full && { full: true }), ...(!full && limit > 0 && { limit }) }) });
      if (!s.script) throw new Error("המערכת במחשב הזה לא החזירה סקריפט. כדאי לרענן את הדף.");
      state.pullScript = { ...s, assignmentId: A.id, full, limit, started: false };
      if (route() !== "/pull") location.hash = "#/pull";
      render();
      showPullPanel();
    } catch (e) {
      toast(e.message, ICON.warn);
    }
  }
  async function copyText(text) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch (e) {  // בלי הרשאת לוח: הדרך הישנה
      const t = document.createElement("textarea");
      t.value = text;
      t.style.cssText = "position:fixed;opacity:0";
      document.body.appendChild(t);
      t.select();
      const ok = document.execCommand("copy");
      t.remove();
      return ok;
    }
  }
  async function pullScriptCopy() {
    const ok = state.pullScript && await copyText(state.pullScript.script);
    toast(ok ? "הסקריפט הועתק. מדביקים ב-Console של מודל." : "ההעתקה לא הצליחה. כדאי לאשר ל-Chrome גישה ללוח ולנסות שוב.", ok ? ICON.check : ICON.warn);
    return ok;
  }
  async function pullScriptGo() {
    const A = cur(), s = state.pullScript;
    if (!A || !s || s.assignmentId !== A.id || s.started || state.run[A.id]) return;
    if (!(await pullScriptCopy())) return;
    window.open(s.url, "_blank", "noopener");
    s.started = true;
    await runLocalPull(s.full, s.limit, true);
    if (state.pullScript === s) state.pullScript = null;
    render();
  }
  async function startClaudePullFlow({ full = false, limit = 0 } = {}) {
    const A = cur();
    if (!A || state.run[A.id] || !LOCAL.health?.root || (LOCAL.rd?.flow && LOCAL.rd.assignmentId === A.id)) return;
    if (A.empty) { runLocalPull(full, limit); return; }
    const rd = (LOCAL.rd = newReady(A, true, "pull"));
    rd.full = full;
    rd.limit = limit;
    render();
    try {
      rd.data = await api(readyUrl(A));
    } catch (e) {
      LOCAL.rd = null;
      render();
      toast(e.message, ICON.warn);
      return;
    }
    if (allReady(rd.data)) { readyDone(rd); return; }
    render();
    readyLoop(rd);
  }

  // הכול ✓: ממשיכים למה שביקשו, משיכה או הכנת ההעלאה
  function readyDone(rd) {
    rd.flow = false;
    render();
    if (rd.then === "pull") runLocalPull(rd.full, rd.limit);
    else if (rd.then === "grades") prepareLocalGrades();
    else prepareLocalSend();
  }

  // הרשימה עצמה: ✓ מוכן, ✗ חסר (עם כפתור), ⏳ בעבודה. משמשת גם את חלון ההכנה וגם את הלשונית
  function readyChecklistHTML(rd) {
    const d = rd.data;
    if (!d) return `<p class="send-line">${ICON.spin}<span>בודק את המחשב…</span></p>`;
    const uploading = !!LOCAL.sending?.running;
    const row = (kind, title, body = "", actions = "") => `<li class="ready-row ${kind}">
      <span class="ready-mark">${kind === "ok" ? ICON.check : kind === "bad" ? ICON.warn : kind === "busy" ? ICON.spin : "<i></i>"}</span>
      <div class="ready-text"><b>${title}</b>${body ? `<div class="ready-body">${body}</div>` : ""}</div>
      ${actions ? `<div class="ready-actions">${actions}</div>` : ""}</li>`;
    const btn = (act, label, primary = false) => `<button class="btn ${primary ? "primary" : "secondary"} small" data-act="${act}" ${uploading ? "disabled" : ""}>${label}</button>`;
    const link = (href, label) => `<a class="btn secondary small" href="${href}" target="_blank" rel="noopener">${label}</a>`;

    let install;
    if (d.installed) install = row("ok", "Claude Code מותקן");
    else if (d.installing) install = row("busy", "Claude Code מותקן", "מתקין ברקע. זה לוקח בערך דקה.");
    else if (rd.installAsk) {
      install = row("bad", "Claude Code מותקן", "להתקין את Claude Code מהאתר הרשמי של Anthropic?",
        `${btn("ready-install-yes", "כן, התקן", true)}${btn("ready-install-no", "לא")}`);
    } else {
      install = row("bad", "Claude Code מותקן",
        esc(rd.installError || (rd.installTried ? "ההתקנה הסתיימה, אבל Claude Code עדיין לא נמצא. אפשר לנסות שוב." : "Claude Code לא נמצא במחשב הזה.")),
        btn("ready-install-ask", "התקן את Claude Code", true));
    }

    let login;
    if (!d.installed) login = row("wait", "מחובר ל-Claude", "אחרי ההתקנה.");
    else if (d.logged_in) login = row("ok", "מחובר ל-Claude");
    else if (d.login_running) {
      login = row("busy", "מחובר ל-Claude",
        `נפתח דף התחברות בדפדפן. התחבר עם החשבון שלך ב-Claude (של האוניברסיטה) ולחץ Authorize. המערכת תזהה לבד כשזה הסתיים.
         <div class="ready-tip">אם הדף אומר שצריך מנוי Max או Pro, הדפדפן מחובר לחשבון Claude אחר: היכנס ל-claude.ai, התנתק, ולחץ 'נסה שוב'.</div>`,
        btn("ready-login-retry", "נסה שוב"));
    } else {
      login = row("bad", "מחובר ל-Claude",
        esc(rd.loginError || (rd.loginTried ? "ההתחברות לא הסתיימה. אפשר לנסות שוב." : "עוד לא מחוברים לחשבון Claude.")),
        btn("ready-login-retry", rd.loginTried ? "נסה שוב" : "התחבר ל-Claude", true));
    }

    let chrome;
    if (!d.installed || !d.logged_in) chrome = row("wait", "הכרום והמודל מחוברים", "אחרי ההתחברות ל-Claude.");
    else if (rd.checking) chrome = row("busy", "הכרום והמודל מחוברים", "בודק את הכרום ואת המודל (כחצי דקה)…");
    else if (d.chrome === true && d.moodle === true) chrome = row("ok", "הכרום והמודל מחוברים", d.checked_at ? `נבדק ${when(d.checked_at)}` : "");
    else if (rd.checkError) chrome = row("bad", "הכרום והמודל מחוברים", esc(rd.checkError), btn("ready-check", "בדוק שוב", true));
    else if (d.chrome === false) {
      chrome = row("bad", "הכרום והמודל מחוברים", `צריך את התוסף Claude in Chrome בכרום. אחרי ההתקנה והחיבור שלו לוחצים 'בדוק שוב'.${d.message ? `<div>${esc(d.message)}</div>` : ""}`,
        `${link(CHROME_EXT_URL, "פתח את claude.ai/chrome")}${btn("ready-check", "בדוק שוב", true)}`);
    } else if (d.moodle === false) {
      chrome = row("bad", "הכרום והמודל מחוברים", `צריך להתחבר למודל בכרום. אחרי ההתחברות לוחצים 'בדוק שוב'.${d.message ? `<div>${esc(d.message)}</div>` : ""}`,
        `${link(MOODLE_LOGIN_URL, "פתח את מודל")}${btn("ready-check", "בדוק שוב", true)}`);
    } else chrome = row("wait", "הכרום והמודל מחוברים", "עוד לא נבדק. הבדיקה לא מעלה כלום למודל.", btn("ready-check", "בדוק חיבור"));

    return `<ul class="ready-list">${install}${login}${chrome}</ul>`;
  }

  // חלון ההכנה: מופיע אחרי הלחיצה על "העלה N למודל" (then: "send") או על "משוך" (then: "pull"), ונעלם כשהכול ✓
  // (ואז עוברים להכנת האצווה, או שהמשיכה מתחילה)
  function readyPanelHTML(then = "send") {
    const rd = LOCAL.rd;
    const same = rd?.then === then || (then === "send" && rd?.then === "grades");  // הציונים: אותו חלון בדף ההחזרה
    if (!LOCAL.on || !rd?.flow || !same || rd.assignmentId !== cur()?.id || !rd.data) return "";
    const title = then === "pull" ? "לפני המשיכה: מחברים את המחשב הזה ל-Claude שלך" : "לפני ההעלאה: בודקים שהמחשב הזה מוכן";
    return `<section class="panel report send-panel ready-panel" aria-live="polite">
      <div class="panel-head"><h3>${title}</h3><button class="btn ghost small end" data-act="ready-close">ביטול</button></div>
      ${then === "pull" ? `<p class="hint" style="margin:0 16px">המשיכה רצה דרך Claude Code שבמחשב הזה ודרך התוסף Claude in Chrome בכרום שלך, עם ההתחברות שלך למודל. כשהכול כאן ✓ היא מתחילה לבד.</p>` : ""}
      <div class="panel-body">${readyChecklistHTML(rd)}</div>
    </section>`;
  }

  function pullList() {
    const A = cur(), I = info(A);
    if (!I.subs.length) return `${pullReportHTML()}<section class="panel">${emptyPulled()}</section>${pullBelow() ? pullBarHTML() : ""}`;
    const rows = I.subs.filter((s) => matches(s, state.query.pull)).sort((a, b) => (b.submittedAt || "").localeCompare(a.submittedAt || ""));
    return `${pullReportHTML()}
      <section class="panel">
        <div class="panel-head">
          <div class="stats">
            <span><b class="num">${I.subs.length}</b> הגשות</span>
            <span><b class="num">${I.files}</b> קבצים</span>
          </div>
          <div class="end">${searchBox("pull")}</div>
        </div>
        <div class="table-wrap"><table>
          <thead><tr><th>הגשה</th><th>זמן הקובץ</th><th class="col-hide">קבצים</th><th>מצב</th></tr></thead>
          <tbody>${rows.map((s) => `
            <tr class="${s.fresh ? "flash" : ""}">
              <td>${who(s)}</td>
              <td class="muted num">${when(s.submittedAt)}</td>
              <td class="col-hide"><div class="files">${s.files.filter((f) => !f.marked).map((f) => `<span class="file">${/\.(jpe?g|png)$/i.test(f.name) ? ICON.img : ICON.file}<span dir="ltr">${esc(f.name)}</span></span>`).join("")}</div></td>
              <td>${statusPill(s)}</td>
            </tr>`).join("") || `<tr><td colspan="4"><div class="empty slim">אין תוצאות לחיפוש הזה.</div></td></tr>`}
          </tbody>
        </table></div>
      </section>`;
  }

  // ---------- חלוקת העבודה בצוות ----------
  function nameFormHTML() {
    const value = state.nameDraft ?? (state.renaming ? myName() : "");
    return `<section class="panel team">
      <div class="panel-head"><h3>חלוקת העבודה בצוות</h3>${state.renaming ? `<button class="btn ghost small end" data-act="rename-cancel">ביטול</button>` : ""}</div>
      <div class="panel-body">
        <p class="team-lead">כדי לחלק את העבודות בין חברי הצוות, המערכת צריכה לדעת מי בודק במחשב הזה. השם יופיע אצל כולם ליד העבודות שלוקחים.</p>
        <div class="team-act">
          <div class="field"><label for="my-name">השם שלך</label><input id="my-name" data-name-draft maxlength="40" autocomplete="name" value="${esc(value)}" placeholder="למשל: מתן"></div>
          <button class="btn primary small" data-act="save-name">שמור</button>
        </div>
      </div>
    </section>`;
  }

  function teamHTML() {
    const A = cur(), I = info(A);
    if (!LOCAL.on || !LOCAL.me) return "";
    if (!LOCAL.me.set || state.renaming) return nameFormHTML();
    const people = {};
    I.subs.forEach((s) => {
      if (!s.claim) return;
      const p = (people[s.claim.who] ||= { all: 0, left: 0 });
      p.all++;
      if (s.status === "pulled") p.left++;
    });
    const mine = people[myName()] || { all: 0, left: 0 };
    const others = Object.entries(people).filter(([who]) => who !== myName()).sort((x, y) => y[1].all - x[1].all);
    const free = I.toGrade.filter((s) => !s.claim).length;
    const count = Math.max(1, Math.min(state.teamCount || 1, free || 1));
    return `<section class="panel team" aria-live="polite">
      <div class="panel-head">
        <h3>חלוקת העבודה בצוות</h3>
        <span class="meta">בודק/ת במחשב הזה: <b>${esc(myName())}</b></span>
        <button class="btn ghost small end" data-act="rename">שינוי שם</button>
      </div>
      <div class="panel-body">
        <div class="team-people">
          <span class="person mine"><b class="num">${mine.all}</b> שלך${mine.left ? ` · ${mine.left} עוד לא נבדקו` : ""}</span>
          <span class="person free"><b class="num">${free}</b> פנויות</span>
          ${others.map(([who, p]) => `<span class="person"><b class="num">${p.all}</b> ${esc(who)}${p.left ? ` · ${p.left} עוד לא נבדקו` : ""}</span>`).join("")}
        </div>
        <div class="team-act">
          <label class="team-count">קח <input type="number" id="team-count" data-team-count min="1" max="${free || 1}" value="${count}" ${free ? "" : "disabled"}> עבודות פנויות</label>
          <button class="btn primary small" data-act="claim-next" ${free ? "" : "disabled"}>סמן אותן עליי</button>
          ${mine.left ? `<button class="btn secondary small" data-act="release-mine">שחרר ${plural(mine.left, "עבודה אחת שלי", "עבודות שלי")} שלא נבדקו</button>` : ""}
        </div>
        <p class="team-note">אפשר גם ללחוץ "קח" ליד עבודה בטבלה. הסימון נשמר בתיקיית OneDrive ומגיע לשאר הצוות תוך כמה שניות עד דקה. "בדוק" שואל כמה עבודות לבדוק, משלים מהפנויות ומסמן אותן עליך, ובודק רק את מה שעליך.</p>
      </div>
    </section>`;
  }

  function claimCell(s) {
    if (s.claim) {
      const mine = isMine(s);
      const release = mine ? `<button class="btn ghost small" data-act="release" data-id="${esc(s.id)}" title="להחזיר את העבודה לפנויות">שחרר</button>` : "";
      return `<span class="claim ${mine ? "mine" : ""}" title="${esc(`לקח/ה ${when(s.claim.at)}`)}">${mine ? "שלך" : esc(s.claim.who)}</span>${release}`;
    }
    if (s.status === "pulled" && LOCAL.me?.set) return `<button class="btn secondary small" data-act="claim" data-id="${esc(s.id)}">קח</button>`;
    return `<span class="muted">—</span>`;
  }

  const GRADE_PAGE = 50;
  function gradeList() {
    const A = cur(), I = info(A);
    if (!I.subs.length) return `<section class="panel">${emptyPulled()}</section>`;
    const qs = rubric().questions;
    const team = [["mine", "שלי", I.subs.filter(isMine).length], ["free", "פנויות", I.toGrade.filter((s) => !s.claim).length]];
    const opts = [["all", "הכל", I.subs.length], ...(LOCAL.me?.set ? team : []), ...Object.keys(STATUS).map((k) => [k, STATUS[k], I.subs.filter((s) => s.status === k).length])]
      .filter(([k, , c]) => k === "all" || c);
    if (!opts.some(([k]) => k === state.filter)) state.filter = "all";
    const shown = (s) => state.filter === "all" || (state.filter === "mine" ? isMine(s) : state.filter === "free" ? !s.claim && s.status === "pulled" : s.status === state.filter);
    const found = I.subs.filter((s) => shown(s) && matches(s, state.query.grade));
    // עד 1,000 שורות בטבלה מכבידות על הדף: מציגים חמישים, ו"עוד" מוסיף. משנים סינון, חיפוש או מטלה: חוזרים לחמישים
    const key = `${A.id}|${state.filter}|${state.query.grade}`;
    if (state.gradeKey !== key) { state.gradeKey = key; state.gradeShown = GRADE_PAGE; }
    const rows = found.slice(0, state.gradeShown);
    const more = found.length - rows.length;
    const K = A.officialKey;
    const keyLine = `<div class="notice ${K ? "ok" : ""}">${K ? ICON.check : ICON.warn}<div>${K
      ? `<b>הבדיקה הולכת לפי מכוון המרצה</b>${K.at ? ` (הועלה ${esc(when(K.at))})` : ""}. כדאי להתחיל ב"בדוק" על כמה עבודות ולעבור עליהן לפני שבודקים את כולן.`
      : `<b>עוד אין מכוון מהמרצה.</b> כשהוא מגיע מעלים אותו`} <button class="btn ghost small" data-tab="grade:instr">${K ? "לצפייה במכוון המרצה" : "בלשונית \"מכוון והנחיות\""}</button></div></div>`;
    return `${teamHTML()}
      ${keyLine}
      <section class="panel">
        <div class="panel-head">
          <div class="chips" role="group" aria-label="סינון לפי מצב">
            ${opts.map(([k, label, c]) => `<button class="chip" data-filter="${k}" aria-pressed="${state.filter === k}">${label}<span class="c num">${c}</span></button>`).join("")}
          </div>
          <div class="end">${searchBox("grade")}</div>
        </div>
        <div class="table-wrap"><table>
          <thead><tr><th>הגשה</th><th>מצב</th><th>בודק/ת</th><th>${noGrade(A) ? "סעיפים תקינים" : "ציון"}</th>${qs.map((q) => `<th class="col-hide qcol">ש${q.n}</th>`).join("")}<th class="col-hide-sm">הערות</th></tr></thead>
          <tbody>${rows.map((s) => {
            const lost = s.q ? s.q.filter((v, i) => v < qs[i].pts).length : 0;
            return `<tr data-open="${s.id}" tabindex="0" class="clickable ${s.fresh ? "flash" : ""} ${isMine(s) ? "mine" : ""}" aria-label="פתח את העבודה של ${esc(s.name)}">
              <td>${who(s)}</td>
              <td>${statusPill(s)}</td>
              <td class="claim-cell">${claimCell(s)}</td>
              <td><span class="score-cell">${scoreHTML(s)}${editLinkHTML(s)}</span></td>
              ${qs.map((q, i) => `<td class="col-hide qcol num">${s.q ? noGrade(A) ? levelHTML(s.q[i], q.pts) : `<span class="qv ${s.q[i] < q.pts ? "lost" : ""}">${s.q[i]}</span>` : `<span class="muted">·</span>`}</td>`).join("")}
              <td class="col-hide-sm">${s.issue ? `<span class="flag">${esc(s.issue)}</span>` : needsReview(s) ? `<span class="flag" title="${esc(s.failed || s.review)}">לבדיקה ידנית: ${esc(REVIEW_KIND[kindOf(s)][0])}</span>` : s.q ? (lost ? `<span class="pen-count">${ICON.pen}${plural(lost, "הערה אחת", "הערות")}</span>` : `<span class="muted">ללא הערות</span>`) : `<span class="muted">—</span>`}</td>
            </tr>`;
          }).join("") || `<tr><td colspan="${5 + qs.length}"><div class="empty slim">אין עבודות שמתאימות לסינון.</div></td></tr>`}
          </tbody>
        </table></div>
        ${more > 0 ? `<div class="panel-body more-row"><span class="muted">מוצגות <b class="num">${rows.length}</b> מתוך <b class="num">${found.length}</b></span>
          <button class="btn secondary small" data-act="grade-more">הצג עוד ${Math.min(more, GRADE_PAGE)}</button></div>` : ""}
      </section>`;
  }

  function returnList() {
    const I = info();
    if (!I.subs.length) return `<section class="panel">${emptyPulled()}</section>`;
    const list = [...I.toReturn, ...I.returned].filter((s) => matches(s, state.query.ret));
    if (!I.graded.length) {
      return `${readyPanelHTML()}${sendPanelHTML()}<section class="panel"><div class="empty"><strong>עוד אין עבודות בדוקות</strong>אחרי שלב הבדיקה, העבודות המסומנות יופיעו כאן מוכנות להעלאה למודל.<div class="empty-act">${stageButton("ret")}</div></div></section>`;
    }
    return `${readyPanelHTML()}${sendPanelHTML()}
      <section class="panel">
        <div class="panel-head">
          <div class="stats">
            <span><b class="num">${I.toReturn.length}</b> מוכנות להעלאה</span>
            <span><b class="num">${I.returned.length}</b> הוחזרו</span>
            <span><b class="num">${I.toGrade.length}</b> עוד לא נבדקו</span>
          </div>
          <div class="end">${searchBox("ret")}</div>
        </div>
        <div class="table-wrap"><table>
          <thead><tr><th>הגשה</th><th>${noGrade() ? "סעיפים תקינים" : "ציון"}</th><th>מצב</th></tr></thead>
          <tbody>${list.map((s) => `
            <tr data-open="${s.id}" tabindex="0" class="clickable ${s.fresh ? "flash" : ""}">
              <td>${who(s)}</td>
              <td>${scoreHTML(s)}</td>
              <td>${s.status === "returned" ? `<span class="check ok">${ICON.check}הוחזרה</span>` : `<span class="status graded">מוכנה להעלאה</span>`}</td>
            </tr>`).join("") || `<tr><td colspan="3"><div class="empty slim">אין תוצאות לחיפוש הזה.</div></td></tr>`}
          </tbody>
        </table></div>
        <div class="panel-body"><button class="btn secondary small" data-act="open-upload">${ICON.folder}פתח את התיקייה "3 - Ready to upload to Moodle"</button></div>
      </section>`;
  }

  // ---------- Instruction + connection tabs ----------
  function instrBox(stage, title, help) {
    return `
      <section class="panel instr">
        <div class="panel-head"><h2>${title}</h2><span class="saved" id="saved-${stage}">נשמר במכשיר הזה</span></div>
        <div class="panel-body">
          <p class="lead">${help}</p>
          <label class="sr" for="instr-${stage}">${title}</label>
          <textarea id="instr-${stage}" data-instr="${stage}" rows="9" class="instr-text">${esc(state.instr[stage])}</textarea>
          <div class="row-end">
            <button class="btn ghost small" data-reset="${stage}">${ICON.redo}החזר לברירת המחדל</button>
          </div>
        </div>
      </section>`;
  }

  function sw(id, label, desc, on, key) {
    return `<div class="switch-row"><div><b id="${id}-l">${label}</b><small>${desc}</small></div><span class="switch"><input type="checkbox" id="${id}" ${on ? "checked" : ""} aria-labelledby="${id}-l" ${key ? `data-set="${key}"` : ""}><i></i></span></div>`;
  }

  function secretField(name, where, isSet = false) {
    return `<div class="secret">${ICON.lock}<div><b dir="ltr">${name}</b><small>${where}</small></div><span class="tag ${isSet ? "ok" : "warn"}">${isSet ? "מוגדר" : "לא הוגדר"}</span></div>`;
  }

  // שלב 1: מה קורה בלחיצה על "משוך הגשות" (moodle/ingest.py, moodle/anonymize.py)
  function pullInstr() {
    const A = cur();
    return `<div class="split wide-first">
      <section class="panel">
        <div class="panel-head"><h2>מה קורה כשמושכים הגשות</h2></div>
        <div class="panel-body">
          <ol class="todo">
            <li><b>סקריפט מוריד ממודל, בדפדפן שלך.</b> הכפתור מעתיק את הסקריפט ופותח את עמוד ההגשות של המטלה. שם ${IS_MAC ? "לוחצים <kbd>Option</kbd>+<kbd>Cmd</kbd>+<kbd>J</kbd>" : "לוחצים <kbd>F12</kbd>, בוחרים Console"}, מדביקים ולוחצים <kbd>Enter</kbd>. הסקריפט רק מוריד, עם ההתחברות שלך: הוא לא משנה ציון, הגשה או הגדרה, ו-Claude לא פותח את מודל. ההגשות יורדות בחלקים לתיקיית ההורדות, והמערכת סופרת אותם ומחכה עד שכולם הגיעו.</li>
            <li><b>משיכה חוזרת מורידה רק מה שהשתנה.</b> אחרי המשיכה הראשונה, הסקריפט מבקש ממודל רק את מי שהגיש או החליף קובץ מאז המשיכה הקודמת: כמה דקות במקום כמה GB. כל השאר נשארים כמו שהם. "משוך הכול מחדש" מוריד את כולם.</li>
            <li><b>בלילה זה קורה לבד.</b> מועד ההגשה נקרא ממודל בכל משיכה. בלילה שאחריו (00:05), ובכל לילה בשבוע שאחריו (הגשות מאוחרות והארכות), המחשב של מי שלקח את "משיכה" מושך בעצמו: פותח את כרום אם הוא סגור, ומנסה שוב אחרי חצי שעה אם מודל לא ענה. רק המחשב שלו, כדי ששני מחשבים לא ימשכו יחד.</li>
            <li><b>רק ממודל האמיתי.</b> צריך להיות מחוברים למודל בדפדפן. אם הסקריפט הודבק בעמוד אחר או שמודל לא ענה, פס אדום בראש העמוד אומר מה לתקן ושום דבר לא נקלט. קבצים שכבר היו בתיקיית ההורדות לא נקלטים: כל משיכה מורידה ממודל מחדש.</li>
            <li><b>שומרת אותו רק במחשב הזה</b>, בתיקייה <code dir="ltr">Moodle originals/Backup - Moodle downloads</code>, ולא ב-OneDrive (יש בו שמות, וכמה GB בכל משיכה). כל הורדה נשמרת, כך שהורדה מאוחרת לא מוחקת את הקודמת. בתיקיית המטלה נרשמת שורה ב-<code dir="ltr">Pull log.csv</code>: מתי, מי וכמה.</li>
            <li><b>אפשר למשוך רק חלק.</b> בשדה "כמה הגשות?" ליד הכפתור כותבים מספר (למשל 30, לניסוי): נמשכות ההגשות הראשונות בטבלת ההגשות במודל. משיכה בלי מספר מביאה אחר כך את כל השאר, ומי שכבר נמשך שומר על המספר שלו.</li>
            <li><b>מחלצת אותו עם 7-Zip במחשב שלך בלבד.</b> התיקיות עם שמות הסטודנטים לא עולות ל-OneDrive.</li>
            <li><b>נותנת לכל סטודנט מספר קבוע</b> (0001, 0002…) ומעתיקה את הקבצים ל-"1 - Submissions to grade". מי שכבר נמשך שומר על המספר שלו, ומי שהגיש מאז מקבל את המספר הפנוי הבא.</li>
            <li><b>מעדכנת את טבלת המפתח</b> (מספר ← מזהה המשתתף במודל). זה המקום היחיד שמקשר מספר לסטודנט, והוא נשאר בתיקיית המטלה.</li>
          </ol>
          <div class="row-start">
            ${moodleLink(A, "small")}
            <button class="btn secondary small" data-act="open-inbox">${ICON.folder}פתח את תיקיית ההורדות</button>
            ${LOCAL.on && !A.empty && A.pulledAt ? `<button class="btn secondary small" data-act="pull-full">משוך הכול מחדש</button>` : ""}
          </div>
        </div>
      </section>
      <section class="panel">
        <div class="panel-head"><h3>מה נשמר ב-OneDrive</h3></div>
        <div class="panel-body">
          <dl class="fields">
            <div><dt>הגשות</dt><dd>הקבצים של כל סטודנט תחת המספר שלו: 0001.pdf, ואם יש עוד קובץ 0001-2.pdf. בלי שמות</dd></div>
            <div><dt>ה-ZIP</dt><dd>בדיוק כמו שמודל נתן אותו, לכל הורדה</dd></div>
            <div><dt>טבלת המפתח</dt><dd>מספר ← מזהה משתתף במודל. Claude לא רואה אותה</dd></div>
            <div><dt>נעילה</dt><dd>בזמן משיכה נוצר "Pull in progress.txt", ומשיכה נוספת של אותה מטלה מחכה</dd></div>
          </dl>
        </div>
      </section>
    </div>`;
  }

  // מודל: בלי API ובלי סיסמאות. Claude in Chrome עובד בכרום של האדם, עם החשבון שלו
  function pullConn() {
    const A = cur(), rd = ensureReady();
    return `<section class="panel">
      <div class="panel-head"><h2>חיבור למודל</h2>${allReady(rd.data) ? `<span class="end tag ok">מחובר</span>` : ""}</div>
      <div class="panel-body">
        <p class="lead">למודל של האוניברסיטה אין API, ולכן המערכת לא מתחברת אליו עם מפתח. מודל נפתח בכרום שלך, עם החשבון שלך, ו-Claude in Chrome עובד בו. אף סיסמה לא נכנסת למערכת.</p>
        <p class="lead">במשיכה מדביקים סקריפט בעמוד ההגשות במודל, והמערכת קולטת מתיקיית ההורדות את מה שהוא הוריד; לזה מספיק להיות מחוברים למודל בדפדפן. בהחזרה Claude בכרום מעלה את העבודות המסומנות, ולזה צריך את רשימת המוכנות שלמטה.</p>
        <div class="row-start" style="margin:0 0 16px">
          ${moodleLink(A, "small")}
        </div>
        ${readyChecklistHTML(rd)}
      </div>
    </section>`;
  }

  function promptPreview() {
    const A = cur(), R = rubric();
    return [
      `בדיקה של ${A.title}, ${course().name}.`,
      "",
      "הנחיות:",
      state.instr.grade,
      "",
      noGrade(A) ? "השאלות (רק הערות, בלי ציון):" : `השאלות והניקוד (מתוך ${A.maxGrade || 100}):`,
      ...R.questions.map((q) => `${q.req || `שאלה ${q.n}`}${noGrade(A) ? "" : `: ${q.pts} נק'`}${q.criteria ? `. ${q.criteria}` : ""}`),
      "",
      ...(A.officialKey ? ["מכוון המרצה מצורף, והבדיקה הולכת לפיו (הוא גובר על המכוון)."] : []),
      state.claude.sendSolution && A.solution ? "מצורפים: הפתרון הרשמי ועמודי ההגשה כתמונות." : "מצורפים: עמודי ההגשה כתמונות.",
      "Claude מחזיר JSON לפי הסכמה.",
    ].join("\n");
  }

  const SCHEMA = `{
  "questions": [
    { "label": "דף קבוצות 11", "points": 16, "comment": "חסר נימוק" }
  ],
  "feedback": "משוב כללי לסטודנט",
  "annotations": [
    { "page": 2, "x0": 120, "y0": 340, "x1": 480, "y1": 372,
      "text": "חסר נימוק לכך ש-det A ≠ 0" }
  ],
  "needs_review": false,
  "review_reason": ""
}`;

  // המכוון שבנה הסקיל rubric-builder: Rubric.pdf לאנשים ו-Rubric.md לבוט, שניהם מ-rubric.json. המצב לפי היומן ב-Working notes
  function rubricFilePanel(A) {
    const r = A.rubricFile || {};
    if (!r.pdf) return `<section class="panel">
      <div class="panel-head"><h3>המכוון (PDF)</h3><span class="end tag warn">אין מכוון</span></div>
      <div class="panel-body"><p class="lead" style="margin:0">עוד אין מכוון למטלה הזאת.${r.md === "council" ? " יש בתיקייה \"פדגוגי\" Rubric.md ישן, והבוט עובד לפיו בינתיים." : ""}
        <span class="muted" style="display:block">בונים אותו ב-Claude Code בתיקיית הריפו: "מכוון לדף תרגילים X, תמשוך Y עבודות". כשייבנה, ה-PDF יופיע כאן.</span></p></div>
    </section>`;
    const url = AUTH.withKey(`${BASE}api/file?path=${encodeURIComponent(r.path)}`);
    const bot = r.md === "rendered" ? "הבוט בודק לפי אותו מכוון (Rubric.md מיוצר מאותו מקור)."
      : r.md === "council" ? "שימו לב: Rubric.md של הבוט ישן ולא מאותו מקור." : "אין Rubric.md לבוט.";
    return `<section class="panel">
      <div class="panel-head"><h3>המכוון (PDF)</h3><span class="end tag ${r.approved ? "ok" : "warn"}">${r.approved ? "מאושר" : "ממתין לאישור"}</span></div>
      <div class="panel-body">
        <p class="lead" style="margin:0 0 8px">נבנה ${esc(when(r.pdfAt))}${r.rounds ? `, ${r.rounds} סבבי ועדה` : ""}. ${bot}
          ${r.approved ? "" : " הוועדה ממתינה להערות המתרגל; \"מאושר\" סוגר את הלופ."}</p>
        <div class="row-start" style="margin-bottom:8px"><a class="btn secondary small" href="${url}" target="_blank" rel="noopener">${ICON.folder}פתח את ה-PDF</a></div>
        <object data="${url}" type="application/pdf" style="width:100%;height:520px;border:1px solid var(--line,#ddd);border-radius:8px"><p class="muted">הדפדפן לא מציג PDF בתוך הדף. <a href="${url}" target="_blank" rel="noopener">פתחו אותו בלשונית חדשה</a>.</p></object>
      </div>
    </section>`;
  }

  // מכוון המרצה (grading.official_key): קובץ (PDF, תמונה, Word, טקסט) או טקסט מודבק, וניקוד לכל שאלה.
  // כשיש מכוון מהמרצה, כל "בדוק" שולח אותו ל-Claude עם כל עבודה, והוא גובר על המכוון. נשמר בתיקיית המטלה, אז כל הצוות רואה אותו
  const KEY_ACCEPT = ".pdf,.png,.jpg,.jpeg,.docx,.txt,.md";
  function keyDraft(A) {
    const k = A.officialKey;
    return (state.keyDraft[A.id] ||= { file: null, text: k?.text || "", points: { ...(k?.points || {}) } });
  }
  function officialKeyPanel(A) {
    const k = A.officialKey, d = keyDraft(A), qs = A.rubric?.length ? A.rubric : (A.questionLabels || []).map((l) => ({ label: l, points: 0 }));
    const missing = qs.filter((q) => !(Number(d.points[q.label]) > 0) && !(q.points > 0));
    const files = (k?.files || []).map((f) => f.path
      ? `<a class="btn secondary small" href="${AUTH.withKey(`${BASE}api/file?path=${encodeURIComponent(f.path)}`)}" target="_blank" rel="noopener">${ICON.folder}${esc(f.name)}</a>`
      : `<span class="tag">${esc(f.name)}</span>`).join(" ");
    return `<section class="panel" id="official-key">
      <div class="panel-head"><h2>מכוון המרצה</h2><span class="end tag ${k ? "ok" : "warn"}">${k ? "פעיל: הבדיקה לפיו" : "עוד לא הועלה"}</span></div>
      <div class="panel-body">
        <p class="lead" style="margin:0 0 10px">${k
          ? `הועלה${k.by ? ` על ידי ${esc(k.by)}` : ""}${k.at ? ` ב-${esc(when(k.at))}` : ""}. כל לחיצה על "בדוק" שולחת אותו ל-Claude עם כל עבודה, והוא גובר על המכוון ועל הפתרון.`
          : "כשמכוון המרצה מגיע, מעלים אותו כאן (PDF, תמונה, Word או טקסט) או מדביקים את הטקסט שלו. מאותו רגע כל בדיקה הולכת לפיו."}</p>
        ${files ? `<div class="row-start" style="margin-bottom:10px;flex-wrap:wrap;gap:6px">${files}</div>` : ""}
        <div class="field"><label for="ok-file">${k ? "להחליף בקובץ אחר" : "קובץ מכוון המרצה"}</label>
          <input id="ok-file" type="file" accept="${KEY_ACCEPT}" data-key-file>
          ${d.file ? `<p class="hint">נבחר: <b>${esc(d.file.name)}</b> (${Math.ceil(d.file.size / 1024)} KB). יישמר בלחיצה על "שמור".</p>` : ""}
          <p class="hint">PDF ותמונות נשלחים ל-Claude כמו שהם. מ-Word נשלח הטקסט (נוסחאות מורכבות עדיף לשמור כ-PDF).</p></div>
        <div class="field"><label for="ok-text">טקסט מכוון המרצה${k?.files?.length ? " (לא חובה, נוסף לקובץ)" : ""}</label>
          <textarea id="ok-text" rows="6" data-key-text placeholder="אפשר להדביק כאן את מכוון המרצה, או הערות נוספות של המרצה לבדיקה">${esc(d.text)}</textarea></div>
        ${noGrade(A) ? "" : `<div class="field"><label>ניקוד לכל שאלה לפי מכוון המרצה</label>
          ${qs.length ? qs.map((q) => `<div class="rubric-row">
              <span>${esc(q.label)}${q.points ? `<small class="muted" style="display:block">עכשיו: ${q.points} נק׳</small>` : ""}</span>
              <span class="rpts"><input type="number" min="0" step="0.5" style="width:80px" data-key-pt="${esc(q.label)}" value="${d.points[q.label] ?? ""}" placeholder="${q.points || ""}"><span>נק׳</span></span>
            </div>`).join("") : `<p class="muted">למטלה עוד אין רשימת שאלות.</p>`}
          <p class="hint">${missing.length ? `אין ציונים בלי ניקוד לכל שאלה: חסר ל${esc(missing.map((q) => q.label).join(", "))}.` : "ריק = הניקוד מהמכוון."}</p></div>`}
        <div class="row-start" style="gap:8px">
          <button class="btn primary small" data-act="key-save">${ICON.check}${k ? "שמור שינויים" : "שמור את מכוון המרצה"}</button>
          ${k ? `<button class="btn ghost small" data-act="key-remove">הוצא את מכוון המרצה מהבדיקה</button>` : ""}
        </div>
      </div>
    </section>`;
  }

  async function saveOfficialKey(remove) {
    const A = cur(), d = keyDraft(A);
    if (remove && !confirm("להוציא את מכוון המרצה מהבדיקה? הקבצים לא נמחקים: הם עוברים לתיקייה Earlier official keys.")) return;
    const body = { course: A.courseFolder, assignment: A.folder };
    if (remove) body.remove = true;
    else {
      if (d.file) {
        const buf = new Uint8Array(await d.file.arrayBuffer());
        let bin = "";
        for (let i = 0; i < buf.length; i += 0x8000) bin += String.fromCharCode.apply(null, buf.subarray(i, i + 0x8000));
        Object.assign(body, { fileName: d.file.name, data: btoa(bin) });
      }
      body.text = d.text;
      body.points = Object.fromEntries(Object.entries(d.points).filter(([, v]) => v !== "" && v != null).map(([k, v]) => [k, Number(v)]));
    }
    try {
      await api("api/official-key", { method: "POST", body: JSON.stringify(body) });
      delete state.keyDraft[A.id];
      await loadLocal();
      toast(remove ? "מכוון המרצה הוצא מהבדיקה." : "מכוון המרצה נשמר. מעכשיו כל בדיקה הולכת לפיו.");
    } catch (e) {
      toast(e.message, ICON.warn);
    }
  }

  // שלב 2: ההנחיות נשלחות ל-Claude. המכוון והפתרון נקראים מתיקיית המטלה (grading/grade.py)
  function gradeInstr() {
    const R = rubric(), A = cur();
    const total = R.questions.reduce((a, q) => a + q.pts, 0);
    return `<div class="split wide-first">
      <div class="stack">
        ${officialKeyPanel(A)}
        ${instrBox("grade", "הנחיות לבדיקה", "ההנחיות הכלליות שנשלחות ל-Claude עם כל עבודה, יחד עם המכוון. כדאי לכתוב כאן כל מה שהייתם אומרים למתרגל חדש לפני שהוא מתחיל לבדוק. הן נשמרות בדפדפן הזה ונשלחות בכל לחיצה על \"בדוק\".")}
        <section class="panel">
          <div class="panel-head"><h2>מכוון</h2><span class="meta">${esc(course().name)}, ${esc(A.title)}</span></div>
          <div class="panel-body">
            ${R.missing ? rubricNoticeHTML() : ""}
            ${R.questions.map((q) => `
              <div class="rubric-row">
                <span class="rq">שאלה ${q.n}</span>
                ${noGrade(A) ? "" : `<span class="rpts"><b class="num">${q.pts}</b><span>נק׳</span></span>`}
                <span>${esc(q.req)}${q.criteria ? `<small class="muted" style="display:block">${esc(q.criteria)}</small>` : ""}</span>
              </div>`).join("")}
            ${noGrade(A) ? `<p class="hint">בקורס הזה נותנים רק הערות. מה נחשב טעות ומה כותבים עליה נקבע במכוון (Rubric.md בתיקייה "פדגוגי"), ולא צריך בו ניקוד.</p>` : `<div class="total-line"><span>סך הכל</span><span class="num">${total} נק׳</span></div>
            <p class="hint">כך הבדיקה קוראת את המכוון מהקובץ Assignment details.json שבתיקיית המטלה. ${esc(RUBRIC_RULE)} כדי לשנות, עורכים את הקובץ.</p>`}
            <div class="row-start"><button class="btn secondary small" data-act="open-folder">${ICON.folder}פתח את תיקיית המטלה</button></div>
          </div>
        </section>
      </div>
      <div class="stack">
        ${rubricFilePanel(A)}
        <section class="panel">
          <div class="panel-head"><h3>פתרון רשמי</h3><span class="end tag ${A.solution ? "ok" : "warn"}">${A.solution ? "נמצא" : "אין"}</span></div>
          <div class="panel-body"><p class="lead" style="margin:0">${A.solution
            ? "הקובץ Official solution.pdf שבתיקיית המטלה נשלח ל-Claude עם כל הגשה (אפשר לכבות בלשונית \"חיבור ל-Claude\")."
            : "עוד אין פתרון רשמי. כדי שהבדיקה תשווה אליו, שמים את הפתרון בשם Official solution.pdf בתיקיית המטלה."}</p></div>
        </section>
        <section class="panel">
          <div class="panel-head"><h3>מה נשלח ל-Claude</h3><span class="meta">בקיצור</span></div>
          <div class="panel-body"><pre class="prompt" id="prompt-preview">${esc(promptPreview())}</pre></div>
        </section>
      </div>
    </div>`;
  }

  function gradeConn() {
    const c = state.claude;
    return `<div class="split">
      <section class="panel">
        <div class="panel-head"><h2>חיבור ל-Claude</h2>${LOCAL.health?.claude ? `<span class="end tag ok">מחובר</span>` : `<span class="end tag warn">עוד לא מחובר</span>`}</div>
        <div class="panel-body">
          ${LOCAL.health?.claude ? `<div class="notice">${ICON.lock}<div><b>הבדיקה עובדת</b> (${LOCAL.health?.claudeVia === "api" ? "דרך מפתח ה-API" : "דרך Claude Code במחשב, במנוי של הצוות"}). ל-Claude נשלחים רק העמודים של ההגשה הממוספרת, בלי שמות. העבודה המסומנת נשמרת ב-"2 - Graded with comments" והציון בקובץ הציונים של הבודק ("Grades by <שם>.csv").</div></div>`
            : `<div class="notice">${ICON.lock}<div><b>הבדיקה עם Claude עוד לא מחוברת.</b> ${esc(NO_KEY)}</div></div>`}
          <div class="form-grid">
            <div class="field"><label for="c-model">מודל</label>
              <select id="c-model" dir="ltr" data-set="claude.model">
                ${["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"].map((m) => `<option ${c.model === m ? "selected" : ""}>${m}</option>`).join("")}
              </select>
              <p class="hint">Opus לבדיקה מעמיקה של הוכחות. Haiku לבדיקות מהירות וזולות.</p></div>
            <div class="field"><label for="c-par">עבודות במקביל</label><input id="c-par" type="number" min="1" max="20" value="${c.parallel}" data-set="claude.parallel"></div>
          </div>
          ${sw("c-sol", "לצרף את הפתרון הרשמי", "Claude משווה כל עבודה ל-Official solution.pdf של המטלה, אם יש", c.sendSolution, "claude.sendSolution")}
        </div>
      </section>
      <div class="stack">
        <section class="panel">
          <div class="panel-head"><h3>מפתח</h3></div>
          <div class="panel-body">${secretField("ANTHROPIC_API_KEY", "לא חובה: בלי מפתח הבדיקה רצה דרך Claude Code שמחובר במחשב. אם יש מפתח, הוא נשמר בקובץ .env במחשב שמריץ את המערכת, לא בדפדפן ולא ב-GitHub.", LOCAL.health?.claudeVia === "api")}</div>
        </section>
        <section class="panel">
          <div class="panel-head"><h3>מה Claude מחזיר על כל עבודה</h3></div>
          <div class="panel-body"><pre class="code-block" dir="ltr">${esc(SCHEMA)}</pre>
          <p class="hint">המיקום של כל הערה (עמוד ומלבן, באלפיות של העמוד) מאפשר לצייר את הסימון האדום על גבי ה-PDF המקורי. את הציון מחשבת המערכת מהניקוד של השאלות, לא Claude.</p></div>
        </section>
      </div>
    </div>`;
  }

  // שלב 3: מה בדיוק עולה למודל ואיך (moodle/send.py, moodle/claude_upload.md)
  function retInstr() {
    return `<div class="split wide-first">
      <section class="panel">
        <div class="panel-head"><h2>מה קורה כשלוחצים "העלה למודל"</h2></div>
        <div class="panel-body">
          <ol class="todo">
            <li><b>בוחרים מה עולה.</b> רק עבודות מסומנות מ-"2 - Graded with comments" שעוד לא עלו, או שהשתנו מאז ההעלאה האחרונה שלהן (לפי Upload log.csv).</li>
            <li><b>אורזים לפי מה שמודל מצפה לו.</b> לכל סטודנט תיקייה עם השם ומזהה המשתתף שלו מטבלת המפתח, ובתוכה feedback.pdf. ה-ZIP-ים (עד 9MB כל אחד) נשמרים ב-"3 - Ready to upload to Moodle". עבודה שהוגשה מחדש אחרי הבדיקה, או קובץ גדול מדי, נשארים בחוץ ומדווחים.</li>
            <li><b>בודקים שהמחשב מוכן:</b> Claude Code מותקן ומחובר, והכרום והמודל מחוברים (לשונית "חיבור למודל").</li>
            <li><b>אדם מאשר.</b> חלון אישור מראה כמה קבצים וכמה סטודנטים. בלי "כן" שום דבר לא עולה.</li>
            <li><b>Claude בכרום מעלה כל ZIP</b> בעמוד "העלאת מספר קובצי משוב כקובץ 7Zip אחד" של המטלה. מודל של האוניברסיטה קולט את הקבצים מיד, בלי מסך אישור נוסף.</li>
            <li><b>המערכת מאמתת.</b> אחרי כל ZIP היא (לא Claude) בודקת שמודל קלט בדיוק את מספר הקבצים שבו, ורושמת אותם ב-Upload log.csv. מספר שלא מתאים עוצר הכל עד שמישהו בודק במודל.</li>
          </ol>
        </div>
      </section>
      <div class="stack">
        <section class="panel">
          <div class="panel-head"><h3>מה הסטודנט מקבל</h3></div>
          <div class="panel-body">
            <dl class="fields">
              <div><dt>קובץ משוב</dt><dd>העבודה שלו עם ההערות במקום של כל טעות, ובהתחלה עמוד עם ${noGrade() ? "✓ או ✗ לכל שאלה והמשוב, בלי ציון" : "הציון, הניקוד לכל שאלה והמשוב"}</dd></div>
              ${cur().handInGrade ? `<div><dt>ציון</dt><dd>100 או 0 על עצם ההגשה, אותו מספר שכתוב בעמוד הראשון של העבודה. עולה למודל אחרי הקבצים. 0 עולה רק אחרי שאדם אישר אותו בבדיקה הידנית</dd></div>` : noGrade() ? `<div><dt>ציון</dt><dd>אין. בקורס הזה נותנים רק הערות, ושום ציון לא עולה למודל</dd></div>` : `<div><dt>הציון</dt><dd>עולה עם הקבצים, באותה לחיצה ובאותו אישור: אחרי שהקבצים עלו, Claude מוריד ממודל גיליון ציונים טרי, המערכת ממלאת אותו לפי מזהה המשתתף מאותם ציונים שב-"Grades for Moodle.csv", ו-Claude מעלה אותו ומאשר רק אם רשימת השינויים של מודל תואמת. גיליון הציונים של מודל יורד גם עם כל משיכה, ונשמר בתיקיית המטלה בלי שמות ובלי מיילים, ממולא תמיד בציונים העדכניים</dd></div>`}
            </dl>
          </div>
        </section>
        <section class="panel">
          <div class="panel-head"><h3>יומן ההעלאה</h3></div>
          <div class="panel-body"><p class="lead" style="margin:0">עבודה נחשבת "הוחזרה" רק כשהקובץ המסומן שלה זהה למה שנרשם ב-Upload log.csv אחרי העלאה שאומתה. אם מישהו מתקן את העבודה אחר כך, היא חוזרת להיות "מוכנה להעלאה".</p></div>
        </section>
      </div>
    </div>`;
  }

  function retConn() {
    const rd = ensureReady();
    return `<section class="panel">
      <div class="panel-head"><h2>חיבור למודל</h2>${allReady(rd.data) ? `<span class="end tag ok">מוכן להעלאה</span>` : ""}</div>
      <div class="panel-body">
        <p class="lead">ההעלאה למודל נעשית דרך Claude Code ו-Claude in Chrome, בכרום שלך ועם החשבון שלך. אף סיסמה לא נכנסת למערכת: מתחברים למודל בעצמך. כשלוחצים "העלה למודל", הבדיקה הזו רצה לבד ומחברת מה שחסר.</p>
        ${readyChecklistHTML(rd)}
      </div>
    </section>`;
  }

  // ---------- Views ----------
  function stageView(stage) {
    const t = state.tab[stage];
    const body = {
      pull: { list: pullList, instr: pullInstr, conn: pullConn },
      grade: { list: gradeList, instr: gradeInstr, conn: gradeConn },
      ret: { list: returnList, instr: retInstr, conn: retConn },
    }[stage][t]();
    return `${stageHeroHTML(stage)}${boardHTML(stage)}
      <h2 class="picked">${esc(cur().title)}<small>המטלה שנבחרה</small></h2>
      ${stage === "grade" ? assignmentStatsHTML(cur()) : ""}
      ${tabsHTML(stage)}<div class="tab-body" role="tabpanel" aria-labelledby="tab-${stage}-${t}">${body}</div>`;
  }

  // ---------- חלון מתקפל ----------
  // שורה קטנה עם כותרת וסיכום קצר; לחיצה מגדילה אותו לפרטים המלאים. מה שנפתח או נסגר נזכר בין ביקורים (state.fold)
  const foldOpen = (k, def = false) => (k in state.fold ? state.fold[k] : def);
  function foldHTML(k, { title, sum = "", body, link = "", def = false, cls = "" }) {
    const open = foldOpen(k, def);
    return `<section class="panel fold ${open ? "open" : ""} ${cls}">
      <div class="fold-head">
        <button type="button" class="fold-btn" data-fold="${esc(k)}" data-fold-def="${def ? 1 : 0}" aria-expanded="${open}">
          <span class="fold-chev" aria-hidden="true">${ICON.chev}</span><span class="fold-title">${title}</span>${sum ? `<span class="fold-sum">${sum}</span>` : ""}
        </button>${link}
      </div>
      ${open ? `<div class="fold-body">${typeof body === "function" ? body() : body}</div>` : ""}
    </section>`;
  }

  // לוח הבקרה: כרטיס קטן עם המספרים העיקריים של המטלה. לחיצה עליו פותחת את לשונית הסטטיסטיקה, שם כל הפירוט
  function statsMiniHTML(A, I) {
    const max = A.maxGrade || 100;
    const g = I.graded.map((s) => s.score).filter((x) => typeof x === "number");
    const mean = g.length ? g.reduce((a, b) => a + b, 0) / g.length : null;
    const pass = g.length ? Math.round((100 * g.filter((x) => x >= 0.6 * max).length) / g.length) : null;
    const approved = I.graded.filter((s) => s.approved).length;
    const item = (label, value) => `<span class="sm-item"><b class="num">${value}</b><small>${label}</small></span>`;
    return `<a class="stats-mini" href="#/stats" title="פתח את הסטטיסטיקה המלאה של המטלה">
      <span class="sm-icon" aria-hidden="true">${ICON.chart}</span>
      ${item("נבדקו", `${I.graded.length}<i>/${I.ok.length}</i>`)}
      ${noGrade(A) ? item("מחכות לבדיקה", I.toGrade.length) + item("לבדיקה ידנית", A.subs.filter(needsReview).length)
        : item("ממוצע", fmt(mean)) + item("חציון", fmt(median(g))) + item("עוברים", pass != null ? `${pass}%` : "—")}
      ${item("אושרו", `${approved}<i>/${I.graded.length}</i>`)}
      <span class="sm-more">לסטטיסטיקה המלאה<span aria-hidden="true">${ICON.chev}</span></span>
    </a>`;
  }

  // מה מחכה לבדיקה ידנית, לפי סוג הבעיה. Claude שולח לשם כל עבודה שהוא לא בטוח בה
  function reviewCalloutHTML(A) {
    const queue = A.subs.filter(needsReview);
    if (!queue.length) return "";
    const kinds = Object.keys(REVIEW_KIND).map((k) => [k, queue.filter((s) => kindOf(s) === k).length]).filter(([, c]) => c);
    return `<section class="review-callout">
      <span class="rc-icon">${ICON.hand}</span>
      <div class="rc-text">
        <b>${plural(queue.length, "מקרה מיוחד אחד מחכה", "מקרים מיוחדים מחכים")} לבדיקה ידנית</b>
        <div class="rc-kinds">${kinds.map(([k, c]) => `<span class="chip">${REVIEW_KIND[k][0]}<span class="c num">${c}</span></span>`).join("")}</div>
      </div>
      <a class="btn primary" href="#/review">${ICON.pen}התחל לבדוק</a>
    </section>`;
  }

  // טעויות נפוצות: מה הכי הרבה סטודנטים טעו בו. לחיצה על טעות מראה את העבודות שעשו אותה
  // טקסט של טעות: נוסחה שהמכוון כתב בין גרשיים אחוריים מוצגת משמאל לימין, שלא תתבלגן בתוך העברית
  // השם שהבדיקה שומרת בקובצי הציונים לטעות בלי שורה (grading.NO_ROW), במילה של האתר: "מכוון"
  const noRowName = (text) => String(text ?? "").replace("טעות בלי שורה במחוון", "טעות בלי שורה במכוון");
  const mistakeText = (text) => window.PlainMath.html(noRowName(text), esc).replace(/`([^`]+)`/g, '<bdi dir="ltr">$1</bdi>');
  // הטקסט הקצר מעמודת "לדוח" לפי המזהה שבתחילת הניסוח ("2ב.15: ..."), או הניסוח עצמו
  const shortMistake = (text, short) => {
    const id = /^\s*((?:[A-Za-zא-ת]|\d+[א-ת]?)\.\d+[א-ת]?)\s*(?::|$)/.exec(text);
    return (id && short && short[id[1]]) || text;
  };
  // בטבלת הטעויות הנפוצות: שורה אחת לכל סוג טעות, גם כשהוא בכמה שאלות. המספר הוא מקרים: עבודה שטעתה בשתי שאלות נספרת פעמיים
  const mergeMistakes = (rows) => {
    const byText = new Map();
    rows.forEach((m) => byText.set(m.text, [...(byText.get(m.text) || []), m]));
    return [...byText].map(([text, parts]) => {
      parts.sort((a, b) => a.q - b.q);
      return { text, parts, q: parts[0].q, count: parts.reduce((n, m) => n + m.count, 0) };
    }).sort((a, b) => b.count - a.count || a.q - b.q);
  };
  // "שאלה 2ב" / "שאלות 6א, 6ג, 10": מספר לבדו ("2ב") לא ברור
  const questionsOf = (labels) => {
    const names = [...new Set(labels.map((l) => l.replace(/^שאלה\s+/, "")))];
    return names.every((n) => /^\d/.test(n)) ? `${names.length > 1 ? "שאלות" : "שאלה"} ${names.join(", ")}` : [...new Set(labels)].join(", ");
  };
  // "בדרך כלל −X" רק כשזה אותו ניכוי בכל השאלות
  const sameDeduction = (values) => (values[0] > 0 && values.every((v) => v === values[0]) ? values[0] : null);
  function mistakesHTML(A, short) {
    const list = mergeMistakes(mistakeStats(A).map((m) => ({ ...m, text: shortMistake(m.text, short) })));
    if (!list.length) return `<p class="muted empty-line">יופיע אחרי שיהיו עבודות בדוקות. Claude רושם לכל שאלה את סוגי הטעויות, ומכאן הרשימה.</p>`;
    const qs = rubric().questions, top = list.slice(0, 10), most = top[0].count;
    const label = (m) => (qs[m.q]?.req && window.RubricPoints.shortName(qs[m.q].req)) || `שאלה ${m.q + 1}`;
    return `<ol class="mk-list">${top.map((m) => {
      const k = m.text, open = state.mistakeOpen === k;
      const ded = noGrade(A) ? null : sameDeduction(m.parts.map((x) => x.ded)), ids = [...new Set(m.parts.flatMap((x) => x.ids))];
      return `<li class="${open ? "open" : ""}">
        <button class="mk-row" data-mistake="${esc(k)}" aria-expanded="${open}">
          <span class="mk-text"><b>${mistakeText(m.text)}</b><small>${esc(questionsOf(m.parts.map(label)))}${ded != null ? ` · בדרך כלל −${fmt(ded)}` : ""}</small></span>
          <span class="track"><i style="width:${(m.count / most) * 100}%"></i></span>
          <span class="mk-n num">${m.count}<small>מקרים</small></span>
        </button>
        ${open ? `<div class="mk-works">${ids.map((id) => `<button class="work-tile mini" data-open="${id}" title="פתח את עבודה ${id}"><b class="num">${id}</b></button>`).join("")}</div>` : ""}
      </li>`;
    }).join("")}</ol>
    ${list.length > top.length ? `<p class="hint">ועוד ${list.length - top.length} סוגי טעויות פחות נפוצים.</p>` : ""}`;
  }

  // עלות הבדיקה עד עכשיו, מתוך יומן השימוש של Claude Code. שווה ערך ל-API: הבדיקה רצה במנוי של הצוות, לא מחויבת
  function usageHTML() {
    const u = D.usage;
    if (!u) return "";
    const share = u.cacheReadShare == null ? "—" : `${Math.round(u.cacheReadShare * 100)}%`;
    const models = Object.entries(u.models || {}).map(([m, v]) => `<bdi>${esc(m)}</bdi> · ${v.runs} ריצות · <bdi>$${v.costUsd}</bdi>`).join("<br>");
    return foldHTML("stats:usage", {
      title: "עלות הבדיקה", sum: `<bdi>$${u.costUsd}</bdi> · ${u.runs} ריצות · שווה ערך ל-API, לא חיוב`,
      body: () => `<div class="stat-row compact" style="grid-template-columns:repeat(3,minmax(0,1fr));margin-top:0">
        <div class="stat"><span class="stat-l">סך הכל</span><b class="stat-v num">$${u.costUsd}</b><span class="stat-s">${u.runs} ריצות</span></div>
        <div class="stat"><span class="stat-l">לעבודה</span><b class="stat-v num">$${u.avgUsd}</b><span class="stat-s">ממוצע לריצה</span></div>
        <div class="stat"><span class="stat-l">מהמטמון</span><b class="stat-v num">${share}</b><span class="stat-s">מהקלט נקרא ולא נכתב מחדש</span></div>
      </div><p class="muted" style="margin:12px 0 0">${models}</p>`,
    });
  }

  function logHTML(limit, onlyHere) {
    const icon = { pull: ICON.pull, grade: ICON.grade, return: ICON.ret, error: ICON.warn };
    const list = D.runs.filter((r) => !onlyHere || (r.where || "").startsWith(course()?.name || "")).slice(0, limit);
    if (!list.length) return `<p class="muted empty-line" style="padding:12px 0">עוד אין פעילות.</p>`;
    return `<ul class="log">${list.map((r) => `
      <li><span class="ic ${r.kind}">${icon[r.kind]}</span><div>${esc(r.text)}<small>${esc(r.where || "")}<time class="num">${when(r.at)}</time>${r.actor ? `<span dir="ltr">${esc(r.actor)}</span>` : ""}</small></div></li>`).join("")}</ul>`;
  }

  // כל המטלות של הקורס. בקטן: רק מטלות שיש בהן הגשות (והנבחרת); "הצג את כולן" מגדיל לכל עשר המשבצות
  function overviewHTML() {
    const list = D.assignments.filter((a) => a.courseId === state.courseId);
    const active = list.filter((A) => A.subs.length || A.id === state.assignmentId);
    const bare = list.some((A) => A.subs.length) && list.filter((A) => A.subs.length).every(noGrade);
    const all = foldOpen("overview:all") || active.length === list.length;
    const mark = (done, txt) => `<span class="ov ${done ? "done" : ""}">${done ? ICON.check : ""}${txt}</span>`;
    const more = list.length > active.length || foldOpen("overview:all")
      ? `<button type="button" class="fold-more" data-fold="overview:all" data-fold-def="0" aria-expanded="${all}">${all ? "הצג רק מטלות עם הגשות" : `הצג את כל ${list.length} המטלות`}</button>` : "";
    return `<div class="table-wrap"><table class="overview">
      <thead><tr><th>מטלה</th><th class="col-hide">מועד הגשה</th><th>משיכה</th><th>בדיקה</th><th>החזרה</th>${bare ? "" : "<th>ממוצע</th>"}</tr></thead>
      <tbody>${(all ? list : active).map((A) => {
        const I = info(A);
        const sel = A.id === state.assignmentId;
        return `<tr class="clickable ${sel ? "sel" : ""}" data-assign="${A.id}" tabindex="0" ${sel ? 'aria-current="true"' : ""}>
          <td><b>${A.title}</b></td>
          <td class="col-hide muted num">${A.due ? new Date(A.due).toLocaleDateString("he-IL", { day: "numeric", month: "short" }) : "—"}</td>
          <td>${I.subs.length ? mark(I.done.pull, `${I.subs.length}`) : `<span class="muted">—</span>`}</td>
          <td>${I.subs.length ? mark(I.done.grade, `${I.graded.length}/${I.ok.length}`) : `<span class="muted">—</span>`}</td>
          <td>${I.subs.length ? mark(I.done.ret, `${I.returned.length}/${I.ok.length}`) : `<span class="muted">—</span>`}</td>
          ${bare ? "" : `<td class="num">${(noGrade(A) ? null : avg(I.graded.map((s) => s.score))) ?? `<span class="muted">—</span>`}</td>`}
        </tr>`;
      }).join("")}</tbody>
    </table></div>${more}`;
  }

  function rubricSummaryHTML() {
    // הרכיב עצמו ב-rubric-points.js: שאלה, הניקוד שלה, ומתחתיה הסעיפים
    if (noGrade()) return `<ul class="rp">${rubric().questions.map((q, i) => `<li class="rp-q"><b>${esc(q.req || `שאלה ${i + 1}`)}</b></li>`).join("")}</ul>`;
    return window.RubricPoints.html(rubric().questions, esc);
  }

  // ---------- לוח המספרים הציבורי ----------
  // מי שאין במחשב שלו מערכת רואה כאן מה נעשה: מחשב אחד בצוות מפרסם סיכום של מספרים בלבד (dashboard/public_status.py)
  // לקובץ ציבורי, והאתר קורא אותו. בלי שמות, ציונים, הערות או קבצים. מתרענן כל דקה
  const PUBLIC_STATUS_URL = "https://gist.githubusercontent.com/matanravitsky-crypto/f1d11991473c2ece643fc479ed963117/raw/status.json";
  const PUBLIC_STALE_H = 3;  // המחשב שמפרסם שולח לפחות פעם בשעה. יותר מזה: כנראה כבוי
  const PUB = { data: null, error: "", loading: !!PUBLIC_STATUS_URL && !ON_LOCAL_HOST };

  // פעם בדקה מקבלים עותק טרי (ה-CDN של GitHub שומר עותק עד 5 דקות). fresh: הכפתור "סנכרון", כתובת שלא הייתה
  // בשום מטמון, כדי לקבל את מה שפורסם ממש עכשיו
  async function fetchPublic(fresh = false) {
    const q = fresh ? `t=${Date.now()}` : `m=${Math.floor(Date.now() / 60000)}`;
    const r = await fetch(`${PUBLIC_STATUS_URL}?${q}`, { cache: "no-store" });
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return r.json();
  }

  async function loadPublic() {
    if (!PUBLIC_STATUS_URL || LOCAL.on) return;
    try {
      PUB.data = await fetchPublic();
      PUB.error = "";
    } catch (e) {
      PUB.error = e.message;
    }
    PUB.loading = false;
    if (!LOCAL.on && !cur()) render();
  }

  function publicBoardHTML() {
    const d = PUB.data;
    if (!d?.courses?.length) return PUB.loading ? `<p class="send-line">${ICON.spin}<span>טוען את מצב העבודה…</span></p>` : "";
    const age = (Date.now() - Date.parse(d.publishedAt)) / 3600000;
    const stale = age > PUBLIC_STALE_H;
    const cell = (n, of) => `<td><b class="num">${n}</b>${of && n < of ? `<small class="sub">מתוך ${of}</small>` : ""}</td>`;
    const courses = d.courses.map((c) => {
      const rows = c.assignments.filter((a) => !a.empty);
      const notYet = c.assignments.length - rows.length;
      const body = rows.map((a) => `<tr>
          <td><b>${esc(a.title)}</b>${a.due ? `<small class="sub">הגשה עד ${esc(when(a.due))}</small>` : ""}</td>
          <td><b class="num">${a.pulled}</b>${a.pulledAt ? `<small class="sub">${esc(when(a.pulledAt))}</small>` : ""}</td>
          ${cell(a.graded, a.pulled)}${cell(a.review)}${cell(a.approved, a.graded)}
          <td><b class="num">${a.returned}</b>${a.returnedAt ? `<small class="sub">${esc(when(a.returnedAt))}</small>` : ""}</td>
          <td class="col-hide-sm">${a.pullOwner ? esc(a.pullOwner) : `<span class="muted">—</span>`}</td>
        </tr>`).join("");
      return `<section class="panel" style="margin-bottom:24px">
        <div class="panel-head"><h2>${esc(c.name)}</h2><span class="meta">${rows.length ? plural(rows.length, "מטלה אחת נמשכה", "מטלות נמשכו") : "עוד לא נמשכה אף מטלה"}${notYet ? ` · ${notYet} עוד לא` : ""}</span></div>
        ${rows.length ? `<div class="table-wrap"><table class="board-table">
          <thead><tr><th>מטלה</th><th>נמשכו</th><th>נבדקו</th><th>לבדיקה ידנית</th><th>אושרו</th><th>הוחזרו למודל</th><th class="col-hide-sm">מושך/ת</th></tr></thead>
          <tbody>${body}</tbody></table></div>` : ""}
      </section>`;
    }).join("");
    return `<p class="hint" style="margin:0 0 16px">${stale ? `<span class="tag warn">לא עודכן מאז ${esc(when(d.publishedAt))}</span> המחשב שמפרסם את המספרים כנראה כבוי, אז ייתכן שהם ישנים.`
      : `עודכן ${esc(when(d.publishedAt))}${d.publishedBy ? `, מהמחשב של ${esc(d.publishedBy)}` : ""}. מתעדכן לבד.`}</p>${courses}`;
  }

  // אין חיבור למערכת שבמחשב, או שאין עדיין מטלות: אין מספרים להציג
  function offlineHTML() {
    const how = `
      <section class="pipeline" aria-label="מסלול הבדיקה">
        ${["pull", "grade", "ret"].map((st, idx) => `
          <article class="stage" data-state="idle">
            ${idx ? `<span class="stage-arrow" aria-hidden="true">${ICON.chev}</span>` : ""}
            <header class="stage-top"><span class="stage-mark">${STAGES[st].no}</span><div><h2>${STAGES[st].name}</h2></div></header>
            <p class="lead" style="margin:0">${esc(STAGES[st].desc)}</p>
          </article>`).join("")}
      </section>`;
    if (LOCAL.on && LOCAL.health?.root) {
      return `<div class="page-head"><div><h1>עוד אין מטלות בתיקייה</h1>
          <p>המערכת מחוברת לתיקיית OneDrive, אבל אין בה עדיין מטלה. מטלה חדשה נוספת פעם אחת משורת הפקודה, עם שמות התיקיות באנגלית, ואחר כך מושכים אליה מכאן:</p>
          <pre class="prompt" dir="ltr">python -m moodle ingest &lt;assignment id&gt; --course "Linear Algebra" --name "Assignment 1 - Vectors"</pre></div></div>${how}`;
    }
    if (LOCAL.on) return `<div class="page-head"><div><h1>תיקיית OneDrive לא נמצאה</h1><p>המערכת פועלת, אבל לא מצאה במחשב הזה את התיקייה של הקורס. ההסבר מופיע למעלה.</p></div></div>${how}`;
    const board = publicBoardHTML();
    return `
      ${board ? `<div class="page-head"><div><h1>מצב העבודה</h1>
        <p>כל אחד רואה כאן כמה הגשות נמשכו, נבדקו והוחזרו בכל מטלה. רק מספרים: בלי שמות, בלי ציונים ובלי קבצים. כדי למשוך, לבדוק ולהחזיר מהמחשב שלך, מחברים אותו פעם אחת (למטה).</p></div></div>${board}`
        : `<div class="page-head"><div><h1>המערכת לא מחוברת</h1>
        <p>האתר מציג רק נתונים אמיתיים, מתוך תיקיית OneDrive של הקורס. הם מגיעים מהמערכת שרצה במחשב שלך, ועכשיו היא לא מחוברת.</p></div></div>`}
      <section class="panel" style="margin-bottom:24px">
        <div class="panel-head"><h2>איך מתחברים</h2><span class="end tag warn">${LOCAL.probing ? (LOCAL.access === "prompt" ? "מחכה לאישור בכרום…" : "מנסה להתחבר…") : "לא מחובר"}</span></div>
        <div class="panel-body">
          <ol class="todo">
            <li>המערכת צריכה לרוץ במחשב הזה. <b>פעם ראשונה במחשב הזה?</b> הפקודה שבחלק הבא מתקינה אותה, כך שהיא עולה לבד, בלי חלון, בכל הדלקה. מחשב שכבר מותקן: היא עולה לבד, או ${IS_MAC ? `ב-Terminal: <code dir="ltr">bash start.sh</code> בתיקייה שלה` : `בלחיצה כפולה על <code dir="ltr">start.bat</code>`}.</li>
            <li>${accessStep()}</li>
          </ol>
          <div class="row-start">
            <button class="btn primary lg" data-act="recheck">${ICON.redo}התחבר</button>
            <a class="btn secondary small" href="${LOCAL_SITE}${esc(location.hash)}">פתח בכתובת המקומית (localhost:8765)</a>
          </div>
          <p class="hint">האתר מתחבר לבד ברגע שהמערכת במחשב עונה, ונשאר בכתובת הזו.</p>
        </div>
      </section>
      <section class="panel" style="margin-bottom:24px">
        <div class="panel-head"><h2>פעם ראשונה במחשב הזה? פקודה אחת מחברת אותו</h2><span class="meta">פעם אחת לכל אחד מהצוות</span></div>
        <div class="panel-body">
          <p class="lead">כל אחד בצוות מושך, בודק ומעלה דרך ה-Claude שלו, במחשב שלו. כדי שהכפתורים כאן יפעילו אותו, מחברים את המחשב פעם אחת:</p>
          <ol class="todo">
            <li>${IS_MAC ? "<b>פותחים Terminal:</b> לוחצים Cmd+רווח, כותבים Terminal ולוחצים Enter." : "<b>פותחים PowerShell:</b> לוחצים על מקש Windows, כותבים PowerShell ולוחצים Enter."}</li>
            <li><b>מדביקים את השורה הזו ולוחצים Enter:</b>
              <div class="row-start" style="margin-top:8px"><pre class="prompt" dir="ltr" style="flex:1">${esc(CONNECT_COMMAND)}</pre>
              <button class="btn primary small" data-act="copy-connect">${ICON.check}העתק</button></div>
              <p class="hint">${IS_MAC ? "במחשב Windows, ב-PowerShell" : "ב-Mac, ב-Terminal"}: <code dir="ltr">${esc(IS_MAC ? CONNECT_COMMANDS.win : CONNECT_COMMANDS.mac)}</code></p></li>
            <li><b>זהו.</b> הפקודה מתקינה מה שחסר (Git, Python, 7-Zip ו-Claude Code${IS_MAC ? ", בלי סיסמה" : ""}), מורידה את המערכת, מפעילה אותה כך שתעלה לבד, בלי חלון, בכל הדלקה של המחשב, ופותחת את האתר מחובר. מהפעם הבאה הקישור הזה מעביר לשם לבד.</li>
            <li><b>בלחיצה הראשונה על "משוך הגשות"</b> האתר מחבר את Claude Code לחשבון Claude שלך (נפתח דף התחברות) ובודק שהתוסף Claude in Chrome מחובר בכרום שלך ושכרום מחובר למודל. מאז כל משיכה רצה דרך ה-Claude שלך, וההגשות נשמרות ממוספרות בתיקיית OneDrive של הקורס.</li>
            <li><b>גישה לתיקייה:</b> מבקשים מהמרצה גישה לתיקייה YallaLinearit. בדפדפן, על התיקייה: Add shortcut to My files. באפליקציית OneDrive במחשב מתחברים עם חשבון האוניברסיטה.</li>
          </ol>
          <details style="margin-top:12px"><summary>בלי הפקודה: אותו דבר ביד</summary>
            <ol class="todo" style="margin-top:8px">
              <li><b>התוכנות</b>, ${IS_MAC
                ? `ב-Terminal: <code dir="ltr">xcode-select --install</code> (Git), Python 3.12 מ-python.org, <code dir="ltr">brew install sevenzip</code>`
                : `בחלון PowerShell: <code dir="ltr">winget install Python.Python.3.12</code>, <code dir="ltr">winget install 7zip.7zip</code>, <code dir="ltr">winget install Git.Git</code>`}</li>
              <li><b>המערכת:</b> בחלון חדש, בתיקייה שבה רוצים לשמור אותה: <code dir="ltr">git clone ${REPO_URL}</code></li>
              <li><b>מפעילים, פעם אחת:</b> ${IS_MAC ? `ב-Terminal, בתיקייה assignment-checker: <code dir="ltr">bash install-autostart.sh</code>.` : `לחיצה כפולה על <code dir="ltr">install-autostart.bat</code> בתיקייה assignment-checker.`} מעכשיו המערכת עולה לבד, בלי חלון, בכל פעם שהמחשב נדלק. בכל הפעלה היא מתעדכנת מ-GitHub, כך שכולם עובדים על אותה גרסה. (בלי הפעלה אוטומטית: ${IS_MAC ? `<code dir="ltr">bash start.sh</code>, והחלון של Terminal נשאר פתוח` : `לחיצה כפולה על <code dir="ltr">start.bat</code>, והחלון השחור נשאר פתוח`}.)</li>
            </ol>
          </details>
          <div class="row-start" style="margin-top:12px"><a class="btn secondary small" href="${REPO_URL}#readme" target="_blank" rel="noopener">ההסבר המלא ב-GitHub</a>
            <a class="btn secondary small" href="${IS_MAC ? "connect.sh" : "connect.ps1"}" target="_blank" rel="noopener">מה הפקודה עושה</a></div>
        </div>
      </section>
      ${how}`;
  }

  // ---------- הגרסה המחוברת: תיקיית OneDrive דרך השרת המקומי ----------
  // שער השלמות: באנר אחד למטלה הנוכחית עם מה ש-datastore doctor מצא (שגיאות, אזהרות), ו"תקן" למה שהוא יודע לתקן לבד
  const INTEGRITY_LEVEL = { reject: "שגיאה", warn: "אזהרה", info: "ידיעה" };
  function integrityOf(A) {
    return A ? D.integrity.find((r) => r.course === A.courseFolder && r.folder === A.folder) : null;
  }
  function integrityBannerHTML() {
    const A = cur(), R = integrityOf(A);
    if (!R || !R.problems?.length) return "";
    const shown = R.problems.filter((p) => p.level !== "info");
    if (!shown.length) return "";
    const s = R.summary || {}, open = state.integrityOpen;
    const fixable = (R.fixable || []).length;
    return `<div class="banner ${s.reject ? "warn" : ""} integrity" role="status">${ICON.warn}<div>
        <b>שלמות הנתונים: ${s.reject ? `${s.reject} שגיאות` : ""}${s.reject && s.warn ? ", " : ""}${s.warn ? `${s.warn} אזהרות` : ""}</b>
        <span class="muted"> · נבדק ${when(R.checked_at)}${fixable ? ` · ${fixable} סוגים אפשר לתקן לבד` : ""}</span>
        ${open ? `<ul class="integrity-list">${shown.slice(0, 40).map((p) => `<li><span class="chip">${INTEGRITY_LEVEL[p.level] || p.level}</span> ${esc(p.message)}</li>`).join("")}
          ${shown.length > 40 ? `<li class="muted">ועוד ${shown.length - 40}…</li>` : ""}</ul>` : ""}
      </div>
      <button type="button" class="btn secondary small" data-integrity-toggle>${open ? "סגור" : "פרטים"}</button>
      ${fixable ? `<button type="button" class="btn primary small" data-integrity-fix ${state.integrityFixing ? "disabled" : ""}>${state.integrityFixing ? ICON.spin : ICON.check}תקן מה שאפשר</button>` : ""}
    </div>`;
  }
  async function runIntegrityFix() {
    const A = cur();
    if (!A || state.integrityFixing) return;
    state.integrityFixing = true; render();
    try {
      const out = await api("api/integrity/fix", { method: "POST", body: JSON.stringify({ course: A.courseFolder, assignment: A.folder, dryRun: false }) });
      toast(out.done?.length ? out.done.join(" · ") : "לא היה מה לתקן", ICON.check);
      await loadLocal();
    } catch (e) {
      toast(e.message, ICON.warn);
    } finally {
      state.integrityFixing = false; render();
    }
  }

  function bannerHTML() {
    if (LOCAL.on && !LOCAL.health?.root) {
      return `<div class="banner warn">${ICON.warn}<div><b>המערכת פועלת, אבל תיקיית OneDrive של הקורס עוד לא נמצאה במחשב.</b><pre class="banner-pre">${esc(LOCAL.health?.error || "")}</pre></div><button class="btn secondary small" data-act="recheck">בדוק שוב</button></div>`;
    }
    return integrityBannerHTML();
  }

  function drivePanelHTML() {
    if (LOCAL.on) {
      const h = LOCAL.health || {};
      return `<section class="panel" style="margin-top:24px">
        <div class="panel-head"><h2>תיקיית OneDrive</h2><span class="end tag ${h.root ? "ok" : "warn"}">${h.root ? "מחובר" : "לא נמצאה"}</span></div>
        <div class="panel-body">
          ${h.root ? `<p class="lead">ההגשות, טבלאות הציונים והיומן נשמרים בתיקייה הזו, ו-OneDrive מסנכרן אותה לכל מי שיש לו גישה.</p>
            <div class="path-line" dir="ltr">${esc(h.root)}</div>
            <div class="row-start">
              <button class="btn secondary small" data-act="open-folder">${ICON.folder}פתח את תיקיית המטלה</button>
              <button class="btn secondary small" data-act="open-inbox">${ICON.upload}פתח את תיקיית ההורדות</button>
            </div>` : `<pre class="prompt">${esc(h.error || "")}</pre>`}
        </div>
      </section>`;
    }
    return `<section class="panel" style="margin-top:24px">
      <div class="panel-head"><h2>תיקיית OneDrive</h2><span class="end tag warn">לא מחובר</span></div>
      <div class="panel-body">
        <p class="lead">האתר קורא את תיקיית OneDrive של הקורס דרך המערכת שרצה במחשב שמסנכרן אותה:</p>
        <ol class="todo">
          <li>באפליקציית OneDrive מחברים את חשבון האוניברסיטה. בדפדפן, על התיקייה YallaLinearit, לוחצים Add shortcut to My files.</li>
          <li>מורידים את הריפו מ-GitHub ולוחצים פעם אחת על <code dir="ltr">${AUTOSTART_FILE}</code> (או בכל פעם על <code dir="ltr">${START_FILE}</code>).</li>
          <li>עובדים בכתובת <code dir="ltr">http://localhost:8765</code>. מי שפתח אותה פעם אחת מהאתר הציבורי מועבר אליה לבד.</li>
        </ol>
      </div>
    </section>`;
  }

  // עבודה אמיתית: מציגים את הקובץ עצמו. אחרי הבדיקה, את העבודה המסומנת
  function localDrawerHTML(s, head) {
    const url = (f) => AUTH.withKey(`${BASE}api/file?path=${encodeURIComponent(f.path)}`);
    const pdf = s.files.find((f) => f.marked) || s.files.find((f) => f.name.toLowerCase().endsWith(".pdf") && f.size);
    const qs = rubric().questions;
    const busy = s.status === "grading";
    const canGrade = LOCAL.health?.claude && !s.approved && s.status !== "returned" && !state.run[cur().id];
    return `${head}
      <div class="drawer-body">
        <div class="doc-col">
          ${pdf ? `<iframe class="pdf-view" src="${url(pdf)}" title="${esc(pdf.name)}"></iframe>`
            : `<div class="panel"><div class="empty"><strong>${esc(s.issue || "אין קובץ PDF לתצוגה")}</strong>אפשר לפתוח את הקבצים מהרשימה.</div></div>`}
        </div>
        <aside class="grade-col">
          <div class="grade-card">
            <h3 class="gc-title">הורדה</h3>
            <div class="dl-stack">${downloadsHTML(s)}</div>
            <ul class="file-list">${s.files.map((f) => `<li>${ICON.file}<a href="${url(f)}" target="_blank" rel="noopener" dir="ltr">${esc(f.name)}</a>${f.marked ? `<span class="muted">מסומן</span>` : ""}</li>`).join("") || `<li class="muted">אין קבצים</li>`}</ul>
          </div>
          <div class="grade-card">
            <h3 class="gc-title">${noGrade() ? "הבדיקה" : "ציון"}</h3>
            ${busy ? `<p class="muted" style="margin:0">Claude בודק את העבודה עכשיו.</p>`
              : s.score != null ? `${noGrade() ? `<p style="margin:0"><b>${okText(s)}</b><br><span class="muted">${s.approved ? "אושרה" : "עוד לא אושרה"}</span></p>
                  ${s.q && s.q.length === qs.length ? `<ul class="lvl-list">${qs.map((q, i) => `<li>${levelHTML(s.q[i], q.pts)}<span>${esc(q.req || `שאלה ${q.n}`)}</span></li>`).join("")}</ul>` : ""}`
                : `<div class="grade-top"><span class="big num">${s.score}</span><span class="lbl"><b>${s.approved ? "מאושר" : "עוד לא אושר"}</b>מתוך ${cur().maxGrade || 100}</span></div>`}
                ${!noGrade() && s.q && s.q.length === qs.length && !noRubric() ? `<ul class="breakdown">${qs.map((q, i) => `<li><label>${esc(q.req || `שאלה ${q.n}`)}</label><span class="num ${s.q[i] > q.pts ? "over" : ""}" ${s.q[i] > q.pts ? `title="יותר מהניקוד של השאלה במכוון: צריך לבדוק מחדש"` : ""}>${s.q[i]} / ${q.pts}</span><span class="track"><i class="${s.q[i] < q.pts ? "short" : ""}" style="width:${Math.min(100, (s.q[i] / q.pts) * 100)}%"></i></span></li>`).join("")}</ul>` : ""}
                ${s.review ? `<p class="hint"><span class="flag" style="white-space: normal">${s.approved ? "נבדקה ידנית" : "לבדיקה ידנית"}: ${esc(s.review)}</span></p>` : ""}`
              : `<p class="muted" style="margin:0">עוד לא נבדקה.</p>`}
            ${busy ? "" : gradedWithHTML(s)}
            <p class="hint">אחרי הבדיקה, העבודה עם ההערות נשמרת ב-"2 - Graded with comments" באותו מספר${noGrade() ? "" : ", והציון בקובץ הציונים של הבודק"}.</p>
          </div>
          ${s.feedback ? `<div class="grade-card"><h3 class="gc-title">משוב לסטודנט</h3><p style="margin:0; white-space: pre-line">${esc(s.feedback)}</p></div>` : ""}
        </aside>
      </div>
      <div class="drawer-foot"><span class="grow">${s.issue ? esc(s.issue) : "הקבצים שמורים בתיקיית OneDrive של המטלה."}</span>
        ${s.score != null || s.failed ? `<a class="btn ${needsReview(s) ? "primary" : "secondary"}" href="#/review?n=${s.id}">${ICON.pen}${needsReview(s) ? "לבדיקה ידנית" : editWord()}</a>` : ""}
        ${canGrade && !busy ? `<button class="btn ${s.status === "pulled" ? "primary" : "secondary"}" data-act="grade-one" data-id="${s.id}">${s.status === "pulled" ? ICON.grade + "בדוק עכשיו" : ICON.redo + "בדיקה חוזרת"}</button>` : ""}
        <button class="btn secondary" data-act="open-folder">${ICON.folder}פתח את התיקייה</button></div>`;
  }

  // ---------- בדיקה ידנית ----------
  // לכאן Claude שולח כל עבודה שהוא לא בטוח בה (needs_review), וגם עבודות שהבדיקה שלהן נכשלה. לכל עבודה: מה הבעיה ואיפה,
  // הערות מוכנות מהמכוון ומהטעויות הנפוצות עם הניקוד שלהן, והציון מחושב לבד. "אשר" שומר ועובר לעבודה הבאה.
  const hashParam = (k) => new URLSearchParams(location.hash.split("?")[1] || "").get(k);

  function reviewList(A = cur()) {
    const queue = A.subs.filter(needsReview);
    return { queue, done: A.subs.filter(wasReviewed) };
  }

  // ההערות המוכנות לשאלה: הטעויות המוכרות מהמכוון, הטעויות הנפוצות במטלה, ומה ש-Claude מצא בעבודה הזו. לכל אחת: בכמה מורידים
  function readyComments(qi, s) {
    const q = rubric().questions[qi], out = new Map();
    (q.deductions || []).forEach((d) => out.set(d.text, { text: d.text, pts: d.points, src: "rubric", n: 0 }));
    mistakeStats().filter((m) => m.q === qi).slice(0, 8).forEach((m) => {
      if (out.has(m.text)) out.get(m.text).n = m.count;
      else out.set(m.text, { text: m.text, pts: m.ded, src: "common", n: m.count });
    });
    const mine = s.mistakes?.[qi] || [];
    mine.forEach((t) => {
      if (!out.has(t)) out.set(t, { text: t, pts: mine.length === 1 && s.q ? q.pts - s.q[qi] : null, src: "claude", n: 0 });
    });
    return [...out.values()].slice(0, 6);
  }

  // הטיוטה שייכת לעבודה במטלה הזו (אותו מספר קיים בכל מטלה) ולמה שהמערכת מחזיקה עליה עכשיו (sig)
  const dkey = (s) => `${cur()?.id}:${s.id}`;
  const workSig = (s) => JSON.stringify([s.score ?? null, s.q || [], s.comments || [], s.feedback || "",
    (s.marks || []).map((m) => [m.page, m.x0, m.y0, m.x1, m.y1, m.text])]);
  const dirtyDrafts = () => Object.values(state.review.edits).some((d) => d.changed);
  function draft(s) {
    const key = dkey(s), sig = workSig(s), qs = rubric().questions;
    let d = state.review.edits[key];
    const boxes = () => (s.marks || []).map((m) => ({ x0: m.x0, y0: m.y0, x1: m.x1, y1: m.y1 }));
    const texts = () => (s.marks || []).map((m) => String(m.text ?? ""));
    // העבודה השתנתה מאז שהטיוטה נוצרה (נבדקה מחדש, מישהו אחר שמר, או שמירה שלי): טיוטה שלא נגעו בה מתחילה מחדש
    if (d && (d.points.length !== qs.length || (d.sig !== sig && !d.changed))) d = null;
    if (d && d.sig !== sig) {
      // נגעו בה: מה שנכתב כאן נשאר, אבל הסימונים נלקחים מהמצב החדש, כי המקומות הישנים כבר לא שייכים לסימונים האלה
      d.marks = boxes(); d.notes = texts(); d.gone = d.notes.map(() => false); d.sig = sig;
      setTimeout(() => toast(`עבודה ${s.id} השתנתה בינתיים במקום אחר. הסימונים חזרו למקום השמור, וכדאי לבדוק את הניקוד לפני השמירה.`, ICON.warn), 0);
    }
    if (d) return d;
    const fresh = s.score == null;  // נכשלה: מתחילים מניקוד מלא ומורידים לפי ההערות
    d = state.review.edits[key] = {
      sig,
      points: qs.map((q, i) => (fresh ? q.pts : s.q?.[i] ?? 0)),
      comments: qs.map((q, i) => s.comments?.[i] || ""),
      picks: qs.map((q, i) => [...(s.mistakes?.[i] || [])]),
      feedback: s.feedback || "",
      reason: "",
      changed: false,
      marks: boxes(),   // איפה כל סימון עכשיו (אלפיות של העמוד): מה שהוזז נשלח בשמירה
      notes: texts(),   // מה כתוב בכל סימון עכשיו: אדם יכול לכתוב את ההערה מחדש
      gone: (s.marks || []).map(() => false),   // סימונים שהאדם מחק
      // מה הוגש, לכל סעיף במכוון (רק במטלה שהציון שלה במודל נקבע לפי זה). עבודה בלי הנתון (נכשלה): הכול הוגש, עד שאומרים אחרת
      handed: cur()?.coursePolicy ? qs.map((q, i) => (s.submitted?.length === qs.length ? !!s.submitted[i] : true)) : null,
      handedChanged: false,
    };
    return d;
  }
  const draftTotal = (d) => {
    const qs = rubric().questions, full = qs.reduce((a, q) => a + q.pts, 0), max = cur().maxGrade || 100;
    return full ? Math.floor((d.points.reduce((a, b) => a + b, 0) / full) * max + 0.5) : 0;
  };

  // ציון הקורס (מה שעולה למודל) במטלה שהוא נקבע בה לפי מה שהוגש, כמו moodle/grades.course_grade: לכל שאלה חלק שווה,
  // כולו כשהוגש ממנה סעיף אחד לפחות ("any") או לפי חלק הסעיפים שהוגשו ("share"). null: למודל עולה ציון המכוון
  const courseGroups = (A) => { const out = []; (A.coursePolicy?.groups || []).forEach((g, i) => { let x = out.find((y) => y.name === g); if (!x) out.push(x = { name: g, at: [] }); x.at.push(i); }); return out; };
  function courseOf(A, s, d) {
    if (!A.coursePolicy || !d.handed) return null;
    if (!d.handedChanged && s.courseGrade != null) return s.courseGrade;   // כמו שנשמר (גם 0 על עבודה מוקלדת או זהה לאחרת)
    if (s.courseWhy) return 0;
    const groups = courseGroups(A), any = A.coursePolicy.perQuestion === "any", max = A.maxGrade || 100;
    if (!groups.length) return 0;
    const total = groups.reduce((a, g) => { const n = g.at.filter((i) => d.handed[i]).length; return a + (max / groups.length) * (any ? (n ? 1 : 0) : n / g.at.length); }, 0);
    return Math.floor(total + 0.5 + 1e-9);
  }
  // "מה הוגש": כל שאלה ככפתור, ומתחתיה הציון שיעלה למודל. "הגשה לא תקינה" מאפס הכול
  function handedHTML(A, s, d) {
    if (noGrade(A)) return "";
    const zeroAll = `<button type="button" class="link-btn" data-rv-zero-all title="0 בכל הסעיפים${A.coursePolicy ? ", ושום שאלה לא נחשבת כמוגשת" : ""}">הגשה לא תקינה: ציון 0</button>`;
    if (!A.coursePolicy || !d.handed) return `<div class="rq-block rv-handed"><h4>כל העבודה</h4><div class="rv-handed-acts">${zeroAll}</div></div>`;
    const groups = courseGroups(A);
    return `<div class="rq-block rv-handed"><h4>מה הוגש <small>קובע את הציון במודל</small></h4>
      <div class="rv-handed-chips" role="group" aria-label="אילו שאלות הוגשו">${groups.map((g, gi) => {
        const n = g.at.filter((i) => d.handed[i]).length;
        return `<button type="button" class="hc ${n && n < g.at.length ? "part" : ""}" data-rv-handed="${gi}" aria-pressed="${n > 0}" title="${n ? "הוגשה. לחיצה מסמנת שלא הוגשה" : "לא הוגשה. לחיצה מסמנת שהוגשה"}">${n ? ICON.check : ICON.close}<span>${esc(/^\d+$/.test(g.name) ? `שאלה ${g.name}` : g.name)}</span></button>`;
      }).join("")}</div>
      <p class="rv-handed-sum">הציון שיעלה למודל: <b class="num" id="rv-course">${fmt(courseOf(A, s, d))}</b> מתוך ${A.maxGrade || 100}${s.courseWhy && !d.handedChanged ? ` · ${esc(s.courseWhy)}` : ""}</p>
      <p class="rv-handed-help">במטלה הזו הציון במודל נקבע לפי השאלות שהוגשו, לא לפי הניקוד שלמעלה. הניקוד מופיע לסטודנט בעבודה הבדוקה.</p>
      <div class="rv-handed-acts">${zeroAll}<button type="button" class="link-btn" data-rv-handed="all">הכול הוגש</button></div></div>`;
  }

  // בחירה של הערה מוכנה: מסמנת אותה, מחשבת מחדש את הניקוד של השאלה וכותבת את ההערה
  function togglePick(s, qi, text) {
    const d = draft(s), q = rubric().questions[qi], opts = readyComments(qi, s);
    const picks = d.picks[qi];
    const at = picks.indexOf(text);
    if (at >= 0) picks.splice(at, 1); else picks.push(text);
    const lost = picks.reduce((a, t) => a + (opts.find((o) => o.text === t)?.pts || 0), 0);
    d.points[qi] = Math.max(0, half(q.pts - lost));
    d.comments[qi] = picks.length ? picks.join(". ") + "." : "";
    d.changed = true;
  }

  // עריכה של ציון קיים (לא אישור ראשון מהתור, ולא ציון ראשון לעבודה שנכשלה): חייבים לכתוב סיבה, כמו grade_edit.kind_of
  const isEdit = (s) => s.score != null && !needsReview(s);
  // לכל עבודה שנבדקה יש "ערוך ציון" ישר בשורה שלה בטבלה (וגם בחלונית העבודה), לכל אחד בצוות, לא משנה מי בדק
  const editWord = () => (noGrade() ? "ערוך הערות" : "ערוך ציון");
  const editLinkHTML = (s) => (s.score == null ? "" : `<a class="row-edit" data-row-link href="#/review?n=${s.id}" title="${needsReview(s) ? "לבדיקה ידנית" : editWord()} (עבודה ${s.id})">${ICON.pen}${needsReview(s) ? "לבדיקה" : editWord()}</a>`);

  // יומן העריכות של הציון (api/grade-log): מי, מתי, מאיזה ציון לאיזה ולמה
  function gradeLog(A, s) {
    const key = `${A.id}:${s.id}`, known = state.review.log[key];
    if (known !== undefined) return known;
    state.review.log[key] = null;
    api(`api/grade-log?course=${encodeURIComponent(A.courseFolder)}&assignment=${encodeURIComponent(A.folder)}&number=${s.id}`)
      .then((r) => { state.review.log[key] = r.history?.length ? r.history : (r.entries || []); }, () => { state.review.log[key] = []; })
      .then(() => { if (route() === "/review") render(); });
    return null;
  }
  const KIND_TEXT = { edit: "עריכה", review: "אישור מהבדיקה הידנית", first: "ציון ראשון" };
  // שורה אחת לכל אירוע ביומן (datastore/ledger.py): בדיקה אוטומטית, כישלון, עריכה, שחזור. "עריכה התחילה" לא מוצגת
  function histLine(e) {
    const who = `${esc(e.by || "")} · ${esc(when(e.at))}`;
    if (noGrade()) {
      const failed = ["grade_edit_failed", "grade_failed"].includes(e.action);
      const what = { grade_set: "בדיקה אוטומטית", grade_failed: "הבדיקה נכשלה", grade_replayed: "שוחזרה מהיומן" }[e.action]
        || (e.kind === "first" ? "בדיקה ראשונה בידי אדם" : KIND_TEXT[e.kind] || "עריכה");
      return `<div class="rv-hist-top"><span>${esc(what)} · ${who}</span></div>${e.reason ? `<p>${esc(e.reason)}</p>` : ""}
        ${failed ? `<p class="rv-hist-err">${esc(e.error || "")}</p>` : ""}`;
    }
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
    const log = (gradeLog(A, s) || []).filter((e) => e.action !== "grade_edit_intent");
    if (!log.length) return "";
    return `<details class="rv-hist"><summary>${noGrade(A) ? "היסטוריית הבדיקה" : "היסטוריית הציון"} (${log.length})</summary><ol>${log.slice().reverse().map((e) => `
      <li class="${["grade_edit_failed", "grade_failed"].includes(e.action) ? "failed" : ""}">${histLine(e)}</li>`).join("")}</ol></details>`;
  }

  // העמודים של ההגשה כתמונות (api/page), והסימונים של Claude מצוירים מעליהם במקום שלהם
  // v: המפתח של ההגשה כמו שהיא עכשיו (api/pages). עמוד שמתבקש איתו נשמר בדפדפן, אז חזרה לעבודה לא טוענת אותו שוב
  const pageUrl = (A, id, p, v) => AUTH.withKey(`${BASE}api/page?course=${encodeURIComponent(A.courseFolder)}&assignment=${encodeURIComponent(A.folder)}&number=${id}&page=${p}${v ? `&v=${v}` : ""}`);
  const pagesUrl = (A, id) => `api/pages?course=${encodeURIComponent(A.courseFolder)}&assignment=${encodeURIComponent(A.folder)}&number=${id}`;
  const pagesFrom = (r) => ({ n: r.pages || 0, sizes: r.sizes || [], v: r.v || "" });
  // { n: כמה עמודים, sizes: [רוחב, גובה] לכל עמוד, v }. הגודל שומר לכל תמונה את המקום שלה לפני שהיא נטענת
  function pagesOf(A, s) {
    const key = `${A.id}:${s.id}`, known = state.review.pages[key];
    if (known !== undefined) return known;
    state.review.pages[key] = null;
    api(pagesUrl(A, s.id))
      .then((r) => { state.review.pages[key] = pagesFrom(r); }, () => { state.review.pages[key] = { n: 0, sizes: [], v: "" }; })
      .then(() => { if (route() === "/review") render(); });
    return null;
  }

  // חימום מראש (אורי, 2026-12-15): כשעבודה מוצגת, העמודים של העבודות הבאות בתור ושל הקודמת נטענים ברקע, אחד אחד,
  // כדי שמעבר ביניהן לא יחכה לכלום. הדפדפן שומר אותם (v), וכאן מוחזקות התמונות של WARM_KEEP העבודות האחרונות;
  // ישנות יותר משתחררות. מערכת ישנה במחשב (בלי v) לא מחוממת: הדפדפן לא היה שומר את מה שנטען
  const WARM_AHEAD = 3, WARM_BEHIND = 1, WARM_KEEP = 10, WARM_WAIT_MS = 700;
  const warmed = new Map();   // "מטלה:עבודה" -> התמונות שנטענו, לפי סדר השימוש
  let warmRun = 0;
  function warmAround(A, list, at) {
    const mine = ++warmRun;
    const targets = [...list.slice(at + 1, at + 1 + WARM_AHEAD), ...list.slice(Math.max(0, at - WARM_BEHIND), at).reverse()];
    const live = () => mine === warmRun && route() === "/review" && cur() === A && LOCAL.on;
    (async () => {
      await new Promise((res) => setTimeout(res, WARM_WAIT_MS));   // קודם העבודה שמוצגת
      for (const x of targets) {
        if (!live()) return;
        const key = `${A.id}:${x.id}`;
        if (state.review.pages[key] === undefined) {
          state.review.pages[key] = null;
          try { state.review.pages[key] = pagesFrom(await api(`${pagesUrl(A, x.id)}&ahead=1`)); }
          catch { delete state.review.pages[key]; continue; }
          if (route() === "/review" && state.review.id === x.id) render();   // עברו אליה בינתיים, והיא מחכה לזה
        }
        const pg = state.review.pages[key];
        if (!pg || !pg.v) continue;
        const imgs = warmed.get(key) || [];
        warmed.delete(key); warmed.set(key, imgs);
        while (warmed.size > WARM_KEEP) warmed.delete(warmed.keys().next().value);
        for (let p = imgs.length + 1; p <= pg.n; p++) {
          if (!live()) return;
          await new Promise((res) => { const im = new Image(); im.onload = im.onerror = res; im.src = pageUrl(A, x.id, p, pg.v); imgs.push(im); });
        }
      }
    })();
  }

  // מעבר עכבר (או פוקוס) על קישור לעבודה בבדיקה הידנית: הרשימה של העמודים והעמוד הראשון מתחילים להיטען כבר עכשיו,
  // כך שהלחיצה פותחת עבודה מוכנה (אורי, 2026-12-17: "אחרי לחיצה יפתח מהר")
  const hoverWarm = (e) => {
    const a = e.target.closest?.('a[href^="#/review?n="]'), A = cur();
    if (!a || !A || !LOCAL.on) return;
    const id = new URLSearchParams(a.getAttribute("href").split("?")[1]).get("n"), key = `${A.id}:${id}`;
    if (!id || state.review.pages[key] !== undefined) return;
    state.review.pages[key] = null;
    api(`${pagesUrl(A, id)}&ahead=1`).then((r) => {
      const pg = state.review.pages[key] = pagesFrom(r);
      if (pg.n && pg.v) { const im = new Image(); im.src = pageUrl(A, id, 1, pg.v); }
      if (route() === "/review" && state.review.id === id) render();
    }, () => { delete state.review.pages[key]; });
  };
  document.addEventListener("mouseover", hoverWarm, { passive: true });
  document.addEventListener("focusin", hoverWarm);

  // מתמטיקה בהערות (math-text.js): העברית מימין לשמאל, וכל ביטוי כנוסחה אמיתית במקום שלו
  const mt = (t) => window.MathText.html(t, esc, window.katex);
  const mtNote = (t) => window.MathText.noteHTML(t, esc, window.katex);
  const mtSheet = (t) => window.MathText.sheetHTML(t, esc, window.katex);

  // הסימונים על העבודה: לאיזו שאלה כל אחד שייך, ואיפה הוא עכשיו בטיוטה (אדם יכול להזיז ולשנות גודל)
  const normLabel = (t) => String(t || "").replace(/\s+/g, "");
  const markQuestion = (m) => { const want = normLabel(m.part); return want ? rubric().questions.findIndex((q) => normLabel(q.req) === want) : -1; };
  const marksOfQuestion = (s, qi) => (s.marks || []).map((m, i) => i).filter((i) => !markGone(s, i) && markQuestion(s.marks[i]) === qi);
  // ההערה של סימון כמו שהיא עכשיו (אדם יכול לכתוב אותה מחדש), והאם הוא נמחק. הכול בטיוטה עד השמירה
  const noteOf = (s, i) => draft(s).notes?.[i] ?? String(s.marks[i].text ?? "");
  const markGone = (s, i) => !!draft(s).gone?.[i];
  const noteEdited = (s, d, i) => !!d.notes && d.notes[i].trim() !== "" && d.notes[i].trim() !== String(s.marks[i].text ?? "").trim();
  const BOX = ["x0", "y0", "x1", "y1"];
  const markMoved = (s, d, i) => !!d.marks[i] && BOX.some((k) => Math.abs(s.marks[i][k] - d.marks[i][k]) >= 0.5);
  const MIN_BOX = 5;   // כמו grade_edit._move_marks: סימון דק מדי מורחב סביב האמצע שלו, כדי שהשמירה לא תיכשל בגללו
  const wide = (lo, hi) => { if (hi - lo >= MIN_BOX) return [lo, hi]; const a = Math.min(1000 - MIN_BOX, Math.max(0, (lo + hi - MIN_BOX) / 2)); return [a, a + MIN_BOX]; };
  const sendBox = (b) => { const [x0, x1] = wide(b.x0, b.x1), [y0, y1] = wide(b.y0, b.y1); return { x0, y0, x1, y1 }; };
  // was: איפה הסימון היה כשהדף הוצג. המערכת מסרבת להזיז סימון שהשתנה בינתיים
  // כל סימון שהאדם שינה: הזיז, כתב לו הערה אחרת, או מחק
  const movedMarks = (s, d) => (s.marks || []).map((m, i) => i).filter((i) => d.gone?.[i] || markMoved(s, d, i) || noteEdited(s, d, i))
    .map((i) => ({ i, ...sendBox(d.gone?.[i] ? s.marks[i] : d.marks[i]), was: BOX.map((k) => s.marks[i][k]),
      ...(d.gone?.[i] ? { remove: true } : noteEdited(s, d, i) ? { text: d.notes[i].trim() } : {}) }));
  const boxArea = (b) => (b.x1 - b.x0) * (b.y1 - b.y0);
  const boxStyle = (b) => `left:${b.x0 / 10}%;top:${b.y0 / 10}%;width:${(b.x1 - b.x0) / 10}%;height:${(b.y1 - b.y0) / 10}%`;
  const dedOf = (m) => (noGrade() ? 0 : m.deduct || 0);   // בלי ציונים: סימון הוא רק הערה
  const dedHTML = (m) => (dedOf(m) > 0 ? `<em class="rv-ded num">−${fmt(m.deduct)}</em>` : "");

  function markHTML(s, d, i) {
    const m = { ...s.marks[i], text: noteOf(s, i) }, sel = state.review.sel === i;
    // סימון קטן מעל סימון גדול, כדי שגדול לא יבלע את הלחיצות על מה שבתוכו; הנבחר מעל כולם
    const z = sel ? 55 : 1 + d.marks.filter((b) => boxArea(b) > boxArea(d.marks[i])).length;
    return `<div class="rv-mark ${sel ? "sel" : ""} ${markMoved(s, d, i) || noteEdited(s, d, i) ? "moved" : ""}" id="rv-mark-${i}" data-rv-mark="${i}" style="${boxStyle(d.marks[i])};z-index:${sel ? 55 : Math.min(50, z)}"
      tabindex="0" role="button" aria-pressed="${sel}" aria-label="סימון ${i + 1}: ${esc(window.PlainMath.plain(m.text))}" title="${esc(window.PlainMath.plain(m.text))}${dedOf(m) > 0 ? ` (−${fmt(m.deduct)})` : ""}">
      <b class="rv-n num">${i + 1}${dedOf(m) > 0 ? `<i>−${fmt(m.deduct)}</i>` : ""}</b><i class="rv-grip" data-rv-resize aria-hidden="true"></i></div>`;
  }

  // ההערה המלאה של סימון שנבחר, צמודה אליו: מה כתוב, לאיזה סעיף, כמה ירד, וקישור לשאלה ולפתרון
  function calloutHTML(s, d, i) {
    const m = { ...s.marks[i], text: noteOf(s, i) }, b = d.marks[i], qi = markQuestion(m), q = rubric().questions[qi];
    const editing = state.review.noteEdit === i;
    const pos = `${b.y1 < 760 ? `top:calc(${b.y1 / 10}% + 10px)` : b.y0 > 240 ? `bottom:calc(${100 - b.y0 / 10}% + 10px)` : `top:calc(${b.y0 / 10}% + 14px)`};left:clamp(8px, calc(${(b.x0 + b.x1) / 20}% - 190px), calc(100% - 388px))`;
    return `<div class="rv-callout" style="${pos}">
      <div class="rv-co-head"><b class="rv-n num">${i + 1}</b><span>${esc(q?.req || m.part || "הערה")}</span>
        ${dedOf(m) > 0 ? dedHTML(m) : noGrade() ? "" : `<em class="rv-ded zero">בלי הורדה</em>`}
        <button type="button" class="rv-x" data-rv-unsel aria-label="סגור את ההערה">${ICON.close}</button></div>
      ${editing ? `<div class="rv-co-edit">
          <textarea id="rv-note-ta" data-rv-note-text="${i}" rows="4" maxlength="500" dir="auto" aria-label="ההערה של סימון ${i + 1}">${esc(d.notes[i])}</textarea>
          <p class="rq-preview" id="rv-note-prev" ${hasMath(d.notes[i]) ? "" : "hidden"}>${mtNote(d.notes[i])}</p>
          <div class="rv-co-acts"><button type="button" class="btn primary small" data-rv-note-done>${ICON.check}סיום</button>
            ${noteEdited(s, d, i) ? `<button type="button" class="link-btn" data-rv-note-back="${i}">החזר לנוסח של Claude</button>` : ""}</div>
        </div>` : `<div class="rv-co-text">${mtNote(m.text)}</div>`}
      <div class="rv-co-foot">
        ${editing ? `<span>ההערה נשמרת עם ${noGrade() ? "העבודה" : "הציון"}, ומופיעה כך בעבודה שהסטודנט מקבל</span>` : `<span class="rv-co-acts">
          <button type="button" class="link-btn" data-rv-note-edit="${i}">${noteEdited(s, d, i) ? "ערוך שוב" : "ערוך הערה"}</button>
          <button type="button" class="link-btn danger" data-rv-note-del="${i}">מחק הערה</button></span>
        ${markMoved(s, d, i) ? `<button type="button" class="link-btn" data-rv-reset="${i}">החזר למקום</button>` : `<span>גוררים כדי להזיז · הפינה משנה גודל</span>`}`}
      </div></div>`;
  }

  // הערה בשוליים, ליד העמוד ובגובה של הסימון שלה: המספר, כמה ירד, באיזה סעיף ולמה. לחיצה בוחרת את הסימון
  function noteHTML(s, d, i) {
    const m = { ...s.marks[i], text: noteOf(s, i) }, qi = markQuestion(m);
    return `<button type="button" class="rv-note ${state.review.sel === i ? "on" : ""} ${noteEdited(s, d, i) ? "edited" : ""}" data-rv-goto="${i}" data-y="${d.marks[i].y0}" data-note="${i}">
      <span class="rv-note-h"><b class="rv-n num">${i + 1}</b><span class="rv-note-q">${esc(qi >= 0 ? qLabel(qi) : m.part || "")}</span>
        ${dedOf(m) > 0 ? `<em class="rv-ded num">−${fmt(m.deduct)}</em>` : noGrade() ? "" : `<em class="rv-ded zero">בלי הורדה</em>`}</span>
      <span class="rv-note-t">${mtNote(m.text)}</span></button>`;
  }

  // ההערות בשוליים יורדות לגובה של הסימון שלהן, ואם שתיים נפגשות, השנייה מתחת לראשונה
  function layoutRails() {
    $$(".rv-page.railed").forEach((fig) => {
      const rail = $(".rv-rail", fig), sheet = $(".rv-sheet", fig);
      if (!rail || !sheet) return;
      const side = getComputedStyle(fig).display === "grid" && getComputedStyle(fig).gridTemplateColumns.split(" ").length > 1;
      let low = 0;
      $$(".rv-note", rail).forEach((n) => {
        if (!side) { n.style.top = ""; return; }
        const top = Math.max(low, (Number(n.dataset.y) / 1000) * sheet.offsetHeight - 6);
        n.style.top = `${top}px`;
        low = top + n.offsetHeight + 8;
      });
      rail.style.minHeight = side ? `${low}px` : "";
    });
  }
  window.addEventListener("resize", () => { if (route() === "/review") requestAnimationFrame(layoutRails); });
  document.addEventListener("load", (e) => { if (e.target.closest?.(".rv-pages")) requestAnimationFrame(layoutRails); }, true);
  // מעבר עכבר על הערה מדליק את הסימון שלה בעבודה, ולהפך
  ["mouseover", "mouseout"].forEach((type) => document.addEventListener(type, (e) => {
    const el = e.target.closest?.("[data-note], [data-rv-mark]");
    if (!el) return;
    const i = el.dataset.note ?? el.dataset.rvMark, on = type === "mouseover";
    $$(`[data-note="${i}"], #rv-mark-${i}`).forEach((x) => x.classList.toggle("hot", on));
  }));

  function docHTML(A, s, d) {
    const pg = pagesOf(A, s), orig = origFiles(s)[0], marked = markedFiles(s)[0];
    const has = s.marks?.length, show = state.review.marks && has, nMoved = movedMarks(s, d).length;
    const tools = `<header class="rv-col-head rv-doc-tools"><h2>העבודה</h2>
      ${has ? `<button type="button" class="rv-toggle" data-rv-marks aria-pressed="${!!state.review.marks}">${ICON.eye}${state.review.marks ? "הסימונים מוצגים" : "הסימונים מוסתרים"}<span class="num">${s.marks.filter((m, i) => !d.gone?.[i]).length}</span></button>` : `<span class="muted">אין סימונים על העבודה</span>`}
      ${nMoved ? `<span class="rv-moved">${plural(nMoved, "סימון אחד שונה", "סימונים שונו")} · <button type="button" class="link-btn" data-rv-reset="all">בטל</button></span>`
        : ""}
      ${pg && pg.n > 1 ? `<span class="rv-pnav" role="group" aria-label="דפדוף בעמודי העבודה">
        <button type="button" data-rv-page="-1" aria-label="העמוד הקודם" title="העמוד הקודם">↑</button>
        <span>עמוד <b class="num" id="rv-pnow">1</b> מתוך <b class="num">${pg.n}</b></span>
        <button type="button" data-rv-page="1" aria-label="העמוד הבא" title="העמוד הבא">↓</button></span>` : ""}
      <button type="button" class="rv-toggle rv-wide" data-rv-wide aria-pressed="${!!state.review.wide}" title="${state.review.wide ? "מחזיר את עמודת השאלה ופתרון המרצה" : "העבודה על רוב המסך; השאלה והפתרון חוזרים באותו כפתור"}">${state.review.wide ? "הצג את השאלה והפתרון" : "הסתר את השאלה והפתרון"}</button>
      <span class="rv-dl">
        ${orig ? `<a href="${fileUrl(orig, true)}" download>${ICON.download}ההגשה</a>` : ""}
        ${marked ? `<a href="${fileUrl(marked, true)}" download>${ICON.download}הבדוקה</a>` : ""}
      </span>
    </header>`;
    const pane = `<div class="rv-pane rv-pages" data-scroll="doc">`;
    if (pg === null) return `${tools}${pane}<div class="rv-page loading">${ICON.spin}טוען את העבודה…</div></div>`;
    if (!pg.n) return `${tools}${pane}<div class="rv-page empty">אין בהגשה עמודים שאפשר להציג.${orig ? ` אפשר להוריד את הקובץ.` : ""}</div></div>`;
    return `${tools}${pane}${Array.from({ length: pg.n }, (_, i) => i + 1).map((p) => {
      const size = pg.sizes[p - 1], on = (i) => !d.gone?.[i] && Number(s.marks[i].page) === p && s.marks[i].x1 > s.marks[i].x0;
      const here = show ? s.marks.map((m, i) => i).filter(on).sort((a, b) => d.marks[a].y0 - d.marks[b].y0) : [];
      return `<figure class="rv-page ${show ? "railed" : ""}" id="rv-pg-${p}" data-page="${p}">
        ${show ? `<aside class="rv-rail" aria-label="הטעויות בעמוד ${p}">${here.length ? here.map((i) => noteHTML(s, d, i)).join("")
          : `<p class="rv-rail-none">${ICON.check}אין טעויות בעמוד הזה</p>`}</aside>` : ""}
        <div class="rv-sheet">
          <img data-keep src="${pageUrl(A, s.id, p, pg.v)}" alt="עבודה ${s.id}, עמוד ${p}" ${p === 1 ? 'fetchpriority="high"' : 'loading="lazy"'} draggable="false"${size ? ` style="aspect-ratio:${size[0]} / ${size[1]}"` : ""}>
          ${show ? s.marks.map((m, i) => (on(i) ? markHTML(s, d, i) : "")).join("") : ""}
          ${show && state.review.sel != null && s.marks[state.review.sel] && on(state.review.sel) ? calloutHTML(s, d, state.review.sel) : ""}
        </div>
        ${pg.n > 1 ? `<figcaption>עמוד ${p} מתוך ${pg.n}</figcaption>` : ""}
      </figure>`;
    }).join("")}</div>`;
  }

  // העמוד שמול העיניים עכשיו: האחרון שהתחיל מעל שליש הגובה של העמודה (או של החלון, כשהעמודות זו מתחת לזו)
  function rvPageNow() {
    const pane = $(".rv-pages"), figs = $$(".rv-pages .rv-page[data-page]");
    if (!pane || !figs.length) return 0;
    const inPane = colsMode(), top = inPane ? pane.getBoundingClientRect().top : 0;
    const line = top + (inPane ? pane.clientHeight : window.innerHeight) * 0.35;
    let now = 1;
    figs.forEach((f) => { if (f.getBoundingClientRect().top <= line) now = Number(f.dataset.page); });
    return now;
  }
  let rvPageTick = 0;
  document.addEventListener("scroll", () => {
    if (rvPageTick || route() !== "/review") return;
    rvPageTick = requestAnimationFrame(() => { rvPageTick = 0; const el = $("#rv-pnow"), now = rvPageNow(); if (el && now) el.textContent = now; });
  }, { capture: true, passive: true });

  // השאלה והפתרון של המרצה לכל שאלה במכוון (api/reference: מגיליון התרגילים של המרצה, ואם אין - מהמכוון)
  function refOf(A) {
    const known = state.review.ref[A.id];
    if (known !== undefined) return known;
    state.review.ref[A.id] = null;
    api(`api/reference?course=${encodeURIComponent(A.courseFolder)}&assignment=${encodeURIComponent(A.folder)}`)
      // נכשל (מערכת ישנה בלי הכתובת הזו, או שהיא עולה מחדש): false, ומנסים שוב אחרי חצי דקה
      .then((r) => { state.review.ref[A.id] = r.questions || []; }, () => { state.review.ref[A.id] = false; setTimeout(() => { if (state.review.ref[A.id] === false) delete state.review.ref[A.id]; }, 30000); })
      .then(() => { if (route() === "/review") render(); });
    return null;
  }
  const refFor = (A, qi) => (refOf(A) || []).find((r) => normLabel(r.label) === normLabel(rubric().questions[qi]?.req)) || null;

  // שורה של סימון ברשימה: לחיצה מביאה אליו בעבודה ופותחת את ההערה שלו
  const markRowHTML = (s, i, withQ) => `<button type="button" class="rv-mrow ${state.review.sel === i ? "on" : ""}" data-rv-goto="${i}" title="הצג בעבודה (עמוד ${esc(s.marks[i].page)})">
      <b class="rv-n num">${i + 1}</b><span class="rv-mtext">${mtNote(noteOf(s, i))}<small>${withQ && markQuestion(s.marks[i]) >= 0 ? `${esc(qLabel(markQuestion(s.marks[i])))} · ` : ""}עמוד ${esc(s.marks[i].page)}</small></span>${dedHTML(s.marks[i])}</button>`;

  // הסעיף שפתוח עכשיו: זה שנבחר במפה. עד שנבחר: הראשון ש-Claude לא בטוח בו, ואחריו הראשון שירדו בו נקודות
  function curQ(s) {
    const qs = rubric().questions;
    if (state.review.qi != null && qs[state.review.qi]) return state.review.qi;
    const unsure = qs.findIndex((q, i) => s.unsure?.[i]), lost = qs.findIndex((q, i) => s.q && s.q[i] < q.pts);
    return (state.review.qi = unsure >= 0 ? unsure : lost >= 0 ? lost : 0);
  }
  const qLabel = (qi) => rubric().questions[qi]?.req || `שאלה ${qi + 1}`;

  // מפת הסעיפים: כל סעיפי המכוון בשורה אחת, עם הניקוד וכמה סימונים יש בו בעבודה. לחיצה פותחת את הסעיף בשתי
  // העמודות (השאלה והפתרון, הניקוד) ומביאה את העבודה לסימון הראשון שלו
  function mapHTML(s, d, qi) {
    return `<nav class="rv-map" aria-label="מפת הסעיפים" data-scroll="map">
      <span class="rv-map-t">סעיפים</span>
      ${rubric().questions.map((q, i) => {
        const p = d.points[i], n = marksOfQuestion(s, i).length;
        const st = s.unsure?.[i] ? "unsure" : p > q.pts ? "over" : p < q.pts ? "lost" : "full";
        const tip = `${s.unsure?.[i] ? "Claude לא בטוח. " : ""}${noGrade() ? (LEVELS[levelOf(p, q.pts)] || ["", ""])[1] : `${fmt(p)} מתוך ${q.pts}`}${n ? `, ${plural(n, "סימון אחד בעבודה", "סימונים בעבודה")}` : ""}`;
        return `<button type="button" class="qm ${st} ${i === qi ? "on" : ""}" id="rv-qm-${i}" data-rv-q="${i}" ${i === qi ? 'aria-current="true"' : ""} title="${esc(tip)}">
          <b>${esc(qLabel(i))}</b>${noGrade() ? levelHTML(p, q.pts) : `<span class="num"><i data-rv-qpts="${i}">${fmt(p)}</i>/${q.pts}</span>`}${n ? `<em class="num">${n}</em>` : ""}</button>`;
      }).join("")}
    </nav>`;
  }

  // נוסח שהצוות כתב לשאלה, לתשובה או לפתרון (api/reference, edits): טקסט רגיל -> HTML להצגה. שורה חדשה היא שורה
  // חדשה, **מודגש**, ונוסחאות בין $...$ או $$...$$ (בתוך נוסחה לא נוגעים בכלום)
  const MATH_SPLIT = /(\$\$[\s\S]+?\$\$|\$[^$]+?\$)/g;
  const editHTML = (t) => mtSheet(String(t ?? "").split(MATH_SPLIT)
    .map((part, i) => (i % 2 ? esc(part) : esc(part).replace(/\*\*([^*\n]+)\*\*/g, "<b>$1</b>").replace(/\n/g, "<br>"))).join(""));
  // הנוסח של המרצה (HTML מהשרת) כטקסט שנוח לערוך: שורות אמיתיות, **מודגש**, כל נוסחה מוצגת בשורה משלה
  function htmlToText(html) {
    const el = document.createElement("div");
    el.innerHTML = String(html ?? "");
    const walk = (n) => [...n.childNodes].map((c) => {
      if (c.nodeType === 3) return c.nodeValue.replace(/\s*\n\s*/g, " ");
      const tag = c.nodeName, inner = walk(c);
      if (tag === "BR") return "\n";
      if (tag === "B" || tag === "STRONG") return inner.trim() ? `${/^\s/.test(inner) ? " " : ""}**${inner.trim()}**${/\s$/.test(inner) ? " " : ""}` : inner;
      if (tag === "LI") return `- ${inner.trim()}\n`;
      return /^(P|DIV|UL|OL|H\d|TR|TABLE)$/.test(tag) ? `\n${inner}\n` : inner;
    }).join("");
    // נוסחה מוצגת: $$ בשורות משלו, וכל שורה של מטריצה (\) בשורה משלה, כדי שיהיה אפשר לקרוא ולתקן אותה
    const rows = (m, tex) => `\n$$\n${tex.trim().replace(/\\\\[ \t]*(?!\n)/g, "\\\\\n")}\n$$\n`;
    return walk(el).replace(/[ \t]*\$\$([\s\S]+?)\$\$[ \t]*/g, rows).replace(/[ \t]+\n/g, "\n").replace(/\n[ \t]+/g, "\n").replace(/\n{3,}/g, "\n\n").trim();
  }
  // שלושת החלקים של סעיף: הנוסח של המרצה להצגה (html) ואותו נוסח כטקסט לעריכה (text)
  function refParts(r) {
    const rubricOnly = r?.source === "rubric";
    return [
      { key: "question", title: "השאלה", cls: "",
        html: `${r?.stem ? `<div class="rf-stem">${mtSheet(r.stem)}</div>` : ""}${r?.question ? `<div class="rf-q">${mtSheet(r.question)}</div>` : ""}`,
        text: () => [r?.stem, r?.question].filter(Boolean).map(htmlToText).join("\n\n") },
      { key: "final", title: rubricOnly ? "התשובה לפי המכוון" : "התשובה הסופית", cls: "rf-final",
        html: rubricOnly ? (r.answer ? `<div>${mtSheet(r.answer)}</div>` : "") : (r?.final || []).map((x) => `<div>${mtSheet(x)}</div>`).join(""),
        text: () => (rubricOnly ? [r.answer] : r?.final || []).filter(Boolean).map(htmlToText).join("\n") },
      { key: "solution", title: rubricOnly ? "קווי הפתרון לפי המכוון" : "פתרון המרצה", cls: "",
        html: rubricOnly ? (r.outline ? `<div class="rf-sol">${mtSheet(r.outline)}</div>` : "") : (r?.solutions || []).map((x) => `<div class="rf-sol">${mtSheet(x)}</div>`).join(""),
        text: () => (rubricOnly ? [r.outline] : r?.solutions || []).filter(Boolean).map(htmlToText).join("\n\n") },
    ];
  }
  const refEditKey = (A, r, key) => `${A.id}|${r.label}|${key}`;

  // העמודה "השאלה ופתרון המרצה" של הסעיף הפתוח: מה נשאל, התשובה הסופית, והדרך המלאה של המרצה. כל חלק אפשר לערוך:
  // הנוסח של הצוות נשמר בתיקייה המשותפת ומוצג במקום, והנוסח של המרצה נשאר ואפשר לחזור אליו
  function refColHTML(A, qi) {
    const all = refOf(A), r = refFor(A, qi), ed = state.review.refEdit;
    const part = (x) => {
      const mine = r.edits?.[x.key], on = ed?.key === refEditKey(A, r, x.key);
      const head = `<h3><span>${x.title}</span>${mine ? `<em class="rf-edited" title="הנוסח של המרצה נשמר, ואפשר לחזור אליו">נערך${mine.by ? ` · ${esc(mine.by)}` : ""}${mine.at ? ` · ${when(mine.at)}` : ""}</em>` : ""}
        ${on ? "" : `<button type="button" class="rf-edit" data-rf-edit="${x.key}" aria-label="ערוך: ${x.title}">${ICON.pen}${mine || x.html ? "ערוך" : "כתוב"}</button>`}</h3>`;
      if (on) {
        const rows = Math.min(22, Math.max(5, ed.text.split("\n").length + 1));
        return `<section class="rf-sec editing">${head}
          <div class="rf-editor">
            <textarea id="rf-ta" data-rf-text rows="${rows}" spellcheck="false" aria-label="${x.title}: הנוסח לעריכה">${esc(ed.text)}</textarea>
            <p class="rf-help">נוסחה בתוך שורה: <code dir="ltr">$x^2$</code> · נוסחה בשורה משלה: <code dir="ltr">$$ ... $$</code> · מודגש: <code dir="ltr">**מילה**</code> · שורה חדשה: Enter</p>
            <div class="rf-preview ${x.cls}"><small>כך זה ייראה</small><div id="rf-prev">${editHTML(ed.text)}</div></div>
            <div class="rf-actions">
              <button type="button" class="btn primary small" data-rf-save ${ed.busy ? "disabled" : ""}>${ed.busy ? ICON.spin : ICON.check}שמור לכל הצוות</button>
              <button type="button" class="btn secondary small" data-rf-cancel ${ed.busy ? "disabled" : ""}>בטל</button>
              ${mine ? `<button type="button" class="link-btn" data-rf-restore ${ed.busy ? "disabled" : ""}>החזר לנוסח המרצה</button>` : ""}
            </div>
          </div></section>`;
      }
      const body = mine ? `<div class="rf-mine ${x.key === "solution" ? "rf-sol" : x.key === "question" ? "rf-q" : ""}">${editHTML(mine.text)}</div>` : x.html;
      return `<section class="rf-sec ${x.cls}">${head}${body || `<p class="rf-missing">אין נוסח מהמרצה לחלק הזה.</p>`}</section>`;
    };
    return `<section class="rv-col rv-col-ref" aria-label="השאלה ופתרון המרצה">
      <header class="rv-col-head"><div class="rv-col-t"><small>השאלה ופתרון המרצה</small><h2>${esc(qLabel(qi))}</h2></div></header>
      <div class="rv-pane rf-body" data-scroll="ref-${qi}">
        ${all === null ? `<p class="rf-none">${ICON.spin}טוען את השאלה…</p>` : ""}
        ${all === false ? `<p class="rf-none">השאלה והפתרון לא התקבלו מהמערכת במחשב הזה (היא ישנה, או עולה מחדש עכשיו). מנסה שוב בעוד חצי דקה.</p>` : ""}
        ${all && r && !r.source && !Object.keys(r.edits || {}).length ? `<p class="rf-none">לא נמצא לסעיף הזה נוסח ופתרון בגיליונות התרגילים של המרצה (התיקייה For bot). אפשר לכתוב אותם כאן.</p>` : ""}
        ${all && r ? refParts(r).map(part).join("") : ""}
      </div>
    </section>`;
  }

  async function saveRefEdit(restore) {
    const A = cur(), ed = state.review.refEdit;
    if (!A || !ed || ed.busy) return;
    if (!restore && ed.text.trim() === ed.from.trim()) { state.review.refEdit = null; render(); toast("לא שונה דבר"); return; }
    ed.busy = true; render();
    try {
      const r = await api("api/reference", { method: "POST", body: JSON.stringify({
        course: A.courseFolder, assignment: A.folder, label: ed.label, field: ed.field, text: restore ? "" : ed.text }) });
      state.review.ref[A.id] = r.questions || [];
      state.review.refEdit = null;
      toast(restore ? "חזרנו לנוסח של המרצה" : "הנוסח נשמר, וכל הצוות רואה אותו", ICON.check);
    } catch (e) {
      ed.busy = false;
      toast(/404|405/.test(e.message) ? "המערכת במחשב הזה ישנה ועוד לא יודעת לשמור נוסח. היא מתעדכנת לבד תוך שעה." : e.message, ICON.warn);
    }
    render();
  }

  const hasMath = (t) => window.MathText.parts(t).parts.some((p) => p.t !== "text");

  // העמודה "ניקוד והערות" של הסעיף הפתוח: מה Claude סימן, הניקוד, הערות מוכנות וההערה לסטודנט
  function gradeHTML(s, d, qi) {
    const qs = rubric().questions, q = qs[qi], pts = d.points[qi], mine = marksOfQuestion(s, qi), opts = readyComments(qi, s);
    const go = (to, text, cls) => (qs[to] ? `<button type="button" class="rv-qgo ${cls}" data-rv-q="${to}">${cls ? "" : ICON.chev}<span><small>${text}</small>${esc(qLabel(to))}</span>${cls ? ICON.chev : ""}</button>` : `<span></span>`);
    const others = (s.marks || []).map((m, i) => i).filter((i) => !mine.includes(i) && !markGone(s, i));
    return `<div class="rq-block"><h4>מה Claude סימן בסעיף הזה</h4>
        ${mine.length ? `<div class="rv-mrows">${mine.map((i) => markRowHTML(s, i)).join("")}</div>` : `<p class="rv-nomarks">אין סימונים בעבודה בסעיף הזה.</p>`}</div>
      ${noGrade() ? `<div class="rq-block"><h4>מצב הסעיף</h4>
        <div class="rv-levels" role="group" aria-label="מצב הסעיף">${Object.entries(LEVELS).map(([k, [sign, name]]) =>
          `<button type="button" class="lv ${k}" data-rv-set="${qi}|${k}" aria-pressed="${levelOf(pts, q.pts) === k}"><b aria-hidden="true">${sign}</b>${name}</button>`).join("")}</div>
        <p class="hint">מופיע לסטודנט כסימן ליד השאלה, בלי ציון ובלי נקודות.</p></div>` : `<div class="rq-block"><h4>ניקוד</h4>
        <div class="rq-score">
          <div class="stepper" dir="ltr">
            <button type="button" data-rv-step="${qi}|-0.5" aria-label="פחות חצי נקודה">−</button>
            <input type="number" id="rv-pts-${qi}" data-rv-pts="${qi}" value="${pts}" min="0" max="${q.pts}" step="0.5" aria-label="ניקוד ל${esc(qLabel(qi))}">
            <button type="button" data-rv-step="${qi}|0.5" aria-label="עוד חצי נקודה">+</button>
          </div>
          <span class="rq-of">מתוך ${q.pts}</span>
          <button type="button" class="link-btn" data-rv-set="${qi}|full">ניקוד מלא</button>
          <button type="button" class="link-btn" data-rv-set="${qi}|zero">אפס</button>
          ${s.q && s.q[qi] !== pts ? `<span class="rq-was">Claude נתן ${fmt(s.q[qi])}</span>` : ""}
        </div>
      </div>`}
      ${opts.length ? `<div class="rq-block"><h4>הערות מוכנות</h4><div class="rq-chips" role="group" aria-label="הערות מוכנות">${opts.map((o) => {
        const on = d.picks[qi].includes(o.text);
        return `<button type="button" class="rc" data-rv-pick="${qi}" data-text="${esc(o.text)}" aria-pressed="${on}"
          title="${o.src === "rubric" ? "מהמכוון" : o.src === "common" ? `טעות נפוצה במטלה (${o.n} עבודות)` : "Claude מצא את זה בעבודה"}">
          <span>${mt(noRowName(o.text))}</span>${o.pts && !noGrade() ? `<b class="num">−${fmt(o.pts)}</b>` : ""}</button>`;
      }).join("")}</div></div>` : ""}
      <div class="rq-block"><h4><label for="rv-c-${qi}">ההערה לסטודנט בסעיף הזה</label></h4>
        ${d.comments[qi] && !state.review.editing.has(`${dkey(s)}:${qi}`)
          ? `<div class="rq-said"><p>${mt(d.comments[qi])}</p><button type="button" class="link-btn" data-rv-edit="${qi}">ערוך</button></div>`
          : `<textarea class="rq-comment" id="rv-c-${qi}" data-rv-comment="${qi}" rows="3" dir="auto" placeholder="לא חובה">${esc(d.comments[qi])}</textarea>
        <p class="rq-preview" id="rv-prev-${qi}" ${hasMath(d.comments[qi]) ? "" : "hidden"}>${mt(d.comments[qi])}</p>`}
      </div>
      <div class="rv-qnav">${go(qi - 1, "הסעיף הקודם", "")}${go(qi + 1, "הסעיף הבא", "next")}</div>
      ${others.length ? `<details class="rq-block rv-allmarks"><summary>שאר הסימונים בעבודה <span class="num">${others.length}</span></summary>
        <div class="rv-mrows">${others.map((i) => markRowHTML(s, i, true)).join("")}</div></details>` : ""}`;
  }

  function reviewView() {
    const A = cur();
    if (!A) return offlineHTML();
    const I = info(A), { queue, done } = reviewList(A);
    const want = hashParam("n");
    if (want && A.subs.some((s) => s.id === want)) state.review.id = want;
    let s = A.subs.find((x) => x.id === state.review.id);
    if (!s || (!want && !needsReview(s))) s = queue[0] || null;
    state.review.id = s?.id || null;
    const shown = s ? `${A.id}:${s.id}` : null;
    if (state.review.shown !== shown) {   // עבודה אחרת: אין סימון נבחר, והסעיף הפתוח נבחר מחדש לפיה
      state.review.shown = shown; state.review.sel = null; state.review.qi = null; state.review.noteEdit = null; state.review.issueOpen = false;
      state.review.warm = null;
    }
    const total = queue.length + done.length;
    const top = `<header class="rv-top">
      <div><h1>בדיקה ידנית</h1>
        <p>${queue.length ? `${plural(queue.length, "מקרה מיוחד אחד מחכה", "מקרים מיוחדים מחכים")} לך: חסר תרגיל, חסר עמוד, מטלה אחרת או עמוד שאי אפשר לקרוא` : "אין מקרים מיוחדים שמחכים"}${done.length ? ` · ${done.length} כבר נבדקו` : ""}</p></div>
      ${total ? `<div class="rv-meter" role="progressbar" aria-label="כמה נבדקו" aria-valuemin="0" aria-valuemax="${total}" aria-valuenow="${done.length}"><i style="width:${(100 * done.length) / total}%"></i></div>` : ""}
    </header>`;
    if (!I.subs.length) return `${top}<section class="panel">${emptyPulled()}</section>`;
    if (!s) {
      return `${top}<section class="rv-empty">${ICON.check}<b>הכל נבדק</b><p>${I.graded.length ? "אין עבודות ש-Claude ביקש שאדם יסתכל עליהן." : "אחרי שלב הבדיקה, עבודות ש-Claude לא בטוח בהן יגיעו לכאן."}</p><a class="btn secondary" href="#/">ללוח הבקרה</a></section>`;
    }
    const d = draft(s), qs = rubric().questions, max = A.maxGrade || 100;
    const inQueue = queue.includes(s);
    const list = inQueue ? queue : A.subs.filter((x) => x === s || x.score != null || x.failed);
    const at = list.indexOf(s), prev = list[at - 1], next = list[at + 1];
    const around = `${shown}|${list.slice(Math.max(0, at - WARM_BEHIND), at + 1 + WARM_AHEAD).map((x) => x.id).join(",")}`;
    if (state.review.warm !== around) { state.review.warm = around; warmAround(A, list, at); }
    const k = kindOf(s), flagged = needsReview(s) || s.review || s.failed;
    const unsure = (s.unsure || []).map((u, i) => (u ? i : -1)).filter((i) => i >= 0);
    const over = overRubric(d.points), edit = isEdit(s);
    const blocked = !!noRubric() || over.length > 0;
    // הכלל קודם לכל: בלי מכוון אין טופס ניקוד, וניקוד שעובר את המכוון לא מאושר
    const rule = noRubric() ? rubricNoticeHTML()
      : over.length ? `<div class="notice rule-notice">${ICON.warn}<div><b>הניקוד בעבודה הזו לא לפי המכוון.</b>
          ${over.map((x) => `${esc(x.q.req || `שאלה ${x.i + 1}`)} קיבלה ${fmt(x.p)}, ובמכוון יש לה ${fmt(x.q.pts)}.`).join(" ")}
          כנראה היא נבדקה לפי חלוקה אחרת של הניקוד, אז צריך לתת ניקוד מחדש לכל השאלות לפי המכוון, או לבדוק אותה שוב עם Claude.
          ${LOCAL.health?.claude && !s.approved ? `<button type="button" class="btn secondary small" data-act="grade-one" data-id="${s.id}" ${state.run[A.id] ? "disabled" : ""}>${ICON.redo}לבדוק שוב עם Claude</button>` : ""}</div></div>`
      : "";
    // מה בדיוק מאשרים: באילו סעיפים ירדו נקודות, והאם שינית משהו ממה ש-Claude נתן
    const lost = qs.map((q, i) => i).filter((i) => d.points[i] < qs[i].pts);
    const changedQs = s.q ? qs.map((q, i) => i).filter((i) => d.points[i] !== s.q[i]).length : 0;
    const nMoved = movedMarks(s, d).length;
    const level = noGrade(A), fix = qs.filter((q, i) => levelOf(d.points[i], q.pts) !== "full").length;
    const sum = noRubric() ? "" : level ? (nMoved ? plural(nMoved, "סימון אחד שונה", "סימונים שונו") : "") : [
      lost.length ? `ירדו נקודות ${lost.length === 1 ? "בסעיף אחד" : `ב-${lost.length} סעיפים`}: ${lost.slice(0, 5).map((i) => esc(qs[i].req || i + 1)).join(", ")}${lost.length > 5 ? ` ועוד ${lost.length - 5}` : ""}` : "ניקוד מלא בכל הסעיפים",
      changedQs ? `שינית ניקוד ${changedQs === 1 ? "בסעיף אחד" : `ב-${changedQs} סעיפים`}` : s.q ? "הניקוד כמו ש-Claude נתן" : "",
      nMoved ? plural(nMoved, "סימון אחד שונה", "סימונים שונו") : "",
    ].filter(Boolean).join(" · ");
    const qi = noRubric() || !qs.length ? -1 : curQ(s), q = qs[qi], pts = q ? d.points[qi] : 0;
    // הודעה ארוכה מוצגת בשתי שורות עם "הצג הכול", כדי שהעבודה עצמה תתחיל גבוה במסך
    const issueLong = k === "unreadable_file" || String(s.failed || s.review || "").length + String(s.missing || "").length > 150;
    // למה העבודה כאן. במסך רחב ההודעה בראש עמודת הניקוד, כדי שהעבודה תתחיל גבוה במסך; במסך צר, מעל הכול
    const issue = (where) => (flagged ? `<div class="rv-issue at-${where} k-${k} ${issueLong ? "long" : ""} ${state.review.issueOpen ? "open" : ""}">
          <div class="rv-issue-text">
          ${s.missing ? `<p class="rv-missing">חסר: <b>${esc(s.missing)}</b></p>` : ""}
          <p>${s.failed ? esc(s.failed) : mt(s.review || "Claude ביקש שאדם יבדוק את העבודה.")}</p>
          ${k === "unreadable_file" ? `<p class="rv-origin"><b>הנזק נמצא בקובץ כמו שהוא שמור במודל, לא נוצר במערכת.</b> המערכת לא משנה קובצי הגשה: הקובץ כאן זהה בית בבית למה שהורד ממודל (נבדק בכל משיכה), והנזק מתגלה בבדיקת השלמות של הקובץ עצמו. העמודים שמוצגים כאן מצוירים מאותו קובץ, אחרי שחזור של מה שאפשר.
            ${origFiles(s)[0] ? `<a href="${fileUrl(origFiles(s)[0])}" target="_blank" rel="noopener">פתיחת הקובץ המקורי של הסטודנט</a> להשוואה.` : ""}</p>` : ""}
          ${s.failed && /דיו/.test(s.failed) ? `<p class="rv-origin">המערכת לא הצליחה לצייר עמוד בלי לאבד חלק מהכתב, ולכן לא ${noGrade(A) ? "בדקה אותה. אפשר לבדוק אותה כאן" : "נתנה ציון. אפשר לתת ציון כאן"} לפי <a href="${origFiles(s)[0] ? fileUrl(origFiles(s)[0]) : "#"}" target="_blank" rel="noopener">הקובץ המקורי של הסטודנט</a>.</p>` : ""}
          </div>
          ${issueLong ? `<button type="button" class="link-btn rv-issue-more" data-rv-issue aria-expanded="${!!state.review.issueOpen}">${state.review.issueOpen ? "הצג פחות" : "הצג הכול"}</button>` : ""}
          ${s.failed && LOCAL.health?.claude ? `<button class="btn secondary small" data-act="grade-one" data-id="${s.id}" ${state.run[A.id] ? "disabled" : ""}>${ICON.redo}לבדוק שוב עם Claude</button>` : ""}
        </div>` : "");
    return `<div class="rv-app">
      <header class="rv-head">
        <h1>בדיקה ידנית</h1>
        <span class="rv-work">עבודה <b class="num">${s.id}</b></span>
        ${flagged ? `<span class="rv-kind k-${k}">${esc(REVIEW_KIND[k][0])}</span>` : s.approved ? `<span class="rv-kind ok">אושרה${s.reviewedBy ? ` · ${esc(s.reviewedBy)}` : ""}</span>` : ""}
        ${list.length > 1 ? `<nav class="rv-steps" aria-label="${inQueue ? "העבודות בתור" : "העבודות שנבדקו"}">
          ${prev ? `<a class="rv-go" href="#/review?n=${prev.id}" title="עבודה ${prev.id}">${ICON.chev}<span>העבודה הקודמת</span></a>` : `<span class="rv-go off" aria-hidden="true">${ICON.chev}<span>העבודה הקודמת</span></span>`}
          ${inQueue ? `<div class="rv-pills" data-scroll="pills">${list.map((x) => `<a class="rv-pill ${x.id === s.id ? "on" : ""}" href="#/review?n=${x.id}" title="${esc(REVIEW_KIND[kindOf(x)][0])}" ${x.id === s.id ? 'aria-current="true"' : ""}><i class="k-${kindOf(x)}"></i>${x.id}</a>`).join("")}</div>`
            : `<span class="rv-at num">${at + 1} מתוך ${list.length}</span>`}
          ${next ? `<a class="rv-go next" href="#/review?n=${next.id}" title="עבודה ${next.id}"><span>העבודה הבאה</span>${ICON.chev}</a>` : `<span class="rv-go next off" aria-hidden="true"><span>העבודה הבאה</span>${ICON.chev}</span>`}
        </nav>` : ""}
        <span class="rv-queue">${queue.length ? plural(queue.length, "עבודה אחת מחכה לבדיקה ידנית", "עבודות מחכות לבדיקה ידנית") : "אין עבודות שמחכות לבדיקה ידנית"}${done.length ? ` · ${done.length} נבדקו` : ""}</span>
      </header>
      ${issue("top")}
      ${rule}
      ${q ? mapHTML(s, d, qi) : ""}
      <div class="rv-cols ${q ? "" : "one"} ${q && state.review.wide ? "wide" : ""}">
        <section class="rv-col rv-col-doc" aria-label="העבודה">${docHTML(A, s, d)}</section>
        ${q ? `${refColHTML(A, qi)}
        <form class="rv-col rv-col-grade" data-rv-form="${s.id}" autocomplete="off" aria-label="${level ? "הערות" : "ניקוד והערות"}">
          <header class="rv-col-head"><div class="rv-col-t"><small>${level ? "הערות" : "ניקוד והערות"}</small><h2>${esc(qLabel(qi))}${s.unsure?.[qi] ? `<em class="rq-flag">Claude לא בטוח</em>` : ""}</h2></div>
            ${level ? levelHTML(pts, q.pts) : `<span class="rq-pts num ${pts > q.pts ? "over" : pts < q.pts ? "lost" : ""}"><i data-rv-qpts="${qi}">${fmt(pts)}</i><small>/${q.pts}</small></span>`}</header>
          <div class="rv-pane" data-scroll="grade-${qi}">
            ${issue("side")}
            ${unsure.length > (s.unsure?.[qi] ? 1 : 0) ? `<p class="rv-unsure">Claude לא בטוח גם ב${unsure.filter((i) => i !== qi).map((i) => `<button type="button" class="link-btn" data-rv-q="${i}">${esc(qLabel(i))}</button>`).join(", ")}</p>` : ""}
            ${gradeHTML(s, d, qi)}
            ${handedHTML(A, s, d)}
            <details class="rv-fb" ${state.review.fbOpen ? "open" : ""}><summary>משוב כללי לסטודנט על כל העבודה</summary>
              <textarea id="rv-fb" data-rv-feedback rows="4" dir="auto" aria-label="משוב לסטודנט">${esc(d.feedback)}</textarea></details>
            ${historyHTML(A, s)}
            ${gradedWithHTML(s)}
          </div>
          <div class="rv-bar">
            ${edit ? `<div class="rv-reason"><label for="rv-reason">סיבה לשינוי <small>לא חובה</small></label>
              <textarea id="rv-reason" data-rv-reason rows="1" maxlength="1000" placeholder="למשל: ערעור, הנימוק נמצא בעמוד 2" title="אם כותבים, נרשם ביומן עם השם שלך${level ? " והשעה" : ", השעה, הציון הקודם והחדש"}">${esc(d.reason)}</textarea></div>` : ""}
            ${level ? `<div class="rv-total" ${sum ? `title="${esc(sum)}"` : ""}><span>${fix ? plural(fix, "סעיף אחד עם מה לתקן", "סעיפים עם מה לתקן") : "כל הסעיפים תקינים"}</span></div>` : `<div class="rv-total" ${sum ? `title="${esc(sum.replace(/<[^>]+>/g, ""))}"` : ""}><span>הציון</span><b class="num" id="rv-total">${draftTotal(d)}</b><span>/ ${max}</span>${A.coursePolicy && d.handed ? `<span class="rv-course" title="במטלה הזו הציון שעולה למודל נקבע לפי השאלות שהוגשו">במודל <b class="num" id="rv-course-bar">${fmt(courseOf(A, s, d))}</b></span>` : ""}</div>`}
            <button type="submit" class="btn primary" ${savingNow.has(`${A.id}:${s.id}`) || blocked ? "disabled" : ""} title="${blocked ? "אפשר לאשר רק ניקוד לפי המכוון" : "Ctrl+Enter"}" data-rv-submit>${savingNow.has(`${A.id}:${s.id}`) ? ICON.spin : ICON.check}${needsReview(s) ? (next ? "אשר ועבור לבאה" : "אשר") : edit ? "שמור שינוי" : "שמור"}</button>
          </div>
        </form>` : ""}
      </div>
    </div>`;
  }

  // "שמור" / "אשר ועבור לבאה" (אורי, 2026-12-17): עוברים מיד לעבודה הבאה, והשמירה רצה ברקע. עד שהיא נגמרת
  // העבודה יוצאת מהתור ומסומנת "נשמרת"; נכשלה: היא חוזרת לתור עם כל מה שנכתב בה, והודעה אומרת לאיזו עבודה לחזור.
  // אפשר לשמור עבודה הבאה לפני שהקודמת נגמרה (השרת נועל כל כתיבה לבד), אבל לא את אותה עבודה פעמיים
  const savingNow = new Set();   // "מטלה:עבודה" שנשמרות עכשיו ברקע
  async function saveReview(id) {
    const A = cur(), s = A?.subs.find((x) => x.id === id), key = `${A?.id}:${id}`;
    if (!s || savingNow.has(key)) return;
    const d = draft(s), wasQueued = needsReview(s);
    if (noRubric() || overRubric(d.points).length) { toast(noRubric() || `אפשר לאשר רק ניקוד לפי המכוון. ${RUBRIC_RULE}`, ICON.warn); return; }
    const { queue } = reviewList(A), moved = movedMarks(s, d);
    const at = queue.findIndex((x) => x.id === id);
    const next = wasQueued ? (queue[at + 1] || queue.find((x) => x.id !== id)) : null;
    const body = JSON.stringify({
      course: A.courseFolder, assignment: A.folder, number: id,
      points: d.points, comments: d.comments, feedback: d.feedback, mistakes: d.picks, reason: d.reason,
      marks: moved,
      // מה הוגש נשלח כשהאדם שינה אותו, או כשלעבודה עוד אין ציון קורס (הבדיקה נכשלה, והציון הראשון הוא של אדם)
      ...(A.coursePolicy && d.handed && (d.handedChanged || s.courseGrade == null) ? { submitted: d.handed } : {}),
    });
    savingNow.add(key);
    const was = { approved: s.approved };
    s.approved = s.approved || "נשמרת…";   // יוצאת מהתור כבר עכשיו
    const target = next ? `#/review?n=${next.id}` : wasQueued ? "#/review" : location.hash;
    if (location.hash === target) render(); else location.hash = target;
    try {
      const r = await api("api/review", { method: "POST", body });
      const savedWord = noGrade(A) ? "העבודה נשמרה," : "הציון נשמר,";
      // מערכת ישנה במחשב (לפני הזזת הסימונים) שומרת את הציון ומתעלמת מהסימונים: אומרים את זה
      if (moved.length && r.marks_moved == null) toast(`${savedWord} אבל המערכת במחשב הזה ישנה ולא שמרה את השינויים בסימונים. היא מתעדכנת לבד תוך שעה.`, ICON.warn);
      else if (moved.some((m) => m.text || m.remove) && r.marks_moved < moved.length) toast(`${savedWord} אבל המערכת במחשב הזה ישנה ולא שמרה הערות שנערכו או נמחקו. היא מתעדכנת לבד תוך שעה.`, ICON.warn);
      delete state.review.edits[key];
      delete state.review.log[key];
      toast((noGrade(A) ? `עבודה ${id} נשמרה` : r.from != null && String(r.from) !== String(r.grade) ? `עבודה ${id}: הציון שונה מ-${r.from} ל-${r.grade}` : `עבודה ${id} נשמרה: ${r.grade}`)
        + (r.not_updated?.length ? `. לא עודכן עכשיו: ${r.not_updated.join(", ")} (יתעדכן בפעם הבאה)` : ""));
      // השרת החזיר את השורה של העבודה כמו שהיא עכשיו: מחליפים רק אותה. מערכת ישנה במחשב, בלי השורה: טוענים הכול
      const i = r.sub ? A.subs.findIndex((x) => x.id === id) : -1;
      if (i >= 0) A.subs[i] = r.sub; else await loadLocal();
    } catch (e) {
      Object.assign(s, was);   // חוזרת לתור כמו שהייתה, והטיוטה שלה (מה שנכתב) נשארת
      delete state.review.log[key];  // גם עריכה שנכשלה באמצע נרשמת ביומן
      toast(`עבודה ${id} לא נשמרה, והיא חזרה לתור עם מה שכתבת: ${e.message}`, ICON.warn);
    } finally {
      savingNow.delete(key);
      if (route() === "/review") render();
    }
  }

  // ---------- סטטיסטיקה: לשונית הדשבורד של מסד הנתונים (stats/, api/stats) ----------
  // כל מה שבמסד, לכל המטלות: טבלה לכל קורס להשוואה בין מטלות, ולמטלה שנבחרה ההתפלגות, השאלות והטעויות הנפוצות.
  // המספרים מגיעים מהמודול stats בלבד (אותם מספרים שהאתר מראה בלוח הבקרה), אף פעם לא מחושבים כאן.
  const KIND_LABEL = (k) => (REVIEW_KIND[k] || [k])[0];
  const statOf = (key) => D.stats.find((s) => s.key === key);
  const pctCell = (v) => (v == null ? `<span class="muted">—</span>` : `${v}%`);
  const numCell = (v) => (v == null ? `<span class="muted">—</span>` : fmt(v));
  // צבע פס "הצלחה" לפי אחוז: אדום מתחת ל-60, ירוק מ-90 ומעלה, ובין לבין מעבר הדרגתי אדום ← כתום ← ירוק.
  // צבעי האתר עצמם (--red, --warn, --ok), אז זה עובד גם במצב כהה
  const successColor = (pct) => {
    if (pct == null) return "";
    if (pct < 60) return "var(--red)";
    if (pct >= 90) return "var(--ok)";
    const t = (pct - 60) / 30;
    return t < 0.5
      ? `color-mix(in srgb, var(--warn) ${Math.round(t * 200)}%, var(--red))`
      : `color-mix(in srgb, var(--ok) ${Math.round((t - 0.5) * 200)}%, var(--warn))`;
  };
  const successBar = (pct) => `<i style="width:${pct ?? 0}%${pct == null ? "" : `;background:${successColor(pct)}`}"></i>`;

  // הסטטיסטיקה של מטלה, מאותו מסד נתונים (Statistics/ בדרייב): בשלב "בדיקה וציון" לכל מטלה שיש בה עבודות בדוקות
  // השם האמיתי של הסעיף במכוון ("קבוצות 11א", "8ב"), כי כך מתייחסים אליו. בלי שם: מספר הסידור
  const qName = (q) => (q.label && window.RubricPoints.shortName(q.label)) || `שאלה ${q.index}`;
  const statKeyOf = (A) => (A ? `${A.courseFolder}/Assignment ${A.n - 1}` : null);
  const statOfAssignment = (A) => statOf(statKeyOf(A));
  const statNoGrade = (S) => noGrade(D.assignments.find((A) => statKeyOf(A) === S.key) || null);
  function assignmentStatsHTML(A) {
    const S = statOfAssignment(A);
    if (!S?.counts?.graded) return "";
    const g = S.grade, k = S.counts, bare = noGrade(A), pctOf = (q) => (bare ? q.full_marks_pct : q.success_pct);
    const tile = (label, value, sub = "", cls = "") => `<div class="stat ${cls}"><span class="stat-l">${label}</span><b class="stat-v num">${value}</b>${sub ? `<span class="stat-s">${sub}</span>` : ""}</div>`;
    const qs = S.per_question.map((q) => `<li><span class="sq-l">${esc(qName(q))}</span>
        <span class="track">${successBar(pctOf(q))}</span><b class="num">${pctCell(pctOf(q))}</b>
        <small class="muted">${q.mistakes[0] ? mistakeText(q.mistakes[0].text) : ""}</small></li>`).join("");
    const top = mergeMistakes(S.per_question.flatMap((q) => q.mistakes.map((m) => ({ ...m, q: q.index, ql: qName(q) })))).slice(0, 3);
    return `<section class="panel a-stats" aria-label="הסטטיסטיקה של המטלה">
      <div class="panel-head"><h3>הסטטיסטיקה של המטלה</h3>
        <span class="meta">ממסד הנתונים בדרייב · חושב ${when(S.computed_at)}</span>
        <span class="end btn-pair"><button class="btn secondary small" data-report-open="${esc(S.course)}|${esc(S.folder)}|${esc(S.title || "")}">${ICON.file}הפקת דוח</button>
          <button class="btn ghost small" data-stats-open="${esc(S.key)}">${ICON.chev}כל הנתונים</button></span></div>
      <div class="panel-body">
        <div class="stat-row">
          ${tile("נבדקו", `${k.graded}<small>/${k.submitted}</small>`, k.submitted ? `${Math.round((100 * k.graded) / k.submitted)}% מההגשות` : "")}
          ${bare ? "" : tile("ממוצע", fmt(g.mean), `מתוך ${S.max_grade}`) + tile("חציון", fmt(g.median), g.sd != null ? `סטיית תקן ${fmt(g.sd)}` : "")
            + tile("עוברים", g.pass_pct != null ? `${g.pass_pct}%` : "—", `ציון ${fmt(0.6 * S.max_grade)} ומעלה`)}
          ${tile("לבדיקה ידנית", k.needs_review, "מקרים לאדם", k.needs_review ? "warn" : "ok")}
          ${tile("אושרו", `${k.approved}<small>/${k.graded}</small>`, bare ? "עבודות שאדם אישר" : "ציונים שאדם אישר")}
        </div>
        ${qs ? `${bare ? `<p class="hint">בכמה מהעבודות הסעיף תקין:</p>` : ""}<ol class="sq-list" aria-label="${bare ? "אחוז העבודות שהסעיף תקין בהן" : "הצלחה לפי שאלה"}">${qs}</ol>` : ""}
        ${top.length ? `<p class="hint">הטעויות הנפוצות: ${top.map((m) => `${mistakeText(m.text)} <small class="num">(${esc(questionsOf(m.parts.map((x) => x.ql)))}, ${m.count} מקרים)</small>`).join(" · ")}</p>` : ""}
      </div>
    </section>`;
  }

  function statsView() {
    if (!LOCAL.on) return offlineHTML();
    const all = D.stats.filter((s) => !s.error), withData = all.filter((s) => s.counts?.graded);
    const errors = D.stats.filter((s) => s.error);
    const curKey = cur() ? `${cur().courseFolder}/Assignment ${cur().n - 1}` : null;
    if (curKey !== state.statsCurSeen) {   // הבורר למעלה זז: הפירוט והפקת הדוח עוברים למטלה שנבחרה (אחרת נשארו על המטלה הראשונה, למשל דיסקרטית 0)
      state.statsCurSeen = curKey;
      if (withData.some((s) => s.key === curKey)) state.statsKey = curKey;
    }
    if (!statOf(state.statsKey)?.counts?.graded) state.statsKey = (withData.find((s) => s.key === curKey) || withData[0])?.key || null;
    const S = statOf(state.statsKey);
    const newest = all.map((s) => s.computed_at).filter(Boolean).sort().pop();
    const head = `<div class="page-head">
      <div><h1>סטטיסטיקה</h1>
        <p>מסד הנתונים של הבדיקה: לכל מטלה ולכל שאלה, ממוצע, התפלגות, טעויות נפוצות וכמה מחכות לאדם. מספרים בלבד, בלי שום פרט מזהה של סטודנט. מתעדכן לבד אחרי כל בדיקה ואישור, בכל המחשבים של הצוות.</p>
        ${newest ? `<p class="muted">עודכן לאחרונה ${when(newest)} · הקבצים: <code dir="ltr">Statistics/</code> בתיקייה המשותפת · <code dir="ltr">python -m stats show</code> מהמסוף</p>` : ""}</div>
    </div>
    ${errors.map((e) => `<div class="notice">${ICON.warn}<div><b>${esc(e.key)}</b>: הסטטיסטיקה לא חושבה. ${esc(e.error)}</div></div>`).join("")}`;
    if (!withData.length) return `${head}<section class="rv-empty">${ICON.check}<b>עוד אין עבודות בדוקות</b><p>אחרי הבדיקה הראשונה המטלה תופיע כאן עם הממוצע, ההתפלגות והטעויות הנפוצות שלה.</p></section>`;
    return `${head}${D.courses.map((c) => statsCourseTable(c, all.filter((s) => s.course === c.folder))).join("")}
      ${S ? statsDetailHTML(S) : ""}
      <div class="st-usage">${usageHTML()}</div>`;
  }

  function statsCourseTable(c, list) {
    if (!list.length) return "";
    const sorted = list.slice().sort((a, b) => (a.slot ?? 99) - (b.slot ?? 99));
    const active = sorted.filter((s) => s.counts?.graded || s.key === state.statsKey), allKey = `stats:all:${c.folder}`;
    const showAll = foldOpen(allKey) || active.length === sorted.length;
    const more = sorted.length > active.length || foldOpen(allKey)
      ? `<button type="button" class="fold-more" data-fold="${esc(allKey)}" data-fold-def="0" aria-expanded="${showAll}">${showAll ? "הצג רק מטלות עם עבודות בדוקות" : `הצג את כל ${sorted.length} המטלות`}</button>` : "";
    const inCourse = D.assignments.filter((A) => A.courseFolder === c.folder && A.subs.length), bare = inCourse.length > 0 && inCourse.every(noGrade);
    const rows = (showAll ? sorted : active).map((s) => {
      const g = statNoGrade(s) ? {} : s.grade, k = s.counts, sel = s.key === state.statsKey, has = k.graded > 0;
      const review = k.needs_review ? `<span class="st-warn">${k.needs_review}</span>` : "0";
      return `<tr class="${has ? "clickable" : "muted"} ${sel ? "sel" : ""}" ${has ? `data-stats-key="${esc(s.key)}" tabindex="0"` : ""} ${sel ? 'aria-current="true"' : ""}>
        <td><b>${esc(s.title || `הגשה ${s.slot}`)}</b></td>
        <td class="num">${k.submitted || `<span class="muted">—</span>`}</td>
        <td class="num">${has ? `${k.graded}<small class="muted">/${k.submitted}</small>` : `<span class="muted">—</span>`}</td>
        ${bare ? "" : `<td class="num">${numCell(g.mean)}</td>
        <td class="num col-hide">${numCell(g.median)}</td>
        <td class="num col-hide">${numCell(g.sd)}</td>
        <td class="num">${pctCell(g.pass_pct)}</td>`}
        <td class="num">${has ? review : `<span class="muted">—</span>`}</td>
        <td class="num col-hide">${has ? `${k.approved}<small class="muted">/${k.graded}</small>` : `<span class="muted">—</span>`}</td>
        <td class="col-hide">${s.graders.by.map((x) => esc(x.name)).join(", ") || `<span class="muted">—</span>`}</td>
      </tr>`;
    }).join("");
    return `<section class="panel st-course">
      <div class="panel-head"><h2>${esc(c.name)}${c.periodTitle ? ` · ${esc(c.periodTitle)}` : ""}</h2><span class="meta">לחיצה על מטלה פותחת את הפירוט שלה</span></div>
      <div class="table-wrap"><table class="st-table">
        <thead><tr><th>מטלה</th><th>הוגשו</th><th>נבדקו</th>${bare ? "" : `<th>ממוצע</th><th class="col-hide">חציון</th><th class="col-hide">סטיית תקן</th><th>עוברים</th>`}<th>לבדיקה ידנית</th><th class="col-hide">אושרו</th><th class="col-hide">בודקים</th></tr></thead>
        <tbody>${rows}</tbody></table></div>${more}
    </section>`;
  }

  function statsDetailHTML(S) {
    const bare = statNoGrade(S), pctOf = (q) => (bare ? q.full_marks_pct : q.success_pct);
    const g = S.grade, k = S.counts, H = g.histogram, most = Math.max(...H.counts, 1);
    const cr = D.courses.find((c) => c.folder === S.course), course = cr ? `${cr.name}${cr.periodTitle ? ` · ${cr.periodTitle}` : ""}` : S.course;
    const tile = (label, value, sub = "", cls = "") => `<div class="stat ${cls}"><span class="stat-l">${label}</span><b class="stat-v num">${value}</b>${sub ? `<span class="stat-s">${sub}</span>` : ""}</div>`;
    const kinds = Object.entries(k.review_kinds || {}).map(([kind, n]) => `<span class="chip">${esc(KIND_LABEL(kind))}<span class="c num">${n}</span></span>`).join("");
    const hist = `<div class="dist-wrap">
      <div class="dist" role="img" aria-label="התפלגות ציונים">
        ${H.bins.map((b, i) => `<div class="bar ${b.to <= 0.6 * S.max_grade ? "low" : ""} ${H.counts[i] ? "" : "zero"}"><span class="v num">${H.counts[i] || ""}</span><i style="height:${(H.counts[i] / most) * 100}%"></i><span class="l num">${fmt(b.from)}–${fmt(i === H.bins.length - 1 ? b.to : b.to - (Number.isInteger(b.to) ? 1 : 0))}</span></div>`).join("")}
      </div>
      <dl class="kv">
        <div><dt>מינימום</dt><dd class="num">${numCell(g.min)}</dd></div>
        <div><dt>מקסימום</dt><dd class="num">${numCell(g.max)}</dd></div>
        <div><dt>ציון מלא</dt><dd class="num">${g.full_marks}</dd></div>
        <div><dt>מתחת ל-${fmt(0.6 * S.max_grade)}</dt><dd class="num">${g.n - Math.round(((g.pass_pct ?? 100) / 100) * g.n)}</dd></div>
        ${g.out_of_range ? `<div><dt title="ציונים מחוץ לטווח 0 עד ${S.max_grade}, לא נספרו">מחוץ לטווח</dt><dd class="num">${g.out_of_range}</dd></div>` : ""}
      </dl></div>`;
    const qRows = S.per_question.map((q) => {
      const top = q.mistakes[0];
      return `<tr>
        <td><b>${esc(qName(q))}</b></td>
        ${bare ? "" : `<td class="num">${numCell(q.points)}</td>`}
        <td class="num">${q.graded}</td>
        ${bare ? "" : `<td class="num">${numCell(q.mean)}</td>`}
        <td class="st-bar-cell"><span class="track">${successBar(pctOf(q))}</span><b class="num">${pctCell(pctOf(q))}</b></td>
        ${bare ? "" : `<td class="num col-hide">${pctCell(q.full_marks_pct)}</td>`}
        <td class="num col-hide">${pctCell(q.zero_pct)}</td>
        <td class="num">${q.unsure ? `<span class="st-warn">${q.unsure}</span>` : "0"}</td>
        <td>${top ? `${mistakeText(top.text)} <small class="muted num">(${top.count}, ${top.pct}%)</small>` : `<span class="muted">—</span>`}</td>
      </tr>`;
    }).join("");
    const mistakes = mergeMistakes(S.per_question.flatMap((q) => q.mistakes.map((m) => ({ ...m, q: q.index, ql: qName(q) }))));
    const top = mistakes.slice(0, 15), mostM = top[0]?.count || 1;
    const hardest = S.per_question.filter((q) => pctOf(q) != null).sort((a, b) => pctOf(a) - pctOf(b))[0];
    const live = cur() && `${cur().courseFolder}/Assignment ${cur().n - 1}` === S.key && mistakeStats(cur()).length ? cur() : null;
    const mkList = top.length ? `<ol class="mk-list">${top.map((m) => `<li><div class="mk-row">
        <span class="mk-text"><b>${mistakeText(m.text)}</b><small>${esc(questionsOf(m.parts.map((x) => x.ql)))}${m.parts.some((x) => x.in_rubric) ? " · במכוון" : ""}${!bare && sameDeduction(m.parts.map((x) => x.deduction)) != null ? ` · בדרך כלל −${fmt(sameDeduction(m.parts.map((x) => x.deduction)))}` : ""}</small></span>
        <span class="track"><i style="width:${(m.count / mostM) * 100}%"></i></span>
        <span class="mk-n num">${m.count}<small>מקרים</small></span></div></li>`).join("")}</ol>
      ${mistakes.length > top.length ? `<p class="hint">ועוד ${mistakes.length - top.length} סוגי טעויות פחות נפוצים.</p>` : ""}` : `<p class="muted empty-line">אין טעויות רשומות.</p>`;
    return `<section class="st-detail" aria-live="polite">
      <div class="page-head st-detail-head"><div><h2>${esc(S.title || `הגשה ${S.slot}`)}</h2><p class="muted">${esc(course)}${S.moodle_id ? ` · מזהה מודל ${esc(S.moodle_id)}` : ""} · חושב ${when(S.computed_at)}${S.computed_by ? ` על ידי ${esc(S.computed_by)}` : ""}</p></div>
        <button class="btn secondary" data-report-open="${esc(S.course)}|${esc(S.folder)}|${esc(S.title || "")}">${ICON.file}הפקת דוח לסגל</button></div>
      <div class="stat-row compact">
        ${tile("נבדקו", `${k.graded}<small>/${k.submitted}</small>`, k.submitted ? `${Math.round((100 * k.graded) / k.submitted)}% מההגשות` : "")}
        ${bare ? "" : tile("ממוצע", fmt(g.mean), `מתוך ${S.max_grade}`) + tile("חציון", fmt(g.median), g.sd != null ? `סטיית תקן ${fmt(g.sd)}` : "")
          + tile("עוברים", g.pass_pct != null ? `${g.pass_pct}%` : "—", `ציון ${fmt(0.6 * S.max_grade)} ומעלה`)}
        ${tile("לבדיקה ידנית", k.needs_review, k.failed ? `${k.failed} נכשלו` : "מקרים לאדם", k.needs_review ? "warn" : "ok")}
        ${tile("אושרו", `${k.approved}<small>/${k.graded}</small>`, bare ? "עבודות שאדם אישר" : "ציונים שאדם אישר")}
      </div>
      ${kinds ? `<div class="chips st-kinds">${kinds}</div>` : ""}
      <div class="st-folds">
        ${bare ? "" : foldHTML("stats:hist", { title: "התפלגות ציונים", def: true,
          sum: g.n ? `${g.n} ציונים · מינימום ${numCell(g.min)} · מקסימום ${numCell(g.max)} · ${g.full_marks} ציון מלא` : "אין ציונים",
          body: () => (g.n ? hist : `<p class="muted empty-line">אין ציונים.</p>`) })}
        ${foldHTML("stats:mistakes", { title: "טעויות נפוצות",
          sum: mistakes.length ? `${mistakes.length} סוגים · הנפוצה: ${mistakeText(mistakes[0].text)} (${mistakes[0].count})` : "אין טעויות רשומות",
          body: () => (live ? mistakesHTML(live, S.short_texts) : mkList) })}
        ${foldHTML("stats:questions", { title: "לפי שאלה",
          sum: hardest ? `${S.per_question.length} שאלות · הקשה ביותר: ${esc(qName(hardest))} (${bare ? `תקינה ב-${pctCell(pctOf(hardest))} מהעבודות` : `${pctCell(hardest.success_pct)} הצלחה`})` : bare ? "עוד אין נתונים לפי שאלה" : "אין מכוון, אז אין ניקוד לפי שאלה",
          body: () => `${S.over_rubric ? `<p class="hint">${S.over_rubric} עבודות עם ניקוד מחוץ למכוון לא נספרות כאן.</p>` : ""}<div class="table-wrap"><table class="st-table st-q">
          <thead><tr><th>שאלה</th>${bare ? `<th>נבדקו</th><th>תקין</th><th class="col-hide">שגוי או חסר</th>` : `<th>ניקוד</th><th>נבדקו</th><th>ממוצע</th><th>הצלחה</th><th class="col-hide">ניקוד מלא</th><th class="col-hide">אפס</th>`}<th>לא בטוח</th><th>הטעות הנפוצה ביותר</th></tr></thead>
          <tbody>${qRows || `<tr><td colspan="9" class="muted">אין מכוון, אז אין ניקוד לפי שאלה.</td></tr>`}</tbody></table></div>` })}
      </div>
      <p class="hint">בודקים: ${S.graders.by.map((x) => `${esc(x.name)} (${x.graded})`).join(", ") || "—"}</p>
    </section>`;
  }

  const views = {
    "/access": () => ACCESS.view(),
    "/review": () => reviewView(),
    "/stats": () => statsView(),
    "/"() {
      const A = cur(), I = info(A);
      return `
        <div class="page-head">
          <div>
            <h1>${A.title}</h1>
            <p>${esc(course().name)}. מועד הגשה ${dueText(A)}. ${noGrade(A) ? (noRubric() ? "רק הערות, בלי ציון." : `${plural(rubric().questions.length, "סעיף אחד", "סעיפים")}, רק הערות, בלי ציון.`) : `${rubric().questions.length} שאלות, ${A.maxGrade || 100} נקודות.`}</p>
            ${A.notes ? `<p class="muted">${esc(A.notes)}</p>` : ""}
          </div>
        </div>
        ${noRubric() ? rubricNoticeHTML() : ""}
        ${pipelineHTML()}
        ${statsMiniHTML(A, I)}
        ${reviewCalloutHTML(A)}
        <div class="home-folds">
          ${foldHTML("home:overview", {
            title: `כל המטלות ב${esc(course().name)}`,
            sum: plural(D.assignments.filter((a) => a.courseId === state.courseId && a.subs.length).length, "מטלה אחת עם הגשות", "מטלות עם הגשות"),
            body: () => overviewHTML(),
          })}
          ${foldHTML("home:rubric", {
            title: "מכוון", sum: noRubric() ? "עוד אין מכוון" : noGrade(A) ? `${plural(rubric().questions.length, "סעיף אחד", "סעיפים")} · רק הערות` : `${rubric().questions.length} שאלות · ${A.maxGrade || 100} נקודות`,
            body: () => rubricSummaryHTML(),
            link: `<a class="end link" href="#/grade" data-goto-tab="grade:instr">פרטים</a>`,
          })}
        </div>`;
    },
    "/pull": () => stageView("pull"),
    "/grade": () => stageView("grade"),
    "/return": () => stageView("ret"),
    "/runs"() {
      return `
        <div class="page-head"><div><h1>יומן פעילות</h1><p>מה שבאמת קרה בתיקיות של כל הקורסים: כל ZIP שנמשך ממודל, כל עדכון של קובץ ציונים וכל העלאה למודל שאומתה.</p></div></div>
        <section class="panel"><div class="panel-body tight">${logHTML(80, false)}</div></section>`;
    },
    "/settings"() {
      const node = (title, tech, tag, cls = "warn") => `<div class="node"><b>${title}</b><small>${tech}</small><span class="tag ${cls}">${tag}</span></div>`;
      return `
        <div class="page-head"><div><h1>חיבורים והגדרות</h1><p>איך המערכת בנויה ומה מחובר עכשיו.</p></div></div>
        <section class="panel">
          <div class="panel-head"><h2>איך המערכת בנויה</h2></div>
          <div class="panel-body">
            <div class="arch">
              <div class="arch-row">
                ${node("מודל", "דרך Claude in Chrome, בכרום ובחשבון שלך", ...(LOCAL.health?.moodle ? ["מחובר", "ok"] : LOCAL.on ? ["צריך להתחבר ל-Claude", "warn"] : ["לא ידוע", "warn"]))}
                <span class="arch-link" aria-hidden="true">⇄</span>
                ${node("המערכת", `פייתון במחשב שמסנכרן את התיקייה (${START_FILE})`, ...(LOCAL.on ? ["פועלת", "ok"] : ["לא מחוברת", "warn"]))}
                <span class="arch-link" aria-hidden="true">⇄</span>
                ${node("Claude", "בדיקה, סימון וציון", ...(LOCAL.health?.claude ? ["מחובר", "ok"] : ["עוד לא מחובר", "warn"]))}
              </div>
              <span class="arch-v" aria-hidden="true">⇅</span>
              <div class="arch-row center">${node("תיקיית OneDrive", "YallaLinearit: הגשות, ציונים ויומן", ...(LOCAL.health?.root ? ["מחוברת", "ok"] : ["לא מחוברת", "warn"]))}</div>
              <span class="arch-v" aria-hidden="true">⇅</span>
              <div class="arch-row center">${node("האתר הזה", ON_LOCAL_HOST ? "דרך המערכת במחשב" : "Vercel, מתחבר למערכת שבמחשב", ...(LOCAL.on ? ["מחובר", "ok"] : ["לא מחובר", "warn"]))}</div>
            </div>
          </div>
        </section>
        ${drivePanelHTML()}
        <div class="grid-2">
          <section class="panel">
            <div class="panel-head"><h2>מפתחות</h2><span class="meta">נשמרים בקובץ .env במחשב שמריץ את המערכת</span></div>
            <div class="panel-body">
              ${secretField("ANTHROPIC_API_KEY", "בדיקת העבודות עם Claude. לא חובה כש-Claude Code מחובר במחשב", LOCAL.health?.claudeVia === "api")}
              <p class="hint">למודל לא צריך מפתח: הוא עובד דרך Claude in Chrome, בחשבון שלך.</p>
            </div>
          </section>
          <section class="panel">
            <div class="panel-head"><h3>כללים שהמערכת שומרת</h3></div>
            <div class="panel-body">
              <ul class="emph" style="margin:0; padding:0; border:0">
                <li>שום דבר לא עולה למודל בלי "כן" של אדם על אותה העלאה.</li>
                <li>ל-Claude נשלחות רק הגשות ממוספרות. שמות ות"ז לא יוצאים מהמחשב ומטבלת המפתח.</li>
                <li>ציונים מותאמים לסטודנטים לפי מספר, אף פעם לא לפי סדר השורות.</li>
                <li>אף סיסמה לא נכנסת למערכת. למודל ול-Claude מתחברים בעצמך.</li>
              </ul>
            </div>
          </section>
        </div>`;
    },
  };

  // ---------- Drawer: the submission and its marked copy ----------
  function drawerHTML(s) {
    const files = s.files.filter((f) => !f.marked).map((f) => `<span dir="ltr">${esc(f.name)}</span>`).join(", ");
    const head = `
      <div class="drawer-head">
        <div>
          <h2>${esc(s.name)}</h2>
          <div class="sub"><span>${when(s.submittedAt)}</span><span>${files}</span>${statusPill(s)}</div>
        </div>
        <button class="btn ghost close" data-act="close" aria-label="סגור">${ICON.close}</button>
      </div>`;

    return localDrawerHTML(s, head);
  }

  let lastFocus = null;
  function openDrawer(id) {
    const s = cur().subs.find((x) => x.id === id);
    if (!s) return;
    state.openId = id;
    lastFocus = document.activeElement;
    const d = $("#drawer");
    d.innerHTML = drawerHTML(s);
    d.setAttribute("aria-hidden", "false");
    d.classList.add("open");
    const scrim = $("#scrim");
    scrim.hidden = false;
    requestAnimationFrame(() => scrim.classList.add("on"));
    setTimeout(() => $(".close", d)?.focus(), 60);
  }
  function refreshDrawer() {
    if (!state.openId) return;
    const s = cur().subs.find((x) => x.id === state.openId);
    if (s && !$("#drawer").contains(document.activeElement)) $("#drawer").innerHTML = drawerHTML(s);
  }
  function closeDrawer() {
    if (!state.openId) return;
    state.openId = null;
    const d = $("#drawer");
    d.classList.remove("open");
    d.setAttribute("aria-hidden", "true");
    const scrim = $("#scrim");
    scrim.classList.remove("on");
    setTimeout(() => (scrim.hidden = true), 200);
    lastFocus?.focus?.();
  }

  function gradeOne(id) {
    runLocalGrade([id]);
  }

  // ---------- Render ----------
  const route = () => { const r = (location.hash.replace(/^#/, "") || "/").split("?")[0]; return views[r] ? r : "/"; };

  function renderNav() {
    ACCESS.nav();
    $("#new-site").hidden = !LOCAL.health?.newSite;
    $$(".nav a").forEach((a) => (a.dataset.route === route() ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")));
    const A = cur();
    if (!A) { $$(".nav-badge").forEach((b) => (b.textContent = "")); return; }
    const rb = $("#nav-review-badge"), waiting = A.subs.filter(needsReview).length;
    rb.textContent = waiting || "";
    rb.title = waiting ? `${waiting} עבודות מחכות לבדיקה ידנית` : "";
    const I = info(A), run = state.run[A.id];
    $$(".nav-stage").forEach((a) => {
      const st = a.dataset.stage, done = I.done[st], name = $(".nav-name", a);
      if (name) name.textContent = stageName(st, A);
      a.classList.toggle("done", done);
      $(".nav-step", a).innerHTML = done ? ICON.check : `<span>${STAGES[st].no}</span>`;
      // רק סימן "רץ עכשיו". את המספרים רואים בלוח הבקרה
      const badge = $(".nav-badge", a), running = run?.stage === st || (st === "ret" && sendingHere());
      if (running) badge.innerHTML = ICON.spin;
      else badge.textContent = "";
      badge.className = `nav-badge ${running ? "running" : ""}`;
    });
  }

  const SEM_TITLE = { A: "סמסטר א׳", B: "סמסטר ב׳", C: "סמסטר קיץ" };
  // כל השנים והסמסטרים שיש בתיקייה, גם סמסטר שעוד אין בו קורס (מערכת ישנה לא שולחת אותם: אז לפי הקורסים)
  const periodsList = () => D.periods.length ? D.periods
    : [...new Map(D.courses.map((c) => [`${c.year}/${c.semester}`, { year: c.year, semester: c.semester }])).values()];
  // איזו שנה ואיזה סמסטר מוצגים: של הקורס שנבחר; אחרי מעבר לתקופה שאין בה את מה שנבחר, מה שבחרו בבוררים;
  // ובלי כלום, התקופה האחרונה שיש בה קורס
  function viewPeriod() {
    const c = course(), ps = periodsList();
    if (c && !state.picking) return { year: c.year, semester: c.semester };
    if (state.year && SEM_TITLE[state.semester] && ps.some((p) => p.year === state.year)) return { year: state.year, semester: state.semester };
    const key = (p) => `${p.year}/${p.semester}`;
    const withCourses = ps.filter((p) => D.courses.some((x) => x.year === p.year && x.semester === p.semester));
    return (withCourses.length ? withCourses : ps).slice().sort((a, b) => key(b).localeCompare(key(a)))[0] || null;
  }

  function renderPickers() {
    const ys = $("#year-select"), ss = $("#semester-select"), cs = $("#course-select"), as = $("#assignment-select");
    const ps = periodsList(), here = viewPeriod();
    state.year = here?.year || null;
    state.semester = here?.semester || null;
    const years = [...new Set(ps.map((p) => p.year))].sort();   // הישנה למעלה, החדשה למטה
    const semesters = here ? Object.keys(SEM_TITLE) : [];   // בכל שנה שלושה סמסטרים, גם אם עוד אין בהם קורס
    const courses = D.courses.filter((c) => c.year === here?.year && c.semester === here?.semester);
    const list = D.assignments.filter((a) => a.courseId === state.courseId);
    const placeholder = (text) => `<option value="" disabled selected>${esc(text)}</option>`;
    // כותבים מחדש רק כשמשהו השתנה: טעינה מחדש מ-OneDrive לא סוגרת רשימה שפתוחה עכשיו
    const fill = (el, html) => { if (el.dataset.html !== html) { el.innerHTML = html; el.dataset.html = html; } };
    fill(ys, years.map((y) => `<option value="${esc(y)}" ${y === here?.year ? "selected" : ""}>${esc(y)}</option>`).join("") || "<option>אין שנים</option>");
    fill(ss, semesters.map((s) => `<option value="${esc(s)}" ${s === here?.semester ? "selected" : ""}>${esc(SEM_TITLE[s] || s)}</option>`).join("") || "<option>אין סמסטרים</option>");
    // קורס או מטלה שלא קיימים בתקופה הזו: "יש לבחור…" ולא ברירת מחדל
    const courseHere = courses.some((c) => c.id === state.courseId);
    fill(cs, (courseHere ? "" : placeholder(courses.length ? "יש לבחור קורס…" : "אין קורסים בסמסטר הזה"))
      + courses.map((c) => `<option value="${c.id}" ${c.id === state.courseId ? "selected" : ""}>${esc(c.name)}</option>`).join(""));
    fill(as, (cur() ? "" : placeholder(!courseHere ? "יש לבחור קורס קודם" : list.length ? "יש לבחור מטלה…" : "אין מטלות בקורס"))
      + list.map((a) => `<option value="${a.id}" ${a.id === state.assignmentId ? "selected" : ""}>${esc(a.title)}</option>`).join(""));
    ys.disabled = years.length < 2;
    ss.disabled = !semesters.length;
    cs.disabled = !courses.length;
    as.disabled = !list.length || !courseHere;
  }

  // המסך כשאין מה להציג כי עוד לא נבחרו קורס או מטלה (אחרי מעבר לשנה או לסמסטר שאין בהם את מה שהיה פתוח)
  function chooseHTML() {
    const here = viewPeriod(), c = course();
    const where = here ? `${SEM_TITLE[here.semester] || here.semester} ${here.year}` : "";
    const inPeriod = D.courses.filter((x) => x.year === here?.year && x.semester === here?.semester);
    const hasAssignments = c && D.assignments.some((a) => a.courseId === c.id);
    const [head, text] = !inPeriod.length ? [`אין עדיין קורסים ב${where}`, "אפשר לפתוח קורס חדש בכפתור ״הוספה״."]
      : !c ? ["יש לבחור קורס", `${where}: בוחרים קורס מהרשימה למעלה.`]
      : hasAssignments ? ["יש לבחור מטלה", `${c.name}: בוחרים מטלה מהרשימה למעלה.`]
      : [`ב${c.name} עוד אין מטלות`, "אפשר להוסיף מטלות לקורס בכפתור ״הוספה״."];
    return `<section class="panel"><div class="empty"><strong>${esc(head)}</strong>${esc(text)}
      ${AUTH.on() && !ACCESS.admin() ? "" : `<div class="empty-act"><button class="btn secondary" data-add-open>הוספה</button></div>`}</div></section>`;
  }

  let rvDrag = null;   // סימון שנגרר עכשיו בבדיקה הידנית: עד שמשחררים אותו הדף לא מצויר מחדש
  function render() {
    if (rvDrag) { rvDrag.stale = true; return; }
    const main = $("#main");
    // שמירת פוקוס בשדות טקסט בזמן רינדור מחדש
    const ae = document.activeElement;
    const keep = ae && ae.id && main.contains(ae) ? { id: ae.id, s: ae.selectionStart, e: ae.selectionEnd } : null;
    // אותו מסך מצויר מחדש (לחיצה, עדכון מ-OneDrive): נשארים באותו מקום. הגלילה של הדף ושל כל אזור נגלל (data-scroll)
    // נשמרת, ותמונות שכבר נטענו (data-keep) עוברות כמו שהן לדף החדש, כדי שהגובה שלו לא יתכווץ לרגע והדף לא יקפוץ לראש
    const keepY = window.scrollY;
    const keepEls = $$("[data-scroll]", main).map((el) => [el.dataset.scroll, el.scrollTop, el.scrollLeft]);
    const oldImgs = new Map($$("img[data-keep]", main).map((im) => [im.getAttribute("src"), im]));

    // ה-V מונפש פעם אחת, ברינדור שבו השלב הושלם (false = הושלם הרגע)
    D.assignments.forEach((A) => {
      const I = info(A);
      ["pull", "grade", "ret"].forEach((st) => {
        const k = `${A.id}:${st}`;
        if (!I.done[st] || state.run[A.id]?.stage === st) { delete state.seenDone[k]; return; }
        if (state.seenDone[k] === undefined) state.seenDone[k] = booted && A.id === state.assignmentId ? false : true;
        else if (state.seenDone[k] === false) state.seenDone[k] = true;
      });
    });

    let html;
    if (state.loading && !booted) html = `<div class="loading">${ICON.spin}טוען…</div>`;
    else if (!ACCESS.routeOk(route())) html = ACCESS.denied();  // ההרשאות של מי שמחובר לא כוללות את המסך
    else if (!cur() && !["/settings", "/runs", "/stats", "/access"].includes(route())) html = LOCAL.on && D.courses.length ? chooseHTML() : offlineHTML();
    else html = views[route()]();
    main.innerHTML = bannerHTML() + html;
    ACCESS.prune(main);
    const view = `${route()}:${route() === "/review" ? `${cur()?.id}:${state.review.id}` : ""}`;
    if (main.dataset.view === view) {
      $$("img[data-keep]", main).forEach((im) => {
        const old = oldImgs.get(im.getAttribute("src"));
        if (old?.complete && old.naturalWidth) { old.style.cssText = im.style.cssText; im.replaceWith(old); }
      });
      if (route() === "/review") layoutRails();
      keepEls.forEach(([k, top, left]) => { const el = $(`[data-scroll="${k}"]`, main); if (el) { el.scrollTop = top; el.scrollLeft = left; } });
      if (window.scrollY !== keepY) window.scrollTo({ top: keepY, behavior: "instant" });
    } else if (route() === "/review" && main.dataset.view?.startsWith("/review:")) {
      window.scrollTo({ top: 0, behavior: "instant" });  // עבודה אחרת: מההתחלה, בכניסה רכה
      $(".rv-app", main)?.classList.add("rv-enter");
    }
    main.dataset.view = view;
    if (route() === "/review") requestAnimationFrame(layoutRails);
    renderNav();
    renderStatus();
    // הבדיקה הידנית של עבודה ממלאת את החלון: כל עמודה נגללת לבד והדף עצמו לא זז
    document.body.classList.toggle("rv-on", !!reviewSub() && !!$(".rv-app", main));

    if (keep) {
      const el = document.getElementById(keep.id);
      if (el) { el.focus({ preventScroll: true }); try { el.setSelectionRange(keep.s, keep.e); } catch {} }
    }

    D.assignments.forEach((A) => A.subs.forEach((s) => (s.fresh = false)));
  }

  // ---------- Events ----------
  document.addEventListener("click", (e) => {
    const t = e.target;
    const runBtn = t.closest("[data-run]");
    if (runBtn) {
      if (runBtn.dataset.run === "pull") state.pullBelow = !!runBtn.closest(".empty");
      runStage(runBtn.dataset.run);
      return;
    }
    const pChip = t.closest("[data-pull-chip]");
    if (pChip) { state.pullLimit = Number(pChip.dataset.pullChip); render(); return; }
    if (state.pullPick && !t.closest(".pull-pick")) { state.pullPick = null; render(); }  // לחיצה מחוץ לחלונית סוגרת אותה
    const gChip = t.closest("[data-grade-chip]");
    if (gChip) { state.gradeCount = Number(gChip.dataset.gradeChip); store.set("gradeCount", state.gradeCount); render(); return; }
    if (state.gradePick && !t.closest(".grade-pick")) { state.gradePick = null; render(); }  // לחיצה מחוץ לחלונית סוגרת אותה
    // חלון מתקפל (fold): לחיצה על הכותרת מגדילה או מקטינה, ונזכר בין ביקורים
    const fold = t.closest("[data-fold]");
    if (fold) { const k = fold.dataset.fold; state.fold[k] = !foldOpen(k, fold.dataset.foldDef === "1"); store.set("fold", state.fold); render(); return; }

    // לוח הבקרה: טעות נפוצה שנפתחה
    const mk = t.closest("[data-mistake]");
    if (mk) { state.mistakeOpen = state.mistakeOpen === mk.dataset.mistake ? null : mk.dataset.mistake; render(); return; }

    // הבדיקה הידנית
    const rvs = reviewSub();
    const pick = t.closest("[data-rv-pick]");
    if (pick && rvs) { togglePick(rvs, Number(pick.dataset.rvPick), pick.dataset.text); render(); return; }
    const set = t.closest("[data-rv-set], [data-rv-step]");
    if (set && rvs) {
      const [qi, how] = (set.dataset.rvSet || set.dataset.rvStep).split("|"), q = rubric().questions[qi], d = draft(rvs);
      // "יש מה לתקן": חצי, אלא אם הסעיף כבר חלקי. הערה שנכתבה נשארת, כי בלי ציון ההערה היא כל המשוב
      if (how === "half") { if (levelOf(d.points[qi], q.pts) !== "half") d.points[qi] = half(q.pts / 2) || q.pts / 2; }
      else if (noGrade()) { d.points[qi] = how === "full" ? q.pts : 0; }
      else if (how === "full") { d.points[qi] = q.pts; d.picks[qi] = []; d.comments[qi] = ""; }
      else if (how === "zero") { d.points[qi] = 0; d.picks[qi] = []; d.comments[qi] = d.comments[qi] || "השאלה לא נמצאה בהגשה."; }
      else d.points[qi] = Math.min(q.pts, Math.max(0, half(d.points[qi] + Number(how))));
      d.changed = true;
      render(); return;
    }
    // עריכת הנוסח של השאלה, התשובה או הפתרון
    const rfEdit = t.closest("[data-rf-edit]");
    if (rfEdit && rvs) {
      const A = cur(), r = refFor(A, state.review.qi), key = rfEdit.dataset.rfEdit;
      if (!r) return;
      const from = r.edits?.[key]?.text ?? refParts(r).find((x) => x.key === key).text();
      state.review.refEdit = { key: refEditKey(A, r, key), label: r.label, field: key, text: from, from, busy: false };
      render(); $("#rf-ta")?.focus({ preventScroll: true }); return;
    }
    if (t.closest("[data-rf-cancel]")) { state.review.refEdit = null; render(); return; }
    if (t.closest("[data-rf-save]")) { saveRefEdit(false); return; }
    if (t.closest("[data-rf-restore]")) { saveRefEdit(true); return; }
    // מפת הסעיפים: הסעיף נפתח בשתי העמודות, והעבודה מגיעה לסימון הראשון שלו (כשהיא נגללת בעמודה משלה)
    const qm = t.closest("[data-rv-q]");
    if (qm && rvs) {
      const qi = Number(qm.dataset.rvQ);
      state.review.qi = qi; state.review.sel = null;
      render();
      $(`#rv-qm-${qi}`)?.scrollIntoView({ block: "nearest", inline: "nearest" });
      const first = marksOfQuestion(rvs, qi)[0];
      if (first != null && state.review.marks && colsMode()) $(`#rv-mark-${first}`)?.scrollIntoView({ behavior: calm() ? "auto" : "smooth", block: "center" });
      return;
    }
    if (t.closest("[data-rv-marks]")) { state.review.marks = !state.review.marks; render(); return; }
    if (t.closest("[data-rv-wide]")) { state.review.wide = !state.review.wide; render(); return; }
    const turn = t.closest("[data-rv-page]");
    if (turn) {
      const n = $$(".rv-pages .rv-page[data-page]").length, to = Math.min(n, Math.max(1, rvPageNow() + Number(turn.dataset.rvPage)));
      $(`#rv-pg-${to}`)?.scrollIntoView({ behavior: calm() ? "auto" : "smooth", block: "start" });
      return;
    }
    const editC = t.closest("[data-rv-edit]");
    if (editC && rvs) { state.review.editing.add(`${dkey(rvs)}:${editC.dataset.rvEdit}`); render(); $(`#rv-c-${editC.dataset.rvEdit}`)?.focus({ preventScroll: true }); return; }
    // הסימונים על העבודה: בחירה (ההערה המלאה נפתחת), מעבר לסימון מהרשימה, והחזרה למקום המקורי
    const goTo = t.closest("[data-rv-goto]");
    if (goTo && rvs) {
      state.review.sel = Number(goTo.dataset.rvGoto); state.review.marks = true; state.review.noteEdit = null;
      const itsQ = markQuestion(rvs.marks[state.review.sel]);
      if (itsQ >= 0) state.review.qi = itsQ;   // סימון מסעיף אחר: הסעיף שלו נפתח, כמו בלחיצה על הסימון בעבודה
      render();
      $(`#rv-mark-${state.review.sel}`)?.scrollIntoView({ behavior: calm() ? "auto" : "smooth", block: "center" });
      return;
    }
    const back = t.closest("[data-rv-reset]");
    if (back && rvs) {
      const d = draft(rvs), which = back.dataset.rvReset;
      (which === "all" ? rvs.marks.map((m, i) => i) : [Number(which)]).forEach((i) => { const m = rvs.marks[i]; d.marks[i] = { x0: m.x0, y0: m.y0, x1: m.x1, y1: m.y1 }; if (which === "all") { d.notes[i] = String(m.text ?? ""); d.gone[i] = false; } });
      if (which === "all") state.review.noteEdit = null;
      render(); return;
    }
    // ההערה של סימון: כתיבה מחדש, חזרה לנוסח של Claude, ומחיקה. הכול בטיוטה, ונשמר עם הציון
    const noteEd = t.closest("[data-rv-note-edit]");
    if (noteEd && rvs) { state.review.noteEdit = Number(noteEd.dataset.rvNoteEdit); render(); const ta = $("#rv-note-ta"); ta?.focus({ preventScroll: true }); ta?.setSelectionRange(ta.value.length, ta.value.length); return; }
    if (t.closest("[data-rv-note-done]") && rvs) {
      const d = draft(rvs), i = state.review.noteEdit;
      if (i != null && !d.notes[i].trim()) d.notes[i] = String(rvs.marks[i].text ?? "");   // הערה ריקה: חוזרים לנוסח הקודם. למחיקה יש כפתור
      state.review.noteEdit = null; render(); return;
    }
    const noteBack = t.closest("[data-rv-note-back]");
    if (noteBack && rvs) { const i = Number(noteBack.dataset.rvNoteBack); draft(rvs).notes[i] = String(rvs.marks[i].text ?? ""); render(); $("#rv-note-ta")?.focus({ preventScroll: true }); return; }
    const noteDel = t.closest("[data-rv-note-del]");
    if (noteDel && rvs) {
      const d = draft(rvs), i = Number(noteDel.dataset.rvNoteDel);
      d.gone[i] = true; d.changed = true; state.review.sel = null; state.review.noteEdit = null;
      render();
      toast(`הסימון יימחק מהעבודה בשמירה${rvs.marks[i].deduct > 0 ? `. הניקוד של הסעיף לא השתנה: אם צריך, מעדכנים אותו בעמודת הניקוד` : ""}`, ICON.check);
      return;
    }
    if (t.closest("[data-rv-issue]")) { state.review.issueOpen = !state.review.issueOpen; render(); return; }
    // מה הוגש (קובע את הציון במודל), ו"הגשה לא תקינה": 0 בכל הסעיפים ושום שאלה לא מוגשת
    const handed = t.closest("[data-rv-handed]");
    if (handed && rvs) {
      const A = cur(), d = draft(rvs), which = handed.dataset.rvHanded;
      if (!d.handed) return;
      if (which === "all") d.handed = d.handed.map(() => true);
      else { const g = courseGroups(A)[Number(which)], to = !g.at.some((i) => d.handed[i]); g.at.forEach((i) => { d.handed[i] = to; }); }
      d.handedChanged = true; d.changed = true;
      render(); return;
    }
    if (t.closest("[data-rv-zero-all]") && rvs) {
      const d = draft(rvs);
      d.points = d.points.map(() => 0); d.picks = d.picks.map(() => []);
      if (d.handed) { d.handed = d.handed.map(() => false); d.handedChanged = true; }
      d.changed = true; state.review.fbOpen = true;
      render();
      toast("הציון אופס. כדאי לכתוב במשוב הכללי למה ההגשה לא תקינה, ואז לשמור", ICON.check);
      $("#rv-fb")?.focus({ preventScroll: true });
      return;
    }
    if (t.closest("[data-rv-unsel]")) { state.review.sel = null; state.review.noteEdit = null; render(); return; }
    const onMark = t.closest("[data-rv-mark]");
    if (onMark && rvs) {
      if (rvDragged) return;   // סוף גרירה, לא לחיצה
      const i = Number(onMark.dataset.rvMark), qi = markQuestion(rvs.marks[i]);
      state.review.sel = state.review.sel === i ? null : i; state.review.noteEdit = null;
      if (state.review.sel != null && qi >= 0) state.review.qi = qi;   // הסעיף של הסימון נפתח לידו: השאלה, הפתרון והניקוד
      render(); return;
    }
    if (rvs && state.review.sel != null && t.closest(".rv-sheet") && !t.closest(".rv-callout")) { state.review.sel = null; render(); return; }

    const act = t.closest("[data-act]");
    if (act) {
      const a = act.dataset.act, id = act.dataset.id;
      if (a === "close") closeDrawer();
      if (a === "grade-one") gradeOne(id);
      if (a === "grade-stop") stopLocalGrade();
      if (a === "open-folder") openFolder("folder");
      if (a === "key-save") saveOfficialKey(false);
      if (a === "key-remove") saveOfficialKey(true);
      if (a === "open-inbox") openFolder("inbox");
      if (a === "pull-full") startPullFlow({ full: true });
      if (a === "pull-pick-go") { state.pullPick = null; state.pullBelow = !!t.closest(".empty"); startPullFlow({ limit: state.pullLimit }); state.pullLimit = 0; }  // כמה למשוך נשמר בזרימה
      if (a === "pull-pick-close") { state.pullPick = null; render(); }
      if (a === "pull-script-go") pullScriptGo();
      if (a === "pull-script-copy") pullScriptCopy();
      if (a === "pull-script-close") { state.pullScript = null; render(); }
      if (a === "pull-script-cancel") api("api/pull", { method: "POST", body: JSON.stringify({ cancel: true }) }).catch(() => {});
      if (a === "open-upload") openFolder("upload");
      if (a === "recheck") { if (LOCAL.on) location.reload(); else connect(true); }
      if (a === "copy-connect") {
        // הלוח של הדפדפן, ואם הוא מסרב (דפדפן מוטמע, דף לא מאובטח): הדרך הישנה, טקסט מסומן והעתקה
        (navigator.clipboard ? navigator.clipboard.writeText(CONNECT_COMMAND) : Promise.reject(new Error("no clipboard")))
          .catch(() => {
            const t = Object.assign(document.createElement("textarea"), { value: CONNECT_COMMAND });
            t.style.cssText = "position:fixed;opacity:0";
            document.body.append(t);
            t.select();
            const copied = document.execCommand("copy");
            t.remove();
            if (!copied) throw new Error("copy");
          })
          .then(() => toast(`הפקודה הועתקה. מדביקים אותה ב-${IS_MAC ? "Terminal" : "PowerShell"} ולוחצים Enter.`, ICON.check))
          .catch(() => toast(`לא הצלחתי להעתיק. מסמנים את השורה ומעתיקים ביד (${IS_MAC ? "Cmd+C" : "Ctrl+C"}).`, ICON.warn));
      }
      if (a === "send-confirm" && LOCAL.batch?.assignmentId === cur().id) startLocalSend(LOCAL.batch.id);
      if (a === "send-dry" && LOCAL.batch?.assignmentId === cur().id) startLocalSend(LOCAL.batch.id, true);
      if (a === "send-script-go") sendScriptGo();
      if (a === "send-script-copy") sendScriptCopy();
      if (a === "send-cancel") { LOCAL.batch = null; render(); }
      if (a === "grades-flow") startSendFlow("grades");
      if (a === "grades-confirm" && LOCAL.gradesAsk?.assignmentId === cur().id) startLocalGrades();
      if (a === "grades-cancel") { LOCAL.gradesAsk = null; render(); }
      if (a === "send-stop") stopLocalSend();
      if (a === "send-resume" && LOCAL.sending?.batch_id) startLocalSend(LOCAL.sending.batch_id);
      if (a === "ready-close" && LOCAL.rd) { LOCAL.rd.flow = false; render(); }
      if (a === "ready-install-ask" && LOCAL.rd) { LOCAL.rd.installAsk = true; render(); }
      if (a === "ready-install-no" && LOCAL.rd) { LOCAL.rd.installAsk = false; render(); }
      if (a === "ready-install-yes" && LOCAL.rd) startReadyInstall(LOCAL.rd);
      if (a === "ready-login-retry" && LOCAL.rd) startReadyLogin(LOCAL.rd, true);
      if (a === "ready-check" && LOCAL.rd) checkReady(LOCAL.rd);
      if (a === "save-name") saveName();
      if (a === "rename") { state.renaming = true; state.nameDraft = null; render(); $("#my-name")?.focus(); }
      if (a === "rename-cancel") { state.renaming = false; state.nameDraft = null; render(); }
      if (a === "claim") changeClaims({ take: [id] });
      if (a === "grade-more") { state.gradeShown += GRADE_PAGE * 2; render(); return; }
      if (a === "release") changeClaims({ release: [id] });
      if (a === "claim-next") changeClaims({ next: Math.max(1, state.teamCount || 1) });
      if (a === "release-mine") changeClaims({ release: info().toGrade.filter(isMine).map((s) => s.id) });
      if (a === "grade-pick-go") gradePicked();
      if (a === "grade-pick-close") { state.gradePick = null; render(); }
      if (a === "task-take" || a === "task-release") changeTask(id, act.dataset.stage, a === "task-take");
      return;
    }

    const goto = t.closest("[data-goto-tab]");
    if (goto) { const [st, tab] = goto.dataset.gotoTab.split(":"); state.tab[st] = tab; if (goto.getAttribute("href") === "#" + route()) render(); }

    const tab = t.closest("[data-tab]");
    if (tab) { const [st, k] = tab.dataset.tab.split(":"); state.tab[st] = k; render(); return; }

    const chip = t.closest("[data-filter]");
    if (chip) { state.filter = chip.dataset.filter; render(); return; }

    const reset = t.closest("[data-reset]");
    if (reset) {
      const st = reset.dataset.reset;
      state.instr[st] = DEFAULT_GRADE_INSTR;
      store.set(`instr.${st}`, state.instr[st]);
      render(); toast("ההנחיות חזרו לברירת המחדל"); return;
    }

    // שער השלמות: פרטים ותיקון
    if (t.closest("[data-integrity-toggle]")) { state.integrityOpen = !state.integrityOpen; render(); return; }
    if (t.closest("[data-integrity-fix]")) { runIntegrityFix(); return; }

    // הפקת דוח PDF לסגל ההוראה: חלון משלו (report.js). קורס|תיקיית מטלה|כותרת
    const ro = t.closest("[data-report-open]");
    if (ro) {
      const [course, assignment, title] = ro.dataset.reportOpen.split("|");
      window.ReportDialog.open({ api, base: BASE, course, assignment, title });
      return;
    }

    // סטטיסטיקה: מטלה שנבחרה בטבלה
    const so = t.closest("[data-stats-open]");
    if (so) { state.statsKey = so.dataset.statsOpen; location.hash = "#/stats"; return; }
    const sk = t.closest("[data-stats-key]");
    if (sk) { state.statsKey = sk.dataset.statsKey; render(); return; }

    const as = t.closest("[data-assign]");
    if (as) { state.assignmentId = as.dataset.assign; state.picking = false; state.filter = "all"; resetOpen(); renderPickers(); render(); window.scrollTo({ top: 0, behavior: "smooth" }); return; }

    if (t.closest("[data-row-link]")) return;  // "ערוך ציון" בשורה: הקישור עצמו פותח את העמוד, בלי החלונית
    const row = t.closest("[data-open]");
    if (row) { openDrawer(row.dataset.open); return; }


    if (t.id === "scrim") closeDrawer();
    if (t.closest(".nav a")) $("#sidebar").classList.remove("open");
  });

  // לחיצה כפולה על ריבוע במסלול: מורידה את העבודה למחשב
  document.addEventListener("dblclick", (e) => {
    const dot = e.target.closest?.("[data-dl]");
    if (dot) { e.preventDefault(); downloadDot(dot); }
  });
  const calm = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const colsMode = () => window.matchMedia("(min-width: 1101px) and (min-height: 460px)").matches;   // כמו ב-styles.css: שלוש עמודות שנגללות לבד
  const reviewSub = () => (route() === "/review" && cur()?.subs.find((x) => x.id === state.review.id)) || null;

  // גרירה של סימון בבדיקה הידנית: הזזה (גוררים את המלבן) או שינוי גודל (גוררים את הפינה). בזמן הגרירה רק הסגנון של
  // המלבן משתנה, בלי ציור מחדש. המקום החדש נשמר בטיוטה (draft.marks) ונשלח בשמירה, ואז ה-PDF המסומן מצויר לפיו
  let rvDragged = false;
  const lim = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
  document.addEventListener("pointerdown", (e) => {
    const el = e.target.closest?.("[data-rv-mark]"), s = reviewSub();
    if (!el || !s || e.button !== 0) return;
    const i = Number(el.dataset.rvMark), d = draft(s), r = el.parentElement.getBoundingClientRect();
    if (!d.marks[i] || !r.width || !r.height) return;
    rvDrag = { el, i, d, r, resize: !!e.target.closest("[data-rv-resize]"), x: e.clientX, y: e.clientY, from: { ...d.marks[i] }, moved: false };
    try { el.setPointerCapture(e.pointerId); } catch {}
    e.preventDefault();
    el.focus({ preventScroll: true });   // preventDefault מונע גם את הפוקוס, ובלעדיו החצים גוללים את הדף במקום להזיז
  });
  document.addEventListener("pointermove", (e) => {
    const g = rvDrag;
    if (!g) return;
    if (e.pointerType === "mouse" && !(e.buttons & 1)) { endDrag(); return; }   // הכפתור שוחרר מחוץ לחלון ולא שמענו
    if (!g.moved && Math.hypot(e.clientX - g.x, e.clientY - g.y) < 4) return;
    g.moved = true;
    const dx = ((e.clientX - g.x) / g.r.width) * 1000, dy = ((e.clientY - g.y) / g.r.height) * 1000, f = g.from;
    const mx = lim(dx, -f.x0, 1000 - f.x1), my = lim(dy, -f.y0, 1000 - f.y1);
    const b = g.resize ? { x0: f.x0, y0: f.y0, x1: lim(f.x1 + dx, Math.min(1000, f.x0 + 25), 1000), y1: lim(f.y1 + dy, Math.min(1000, f.y0 + 18), 1000) }
      : { x0: f.x0 + mx, y0: f.y0 + my, x1: f.x1 + mx, y1: f.y1 + my };
    g.d.marks[g.i] = b;
    g.el.style.cssText = boxStyle(b);
    g.el.parentElement.classList.add("dragging");
  });
  const endDrag = (cancel) => {
    const g = rvDrag;
    if (!g) return;
    rvDrag = null;
    if (cancel === true) { g.d.marks[g.i] = g.from; rvDragged = g.moved; setTimeout(() => { rvDragged = false; }, 0); render(); return; }
    if (g.moved) {
      const b = g.d.marks[g.i], r1 = (v) => Math.round(v * 10) / 10;
      // הזזה לא משנה גודל: רק הפינה מעוגלת, והרוחב והגובה נשארים כמו שהיו
      g.d.marks[g.i] = g.resize ? { x0: b.x0, y0: b.y0, x1: r1(b.x1), y1: r1(b.y1) }
        : { x0: r1(b.x0), y0: r1(b.y0), x1: r1(b.x0) + (g.from.x1 - g.from.x0), y1: r1(b.y0) + (g.from.y1 - g.from.y0) };
      g.d.changed = true;
      state.review.sel = g.i;
      rvDragged = true;
      setTimeout(() => { rvDragged = false; }, 0);
    }
    if (g.moved || g.stale) render();
  };
  document.addEventListener("pointerup", () => endDrag());
  document.addEventListener("pointercancel", () => endDrag());
  window.addEventListener("blur", () => endDrag());
  // יציאה מהדף (סגירה, רענון) עם שינויים שלא נשמרו בבדיקה הידנית: הדפדפן שואל קודם
  window.addEventListener("beforeunload", (e) => { if (dirtyDrafts() || (state.review.refEdit && state.review.refEdit.text !== state.review.refEdit.from)) { e.preventDefault(); e.returnValue = ""; } });

  // המשוב לסטודנט נשאר פתוח גם כשהמסך מצויר מחדש
  document.addEventListener("toggle", (e) => { if (e.target.matches?.(".rv-fb")) state.review.fbOpen = e.target.open; }, true);

  document.addEventListener("submit", (e) => {
    if (!e.target.matches("[data-rv-form]")) return;
    e.preventDefault();
    saveReview(e.target.dataset.rvForm);
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && rvDrag) { endDrag(true); return; }   // Esc באמצע גרירה: הסימון חוזר למקום
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey) && e.target.matches?.("[data-rf-text]")) { e.preventDefault(); saveRefEdit(false); return; }   // בעריכת נוסח: שומר את הנוסח, לא את הציון
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey) && reviewSub()) { e.preventDefault(); saveReview(state.review.id); return; }
    // סימון בבדיקה הידנית מהמקלדת: החצים מזיזים (עם Shift בצעדים גדולים), Enter פותח את ההערה
    if (e.target.matches?.("[data-rv-mark]") && reviewSub()) {
      const step = e.shiftKey ? 10 : 2, mv = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }[e.key];
      if (mv) {
        e.preventDefault();
        const d = draft(reviewSub()), i = Number(e.target.dataset.rvMark), b = d.marks[i];
        const mx = lim(mv[0], -b.x0, 1000 - b.x1), my = lim(mv[1], -b.y0, 1000 - b.y1);
        d.marks[i] = { x0: b.x0 + mx, y0: b.y0 + my, x1: b.x1 + mx, y1: b.y1 + my };
        d.changed = true;
        render(); return;
      }
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); e.target.click(); return; }
    }
    if (e.key === "Escape" && state.review.sel != null && route() === "/review") { state.review.sel = null; render(); return; }
    if (e.key === "Enter" && e.target.matches?.("[data-grade-count]")) { gradePicked(); return; }
    if (e.key === "Enter" && e.target.matches?.("[data-pull-limit]")) { state.pullPick = null; startPullFlow({ limit: state.pullLimit }); state.pullLimit = 0; return; }
    if (e.key === "Escape" && state.pullPick) { state.pullPick = null; render(); return; }
    if (e.key === "Escape" && state.gradePick) { state.gradePick = null; render(); return; }
    if (e.key === "Escape") { closeDrawer(); $("#sidebar").classList.remove("open"); }
    if (e.key === "Enter" && e.target.matches("[data-open]")) openDrawer(e.target.dataset.open);
    if (e.key === "Enter" && e.target.matches("[data-assign]")) e.target.click();
    if (e.key === "Enter" && e.target.matches("[data-name-draft]")) saveName();
  });

  let savedTimer;
  function flashSaved(st) {
    const el = $(`#saved-${st}`);
    if (!el) return;
    el.classList.add("on");
    clearTimeout(savedTimer);
    savedTimer = setTimeout(() => el.classList.remove("on"), 1400);
  }

  document.addEventListener("input", (e) => {
    const t = e.target;
    // בבדיקה הידנית לא מציירים מחדש בכל הקשה: רק הציון הכולל מתעדכן
    const rvs = reviewSub();
    if (t.matches("[data-rf-text]") && state.review.refEdit) {   // הנוסח נכתב: התצוגה מתעדכנת מיד, בלי ציור מחדש
      state.review.refEdit.text = t.value;
      const prev = $("#rf-prev");
      if (prev) prev.innerHTML = editHTML(t.value);
      return;
    }
    if (rvs && t.dataset.rvNoteText != null) {   // ההערה של סימון נכתבת: התצוגה מתעדכנת, בלי ציור מחדש (הסמן נשאר בשדה)
      const d = draft(rvs);
      d.notes[t.dataset.rvNoteText] = t.value; d.changed = true;
      const prev = $("#rv-note-prev");
      if (prev) { prev.hidden = !hasMath(t.value); prev.innerHTML = mtNote(t.value); }
      return;
    }
    if (rvs && t.matches("[data-rv-reason]")) {
      const d = draft(rvs);
      d.reason = t.value;
      return;
    }
    if (rvs && (t.dataset.rvPts != null || t.dataset.rvComment != null || t.matches("[data-rv-feedback]"))) {
      const d = draft(rvs);
      if (t.dataset.rvPts != null) {
        const q = rubric().questions[t.dataset.rvPts];
        if (t.value !== "") d.points[t.dataset.rvPts] = Math.min(q.pts, Math.max(0, half(Number(t.value) || 0)));
        $$(`[data-rv-qpts="${t.dataset.rvPts}"]`).forEach((el) => { el.textContent = fmt(d.points[t.dataset.rvPts]); });   // במפה ובראש העמודה
      } else if (t.dataset.rvComment != null) {
        d.comments[t.dataset.rvComment] = t.value;
        state.review.editing.add(`${dkey(rvs)}:${t.dataset.rvComment}`);   // נשאר שדה כתיבה גם אם המסך מצויר מחדש באמצע
        const prev = $(`#rv-prev-${t.dataset.rvComment}`);   // ההערה כמו שהיא תיקרא, עם המתמטיקה
        if (prev) { prev.hidden = !hasMath(t.value); prev.innerHTML = mt(t.value); }
      } else d.feedback = t.value;
      d.changed = true;
      const total = $("#rv-total");
      if (total) total.textContent = draftTotal(d);
      return;
    }
    if (t.dataset.query) { state.query[t.dataset.query] = t.value; render(); return; }
    if (t.dataset.moodleId) { state.moodleDraft[t.dataset.moodleId] = t.value; return; }
    if (t.matches("[data-key-text]")) { keyDraft(cur()).text = t.value; return; }
    if (t.dataset.keyPt != null) { keyDraft(cur()).points[t.dataset.keyPt] = t.value; return; }
    if (t.matches("[data-name-draft]")) { state.nameDraft = t.value; return; }
    if (t.matches("[data-grade-count]")) {
      state.gradeCount = Math.max(1, parseInt(t.value, 10) || 1);
      store.set("gradeCount", state.gradeCount);
      // רק התווית של הכפתור משתנה, בלי לצייר מחדש: הסמן נשאר בשדה
      const go = $("[data-act=grade-pick-go]");
      if (go) go.innerHTML = `${ICON.grade}בדוק ${Math.min(state.gradeCount, Number(t.max) || state.gradeCount)}`;
      return;
    }
    if (t.matches("[data-pull-limit]")) {
      state.pullLimit = Math.max(0, parseInt(t.value, 10) || 0);
      // רק התווית והסימון משתנים, בלי לצייר מחדש: הסמן נשאר בשדה
      const go = $("[data-pull-go]");
      if (go) go.textContent = pullGoLabel();
      document.querySelectorAll("[data-pull-chip]").forEach((b) => b.setAttribute("aria-pressed", String(Number(b.dataset.pullChip) === state.pullLimit)));
      return;
    }
    if (t.matches("[data-team-count]")) { state.teamCount = Math.max(1, parseInt(t.value, 10) || 1); store.set("teamCount", state.teamCount); return; }
    if (t.dataset.instr) {
      const st = t.dataset.instr;
      state.instr[st] = t.value;
      store.set(`instr.${st}`, t.value);
      flashSaved(st);
      updatePrompt(); return;
    }
    if (t.dataset.set && t.type !== "checkbox" && t.tagName !== "SELECT") setPath(t.dataset.set, t.type === "number" ? Number(t.value) : t.value);
  });

  document.addEventListener("change", (e) => {
    const t = e.target;
    if (t.dataset.set && (t.type === "checkbox" || t.tagName === "SELECT")) { setPath(t.dataset.set, t.type === "checkbox" ? t.checked : t.value); updatePrompt(); }
    if (t.dataset.rvPts != null && reviewSub()) render();
    if (t.matches("[data-key-file]")) { keyDraft(cur()).file = t.files[0] || null; render(); }
    if (t.dataset.keyPt != null) render();  // הודעת "חסר ניקוד" מתעדכנת כשיוצאים מהשדה
  });

  function persistSetting(key) { store.set(key, state[key]); }
  function setPath(path, value) {
    const [root, key] = path.split(".");
    state[root][key] = value;
    persistSetting(root);
  }
  function updatePrompt() { const el = $("#prompt-preview"); if (el) el.textContent = promptPreview(); }

  // שנה או סמסטר אחר: נשארים באותו קורס ובאותה מטלה (לפי המספר) אם הם קיימים גם שם. אם לא, הבוררים אומרים
  // "יש לבחור…" ולא בוחרים במקומנו
  function goToPeriod(year, semester) {
    const sems = periodsList().some((p) => p.year === year) ? Object.keys(SEM_TITLE) : [];
    const sem = sems.includes(semester) ? semester : sems.includes(state.semester) ? state.semester : sems[0];
    const nameOf = (c) => c?.folder.split("/").pop();
    const number = (a) => (/^Assignment (\d+)/.exec(a?.folder || "") || [])[1];
    // זוכרים מה היה פתוח לפני שעברנו לתקופה שאין בה אותו: חוזרים אליו כשחוזרים לתקופה שיש בה אותו
    if (course()) state.memory = { course: nameOf(course()), number: number(cur()) };
    const mem = state.memory || {};
    const same = mem.course && D.courses.find((c) => c.year === year && c.semester === sem && nameOf(c) === mem.course);
    const list = same ? D.assignments.filter((a) => a.courseId === same.id) : [];
    const twin = mem.number !== undefined && list.find((a) => number(a) === mem.number);
    state.year = year;
    state.semester = sem;
    state.courseId = same?.id || null;
    state.assignmentId = twin?.id || null;
    state.picking = !twin;
    state.filter = "all";
    resetOpen();
    closeDrawer(); renderPickers(); render();
  }
  $("#year-select").addEventListener("change", (e) => goToPeriod(e.target.value, null));
  $("#semester-select").addEventListener("change", (e) => goToPeriod(state.year, e.target.value));
  $("#course-select").addEventListener("change", (e) => {
    state.courseId = e.target.value;
    const list = D.assignments.filter((a) => a.courseId === state.courseId);
    state.assignmentId = (list.find((a) => a.phase === "current") || list[0])?.id || null;
    state.picking = !state.assignmentId;
    state.filter = "all";
    resetOpen();
    closeDrawer(); renderPickers(); render();
  });
  $("#assignment-select").addEventListener("change", (e) => { state.assignmentId = e.target.value; state.picking = false; state.filter = "all"; resetOpen(); closeDrawer(); renderPickers(); render(); });
  // ---------- הוספה: פותח קורס עם המטלות שלו (ואת השנה והסמסטרים, אם עוד אין) ----------
  // השמות נוצרים בשרת (moodle/new_folders.py), כדי שיצאו אותו דבר בכל שנה: כאן רק בוחרים ממה שיש או מקלידים קורס חדש
  async function openAddDialog() {
    if ($(".ad-overlay")) return;
    const overlay = document.createElement("div");
    overlay.className = "rp-overlay ad-overlay";
    overlay.innerHTML = `<div class="rp-dialog ad-dialog" role="dialog" aria-modal="true" aria-label="הוספה"><p class="rp-body muted">טוען…</p></div>`;
    document.body.appendChild(overlay);
    const dlg = overlay.firstElementChild;
    const close = () => { overlay.remove(); document.removeEventListener("keydown", onKey); };
    const onKey = (e) => { if (e.key === "Escape") close(); };
    document.addEventListener("keydown", onKey);
    overlay.addEventListener("mousedown", (e) => { if (e.target === overlay) close(); });
    let opts;
    try { opts = await api("api/course/options"); } catch (e) {
      dlg.innerHTML = `<div class="rp-body"><p>${esc(e.message)}</p><button class="btn ghost" data-close>סגור</button></div>`;
      dlg.querySelector("[data-close]").onclick = close;
      return;
    }
    const here = viewPeriod();
    const yearIsNew = (y) => !opts.years.includes(y);
    const yearOptions = [...new Set([...opts.years, opts.nextYear])].sort();   // הישנה למעלה, החדשה למטה
    const startYear = here && opts.years.includes(here.year) ? here.year : opts.nextYear;
    const counts = Array.from({ length: opts.maxAssignments }, (_, i) => i + 1);
    dlg.innerHTML = `
      <header><div><h2>הוספה</h2>
        <p class="muted">פותח את הקורס ואת כל התיקיות שלו בדרייב. שנה שעוד לא קיימת נפתחת עם שלושת הסמסטרים.</p></div>
        <button class="rp-x" type="button" data-close aria-label="סגור">×</button></header>
      <form class="rp-body ad-form" novalidate>
        <div class="ad-row">
          <label class="rp-lab">שנה<select name="year">${yearOptions.map((y) => `<option value="${esc(y)}" ${y === startYear ? "selected" : ""}>${esc(y)}${yearIsNew(y) ? " (שנה חדשה)" : ""}</option>`).join("")}</select></label>
          <label class="rp-lab">סמסטר<select name="semester">${opts.semesters.map((s) => `<option value="${esc(s.id)}" ${here && s.id === here.semester ? "selected" : ""}>${esc(s.title)}</option>`).join("")}</select></label>
        </div>
        <label class="rp-lab">קורס<select name="course"><option value="" disabled selected>בחירת קורס…</option>
          ${opts.courses.map((c) => `<option value="${esc(c.name)}">${esc(c.title || c.name)} (${esc(c.name)})</option>`).join("")}
          <option value="__new">קורס חדש…</option></select></label>
        <div class="ad-new" hidden>
          <p class="ad-note muted">קורס שכבר קיים בשנה אחרת? כותבים את שמו או בוחרים מההצעות, והשם השני יתמלא לבד. אפשר גם לבחור אותו ברשימה למעלה.</p>
          <label class="rp-lab">שם הקורס בעברית (כך הוא מוצג באתר)<input name="title" maxlength="60" autocomplete="off" list="ad-titles" placeholder="למשל: חדוא 1"></label>
          <label class="rp-lab">שם הקורס באנגלית (שם התיקייה בדרייב)<input name="name" maxlength="60" dir="ltr" autocomplete="off" list="ad-names" placeholder="Calculus 1"></label>
          <datalist id="ad-names">${opts.courses.map((c) => `<option value="${esc(c.name)}">${esc(c.title || "")}</option>`).join("")}</datalist>
          <datalist id="ad-titles">${opts.courses.filter((c) => c.title).map((c) => `<option value="${esc(c.title)}">${esc(c.name)}</option>`).join("")}</datalist>
        </div>
        <div class="ad-row">
          <label class="rp-lab"><span class="ad-count-label">מספר מטלות צפוי</span>
            <select name="count"></select></label>
          <fieldset class="ad-start" hidden><legend>המטלות מתחילות ב-</legend>
            <label><input type="radio" name="start" value="0"> 0</label><label><input type="radio" name="start" value="1"> 1</label></fieldset>
        </div>
        <p class="ad-preview muted"></p>
        <p class="ad-error" role="alert" hidden></p>
      </form>
      <footer><button class="btn" type="button" data-submit>הוספה</button><button class="btn ghost" type="button" data-close>ביטול</button></footer>`;
    const form = dlg.querySelector("form"), f = (n) => form.elements[n];
    const err = $(".ad-error", dlg), preview = $(".ad-preview", dlg), submit = $("[data-submit]", dlg);
    const startVal = () => form.querySelector('input[name="start"]:checked')?.value ?? null;

    function read() {
      const course = f("course").value, isNew = course === "__new";
      const known = opts.courses.find((c) => c.name === course);
      const period = `${f("year").value}/${f("semester").value}`;
      const have = known ? known.counts[period] ?? null : null;   // כמה מטלות כבר יש לו בתקופה הזו (null: הוא לא קיים בה)
      return { course, isNew, known, have, period, count: Number(f("count").value) || 0 };
    }
    function refresh() {
      const r = read();
      $(".ad-new", dlg).hidden = !r.isNew;
      $(".ad-start", dlg).hidden = r.have !== null || !r.course;
      const wasCount = f("count").value;
      // בקורס שכבר קיים בתקופה אפשר רק להגדיל: הרשימה מתחילה ממה שיש עכשיו
      const from = r.have ?? 1;
      const html = (r.have === null ? `<option value="" disabled>בחירה…</option>` : "") + counts.filter((n) => n >= from)
        .map((n) => `<option value="${n}">${n}${r.have === n ? " (כמו עכשיו)" : ""}</option>`).join("");
      if (f("count").dataset.html !== `${from}|${r.have}`) {
        f("count").innerHTML = html;
        f("count").dataset.html = `${from}|${r.have}`;
        f("count").value = r.have !== null ? String(r.have) : (counts.includes(Number(wasCount)) ? wasCount : "");
        if (r.have === null && !f("count").value) f("count").selectedIndex = 0;
      }
      $(".ad-count-label", dlg).textContent = r.have !== null ? `מספר המטלות בקורס (עכשיו ${r.have})` : "מספר מטלות צפוי";
      const c = read();
      const name = c.isNew ? f("name").value.trim() : c.course;
      const parts = [];
      if (yearIsNew(f("year").value)) parts.push(`שנה חדשה ${f("year").value} עם שלושת הסמסטרים`);
      parts.push(opts.semesters.find((s) => s.id === f("semester").value)?.title || "");
      parts.push(name || "…");
      let ok = !!c.course && (!c.isNew || (f("name").value.trim() && f("title").value.trim())) && c.count > 0;
      if (c.have !== null) {
        ok = ok && c.count > c.have;
        parts.push(c.count > c.have ? `יתווספו ${c.count - c.have} מטלות` : "אין מה להוסיף");
      } else if (c.course) {
        const s = startVal();
        ok = ok && s !== null;
        parts.push(c.count ? (s !== null ? `Assignment ${s}${c.count > 1 ? `–${Number(s) + c.count - 1}` : ""}` : `${c.count} מטלות`) : "…");
      }
      preview.textContent = c.course ? `ייווצרו: ${parts.join(" › ")}` : "";
      submit.disabled = !ok;
      err.hidden = true;
    }
    form.addEventListener("input", refresh);
    // כשסיימו לכתוב (או בחרו מההצעות) שם שכבר קיים באנגלית או בעברית: עוברים לקורס הקיים, שם הקורס השני מגיע ממנו
    form.addEventListener("change", (e) => {
      if (e.target.name === "name" || e.target.name === "title") {
        const n = f("name").value.trim().toLowerCase(), t = f("title").value.trim();
        const known = (n && opts.courses.find((c) => c.name.toLowerCase() === n)) || (t && opts.courses.find((c) => c.title && c.title === t));
        if (known) { f("course").value = known.name; f("name").value = ""; f("title").value = ""; }
      }
      refresh();
    });
    form.addEventListener("submit", (e) => e.preventDefault());
    dlg.querySelectorAll("[data-close]").forEach((b) => { b.onclick = close; });
    submit.onclick = async () => {
      const r = read();
      submit.disabled = true;
      submit.textContent = "פותח…";
      try {
        const res = await api("api/course", { method: "POST", body: JSON.stringify({
          year: f("year").value, semester: f("semester").value, name: r.isNew ? f("name").value.trim() : r.course,
          title: r.isNew ? f("title").value.trim() : "", count: r.count, ...(startVal() !== null && r.have === null && { start: Number(startVal()) }) }) });
        close();
        await loadLocal();
        const made = D.courses.find((c) => c.folder === res.course);
        if (made) {
          const list = D.assignments.filter((a) => a.courseId === made.id);
          state.courseId = made.id;
          state.assignmentId = (list.find((a) => res.created.includes(a.folder)) || list[0])?.id || null;
          state.picking = !state.assignmentId;
          renderPickers(); render();
        }
        toast(res.createdCourse ? `הקורס נפתח, עם ${res.count} מטלות` : `נוספו ${res.created.length} מטלות`);
      } catch (e) {
        err.textContent = e.message;
        err.hidden = false;
        submit.textContent = "הוספה";
        submit.disabled = false;
      }
    };
    refresh();
    f("course").focus();
  }
  $("#add-btn").addEventListener("click", openAddDialog);
  document.addEventListener("click", (e) => { if (e.target.closest?.("[data-add-open]")) openAddDialog(); });

  function resetOpen() {
    state.mistakeOpen = null;
    state.review.id = null;
    if (route() === "/review" && location.hash.includes("?")) history.replaceState(null, "", "#/review");
  }

  $("#menu-btn").addEventListener("click", () => $("#sidebar").classList.toggle("open"));

  // ערכת צבעים
  const applyTheme = (t) => { if (t) document.documentElement.dataset.theme = t; };
  applyTheme(store.get("theme", null));
  $("#theme-btn").addEventListener("click", () => {
    const curTheme = document.documentElement.dataset.theme || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
    const next = curTheme === "dark" ? "light" : "dark";
    applyTheme(next);
    store.set("theme", next);
  });

  window.addEventListener("hashchange", () => { closeDrawer(); render(); window.scrollTo(0, 0); $("#main").focus({ preventScroll: true }); });

  ACCESS.init({
    api: (path, body) => api(path, body ? { method: "POST", body: JSON.stringify(body) } : {}), render: () => render(), toast: (m) => toast(m),
    courseName: (folder) => D.courses.find((c) => c.id === D.assignments.find((a) => a.courseFolder === folder)?.courseId)?.name || folder,
  });

  // ---------- החיבור למערכת שבמחשב (dashboard/web_server.py) ----------
  function api(path, opts = {}) {
    return fetch(BASE + path, { cache: "no-store", ...opts, headers: { "Content-Type": "application/json", "X-Assignment-Checker": "1", ...AUTH.headers() } })
      .then(async (r) => {
        const data = await r.json().catch(() => ({}));
        if (r.status === 401 && data.signIn) AUTH.expired();  // הכניסה פגה, או שהמנהל הסיר את האדם: חוזרים למסך הכניסה
        if (!r.ok) throw Object.assign(new Error(data.error || `המערכת במחשב החזירה שגיאה ${r.status}`), { status: r.status });
        return data;
      }, () => { throw new Error("אין חיבור למערכת במחשב. אם המחשב נדלק עכשיו, מחכים דקה; אחרת מפעילים את " + START_FILE + "."); });
  }

  // מה כרום אומר על הגישה של האתר הציבורי למערכת שבמחשב (Local Network Access): "granted", "prompt", "denied",
  // או null כשאין דרך לדעת (אתר מקומי, דפדפן אחר). השם של ההרשאה השתנה בין גרסאות כרום
  async function localAccess() {
    if (ON_LOCAL_HOST || !navigator.permissions) return null;
    for (const name of ["loopback-network", "local-network-access"]) {
      try { return (await navigator.permissions.query({ name })).state; } catch { /* שם שהגרסה הזו לא מכירה */ }
    }
    return null;
  }

  // השלב השני בדף "לא מחובר", לפי מה שכרום אומר על ההרשאה
  function accessStep() {
    if (LOCAL.access === "denied") {
      return `<b>כרום חוסם לאתר את הגישה למערכת שבמחשב.</b> לוחצים על הסמל שליד הכתובת למעלה, נכנסים ל"הגדרות האתר",
        ובשורה "אפליקציות ושירותים במכשיר" (או "גישה לרשת המקומית") בוחרים "אפשר". חוזרים לכאן, והאתר מתחבר לבד.`;
    }
    if (LOCAL.access === "granted") {
      return `כרום כבר מאשר לאתר לגשת למערכת שבמחשב, אז <b>המערכת פשוט לא רצה עכשיו</b>: אולי המחשב רק נדלק, או שהיא באמצע
        עדכון אוטומטי (עד 3 דקות). האתר מתחבר לבד ברגע שהיא עולה. אם זה נמשך, מריצים את הפקודה שלמטה.`;
    }
    return `כרום ישאל אם לאפשר לאתר לגשת לאפליקציות ולשירותים במכשיר: לוחצים <b>"אפשר"</b>. זה קורה פעם אחת בכל מחשב.
      אם החלון לא הופיע, לוחצים "התחבר".`;
  }

  // המערכת עונה ב-api/health. באתר הציבורי כרום שואל פעם אחת אם לאפשר גישה למכשיר, ועד התשובה הבקשה מחכה
  async function detectLocal(timeoutMs) {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), timeoutMs);
    try {
      const r = await fetch(BASE + "api/health", { cache: "no-store", signal: ctrl.signal });
      if (!r.ok) return false;
      LOCAL.health = await r.json();
      if (NEW_IS_MAIN && LOCAL.health?.newSite && !location.hash) location.replace("new/");
      return LOCAL.health?.ok === true;
    } catch {
      return false;
    } finally {
      clearTimeout(timer);
    }
  }

  // בלי מכוון יש רק את שמות השאלות. ניקוד 0 לכל אחת: לא מחלקים את הציון בעצמנו, ואין ציונים
  const noRubricQ = (labels, why) => ({ questions: labels.map((l, i) => ({ n: i + 1, pts: 0, req: l })), missing: why || `למטלה אין מכוון. ${RUBRIC_RULE}` });

  // המערכת בודקת ברקע אם Claude Code מחובר (זה לוקח כמה שניות). שואלים שוב עד שיש תשובה, ומעדכנים את המסך
  let healthTimer = null;
  function followHealth() {
    if (healthTimer) return;
    healthTimer = setTimeout(async () => {
      healthTimer = null;
      const h = await api("api/health").catch(() => null);
      if (!h) return;
      LOCAL.health = { ...LOCAL.health, ...h };
      renderStatus();
      render();
      if (h.checking) followHealth();
    }, 2500);
  }

  // given: מצב שכבר הגיע (הכפתור "סנכרון" מקבל אותו מ-api/refresh), במקום לבקש את api/state
  let extrasRun = 0;
  // העותק האחרון של המצב נשמר בדפדפן (IndexedDB, רק במחשב הזה), כדי שפתיחה של האתר תציג מיד את מה שהיה, ומהשרת יגיע
  // רק מה שהשתנה מאז (have). בלי העותק כל פתיחה הביאה את כל המטלות מחדש: 46MB, ובמחשב שהתיקייה בו קרה חצי דקה
  const SNAP_DB = "bodek-hacham", SNAP_STORE = "state";
  const snapDb = () => new Promise((ok, no) => {
    if (!window.indexedDB) return no(new Error("no indexedDB"));
    const r = indexedDB.open(SNAP_DB, 1);
    r.onupgradeneeded = () => r.result.createObjectStore(SNAP_STORE);
    r.onsuccess = () => ok(r.result); r.onerror = () => no(r.error);
  });
  async function snapGet(key) {
    try {
      const db = await snapDb();
      return await new Promise((ok) => { const q = db.transaction(SNAP_STORE).objectStore(SNAP_STORE).get(key); q.onsuccess = () => ok(q.result || null); q.onerror = () => ok(null); });
    } catch { return null; }
  }
  let snapTimer = 0;
  function snapPut(key, value) {   // ברקע, כשהדף פנוי: העתקה של 46MB לוקחת רגע
    clearTimeout(snapTimer);
    snapTimer = setTimeout(async () => {
      try { const db = await snapDb(); db.transaction(SNAP_STORE, "readwrite").objectStore(SNAP_STORE).put(value, key); } catch { /* אין עותק: הפעם הבאה פשוט טוענת הכול */ }
    }, 1500);
  }
  // העותק השמור שייך למי שמחובר: אדם אחר באותו דפדפן לא מקבל לרגע את מה שהקודם ראה
  const snapKey = () => `${LOCAL.health?.root || ""}|${LOCAL.health?.version || ""}${LOCAL.user ? `|${LOCAL.user.email}` : ""}`;

  async function loadLocal(given = null) {
    try {
      // have: המטלות שכבר כאן, עם החתימה שלהן. מטלה שלא השתנתה חוזרת בלי התוכן שלה (same) ונשארת כמו שהיא,
      // אז עדכון של עבודה אחת לא מביא שוב את כל 20 המטלות (44MB, חצי דקה). מערכת ישנה מתעלמת ומחזירה הכול
      const have = Object.values(LOCAL.raw).filter((a) => a.sig).map((a) => `${a.id}:${a.sig}`).join(",");
      const [data, health] = given ? [given, null] : await Promise.all([api(`api/state${have ? `?have=${have}` : ""}`), api("api/health").catch(() => null)]);
      const fresh = !given && data.assignments.some((a) => !a.same);
      data.assignments = data.assignments.map((a) => (a.same ? LOCAL.raw[a.id] : a)).filter(Boolean);
      LOCAL.raw = Object.fromEntries(data.assignments.map((a) => [a.id, a]));
      if (fresh && LOCAL.health?.root) snapPut(snapKey(), data);
      // מסד הנתונים הסטטיסטי (api/stats) ושער השלמות (api/integrity) נטענים עם המצב, גם אחרי "סנכרון", אבל הדף לא
      // מחכה להם: הם מגיעים ברקע ומצוירים כשהגיעו (בטעינה הראשונה הם לוקחים כמה שניות)
      const mine = ++extrasRun;
      Promise.all([api("api/stats").catch(() => null), api("api/integrity").catch(() => null)]).then(([statsData, integrityData]) => {
        if (mine !== extrasRun) return;
        const before = JSON.stringify([D.stats, D.integrity]);
        if (Array.isArray(statsData)) D.stats = statsData;
        if (Array.isArray(integrityData)) D.integrity = integrityData;  // שער השלמות (datastore doctor): בעיות לכל מטלה
        if (JSON.stringify([D.stats, D.integrity]) !== before) render();
      });
      D.courses.splice(0, D.courses.length, ...data.courses);
      D.assignments.splice(0, D.assignments.length, ...data.assignments.map((a) => ({
        ...a, phase: a.subs.length ? "current" : "new", gradedAt: a.gradedAt || null, returnedAt: a.returnedAt || null, lastFresh: null,
        rubricQ: a.rubric?.length ? { questions: a.rubric.map((q, i) => ({ n: i + 1, pts: q.points, req: q.label, criteria: q.criteria || "", deductions: q.deductions || [] })), missing: a.noRubric || "" } : null,
      })));
      Object.keys(D.rubrics).forEach((k) => delete D.rubrics[k]);
      data.courses.forEach((c) => {
        const labels = data.assignments.find((a) => a.courseId === c.id && a.questionLabels?.length)?.questionLabels;
        D.rubrics[c.id] = noRubricQ(labels || ["שאלה 1"]);
      });
      D.runs.splice(0, D.runs.length, ...data.assignments
        .flatMap((a) => (a.log || []).map((l) => ({ ...l, where: `${a.course}, ${a.title}` })))
        .sort((x, y) => (y.at || "").localeCompare(x.at || "")));
      // מודל מחובר = Claude Code מחובר במחשב (דרכו Claude in Chrome עובד במודל)
      LOCAL.health = { ...LOCAL.health, ...(health || {}), root: data.root, claude: data.claude, claudeVia: data.claudeVia };
      LOCAL.me = data.me || null;
      D.periods.splice(0, D.periods.length, ...(data.periods || []));
      D.usage = data.usage || null;
      if (health?.checking) followHealth();
      if (!LOCAL.polling) LOCAL.sending = data.sending || null;
      setTimeout(() => reopenUpload(data), 0);
      // בדיקה שרצה כשהדף נטען: מציגים את ההתקדמות ואת כפתור העצירה
      const g = data.grading;
      const gA = g?.running && D.assignments.find((a) => a.courseFolder === g.course && a.folder === g.assignment);
      if (gA && !LOCAL.gradeFollow && !state.run[gA.id]) {
        const run = (state.run[gA.id] = { stage: "grade", steps: STAGES.grade.steps.map((_, i) => (i === 0 ? "done" : i === 1 ? "running" : "pending")) });
        setTimeout(() => followGrade(gA, run), 0);
      }
      if (!state.picking && !D.assignments.some((a) => a.id === state.assignmentId)) {
        // ברירת מחדל: המטלה שנמשכה לאחרונה (באיזה שנה וסמסטר שתהיה), אחרת המטלה הראשונה עם הגשות.
        // קורסי ניסיון (שם התיקייה) מדולגים, אלא אם אין קורס אחר. אותה רשימה: TRIAL_COURSES ב-website/new/model/courses.js
        const TRIAL_COURSES = ["Shira and Matan"];
        const real = D.assignments.filter((a) => !TRIAL_COURSES.includes(String(a.courseFolder || "").split("/").pop()));
        const from = real.length ? real : D.assignments;
        const first = from.filter((a) => a.pulledAt).sort((x, y) => String(y.pulledAt).localeCompare(String(x.pulledAt)))[0]
          || from.find((a) => a.subs.length) || from[0];
        state.assignmentId = first?.id;
      }
      // אחרי מעבר לתקופה שאין בה את מה שנבחר ממשיכים לחכות לבחירה, ולא מחזירים ברירת מחדל מתחת לידיים
      if (!state.picking) state.courseId = D.assignments.find((a) => a.id === state.assignmentId)?.courseId || D.courses[0]?.id;
      else if (state.courseId && !D.courses.some((c) => c.id === state.courseId)) state.courseId = null;
    } catch (e) {
      toast(`הטעינה מתיקיית OneDrive נכשלה: ${e.message}`, ICON.warn);
    }
    renderPickers();
    render();
    if (LOCAL.sending?.running && !LOCAL.polling) followSend();  // העלאה שרצה כשהדף נטען: ממשיכים לעקוב אחריה
    if (!Object.values(state.run).some((r) => r.stage === "pull")) resumePull();
  }

  // מה שנמשך, נבדק או הועלה במחשב אחר (ההגשות מגיעות דרך OneDrive) מופיע לבד, בלי רענון: כל 20 שניות וכשחוזרים
  // ללשונית. רק כשהלשונית גלויה, שום דבר לא רץ כאן ולא מקלידים, ומציירים מחדש רק אם משהו בתיקייה השתנה
  // "משוך הגשות" אמיתי: השרת מושך ממודל (אם יש טוקן) ומקובצי ZIP בקליטה, ישר לתיקיית OneDrive
  // full: את כל ההגשות ממודל. בלי: אחרי משיכה ראשונה, רק מי שההגשה שלו השתנתה מאז המשיכה הקודמת. limit: כמה למשוך (0 = הכול).
  // הכפתורים קוראים ל-startPullFlow, שבודק קודם שהמחשב מחובר ל-Claude
  async function runLocalPull(full = false, limit = 0, byScript = false) {
    const A = cur();
    if (!A || state.run[A.id] || !LOCAL.health?.root) return;
    // הגשה שעוד לא נמשכה: המשיכה הראשונה שומרת את מזהה המטלה במודל (dashboard/actions.py new_assignment)
    const moodleId = draftMoodleId(A);
    if (moodleId === undefined) return;
    const run = (state.run[A.id] = { stage: "pull", startedAt: Date.now() });
    showPull(run, { phase: byScript ? "paste" : "find" });
    render();
    // השרת עונה רק בסוף המשיכה (הורדה של ZIP גדול: כמה דקות). בינתיים שואלים אותו כל שנייה כמה התקדמה
    let settled = false;
    const post = api("api/pull", { method: "POST", body: JSON.stringify({ course: A.courseFolder, assignment: A.folder, ...(moodleId && { moodleId }), ...(full && { full: true }), ...(!full && limit > 0 && { limit }), ...(byScript && { byScript: true }) }) })
      .finally(() => { settled = true; });
    followPull(A, run, () => settled);
    try {
      const rep = await post;
      LOCAL.report = { ...rep, assignmentId: A.id };
      delete state.run[A.id];
      await loadLocal();
      // ה-ZIP היה של מטלה אחרת: עוברים אליה, כדי לראות את מה שנקלט
      const other = !rep.result.total && rep.routed?.find((x) => x.total);
      const target = other && D.assignments.find((a) => a.courseFolder === other.course && a.folder === other.assignment);
      if (target) {
        state.assignmentId = target.id;
        state.courseId = target.courseId;
        state.picking = false;
        LOCAL.report.assignmentId = target.id;
        renderPickers();
        render();
        toast(`ה-ZIP שייך ל${target.title}, אז עברתי אליה: ${plural(other.total, "הגשה אחת נקלטה", "הגשות נקלטו")}`);
      } else {
        toast(rep.result.total ? `המשיכה הסתיימה: ${rep.summary}` : "המשיכה הסתיימה: לא נמצאו הגשות חדשות");
      }
    } catch (e) {
      delete state.run[A.id];
      // גם כשההורדה נכשלה, מזהה המודל כבר נשמר בתיקייה: טוענים מחדש כדי שהשדה יתחלף בקישור למודל
      if (moodleId) await loadLocal(); else render();
      toast(e.message, ICON.warn);
    }
  }

  async function followPull(A, run, over) {
    while (!over()) {
      await new Promise((r) => setTimeout(r, 1000));
      const p = await api("api/pull").catch(() => null);
      if (over() || state.run[A.id] !== run) return;
      if (p?.running && p.course === A.courseFolder && p.assignment === A.folder) showPull(run, p);
      render();
    }
  }

  // משיכה שרצה כשהדף נטען (רענון, או לשונית אחרת): מראים את המד עד שהיא נגמרת
  async function resumePull() {
    let p = await api("api/pull").catch(() => null);
    const A = p?.running && D.assignments.find((a) => a.courseFolder === p.course && a.folder === p.assignment);
    if (!A || state.run[A.id]) return;
    const run = (state.run[A.id] = { stage: "pull", startedAt: Date.parse(p.started_at) || Date.now() });
    while (p.running) {
      showPull(run, p);
      render();
      await new Promise((r) => setTimeout(r, 1000));
      p = (await api("api/pull").catch(() => null)) || { running: false, error: "החיבור למערכת נפל באמצע המשיכה." };
    }
    delete state.run[A.id];
    await loadLocal();
    toast(p.error || `המשיכה הסתיימה: ${p.summary}`, p.error ? ICON.warn : ICON.check);
  }

  // "בדוק" אמיתי: השרת שולח את ההגשות הממוספרות ל-Claude ברקע, והאתר שואל מה המצב עד שזה נגמר
  async function runLocalGrade(ids) {
    const A = cur();
    if (!A || state.run[A.id] || !ids.length) return;
    if (!LOCAL.health?.claude) { toast(NO_KEY, ICON.warn); return; }
    if (noRubric()) { toast(noRubric(), ICON.warn); return; }
    const run = (state.run[A.id] = { stage: "grade", steps: STAGES.grade.steps.map(() => "pending") });
    run.steps[0] = "running";
    A.subs.filter((s) => ids.includes(s.id)).forEach((s) => { s.status = "grading"; });
    render(); refreshDrawer();
    try {
      const c = state.claude;
      await api("api/grade", { method: "POST", body: JSON.stringify({
        course: A.courseFolder, assignment: A.folder, ids,
        model: c.model, parallel: c.parallel, sendSolution: c.sendSolution, instructions: state.instr.grade,
      }) });
      run.steps[0] = "done"; run.steps[1] = "running";
      await followGrade(A, run);
    } catch (e) {
      delete state.run[A.id];
      await loadLocal();
      refreshDrawer();
      toast(e.message, ICON.warn);
    }
  }

  // שואל את השרת על הבדיקה שרצה עד שהיא נגמרת. גם בדיקה שהתחילה לפני שהדף נטען (ואז אפשר לעצור אותה מכאן)
  async function followGrade(A, run) {
    if (LOCAL.gradeFollow) return;
    LOCAL.gradeFollow = true;
    let job;
    try {
      for (;;) {
        await new Promise((r) => setTimeout(r, 1500));
        job = await api("api/grade");
        const done = Object.keys(job.done || {}).length;
        run.stopping = !!job.stopping;
        run.progress = job.stopping ? `עוצר… (נבדקו ${done})` : `נבדקו ${done} מתוך ${job.total}…`;
        if (done) { run.steps[1] = "done"; run.steps[2] = "running"; }
        render();
        if (!job.running) break;
      }
    } finally {
      LOCAL.gradeFollow = false;
      delete state.run[A.id];
    }
    await loadLocal();
    refreshDrawer();
    const failed = Object.keys(job.report?.failed || {}).length, stopped = (job.report?.stopped || []).length;
    toast(job.error || `${stopped ? "הבדיקה נעצרה" : "הבדיקה הסתיימה"}: ${job.summary}`, job.error || failed || stopped ? ICON.warn : ICON.check);
  }

  async function stopLocalGrade() {
    const A = cur(), run = A && state.run[A.id];
    if (!run || run.stage !== "grade" || run.stopping) return;
    run.stopping = true;
    run.progress = "עוצר…";
    render();
    try {
      await api("api/grade/stop", { method: "POST", body: "{}" });
      toast("הבדיקה נעצרת: העבודות שכבר נשלחו ל-Claude יסתיימו ויישמרו");
    } catch (e) {
      run.stopping = false;
      render();
      toast(e.message, ICON.warn);
    }
  }

  // ---------- חלוקה בצוות: לקיחה, החזרה, ומה שאחרים סימנו ----------
  async function saveName() {
    const name = (state.nameDraft ?? "").trim();
    if (!name) { toast("צריך לכתוב שם", ICON.warn); $("#my-name")?.focus(); return; }
    try {
      LOCAL.me = await api("api/me", { method: "POST", body: JSON.stringify({ name }) });
      state.renaming = false;
      state.nameDraft = null;
      await loadLocal();
      toast(`נשמר: ${LOCAL.me.name}. מעכשיו אפשר לקחת עבודות.`);
    } catch (e) {
      toast(e.message, ICON.warn);
    }
  }

  // מעדכן את s.claim לפי מה שהשרת קרא מהתיקייה, בלי לחכות לטעינה הבאה
  function applyClaims(A, view) {
    A.subs.forEach((s) => { s.claim = view.claims?.[s.id] || null; });
  }

  async function changeClaims(body) {
    const A = cur();
    if (!A || !LOCAL.on) return;
    try {
      const rep = await api("api/claims", { method: "POST", body: JSON.stringify({ course: A.courseFolder, assignment: A.folder, ...body }) });
      applyClaims(A, rep);
      render();
      const others = Object.keys(rep.others || {}).length;
      const done = rep.released?.length ? `${plural(rep.released.length, "עבודה אחת חזרה", "עבודות חזרו")} לפנויות`
        : rep.taken?.length ? `${plural(rep.taken.length, "עבודה אחת סומנה", "עבודות סומנו")} עליך` : "לא נמצאו עבודות פנויות";
      toast(others ? `${done}. ${plural(others, "עבודה אחת כבר נלקחה", "עבודות כבר נלקחו")} על ידי מישהו אחר.` : done,
        others || !(rep.taken?.length || rep.released?.length) ? ICON.warn : ICON.check);
    } catch (e) {
      toast(e.message, ICON.warn);
    }
  }

  // לוקח (או משחרר) את המשיכה או את ההחזרה של מטלה. stage: "pull" או "ret"
  async function changeTask(assignmentId, stage, take) {
    const A = D.assignments.find((a) => a.id === assignmentId);
    if (!A || !LOCAL.on || !TASK_STAGE[stage]) return;
    try {
      const rep = await api("api/tasks", { method: "POST", body: JSON.stringify({ course: A.courseFolder, assignment: A.folder, stage: TASK_STAGE[stage], take }) });
      A.owners = { ...A.owners, [TASK_STAGE[stage]]: rep.owner };
      render();
      toast(take ? `${stageName(stage, A)} של ${A.title} אצלך עכשיו` : `${stageName(stage, A)} של ${A.title} שוחררה`);
    } catch (e) {
      toast(e.message, ICON.warn);
    }
  }

  // מה שקורה בתיקיית OneDrive (בודקים אחרים לוקחים עבודות, ציונים מגיעים, מישהו משך או העלה) מופיע לבד:
  // כל כמה שניות שואלים את המערכת על חתימת התיקייה, וכשהיא משתנה טוענים מחדש. רק כשהדף גלוי
  let changesBusy = false, lastSig = null;
  // בזמן הקלדה או בחירה לא מציירים מחדש (רשימה פתוחה הייתה נסגרת). אבל הפוקוס נשאר על השדה גם אחרי שסיימו (למשל
  // אחרי שבחרו מטלה ברשימה למעלה), ואז האתר הפסיק להתעדכן עד שלחצו במקום אחר. לכן חוסמים רק בשניות שאחרי שנגעו בשדה
  let fieldTouched = 0;
  ["pointerdown", "keydown", "input"].forEach((t) => document.addEventListener(t, (e) => {
    if (e.target.matches?.("input, textarea, select")) fieldTouched = Date.now();
  }, true));
  const FIELD_IDLE_MS = 15000;
  const editing = () => !!document.activeElement?.matches?.("input, textarea, select") && Date.now() - fieldTouched < FIELD_IDLE_MS;
  async function pollChanges() {
    if (changesBusy || LOCAL.syncing || !LOCAL.on || !LOCAL.health?.root || document.hidden) return;
    // לא באמצע ריצה ולא בזמן הקלדה: הסיבוב שאחרי יטען
    if (LOCAL.polling || Object.keys(state.run).length || editing()) return;
    changesBusy = true;
    try {
      const { sig, version, oneDriveConnected } = await api("api/changes");
      if (oneDriveConnected !== LOCAL.oneDrive) { LOCAL.oneDrive = oneDriveConnected; renderStatus(); }
      // המערכת התעדכנה לבד מ-GitHub (dashboard/updater.py) ועלתה מחדש: טוענים את הדף, כדי שגם האתר יהיה החדש.
      // רק כאן, כשלא רץ כלום ולא מקלידים (התנאים שלמעלה)
      if (version && LOCAL.version && version !== LOCAL.version && !dirtyDrafts()) {   // לא מעל שינויים שלא נשמרו
        toast("המערכת התעדכנה לגרסה חדשה. טוען מחדש…", ICON.check);
        setTimeout(() => location.reload(), 1500);
        return;
      }
      if (version) LOCAL.version = version;
      if (lastSig !== null && sig !== lastSig) { await loadLocal(); refreshDrawer(); }
      lastSig = sig;
    } catch {
      // המערכת לא ענתה הפעם. מנסים שוב בסיבוב הבא
    } finally {
      changesBusy = false;
    }
  }
  const CHANGES_POLL_MS = 5000;

  // ---------- "סנכרון": קוראים מחדש את כל תיקיית OneDrive ומראים מה השתנה ----------
  // השרת (POST api/refresh) קורא הכול מהדיסק ובודק ש-OneDrive עצמו עובד במחשב: רץ, מחובר לאוניברסיטה, ואין קבצים
  // מכאן שעוד לא עלו. מה שהמסך מציג לכל מטלה נספר לפני ואחרי, כדי לומר בדיוק מה התעדכן
  function stageCounts() {
    const out = {};
    D.assignments.filter((a) => !a.empty).forEach((a) => {
      const I = info(a);
      out[`${a.courseFolder}/${a.folder}`] = { a, pulled: I.subs.length, graded: I.graded.length, returned: I.returned.length };
    });
    return out;
  }

  function syncChanges(before, after) {
    const what = [["pulled", "נמשכו"], ["graded", "נבדקו"], ["returned", "הוחזרו"]];
    return Object.entries(after).flatMap(([k, n]) => {
      const o = before[k] || { pulled: 0, graded: 0, returned: 0 };
      const parts = what.filter(([f]) => n[f] !== o[f]).map(([f, w]) => `${w} ${n[f]} (קודם ${o[f]})`);
      return parts.length ? [`${n.a.title}, ${n.a.course}: ${parts.join(", ")}`] : [];
    });
  }

  function oneDriveNotes(od) {
    if (!od) return [];
    const out = [];
    if (od.synced === false) out.push({ warn: true, text: "התיקייה במחשב הזה היא עותק מקומי ולא תיקייה של OneDrive: מה שאחרים בצוות עושים לא מגיע אליה לבד." });
    if (od.signin) out.push({ warn: true, text: "OneDrive לא מצליח להתחבר לאוניברסיטה (צריך אימות דו-שלבי), ולכן לא מביא את מה שהשתנה בענן. מפעילים את הקיצור \"חיבור OneDrive BGU\" בשולחן העבודה, מתחברים ומאשרים בטלפון, ולוחצים שוב על סנכרון." });
    if (od.connected === false && !od.signin && !od.started) out.push({ warn: true, text: "OneDrive לא מחובר לתיקייה המשותפת במחשב הזה: מה שהצוות עושה לא מגיע לכאן, ומה שנעשה כאן לא עולה, אז המספרים במסך עלולים להיות ישנים. לא מתחילים בדיקה ולא מעלים למודל עד שהחיבור חוזר. אם פתוחה במסך הודעה של OneDrive, סוגרים אותה; אם זה לא עוזר, מפעילים מחדש את OneDrive." });
    if (od.started) out.push({ warn: true, text: "OneDrive לא רץ במחשב, אז הפעלתי אותו. עד שיביא את מה שהשתנה בענן יכולות לעבור כמה דקות: כדאי ללחוץ שוב על סנכרון בעוד דקה." });
    else if (od.running === false) out.push({ warn: true, text: "OneDrive לא רץ במחשב ולא הצלחתי להפעיל אותו. מפעילים אותו מתפריט התחל ולוחצים שוב על סנכרון." });
    if (od.pending) out.push({ warn: true, text: `${plural(od.pending, "קובץ אחד מהמחשב הזה עוד לא עלה", "קבצים מהמחשב הזה עוד לא עלו")} ל-OneDrive (למשל ${od.pendingFiles?.[0] || ""}). שאר הצוות יראה אותם כשיעלו, בדרך כלל תוך דקה.` });
    if (!out.length && od.synced) out.push({ warn: false, text: "האפליקציה של OneDrive רצה ומחוברת, וכל הקבצים של המחשב הזה כבר בענן." });
    return out;
  }

  let syncPopTimer = null;
  function showSyncPop(title, lines, notes, warn) {
    const pop = $("#sync-pop");
    pop.className = `sync-pop${warn ? " warn" : ""}`;
    pop.innerHTML = `<button class="btn ghost small sync-x" aria-label="סגור">✕</button>
      <h3>${warn ? ICON.warn : ICON.check}<span>${esc(title)}</span></h3>
      ${lines.length ? `<ul>${lines.slice(0, 8).map((l) => `<li>${esc(l)}</li>`).join("")}</ul>` : ""}
      ${lines.length > 8 ? `<p class="sync-more">ועוד ${lines.length - 8}</p>` : ""}
      ${notes.map((n) => `<p class="sync-od${n.warn ? " warn" : ""}">${esc(n.text)}</p>`).join("")}`;
    pop.hidden = false;
    $(".sync-x", pop).addEventListener("click", () => { pop.hidden = true; });
    clearTimeout(syncPopTimer);
    if (!warn) syncPopTimer = setTimeout(() => { pop.hidden = true; }, 15000);
  }

  // הכפתור מופיע אצל כולם באתר הציבורי, גם בלי מערכת במחשב (לפני 2026-11-03 הוא הוסתר שם, ולכן רק מי שהמערכת רצה
  // אצלו ראה אותו). בלי מערכת הוא מביא מיד את לוח המספרים שהמחשב המפרסם קרא מתיקיית OneDrive (syncPublic)
  const publicSync = () => !ON_LOCAL_HOST && !!PUBLIC_STATUS_URL;

  function renderSyncBtn() {
    $("#add-btn").hidden = !LOCAL.on || (AUTH.on() && !ACCESS.admin());   // פותח תיקיות בתיקייה המשותפת: רק כשיש מערכת במחשב, ועם הרשאות: רק לאדמין (כמו "קורס חדש")
    const b = $("#sync-btn");
    b.hidden = !LOCAL.on && !publicSync();
    b.disabled = LOCAL.syncing;
    b.classList.toggle("busy", LOCAL.syncing);
    $("span", b).textContent = LOCAL.syncing ? "מסנכרן…" : "סנכרון";
    b.title = (LOCAL.syncedAt ? `סונכרן לאחרונה ב-${LOCAL.syncedAt.slice(11, 16)}. ` : "")
      + (LOCAL.on ? "קורא מחדש את תיקיית OneDrive ומעדכן את כל המספרים במסך" : "מביא את המספרים האחרונים שנקראו מתיקיית OneDrive");
  }

  // המספרים של הלוח הציבורי, באותה צורה כמו stageCounts, כדי ש-syncChanges יאמר מה השתנה
  function publicCounts(d) {
    const out = {};
    (d?.courses || []).forEach((c) => (c.assignments || []).filter((a) => !a.empty).forEach((a) => {
      out[`${c.name}/${a.title}`] = { a: { title: a.title, course: c.name }, pulled: a.pulled, graded: a.graded, returned: a.returned };
    }));
    return out;
  }

  const localNow = () => { const t = new Date(); return new Date(t - t.getTimezoneOffset() * 60000).toISOString().slice(0, 19); };

  // אין מערכת במחשב הזה: אין ממה לקרוא את OneDrive כאן, אז מביאים את מה שהמחשב המפרסם קרא ממנו. הוא בודק את התיקייה
  // כל 2 דקות ומפרסם כל שינוי (PUBLISH_CHECK_S ב-dashboard/public_status.py)
  async function syncPublic() {
    LOCAL.syncing = true;
    renderSyncBtn();
    const had = !!PUB.data, before = publicCounts(PUB.data);
    try {
      const d = await fetchPublic(true);
      PUB.data = d;
      PUB.error = "";
      PUB.loading = false;
      LOCAL.syncedAt = localNow();
      if (!LOCAL.on && !cur()) render();
      const lines = had ? syncChanges(before, publicCounts(d)) : [];
      const stale = (Date.now() - Date.parse(d.publishedAt)) / 3600000 > PUBLIC_STALE_H;
      const from = d.publishedBy ? `המחשב של ${d.publishedBy}` : "המחשב שמפרסם את המספרים";
      const notes = [
        stale ? { warn: true, text: `${from} לא פרסם מספרים מאז ${when(d.publishedAt)}. הוא כנראה כבוי, אז ייתכן שהמספרים ישנים.` }
          : { warn: false, text: `המספרים כאן מגיעים מ${from}: הוא בודק את תיקיית OneDrive כל 2 דקות ומפרסם כל שינוי. הפרסום האחרון: ${when(d.publishedAt)}.` },
        { warn: false, text: "כדי לסנכרן ישירות מ-OneDrive במחשב שלך, ולמשוך, לבדוק ולהחזיר ממנו, מחברים אותו פעם אחת (ההוראות בדף, מתחת ללוח)." },
      ];
      const title = lines.length ? `${plural(lines.length, "מטלה אחת התעדכנה", "מטלות התעדכנו")} מתיקיית OneDrive`
        : "הכול מעודכן: אלה המספרים האחרונים מתיקיית OneDrive";
      showSyncPop(title, lines, notes, stale);
    } catch (e) {
      showSyncPop("הסנכרון לא הצליח", [], [{ warn: true, text: `לא הצלחתי להביא את המספרים (${e.message}). בודקים את החיבור לאינטרנט ולוחצים שוב.` }], true);
    } finally {
      LOCAL.syncing = false;
      renderSyncBtn();
    }
  }

  // מערכת מלפני הכפתור (2026-11-03) עונה 404 על api/refresh. היא גם מלפני העדכון העצמי, אז היא לא תתעדכן בלי לעלות מחדש
  const OLD_SYSTEM = "המערכת שרצה במחשב הזה ישנה: היא מלפני כפתור הסנכרון, והיא לא מתעדכנת לבד. היא מתעדכנת מ-GitHub כשהיא עולה, "
    + "אז מפעילים מחדש את המחשב (או סוגרים את " + START_FILE + " ומפעילים אותו שוב). מאז היא מתעדכנת לבד, והכפתור יעבוד.";

  async function syncNow() {
    if (LOCAL.syncing) return;
    if (!LOCAL.on) { if (publicSync()) await syncPublic(); return; }
    LOCAL.syncing = true;
    renderSyncBtn();
    const hadRoot = !!LOCAL.health?.root, before = stageCounts();
    try {
      const rep = await api("api/refresh", { method: "POST", body: "{}" });
      await loadLocal(rep.state);
      lastSig = rep.sig;
      LOCAL.syncedAt = rep.at;
      refreshDrawer();
      renderStatus();
      const lines = hadRoot ? syncChanges(before, stageCounts()) : [];
      const notes = oneDriveNotes(rep.onedrive);
      const title = !hadRoot ? "המערכת מחוברת לתיקיית OneDrive"
        : rep.onedrive?.connected === false ? "OneDrive לא מחובר לתיקייה המשותפת במחשב הזה"
        : lines.length ? `${plural(lines.length, "מטלה אחת התעדכנה", "מטלות התעדכנו")} מתיקיית OneDrive`
        : "הכול מעודכן: המספרים במסך זהים לתיקיית OneDrive";
      showSyncPop(title, lines, notes, notes.some((n) => n.warn));
    } catch (e) {
      const old = e.status === 404;
      showSyncPop(old ? "המערכת במחשב הזה ישנה" : "הסנכרון לא הצליח", [], [{ warn: true, text: old ? OLD_SYSTEM : e.message }], true);
    } finally {
      LOCAL.syncing = false;
      renderSyncBtn();
    }
  }
  $("#sync-btn").addEventListener("click", syncNow);
  // "Claude" בתפריט: כשהוא מנותק או עומד להתנתק, לחיצה פותחת את דף האישור של Claude. מחובר: עובר להגדרות, כמו תמיד
  $("#conn-claude").addEventListener("click", async (e) => {
    const need = () => !LOCAL.health?.claude || !!LOCAL.health?.claudeEnds;
    if (!LOCAL.on || LOCAL.health?.checking || !need()) return;
    e.preventDefault();
    try {
      const r = await api("api/claude/login", { method: "POST", body: JSON.stringify({ restart: true }) });
      if (!r.started && !r.running) {  // למשל: Claude Code לא מותקן, וההתקנה היא בהגדרות
        toast(r.message, ICON.warn);
        if (!LOCAL.health?.claude) location.hash = "#/settings";
        return;
      }
      toast("נפתח דף של Claude בדפדפן. נכנסים עם החשבון שיש בו מנוי ולוחצים Authorize");
      for (let i = 0; i < 100 && need(); i += 1) {  // עד 5 דקות, עד שהאדם אישר
        await sleep(3000);
        const h = await api("api/health").catch(() => null);
        if (h) { LOCAL.health = { ...LOCAL.health, ...h }; renderStatus(); }
      }
      if (!need()) { toast("Claude מחובר"); render(); }
    } catch (err) {
      toast(err.message, ICON.warn);
    }
  });
  document.addEventListener("click", (e) => {
    const pop = $("#sync-pop");
    if (!pop.hidden && !e.target.closest?.("#sync-pop, #sync-btn")) pop.hidden = true;
  });

  function openFolder(which) {
    const A = cur();
    if (!LOCAL.on || !A) return;
    api("api/open", { method: "POST", body: JSON.stringify({ course: A.courseFolder, assignment: A.folder, which }) })
      .then(() => toast(which === "inbox" ? "תיקיית ההורדות נפתחה בסייר הקבצים" : which === "upload" ? "תיקיית ההעלאה נפתחה בסייר הקבצים" : "תיקיית המטלה נפתחה בסייר הקבצים", ICON.folder))
      .catch((e) => toast(e.message, ICON.warn));
  }

  function renderStatus() {
    const live = LOCAL.on && !!LOCAL.health?.root;
    const cut = live && LOCAL.oneDrive === false;   // התיקייה במחשב, אבל OneDrive לא מחובר אליה (onedrive_check.connected)
    const badge = $("#mode-badge");
    badge.textContent = cut ? "OneDrive מנותק" : live ? "מחובר ל-OneDrive" : LOCAL.on ? "OneDrive לא נמצא" : LOCAL.probing ? "מתחבר…" : "המערכת לא מחוברת";
    badge.className = `demo-badge ${live && !cut ? "ok" : ""}`;
    badge.title = cut ? "OneDrive לא מחובר לתיקייה המשותפת במחשב הזה: המספרים במסך עלולים להיות ישנים" : live ? LOCAL.health.root : "הנתונים מגיעים מהמערכת שרצה במחשב (" + START_FILE + ")";
    const set = (id, ok, text) => {
      const el = $(id);
      el.classList.toggle("ok", ok);
      $(".dot", el).className = `dot ${ok ? "ok" : "warn"}`;
      $("em", el).textContent = text;
    };
    set("#conn-moodle", !!LOCAL.health?.moodle, LOCAL.health?.moodle ? "מחובר" : LOCAL.on ? "צריך להתחבר" : "לא מחובר");
    const ends = LOCAL.on && LOCAL.health?.claude ? LOCAL.health.claudeEnds : null;  // ההתחברות נגמרת בקרוב (30 יום אחרי שנעשתה)
    set("#conn-claude", !!LOCAL.health?.claude && !ends,
      ends ? `לחדש עד ${ends.slice(8, 10)}.${ends.slice(5, 7)}` : LOCAL.health?.claude ? "מחובר" : LOCAL.on ? "לחיצה מחברת" : "לא מחובר");
    set("#conn-drive", live && !cut, live && !cut ? "מחובר" : "לא מחובר");
    renderSyncBtn();
    $("#proto-note").textContent = live
      ? (LOCAL.health?.claude ? "כל המספרים במסך נקראים מתיקיית OneDrive של הקורס." : "כל המספרים במסך נקראים מתיקיית OneDrive של הקורס. הבדיקה עם Claude עוד לא מחוברת (מחברים את Claude Code במחשב, או ANTHROPIC_API_KEY ב-.env).")
      : "האתר מציג רק נתונים אמיתיים, מהמערכת שרצה במחשב (" + START_FILE + "). כרגע היא לא מחוברת.";
  }

  // מתחברים למערכת. באתר הציבורי מנסים שוב כל כמה שניות, עד שמפעילים את start.bat
  async function connect(manual = false) {
    if (LOCAL.probing || LOCAL.on) return;
    LOCAL.probing = true;
    LOCAL.access = await localAccess();
    renderStatus();
    if (manual || !booted) render();  // "מחכה לאישור בכרום" בזמן שכרום שואל
    const ok = await detectLocal(ON_LOCAL_HOST ? 20000 : 60000);  // במחשב עצמו המערכת עונה, גם אם לאט: מחכים, לא "לא מחובר"
    LOCAL.probing = false;
    LOCAL.access = await localAccess();
    if (ok) {
      LOCAL.on = true;
      // כשבמערכת יש רשימת הרשאות: קודם מתחברים (מסך הכניסה של auth.js), ורק אז נטען משהו, גם לא העותק השמור
      LOCAL.user = LOCAL.health.access ? await AUTH.ensure(BASE) : null;
      ACCESS.nav();  // הלשוניות של מי שמחובר, עוד לפני שהנתונים נטענו
      // מה שהיה בפעם הקודמת מוצג מיד, ואז מהשרת מגיע רק מה שהשתנה מאז
      const snap = LOCAL.health.root ? await snapGet(snapKey()) : null;
      if (snap?.assignments?.length) { state.loading = false; booted = true; await loadLocal(snap); }
      if (LOCAL.health.root) await loadLocal();
      if (!ON_LOCAL_HOST) toast("האתר מחובר למערכת שבמחשב");
    }
    // ניסיון שנכשל ברקע לא מצייר את המסך מחדש
    if (ok || manual || !booted) { renderPickers(); render(); } else renderStatus();
  }

  let booted = false;
  (async () => {
    state.loading = ON_LOCAL_HOST;  // באתר הציבורי מראים מיד איך מתחברים, בלי לחכות
    render();
    if (!ON_LOCAL_HOST) {  // לוח המספרים הציבורי, למי שאין במחשב שלו מערכת. נטען במקביל לניסיון החיבור
      loadPublic();
      setInterval(loadPublic, 60000);
    }
    await connect();
    state.loading = false;
    booted = true;
    renderPickers();
    render();
    if (!ON_LOCAL_HOST) setInterval(() => { if (!LOCAL.on) connect(); }, 5000);
    setInterval(pollChanges, CHANGES_POLL_MS);
    document.addEventListener("visibilitychange", pollChanges);
  })();
})();
