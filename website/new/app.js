// The new interface of בודק חכם: the prototype's screens (branch prototype-all-tas, website/prototype/proto.js), filled
// with what the system on this computer reads from the shared folder. Same shape as website/app.js: functions that
// return HTML, one state object S, one delegated listener per event. model.js (NM) holds the logic, api.js (NA) the
// talk to the server. So far: the shell, my name, my courses, a course's assignments and an assignment's dashboard, the
// review (all works of an assignment and one work with its pages and notes), and the stages the current site runs:
// the pull, the rubric page (what the grading reads), the grading and the return, the same way it does them
// (website/app.js: the same calls, bodies and checks).
// What is written: my name (POST api/me), a note's text and points and a note of my own (POST api/review, as "ערוך ציון"
// in website/app.js: every save is an approval), a first grade for a work with no points yet (POST api/review, as the
// manual review of website/app.js), "עברתי" (POST api/new/reviewed), claims (POST api/claims), the lecturer's official
// key (POST api/official-key), a grading run (POST api/grade), a pull by a pasted script (POST api/pull), an upload by a
// pasted script, only after a person's yes on the prepared batch (POST api/upload/prepare, then api/upload/start), and
// the course settings with their free text, after "שמור" (POST api/new/course-settings: my own file in the course
// folder, the newest wins). The grading instructions and the model are kept in this browser, in the same localStorage
// keys as the current site's. Building a rubric stays in the current site (the design's part 6, a plan of its own).
(() => {
  const NM = window.NM, NA = window.NA;
  // Who is signed in (website/auth.js), on a system with a permissions list; null without one (website/access.js me).
  // mayNot(thing): "" or the one line that says why that action is not theirs (NM.denied). Only so that nobody clicks
  // what the server will refuse: the server is the gate (dashboard/permissions.py), and its refusal still shows
  const person = () => { const a = window.BodekAuth; return a && a.on && a.on() ? a.me() : null; };
  const mayNot = (thing) => NM.denied(person(), thing);
  const $ = (sel, root = document) => root.querySelector(sel);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const plural = (n, one, many) => (n === 1 ? one : `${n} ${many}`);
  // a text with commands and keys in it (the server's NO_KEY): escaped, each command or key kept left to right
  const ltrHTML = (text) => NM.ltrParts(text).map((p) => (p.ltr ? `<bdi dir="ltr">${esc(p.t)}</bdi>` : esc(p.t))).join("");

  const SETUP = "https://bodek-hacham.vercel.app/";
  // grading/grade.py RUBRIC_RULE, as the current site says it (website/app.js RUBRIC_RULE)
  const RUBRIC_RULE = "הניקוד ניתן אך ורק לפי המחוון של המטלה: לכל שאלה הניקוד שלה במחוון, ולא יותר. המערכת לא מחלקת ניקוד בעצמה, ובלי מחוון אין ציונים.";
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
    users: '<svg viewBox="0 0 24 24"><circle cx="9" cy="8" r="3.2"/><path d="M3.5 19c.6-3.2 2.8-5 5.5-5s4.9 1.8 5.5 5"/><path d="M15.5 5.2a3 3 0 010 5.6M17.5 14.4c1.6.7 2.7 2.3 3 4.6"/></svg>',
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
    stop: '<svg viewBox="0 0 24 24"><rect x="6.5" y="6.5" width="11" height="11" rx="2"/></svg>',
    redo: '<svg viewBox="0 0 24 24"><path d="M4 12a8 8 0 1 0 2.3-5.6M4 4v4h4"/></svg>',
    pen: '<svg viewBox="0 0 24 24"><path d="M4 20l4-1 11-11-3-3L5 16z"/></svg>',
  };
  // the course settings page: the two lines it says on both tabs and under "לפי החלק שהוגש" (the plan's Task 10, verbatim)
  const CS_SCOPE = "ההגדרות חלות על כל עבודה שנבדקת מעכשיו בקורס הזה. עבודות שכבר נבדקו לא משתנות עד שבודקים אותן שוב. הציון במודל לפי ההגדרה נכנס בהעלאה הבאה.";
  const CS_SHARE = "עבודות שנבדקו לפני השינוי לא עולות למודל עד שבודקים אותן שוב או עורכים אותן.";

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
    "courses-edit": ["עריכת קורסים", [
      "<b>פותח בדרייב</b> קורס בשנים ובסמסטרים שסימנת, ומגדיל את מספר המטלות של קורס שכבר קיים. הכפתור רק לאדמין, כמו בשרת.",
      "<b>שום דבר לא נמחק ולא משתנה שם</b>: קורס נשאר עם אותו שם באנגלית ובעברית בכל השנים, ומספר המטלות רק גדל. המטלות החדשות ממשיכות את המספור מהגבוהה ביותר.",
      "התיקיות מופיעות בתיקייה המשותפת לכולם. שנה שעוד לא קיימת נפתחת עם שלושת הסמסטרים."]],
    courses: ["הקורסים שלי", [
      "<b>כל כרטיס</b> הוא תיקיית קורס בתיקייה המשותפת, בשנה ובסמסטר שנבחרו למעלה. לחיצה פותחת את ההגשות שלו.",
      "<b>השנה והסמסטר</b>: כמו באתר הנוכחי. הדף נפתח במטלה של המשיכה האחרונה. מעבר לשנה או לסמסטר אחרים נשאר באותו קורס ובאותה הגשה אם הם קיימים גם שם, ואם לא, הבוררים כותבים \"יש לבחור…\" ולא בוחרים במקומך. אותו קורס בסמסטר אחר הוא תיקייה נפרדת, עם ההגשות וההגדרות שלו.",
      `השורה "עכשיו" מראה את ההגשה הראשונה שנמשכה ועוד לא הסתיימה, ומה מחכה בה. בלי הגשה כזו: האחרונה.`,
      "הפס הירוק: כמה מההגשות שנמשכו הסתיימו. הגשה הסתיימה כשכל השלבים שלה הסתיימו: יש לה מחוון, כל העבודות שבתיקייה נבדקו, אף עבודה לא מחכה לאדם, וכל מה שנבדק הוחזר למודל. עבודות שנמשכו אחרי זה פותחות אותה שוב.",
      "המספרים באים מהתיקייה המשותפת דרך המערכת במחשב הזה, ומתעדכנים לבד כמה שניות אחרי שמשהו בתיקייה משתנה, גם כשמישהו אחר בצוות עובד."]],
    course: ["ההגשות של הקורס", [
      `שורה לכל הגשה שיש לה תיקייה בקורס, בסמסטר הזה. הגשה שנפתחה מראש (בכפתור "עריכת קורסים") ועוד אין לה מזהה מודל: "עוד לא נמשכה".`,
      "<b>נמשכו</b>: עבודות בתיקייה. <b>נבדקו</b>: יש להן ציון. <b>מחכות לאדם</b>: הבדיקה ביקשה שאדם יסתכל (סעיף שלא נקרא גם בהגדלה, קובץ שלא נבדק, בדיקה שנכשלה), ואף אחד עוד לא שמר אותן. <b>אושרו</b>: אדם אישר או ערך את הציון. <b>הוחזרו</b>: ה-PDF המסומן עלה למודל כמו שהוא עכשיו.",
      "<b>לחיצה על שורה</b> פותחת את לוח הבקרה של ההגשה.",
      `<b>"הגדרות הקורס"</b> חלות על כל ההגשות בטבלה.`]],
    pipeline: ["לוח הבקרה של ההגשה", [
      "ארבעה שלבים לפי הסדר: <b>משיכה ← מחוון ← בדיקה ← סקירה והעלאה למודל</b>.",
      "שלב מקבל ✓ כשהוא גמור: יש עבודות בתיקייה; יש מחוון (או המכוון של המרצה); כל מה שנמשך נבדק; כל מה שנבדק הוחזר ואף עבודה לא מחכה לאדם.",
      "כל ריבוע הוא עבודה. הממוצע והחציון לפי הציון של המחוון, לא לפי מה שיעלה למודל.",
      "הכפתור בתחתית כל שלב פותח את העמוד שלו. המשיכה, המחוון (המכוון של המרצה וההנחיות לבדיקה), הבדיקה וההחזרה עובדות כאן כמו באתר הנוכחי, ומחוון חדש בונים מכאן."]],
    pull: ["משיכת הגשות", [
      `<b>"משוך הגשות"</b> → בוחרים כמה (או הכול), והמערכת במחשב הזה נותנת סקריפט. לחיצה אחת מעתיקה אותו ופותחת את עמוד ההגשות של המטלה במודל, ושם מדביקים אותו ב-Console (F12). כמו "משוך" באתר הנוכחי.`,
      "הסקריפט רק מוריד, בחיבור שלך למודל, בחלקים לתיקיית ההורדות. הוא לא משנה ציון, הגשה או הגדרה, ו-Claude לא פותח את מודל.",
      "המערכת סופרת את החלקים כשהם מגיעים, בודקת שכל ZIP שלם, מחלצת (רק במחשב הזה) וממספרת: כל סטודנט שומר על המספר שלו, ובתיקייה המשותפת אין שמות.",
      `משיכה חוזרת מורידה רק מי שההגשה שלו השתנתה מאז המשיכה הקודמת. <b>"משוך הכול מחדש"</b> מוריד את כולם.`,
      `כל משיכה נרשמת ב-Pull log.csv של המטלה (מתי, מי וכמה), וכך כל הצוות רואה אותה כאן. מי שמשך ראשון נרשם כאחראי/ת על המשיכה, והמחשב שלו/ה מושך בלילה. <b>"העבר אליי"</b> לוקח את האחריות, ו<b>"שחרר"</b> מחזיר אותה לאף אחד.`]],
    grade: ["בדיקה וציון", [
      `<b>"בדוק עבודות"</b> → שואל כמה לבדוק עכשיו, משלים מהעבודות הפנויות (באקראי), והמערכת מסמנת אותן עליך כשהבדיקה מתחילה. עבודה שמישהו אחר לקח בינתיים נשארת שלו. אם הבדיקה לא מתחילה (אין Claude, אין מחוון), שום דבר לא מסומן.`,
      "הבדיקה רצה במחשב הזה, דרך Claude שמחובר בו (Claude Code או מפתח API), עם מה ששמור בדפדפן הזה (בעמוד המחוון כאן, או באתר הנוכחי: אותו מקום): המודל, כמה במקביל, הפתרון הרשמי וההנחיות לבדיקה.",
      `כל עבודה מקבלת ציון, הערה במקום של כל טעות ומשוב קצר, ונשמרת מיד: ה-PDF המסומן ב-"2 - Graded with comments" והציון ב-Grades by &lt;השם שלך&gt;.csv.`,
      `<b>"עצור"</b> → העבודות שכבר נשלחו ל-Claude מסתיימות ונשמרות. השאר נשארות "ממתינות לבדיקה", ועדיין עליך.`,
      "בלי מחוון (או המכוון של המרצה) אין ציונים, ולכן אין בדיקה."]],
    gradeTeam: ["חלוקת העבודה בצוות", [
      `<b>"סמן אותן עליי"</b> → לוקח עבודות פנויות (באקראי) ורושם אותן עליך, בקובץ משלך בתיקייה המשותפת (Who grades what/&lt;השם שלך&gt;.json).`,
      "שני אנשים שלקחו אותה עבודה לפני שהסנכרון הגיע: מי שלקח קודם מקבל אותה, בכל המחשבים.",
      `<b>"שחרר"</b> → העבודות שלך שעוד לא נבדקו חוזרות לפנויות.`,
      `מה שאחרים לקחו מגיע לכאן דרך OneDrive תוך כמה שניות עד דקה, ו"בדוק" אף פעם לא בודק עבודה של מישהו אחר.`]],
    gradeBasis: ["לפי מה הבדיקה הולכת", [
      "<b>המחוון</b> של ההגשה, ו<b>המכוון של המרצה</b> כשהוא הועלה: הוא גובר על כל מחוון אחר.",
      "<b>הגדרות הקורס</b>: רמת הבדיקה, ממה מתעלמים, הכללים שהצוות קבע והגדרות במילים שלך. הבדיקה קוראת אותן פעם אחת, כשריצת בדיקה מתחילה, ושולחת אותן עם כל עבודה בריצה. ריצה שכבר התחילה ממשיכה עם מה שהיה כשהתחילה, ושינוי חל מהריצה הבאה.",
      `<b>ההנחיות והמודל</b>: מה ששמור בדפדפן הזה, בעמוד המחוון כאן או באתר הנוכחי ("הנחיות לבדיקה"): אותו מקום, ושניהם קוראים אותו. אם לא נשמר כלום, ברירת המחדל.`]],
    rubric: ["מחוון והנחיות לבדיקה", [
      "<b>המחוון</b> נקרא מהקובץ Assignment details.json שבתיקיית המטלה, כמו בבדיקה עצמה. כאן רק רואים אותו.",
      `<b>המכוון של המרצה</b>: "שמור" כותב אותו לתיקיית המטלה (Official key), וכל הצוות רואה אותו. מאותו רגע כל לחיצה על "בדוק" שולחת אותו ל-Claude עם כל עבודה, והוא גובר על המחוון ועל הפתרון. "הוצא את המכוון מהבדיקה" מעביר אותו ל-Earlier official keys: שום קובץ לא נמחק.`,
      `<b>ההנחיות לבדיקה, המודל וכמה במקביל</b> נשמרים בדפדפן הזה בלבד, באותו מקום שהאתר הנוכחי שומר אותם: מה שנכתב כאן נשלח גם מ"בדוק" באתר הנוכחי, ולהפך. הם נשלחים עם כל לחיצה על "בדוק".`,
      "<b>מחוון חדש</b> בונים כאן, בחלון הראשון של העמוד: מהעבודות שנמשכו, או מקובץ של מחוון קיים. עד האישור הוא טיוטה, והבדיקה לא קוראת אותו."]],
    upload: ["העלאה למודל", [
      `<b>"הכנת הקבצים"</b> → המערכת בונה במחשב הזה קובצי ZIP של כל ה-PDF המסומנים שחדשים או השתנו מאז ההעלאה האחרונה שלהם, ומראה בדיוק מה יעלה: המטלה, כמה קובצי ZIP וכמה סטודנטים. עוד לא עולה כלום.`,
      `<b>"כן, להעלות"</b> → מקבלים סקריפט. כפתור אחד מעתיק אותו ופותח את עמוד ההגשות במודל, ושם מדביקים אותו ב-Console (F12). הוא מעלה רק את ה-ZIP-ים שאישרת, למטלה הזו בלבד, בחיבור שלך, כמו באתר הנוכחי. Claude לא פותח את מודל.`,
      `<b>"בדיקה יבשה"</b> → הסקריפט בודק את הטופס של מודל ומצרף את הקובץ הראשון, בלי לייבא. בפעם הראשונה כדאי להתחיל בה. <b>"בדיקה מול מודל"</b> (בחלון הזה, בלי להעלות כלום) מדביקים סקריפט שרק קורא ממודל מה יש אצל כל סטודנט ומשווה למה שנשלח.`,
      "<b>הציונים</b> עולים אחרי הקבצים, באותה הדבקה ובאותו \"כן\": הסקריפט מביא את גיליון הציונים של מודל, המערכת ממלאת אותו לפי מספר המשתתף, והוא מאושר במודל רק כשמספר הציונים בדף האישור תואם.",
      `העלאה של חלק מהעבודות ("רק מה שעברתי", "רק מה שסימנתי") מחכה להחלטה על מודל, ועוד לא נתמכת.`]],
    csScope: ["הגדרות הקורס", [
      "<b>מה נשמר כאן:</b> רמת הבדיקה, ממה להתעלם, הציון במודל, הכללים לקורס והמלל החופשי (בלשונית \"במילים שלי\"). הכול חל על כל ההגשות של הקורס בסמסטר הזה. אותו קורס בסמסטר אחר שומר הגדרות משלו.",
      `<b>"שמור"</b> כותב קובץ משלך בתיקיית הקורס של הסמסטר בתיקייה המשותפת (&lt;שנה&gt;/&lt;סמסטר&gt;/&lt;קורס&gt;/Course settings/&lt;השם שלך&gt;.json). כל אחד בצוות כותב רק לקובץ שלו, וההגדרות שנשמרו אחרונות (לפי השעה) הן שבתוקף, בכל המחשבים.`,
      "<b>הבדיקה</b> קוראת את הרמה, ממה להתעלם, הכללים והמלל החופשי פעם אחת, כשהיא מתחילה, ושולחת אותם ל-Claude יחד עם המחוון בכל עבודה. בדיקה שכבר התחילה, במחשב הזה או אצל מישהו אחר בצוות, ממשיכה עד הסוף עם ההגדרות שהיו כשהתחילה, וההגדרות החדשות חלות מהבדיקה הבאה. עבודה שכבר נבדקה לא משתנה עד שבודקים אותה שוב.",
      "<b>הציון במודל</b> נקבע לפי ההגדרה כשמכינים את ההעלאה הבאה. הגשה שיש לה מדיניות ציון משלה (כמו הגשה 0 באלגברה לינארית) נשארת איתה.",
      "קורס שאף אחד לא שמר לו הגדרות נבדק ועולה למודל בדיוק כמו היום. סקיל בדיקה של מחוון (grade-&lt;קורס&gt;-&lt;מספר&gt;) שנבנה לפני השינוי בודק לפי ההגדרות שהיו כשנבנה, עד שבונים אותו מחדש.",
      "לפני כל שמירה הדף בודק אם מישהו שמר מאז שהדף נפתח, מבין השמירות שכבר הגיעו למחשב הזה. אם כן, שום דבר לא נשמר עד שבוחרים: לשמור את שלך מעל, או לטעון את מה שנשמר. שמירה של מישהו אחר שעוד לא הגיעה לכאן דרך OneDrive לא נראית בבדיקה הזו, ובכל מקרה השמירה האחרונה (לפי השעה) היא שבתוקף."]],
    csLevel: ["רמת הבדיקה", [
      `<b>רגילה</b>: כל טעות מורידה את מה שכתוב בעמודת "רגיל" של המחוון. כך נבדק היום.`,
      `<b>מקלה</b>: כל ניכוי של "רגיל" פחות נקודה, ולא פחות מ-0. טעות שהניכוי שלה יורד ל-0 עדיין מסומנת במקומה עם הערה.`,
      `<b>מחמירה</b>: עמודת "מחמיר" של המחוון, כלומר "רגיל" ועוד נקודה, ולא יותר מהניקוד של הסעיף.`,
      "כשהרמה סותרת את המחוון בכמה מורידים, הרמה קובעת."]],
    csIgnore: ["ממה להתעלם", [
      "<b>טעות חישוב</b> (טעות חשבון באמצע דרך נכונה, למשל 3·4=13): מסומנת במקומה עם הערה ולא מורידה נקודות, והבדיקה ממשיכה לפי מה שהסטודנט קיבל.",
      "<b>טעות בהעתקת השאלה</b>: בודקים לפי הנתון שהסטודנט העתיק. ההעתקה מסומנת עם הערה ולא מורידה נקודות.",
      "כבוי: הטעויות האלה מורידות נקודות לפי המחוון, כמו היום."]],
    csMoodle: ["הציון שמתפרסם במודל", [
      "<b>הציון של הבדיקה</b>: מה שהעבודה קיבלה לפי המחוון. כך היום.",
      "<b>ציון קבוע</b>: כל עבודה שהציון שלה מעל 0 מקבלת במודל את המספר שבחרתם, ועבודה עם 0 מקבלת 0.",
      `<b>לפי החלק שהוגש</b>: לכל שאלה חלק שווה מהציון, לפי החלק מהסעיפים שלה שהוגש. עבודה מוקלדת, או זהה לעבודה אחרת, מקבלת 0. הציון הזה נקבע בזמן הבדיקה, ולכן ${CS_SHARE}`,
      `<b>טבלת המרה</b>: כל שורה היא "מציון X ומעלה" והציון שעולה למודל. ציון בבדיקה מקבל את השורה הגבוהה ביותר שהוא מגיע אליה, וציון מתחת לשורה הראשונה עולה כמו שהוא.`,
      `<b>רק הערות, בלי ציון</b>: הסטודנטים מקבלים את העבודה המסומנת עם ההערות, בלי ציון ובלי נקודות (בעמוד הראשון ועל העבודה עצמה), ושום ציון לא עולה למודל, גם של עבודות שכבר נבדקו. הצוות עדיין רואה את הציונים באתר ובסטטיסטיקה. עבודה שכבר נבדקה שומרת את דף הסיכום שלה, עם הציון, עד שבודקים אותה שוב.`,
      "ציון קבוע וטבלת המרה חלים על כל עבודה שנבדקה, גם לפני השמירה, מההעלאה הבאה. ציון גבוה מהציון המרבי של ההגשה (בדרך כלל 100) לא עולה למודל.",
      "בקובצי הציונים נשאר הציון של המחוון, וכך גם ב-PDF שהסטודנט מקבל (חוץ מ\"רק הערות, בלי ציון\"). הגשה עם מדיניות ציון משלה לא משתנה."]],
    csLearned: ["כללים לקורס", [
      `כל כלל נשלח לבודק כמו שנכתב, תחת "כללים שהצוות קבע לקורס", בכל בדיקה שמתחילה בקורס אחרי השמירה.`,
      `<b>"הוספת הגדרה"</b> מוסיפה כלל לטופס, עם השם שלך והשעה. הוא בתוקף רק אחרי "שמור", וכך גם עריכה ומחיקה.`,
      "עד 200 כללים, כל אחד עד 500 תווים."]],
    csProposals: ["הצעות לכללים", [
      `כשהצוות מכריע בדילמה "לכל הקורס", או מתקן שוב ושוב את הניקוד של אותה שאלה באותו כיוון (3 עבודות או יותר באותה מטלה), זה מופיע כאן כהצעה לכלל. ההצעה היא רק הצעה: שום דבר לא משתנה בבדיקה עד שמנהל הקורס מאשר.`,
      `<b>"להוסיף לכללים"</b> (מנהל הקורס) מוסיפה את הנוסח שבתיבה, שאפשר לערוך, ל"כללים לקורס", והוא בתוקף מהבדיקה הבאה. <b>"לא עכשיו"</b> מסירה את ההצעה לכולם. מי שאינו מנהל הקורס רואה "מחכה למנהל הקורס".`,
      `ההצעות כוללות שמות מטלות, שאלות, ספירות וסיבות בלי שמות ומספרים של סטודנטים. הכלל שנוסף משנה את הגדרות הקורס, ולכן סקילים שכבר פורסמו צריכים בנייה מחדש.`]],
    csFree: ["במילים שלי", [
      `הטקסט נשלח לבודק בדיוק כמו שנכתב, כולו, תחת "מה שהצוות כתב על הקורס במילים שלו", בכל הגשה של הקורס, בכל בדיקה שמתחילה אחרי השמירה. אין כאן תרגום לכללים.`,
      `<b>"הטקסט, שורה אחרי שורה"</b> רק עוזר לקרוא: הוא מפרק את הטקסט לשורות כדי שיהיה קל לבדוק כל אחת. הבודק מקבל את הטקסט כולו, ושורה שאומרת "בהגשה 3" חלה לפי הניסוח שלה: הבודק יודע איזו הגשה הוא בודק.`,
      `שורה שנגמרת ב-? או שכתוב בה "לא בטוח" נשמעת כמו שאלה. הבודק מקבל אותה כמו שהיא, ולכן כדאי לכתוב מה עושים.`,
      `נשמר עם שאר ההגדרות ב"שמור". עד 5000 תווים.`]],
    understand: ["Claude, מה הבנת?", [
      "הכפתור שולח את הטקסט שבתיבה, גם אם עוד לא נשמר, ל-Claude Code של המחשב הזה, במנוי של מי שלוחץ. Claude רואה רק את הטקסט ואת ההגדרות שבדף \"ההגדרות\" עם הערכים שלהן: לא עבודות, לא ציונים, לא שמות ולא שום קובץ.",
      `על כל שורה הוא אומר מה היא: <b>כלל לבדיקה</b> (הוראה לבודק שאין לה מקום בדף ההגדרות, והיא נשארת בטקסט), <b>הגדרה</b> (אחת ההגדרות שבדף, למשל "מה הסטודנטים מקבלים → רק הערות, בלי ציון") או <b>לא ברור</b> (שאלה, או שורה שאפשר להבין ביותר מדרך אחת, עם משפט שאומר מה לא ברור).`,
      `Claude לא משנה כלום בעצמו, ושום דבר לא נשמר מהשאלה. "להחיל" מסמן הגדרה בטופס, והיא בתוקף רק אחרי "שמור". ניקוד ומחוון לא משתנים מכאן אף פעם.`,
      "הבודק מקבל את הטקסט כולו בכל מקרה, כמו שנשמר: השאלה ל-Claude רק עוזרת לוודא שהוא ברור."]],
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
      `<b>"העלאה למודל"</b> → חלון שמראה מה עולה, ומכין את הקבצים. שום דבר לא עולה לפני "כן, להעלות" בחלון הזה.`,
      `אחרי ה"כן" מדביקים סקריפט בעמוד ההגשות של מודל, כמו באתר הנוכחי, והוא מעלה את ה-PDF המסומנים בחיבור שלך.`]],
    wkNotes: ["ההערות על העבודה", [
      "<b>+ ליד הערה</b> → עורכים את הטקסט ואת הנקודות שירדו בגללה, או מוחקים אותה (הנקודות חוזרות לסעיף).",
      `<b>"הערה משלי"</b> → לוחצים על המקום בדף, כותבים, ובוחרים סעיף ונקודות (0 = הערה בלי הורדה).`,
      "כשההורדות של ההערות בסעיף מצטברות ליותר מהנקודות שלו, הסעיף נשאר על 0, עד שהן שוב פחות מהנקודות שלו.",
      `<b>"שמור"</b> שומר מיד במערכת, כמו "ערוך ציון" באתר הנוכחי: הציון, ההערות וה-PDF המסומן שהסטודנט יקבל מתעדכנים, והציון נרשם כמאושר בשמך (Grades by &lt;שם&gt;.csv).`,
      "אם העבודה השתנתה מאז שהתחלת לשנות אותה (נבדקה מחדש, או נשמרה במחשב אחר), שום דבר לא נשמר: הדף אומר את זה וטוען את העבודה כמו שהיא עכשיו.",
      `<b>"נשמר חלקית"</b>: חלק מהמקומות נכתבו (למשל ההערות) ואחרים לא. הדף אומר אם הציון עצמו כבר נשמר (בקובץ הציונים, שממנו הוא עולה למודל). <b>"שמור שוב"</b> שולח שוב את אותו ניקוד ומשלים, בלי להוסיף הערה פעמיים.`,
      `<b>ציון ראשון</b>: עבודה שעוד אין לה ניקוד לכל סעיף (הבדיקה שלה נכשלה או לא הסתיימה) מקבלת כאן ציון מאדם, כמו בבדיקה הידנית באתר הנוכחי: ניקוד לכל סעיף, הערה לכל סעיף ומשוב. אחרי השמירה אפשר לערוך בה הערות כמו בכל עבודה.`]],
    ready: ["המחשב הזה מוכן לבדיקה", [
      "הבדיקה רצה דרך <b>Claude Code במחשב הזה</b>, עם החשבון שלך: כל אחד בצוות מתקין אותו ומתחבר פעם אחת, והבדיקות שלו נספרות במנוי שלו.",
      "<b>התקנה</b>: ההתקנה הרשמית של Anthropic, כדקה, ורק אחרי שאישרת. <b>התחברות</b>: נפתח דף בדפדפן, מתחברים בו לחשבון Claude שלך, וזה מתעדכן כאן לבד.",
      "לבדיקה לא צריך את מודל ולא את Chrome: הם נחוצים רק למשיכה ולהעלאה."]],
    copying: ["העתקות", [
      "הבדיקה משווה את ההגשות זו לזו: אותו קובץ, אותו מסמך מקור, אותו עמוד סרוק, או עמודים מוקלדים עם אותו טקסט נדיר.",
      "היא רצה במחשב הזה, <b>בלי Claude ובלי טוקנים</b>, ומתחילה רק כשלוחצים על הכפתור.",
      "התוצאה היא מספרי עבודות בלבד, וזוג הוא <b>חשד</b>: אדם צריך לפתוח את שתי העבודות ולהחליט."]],
    sync: ["סנכרון", [
      "הכפתור <b>קורא מחדש את כל התיקייה המשותפת</b> מהדיסק של המחשב הזה ומעדכן את כל המספרים במסך. הממשק גם מתעדכן לבד כשהתיקייה משתנה.",
      "הוא אומר מה השתנה בכל הגשה מאז הפעם הקודמת: כמה נמשכו, נבדקו והוחזרו.",
      "ובודק את <b>OneDrive עצמו</b> במחשב הזה: שהוא רץ, מחובר לאוניברסיטה, ושכל הקבצים של המחשב הזה כבר עלו לענן. הוא לא משנה קבצים."]],
    integrity: ["שלמות הנתונים", [
      "הבדיקה עוברת על קבצי ההגשה, הציונים וההערות של ההגשה ומחפשת מה שהתקלקל: נעילות תקועות, עותקים מתנגשים של OneDrive, שורות כפולות או קבצים לא תקינים. היא מציגה מספרים והודעות בלבד.",
      "<b>התיקון</b> הוא של האדמין. הוא קודם אומר מה בדיוק ישתנה, ורק אחרי \"לתקן\" משנה. הוא מתקן רק מה שבטוח (נעילה תקועה, עותק מתנגש שמתמזג), ושאר הבעיות נשארות לאדם.",
      "אחרי התיקון הבדיקה רצה שוב וההודעה נעלמת אם הכול תקין."]],
    folder: ["פתיחת התיקייה", [
      "הכפתורים פותחים בסייר הקבצים של המחשב הזה את תיקיית ההגשה, את תיקיית ההורדות (לשם מודל מוריד את ה-ZIP) או את תיקיית ההעלאה למודל.",
      "הם פותחים רק תיקייה ולא משנים בה כלום. מי שאין לו הרשאה לבדוק רואה אותם כבויים."]],
    activity: ["יומן פעילות", [
      "כאן כל מה שקרה בהגשה הזו בתיקייה המשותפת: משיכות, עדכוני ציונים, עריכות של ציון והעלאות למודל, מהחדש לישן.",
      "היומן נקרא מהתיקייה: הוא לא משנה כלום, ואין בו שמות של סטודנטים, רק מספרי עבודות.",
      "מוצגות 10 השורות האחרונות. \"הכול\" פותח את כולן."]],
    stats: ["סטטיסטיקה", [
      "מספרים בלבד על ההגשה הזו: כמה נבדקו, הממוצע, ההתפלגות, ההצלחה בכל שאלה והטעויות הנפוצות. בלי שום פרט מזהה של סטודנט.",
      "המספרים מחושבים מחדש אחרי כל בדיקה ואישור, ונקראים ממסד הנתונים בתיקייה המשותפת. המסך לא משנה כלום.",
      "<b>הפקת דוח לסגל</b> פותחת את חלון הדוח: קובץ PDF למרצים, שנבנה במחשב הזה ולא נשלח לאף אחד."]],
    reference: ["נוסח השאלות והפתרונות", [
      "<b>הבדיקה הידנית</b> מציגה ליד כל עבודה את נוסח השאלה, את התשובה הסופית ואת הפתרון של כל סעיף: כאן אפשר לתקן אותם. הדוח לסגל ממשיך להציג את נוסח המרצה.",
      "העריכה היא <b>של הצוות</b>: היא נשמרת בתיקייה המשותפת וכולם רואים אותה, עם שם מי שערך ומתי. נוסח המרצה עצמו לא משתנה.",
      `<b>"חזרה לנוסח המרצה"</b> מבטלת עריכה אחת, וגם שמירה של טקסט ריק עושה את זה.`]],
    details: ["פרטי המטלה", [
      "<b>הבדיקה קוראת מכאן</b> את הסעיפים, כללי ההגשה, הציון המרבי והניקוד לכל סעיף: הם נשמרים בקובץ Assignment details.json של המטלה, ובלי שינוי שום עבודה לא נבדקת מחדש.",
      "אחרי שנבדקו עבודות הסעיפים נעולים. ניקוד או ציון מרבי משתנים רק באישור שמציין כמה עבודות כבר נבדקו.",
      "<b>הפתרון הרשמי</b> נחתך לעמודים שבוחרים ונשלח ל-Claude עם כל עבודה. דף התרגיל נשמר בתיקיית פדגוגי, ו-Claude לא קורא אותו בבדיקה.",
      "קובץ שמוחלף לא נמחק: הוא עובר ל-Earlier material."]],
    rubricStart: ["מתחילים מחוון", [
      "מכינים מחוון מהחומרים ומ-Y עבודות של סטודנטים. Claude רץ במחשב הזה, מהמנוי שלך, והמחוון נכנס לבדיקה רק אחרי אישור.",
      "כאן רואים מה כבר יש: דף תרגיל, פתרון רשמי, ניקוד מאושר לכל סעיף ועבודות שנמשכו. מה שחסר מקושר למקום שבו משלימים אותו.",
      "<b>מי שלוחץ משלם:</b> הבנייה רצה במחשב שלך ולוקחת טוקנים מהמנוי של Claude שלך. העלות כתובה לפני הכפתור, ומתחילים רק אחרי כן.",
      "עד הלחיצה שום דבר לא נכתב."]],
    rubricImporting: ["מייבאים מחוון קיים", [
      "קובץ של מחוון שכבר קיים (PDF, תמונה, Word, Markdown או טקסט) מתומלל <b>מילה במילה</b> בריצה אחת של Claude, במחשב הזה, מהמנוי שלך.",
      "אחר כך Python בודק את הטקסט (סתירות, סעיפים בלי שורות) ומתאים את הניקוד של כל שאלה לניקוד שבפרטי המטלה. מה שלא ברור מסומן [?] ועולה כדילמה.",
      "הקובץ המקורי נשמר בטיוטה ונמסר איתה, ושום דבר לא נכנס לבדיקה לפני אישור.",
      "אם הריצה נכשלה אפשר להעלות שוב: טיוטה קיימת עוברת הצידה ולא נמחקת."]],
    rubricBuilding: ["בונים מחוון", [
      "הבנייה רצה עכשיו <b>במחשב הזה</b>, מהמנוי שלך: Claude קורא את הפתרון ואת העבודות שנבחרו וכותב טיוטה.",
      "הטיוטה נשמרת בתיקייה המשותפת בנפרד מהמחוון שהבדיקה קוראת. שום דבר לא נכנס לבדיקה לפני אישור.",
      "אפשר לצאת מהעמוד ולחזור. \"עצירה\" נעצרת אחרי התפקיד שרץ עכשיו, ומה שהסתיים נשמר.",
      "אם המחשב הופעל מחדש או שהמכסה נגמרה, הדף אומר זאת ומציע להמשיך מאיפה שנעצר."]],
    rubricElsewhere: ["מחשב אחר בונה", [
      "בתיקייה המשותפת יש נעילה טרייה של <b>מחשב אחר</b>: הוא בונה מחוון למטלה הזאת עכשיו.",
      "ריצה אחת בכל פעם, בכל המחשבים, כדי ששני בודקים לא יכתבו על אותם קבצים. כאן אין מה להתחיל.",
      "נעילה ישנה מ-24 שעות נחשבת תקועה ונעלמת מעצמה."]],
    rubricDilemmas: ["דילמות", [
      "הוועדה לא תמיד מחליטה לבד: דילמה היא שאלה על המחוון שאדם צריך להכריע בה (למשל על חלוקת נקודות).",
      "שלב רשות: אפשר לדלג, והוועדה תחליט לפי הכללים שלה.",
      "הכרעה על סעיף נכנסת לטיוטה כהערה באותו סעיף (וה-PDF נבנה מחדש); הכרעה על כל המטלה נכנסת כשורה ב\"הערות לבדיקה\" של הטיוטה, שהבדיקה קוראת אחרי האישור.",
      "\"נוגע לכל הקורס\" נשמרת כהצעה בלבד: שום דבר בטיוטה לא משתנה, ומנהל הקורס מחליט אם זה כלל. הכרעה שנכנסה לטיוטה נערכת בטבלה, לא כאן."]],
    rubricSamples: ["5 עבודות לדוגמה", [
      "שלב רשות: 5 עבודות שהבנייה לא קראה נבדקות לפי <b>הטיוטה</b>, בדיוק כמו שהבדיקה תבדוק אחרי האישור (אותו מחוון, אותו ניקוד, אותם כללים), כדי לראות איך המחוון מתנהג לפני שמאשרים.",
      "הבדיקה רצה ב-Claude של המחשב הזה ועולה ממנוי של מי שלוחץ (המחיר לעבודה כתוב ליד הכפתור, ונשאלים לפני). שום ציון לא נשמר, שום דבר לא נכתב לתיקיית המטלה ושום דבר לא עולה למודל: התוצאות נשמרות רק במחשב הזה, לפי מספר העבודה (ושורת שימוש של טוקנים ועלות נרשמת, כמו בכל ריצה של Claude).",
      "לוחצים על עבודה כדי לראות אותה עם הסימונים, לקריאה בלבד. משהו לא נכון? כותבים מתחת לסעיף ב\"מה לא נכון כאן?\", וזה נכנס להערות על המחוון שבשלב האישור.",
      "ריצה חדשה מחליפה את הקודמת. עבודה של הצוות על עבודות אחרות בזמן הריצה לא מפריעה; אם השתנו קבצי הבדיקה של עבודה שנבדקת, התוצאות נשמרות והמסך אומר את זה. אפשר לדלג ולעבור ישר לאישור."]],
    rubricApprove: ["אישור המחוון", [
      "אישור <b>מוסר</b> את הטיוטה לתיקיית פדגוגי: Rubric.md שהבדיקה קוראת, Rubric.pdf לאנשים והקבצים שבתיקיית העבודה. אפשרי רק כש-ה-PDF נבנה מהטבלה כמו שהיא.",
      "בטבלה אפשר לערוך את השלבים והניקוד שלהם ואת ההורדות; \"שמירה\" בונה את ה-PDF מחדש. שינוי ניקוד אחרי שנבדקו עבודות דורש אישור עם מספר העבודות, ומסירה חדשה מבטלת אישור קודם.",
      "<b>הערות על המחוון</b> מגיעות מהבדיקה (עריכת ציון שמסומנת \"זו הערה למחוון\"), מעבודות לדוגמה או מהתיבה מתחת לטבלה. \"לכנס את הוועדה\" שולח את ההערות שסימנתם לוועדה של Claude (כ-10–30K טוקנים מהמנוי שלכם, אחרי אישור), עם העמודים של העבודות שההערות מדברות עליהן.",
      "התיקונים של הוועדה לא נכנסים לבד: מסמנים ולוחצים \"החלת התיקונים שסומנו\". תיקון יכול לשנות כמה שורת הורדה מורידה (כתוב מכמה לכמה). הניקוד של סעיף או של שאלה משתנה רק בטבלה."]],
    rubricApproved: ["מחוון מאושר", [
      "המחוון נמסר ואושר: הבדיקה הולכת לפיו (Rubric.md), והצוות קורא אותו ב-Rubric.pdf.",
      "הערה על המחוון, גם אחרי האישור, פותחת סבב חדש מהמחוון הנוכחי ולא בונה מאפס.",
      "עבודות שכבר נבדקו לא משתנות מעצמן: עבודה לא מאושרת שנבדקה במחוון קודם מוצעת לבדיקה חוזרת, ורק אחרי \"כן\" שאומר כמה עבודות וכמה זה עולה.",
      "<b>כיול</b>: אחרי 50 עבודות שנבדקו במחוון הנוכחי (או כולן) הוועדה קוראת את דוחות הבדיקה שלהן ומציעה שורות חדשות וניסוחים (כ-15–25K טוקנים מהמנוי שלכם, אחרי אישור). ההצעות מגיעות למסך הדילמות ונכנסות לטיוטה רק ב\"כן\"; הניקוד לא משתנה."]],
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
    // the year and semester (#201): see NM.settle / goToPeriod. picking: after a move to a period without what was open,
    // nothing is chosen until the person picks; memory: the course name and assignment number to come back to
    year: null, semester: null, picking: false, memory: null,
    work: null, reviewed: null, settings: null,  // the review (S.work: one work, S.reviewed: "עברתי"); course settings next
    rv: {}, pages: {}, logs: {}, logsOf: {}, fb: {}, histOpen: false,  // per assignment / work: the table's filters, pages, history, feedback
    retry: {},  // per work: a save that was written only partly (409), {body, before, why, updated}, to save again
    hd: {},  // per work: what was handed in, changed on a graded work and not saved yet (NM.reviewHanded)
    first: {},  // per work ("<assignment id>:<work id>"): the first-grade form of a work with no points yet (NM.firstDraft), and firstBusy
    firstBusy: null,
    key: {},  // per assignment: the official key not saved yet (NM.keyDraft, and file: the File chosen); keyBusy while it saves
    keyBusy: null,
    newApi: null, oldSaid: false,  // the system here has /api/new/ (and so knows `deduct` and notes of my own): true / false / not known yet
    logicAll: false, logicOpen: {},
    add: null,  // the course window of "עריכת קורסים": {opts: GET api/course/options, form: NM.editInit, loading, busy, error, summary}
    editMode: false,  // "הקורסים שלי" in edit mode: a "+ הוספת קורס" card and a pen on every card
    naming: false, nameDraft: "", nameBusy: false, nameError: "", nameErrorNet: false,
    health: null, healthErr: null,  // GET api/health, once: does the system here pull and upload by a pasted script
    cset: {},  // course folder → its settings (GET api/new/course-settings): null while it loads, {data} or {error}
    // the settings page, per course folder: {loading} | {loadError} | {base: what was read or saved, draft: the form
    // (NM.csDraft), busy, error: a refusal, notice, conflict: what someone saved since base, adding/newText: a rule
    // being written, editI/editText: a rule being changed}; csTry: the grade typed into the Moodle preview
    csEdit: {}, csTry: 73,
    lrn: {},    // course folder → the learned-rule proposals of GET api/new/rubric/learned: {loading, hidden, proposals, texts: {id: the wording being edited}, busy: the id, error}
    csOwn: {},  // course folder → the assignments that keep their own Moodle policy (ownPolicy of GET course-settings)
    // "Claude, מה הבנת?", per course folder: {busy, error, rows (NM.understandRows), asked: the text Claude read}; undReady:
    // per course folder, this computer's Claude Code (GET api/ready of one of its assignments): {loading, data, error}
    und: {}, undReady: {},
    // the grading page: the pick ("כמה לבדוק") open on an assignment, how many, the run of this computer (GET api/grade)
    ready: { aid: null, data: null, error: null, ask: false, msg: "", busy: false, since: 0, timer: null, gaveUp: false },
    det: { aid: null, view: null, mat: null, draft: null, error: "", matError: "", loading: false, busy: false, matBusy: "", prompt: null, ack: null, sumTick: false, raw: {}, sheet: { no: "", topic: "" }, pages: "" },  // #details: the view of GET api/new/details and api/new/material, the draft, the 409 being asked (prompt)
    copy: { job: null, busy: false, follow: false },  // the copying check: the job of this computer (GET api/copying)
    // "סנכרון": busy while POST api/refresh runs, box = what it said {lines, warn} (dismissible). The integrity check
    // (GET api/integrity, one report per assignment, loaded after the state and never blocking it) and the admin's fix:
    // integ.fix = {aid, stage: "asking" | "plan" | "busy", plan: [what would change], shownAt, error}
    sync: { busy: false, box: null },
    stats: null, statsSig: "", statsErr: null,  // the statistics database (GET api/stats): the list of entries, once read
    rb: { imp: null, aid: null, data: null, error: "", loading: false, timer: null, texBusy: false, tb: null, busy: "", y: null, stopAsked: false },  // the rubric engine's state of the assignment (GET api/new/rubric): re-read every few seconds while a job runs
    dl: { aid: null, data: null, error: "", loading: false, cards: {}, editing: null, mine: null },  // the dilemmas of the draft (GET api/new/rubric/dilemmas): the answer typed in each card, the decision being edited, my own dilemma's form
    sm: { aid: null, data: null, error: "", loading: false, open: null, text: {}, run: false },  // the sample works of the draft (GET api/new/rubric/samples): the work open read only, the remark typed under each question, a run seen running
    rm: { aid: null, text: "", q: "", letter: "", off: {}, ticks: {} },  // remarks on the rubric: the box being typed, the open remarks unticked for the round (by id), the patches ticked per round
    folds: {},  // any other folded part, by its data-fold: did the person open it
    rbReport: {},  // assignment id -> did the person open or fold the build's summary (else the page decides)
    ref: { open: false, aid: null, data: null, error: "", edit: {}, busy: "" },  // the wording panel of the rubric page (GET api/reference): the draft of each field being edited, by "label|field"
    actAll: false,  // the activity log of the home page: the last 10 entries, or all
    integrity: [], integritySig: "[]", integ: { fix: null },
    stale: null,  // the unapproved works graded with an older rubric (GET api/new/rubric/stale): {aid, sig, data, error, loading, confirm, unknown}
    rq: null,  // the manual queue of the assignment on the review page: {aid, sig, queue, error, confirm} (GET api/new/regrade)
    grade: { pick: null, count: 100, teamCount: 20, busy: false, aid: null, claimBusy: false, job: null, follow: false, stopping: false, error: null },
    // the pull page: the pick open on an assignment, how many (0: all), the Moodle link typed for an empty slot, the
    // script waiting for its button, the pull running (GET api/pull) and its last report
    pull: { pick: null, taking: false, limit: 0, draft: {}, busy: false, script: null, run: null, report: null, resuming: false },
    // the return: the window open on an assignment, the scope, the batch prepared and waiting for a yes, the upload of
    // this computer (GET api/upload), its script to paste, and how the last one ended
    up: { open: false, aid: null, scope: "all", busy: false, batch: null, grades: null, job: null, script: null, follow: false, stopping: false, ended: null, taking: false },
  };
  let lastSig = null, lastVersion = null, touchedAt = 0;

  const courses = () => (S.state ? NM.coursesOf(S.state) : []);
  // a course is chosen in the period shown (NM.settle keeps one chosen whenever there are courses and nobody is picking)
  const course = (id = S.courseId) => courses().find((c) => c.id === id) || null;
  const SEL_KEYS = ["courseId", "assignmentId", "year", "semester", "picking", "memory"];
  const sel = () => Object.fromEntries(SEL_KEYS.map((k) => [k, S[k]]));
  const setSel = (x) => { SEL_KEYS.forEach((k) => { S[k] = x[k] === undefined ? null : x[k]; }); S.picking = !!S.picking; };
  const period = () => NM.viewPeriod(S.state, sel());
  const periodText = () => NM.periodTitle(period());
  const courseAsgs = (cid = S.courseId) => (course(cid) || { assignments: [] }).assignments;
  const asg = (id) => (S.state ? S.state.assignments.find((a) => a.id === id) : null);
  const pulledOf = NM.pulledOf;  // has works in its folder
  // the assignment a course is "at" (NM.currentOf: the first pulled one not finished yet, else the last pulled, else the first slot)
  const currentOf = (cid) => NM.currentOf(courseAsgs(cid));
  const cur = () => asg(S.assignmentId) || (S.picking ? null : currentOf(S.courseId));
  const shortTitle = (A) => String(A.title || "").split(" - ")[0];
  const when = (iso) => {
    const m = String(iso || "").match(/^(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2}))?/);
    if (!m) return "—";
    return `${Number(m[3])}/${Number(m[2])}${m[1] !== String(new Date().getFullYear()) ? `/${m[1]}` : ""}${m[4] ? ` ${m[4]}:${m[5]}` : ""}`;
  };
  const isOpen = (A) => !!A.due && new Date(A.due) > new Date();
  const initials = (name) => String(name || "").split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join("");

  // the first load opens on the assignment of the last pull; later loads keep what is chosen (NM.settle)
  function pickDefaults() { setSel(NM.settle(S.state || {}, sel())); }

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
    if ((A.noRubric || NM.pointsOnly(A)) && !c.graded) return `${at}נמשכו <b>${c.pulled}</b> · מחכה למחוון`;
    if (c.graded < c.pulled) return `${at}נבדקו <b>${c.graded}</b> מתוך ${c.pulled}`;
    if (c.review) return `${at}<b>${c.review}</b> מחכות לאדם · הוחזרו ${c.returned} מתוך ${c.graded}`;
    return `${at}הוחזרו <b>${c.returned}</b> מתוך ${c.graded}`;
  }
  function coursesView() {
    const greeting = NM.hello(person(), S.me && S.me.name);  // signed in: "שלום, <first name>" from the permissions list
    const where = periodText();
    return `<div class="page-head"><div>${greeting ? `<p class="hello">${esc(greeting)}</p>` : ""}<h1>הקורסים שלי</h1><p>אלה הקורסים שלך${where ? ` ב${esc(where)}` : ""}: בוחרים קורס, ומשם הגשה. שנה וסמסטר אחרים בבוררים למעלה.</p></div>
        <span style="margin-inline-start:auto;display:flex;gap:8px;align-items:center;flex-wrap:wrap">${lgBtn("courses")}${S.editMode ? lgBtn("courses-edit") : ""}
          <button type="button" class="btn ${S.editMode ? "secondary" : "primary"}" data-act="courses-edit" aria-pressed="${S.editMode}" title="פותח קורסים בשנים ובסמסטרים, ומגדיל את מספר המטלות">${ICON.pen}${S.editMode ? "סיום עריכה" : "עריכת קורסים"}</button></span></div>${lgBox("courses", true)}${S.editMode && !S.add ? lgBox("courses-edit", true) : ""}
      ${courseCards()}`;
  }
  // the cards of the courses in the year and semester shown
  function courseCards() {
    const list = NM.coursesIn(S.state || {}, period());
    const addCard = S.editMode ? `<button type="button" class="ccard ccard-add" data-act="course-edit-open">${ICON.plus}<b>הוספת קורס</b><span class="meta">בשנים ובסמסטרים שתבחרו</span></button>` : "";
    if (!courses().length && !S.editMode) return panel("אין קורסים", `<div class="empty"><strong>אין קורסים בתיקייה המשותפת</strong>קורס נפתח בכפתור ״עריכת קורסים״ למעלה, בתוך שנה וסמסטר.</div>`);
    if (!list.length && S.editMode) return `<div class="course-cards">${addCard}</div>`;
    if (!list.length) return panel("אין קורסים", `<div class="empty"><strong>${esc(NM.chooseLine(S.state, sel())[0])}</strong>${esc(NM.chooseLine(S.state, sel())[1])}</div>`);
    return `<div class="course-cards">${addCard}${list.map((c) => {
        const real = pulledOf(c.assignments), A = currentOf(c.id), done = real.filter(NM.finished).length;
        const works = real.reduce((n, a) => n + NM.countsOf(a).pulled, 0);
        const pen = S.editMode ? `<button type="button" class="btn secondary small ccard-pen" data-act="course-edit-open" data-edit-course="${esc(NM.courseName(c.folder))}" aria-label="עריכה: ${esc(c.name)}">${ICON.pen}עריכה</button>` : "";
        const card = `<a class="ccard" href="#course" data-course="${c.id}">
            <div><h2>${esc(c.name)}</h2><span class="meta">${real.length ? `${plural(real.length, "הגשה אחת", "הגשות")} בתיקייה · ${plural(works, "עבודה אחת", "עבודות")}` : "עוד אין הגשות בתיקייה"}</span></div>
            <div class="now">${ICON.clock}<span>${nowLine(A)}</span></div>
            <div class="bar" title="${done} מתוך ${real.length} הגשות הסתיימו"><i style="width:${real.length ? (100 * done) / real.length : 0}%"></i></div>
            <footer><span>${real.length ? `${done} מתוך ${real.length} הגשות הסתיימו` : "עוד לא נמשכה אף הגשה"}</span><span class="link">לקורס ←</span></footer>
          </a>`;
        return S.editMode ? `<div class="ccard-box">${card}${pen}</div>` : card;
      }).join("")}</div>`;
  }
  // a page that needs a course or an assignment while none is chosen (after a move to a year or semester without
  // them): what to pick, then the period's courses or the course's assignments to pick from
  function chooseView() {
    const [head, line] = NM.chooseLine(S.state || {}, sel()), c = course();
    return `<div class="page-head"><div><h1>${esc(head)}</h1><p>${esc(line)}</p></div></div>
      ${c ? courseTable(c, courseAsgs()) : courseCards()}`;
  }

  // ---------- ההגשות של קורס ----------
  function courseView() {
    const c = course(), list = courseAsgs();
    if (!c) return chooseView();
    return `<div class="page-head"><div><h1>${esc(c.name)}</h1><p>${esc(periodText())}. ההגשות של הקורס בסמסטר הזה, כמו שהן בתיקייה המשותפת. הגדרות הקורס חלות על כולן.</p></div>
        <a class="btn secondary" href="#course-settings" style="margin-inline-start:auto">${ICON.sliders}הגדרות הקורס</a></div>
      ${courseTable(c, list)}`;
  }
  function courseTable(c, list) {
    const rbTag = (A) => (A.empty ? `<span class="tag">—</span>` : A.noRubric ? `<span class="tag warn">אין</span>` : NM.pointsOnly(A) ? `<span class="tag warn" title="${esc(NM.POINTS_ONLY)}">ניקוד בלבד</span>` : `<span class="tag ok">יש</span>`);
    const num = (A, n) => (A.empty ? `<span class="muted">—</span>` : n);
    if (!list.length) return panel("ההגשות", `<div class="empty"><strong>ב${esc(c.name)} עוד אין מטלות בסמסטר הזה</strong>מטלות לקורס נפתחות ב״הקורסים שלי״, בכפתור ״עריכת קורסים״.</div>`);
    return `${panel("ההגשות", `<div class="table-wrap"><table><thead><tr><th>הגשה</th><th>נמשכו</th><th>מחוון</th><th>נבדקו</th><th>מחכות לאדם</th><th>אושרו</th><th>הוחזרו</th><th></th></tr></thead><tbody>
        ${list.map((A) => {
          const n = NM.countsOf(A);
          return `<tr class="clickable ${A.empty ? "slot-empty" : ""}" data-asg="${A.id}">
          <td><b>${esc(A.title)}</b>${A.empty ? ` <span class="tag">עוד לא נמשכה</span>` : isOpen(A) ? ` <span class="tag ok">פתוחה</span>` : ""}${NM.integrityOf(S.integrity, A).problems.length ? `<span class="warn-mark" title="${esc(NM.integrityOf(S.integrity, A).text)}: פרטים בלוח של ההגשה" aria-label="${esc(NM.integrityOf(S.integrity, A).text)}">⚠</span>` : ""}</td>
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
    if (!A || !c) return chooseView();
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
        : `<div class="stage-count num">${rubric.length}<small>${rubric.length ? `סעיפים · ${total} נקודות` : "המכוון של המרצה"}</small></div>${NM.pointsOnly(A) ? `<p class="stage-note">${esc(NM.POINTS_ONLY)}</p>` : ""}`,
      grade: `<div class="stage-count num">${n.graded}<small>מתוך ${n.pulled} נבדקו</small></div><div class="dots">${dots(n.pulled, n.graded)}</div>`,
      review: `<div class="stage-count num">${n.returned}<small>מתוך ${n.graded} הוחזרו</small></div><div class="dots">${dots(n.graded, n.returned)}</div>
        ${n.review && n.graded > n.returned ? `<p class="stage-warn">${ICON.flag}${plural(n.review, "עבודה אחת מחכה", "מחכות")} לאדם</p>` : ""}`,
    };
    const go = { pull: [ICON.pull, "לעמוד המשיכה"], rubric: [ICON.rubric, "לעמוד המחוון"], grade: [ICON.grade, "לעמוד הבדיקה"], review: [ICON.eye, "לסקירה ולהעלאה"] };
    const head = A.empty ? `${esc(c.name)}, ${esc(periodText())}. ההגשה עוד לא נמשכה: אין לה עדיין מזהה מודל.`
      : `${esc(c.name)}, ${esc(periodText())}. מועד הגשה ${esc(when(A.due))}. ${rubric.length ? `${rubric.length} שאלות, ${total} נקודות.` : "עוד אין מחוון."}`;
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
      <p class="hint" style="margin:10px 0 0"><a class="link" href="#details">פרטי המטלה</a>: סעיפים, ניקוד, ציון מרבי, דף התרגיל והפתרון הרשמי.</p>
      ${usageHTML()}
      ${n.graded ? `<div class="row-start" style="margin-top:14px">${reportBtn(A)}<a class="btn ghost" href="#stats">${ICON.chart}סטטיסטיקה</a></div>` : ""}
      ${integrityHTML(A)}
      ${folderHTML(A)}
      ${copyingHTML(A)}
      ${n.graded ? `<a class="stats-mini" href="#review" style="margin-top:18px">
        <span class="sm-icon" aria-hidden="true">${ICON.chart}</span>
        <span class="sm-item"><b class="num">${n.graded}<i>/${n.pulled}</i></b><small>נבדקו</small></span>
        <span class="sm-item"><b class="num">${NM.mean(g) ?? "—"}</b><small>ממוצע</small></span>
        <span class="sm-item"><b class="num">${NM.median(g) ?? "—"}</b><small>חציון</small></span>
        <span class="sm-item"><b class="num">${n.review}</b><small>מחכות לאדם</small></span>
        <span class="sm-item"><b class="num">${n.approved}<i>/${n.graded}</i></b><small>אושרו</small></span>
        <span class="sm-more">לסקירה<span aria-hidden="true">${ICON.chev}</span></span></a>` : ""}
      ${activityHTML(A)}`;
  }

  // the cost of grading so far (state.usage = dashboard/usage.summary): one line, an API equivalent and not a bill
  const usageHTML = () => { const t = NM.usageLine(S.state && S.state.usage); return t ? `<p class="usage-line">${ICON.chart}<span>${esc(t)}</span></p>` : ""; };
  // the activity log of the assignment (its state's `log`), newest first: the last 10, or all with "הכול"
  const ACT_KIND = { pull: "משיכה", grade: "ציון", return: "העלאה", error: "שגיאה" };
  function activityHTML(A) {
    const all = NM.activity(A), shown = S.actAll ? all : all.slice(0, 10);
    const body = shown.length ? `<ul class="act-list">${shown.map((e) => `<li><span class="when num">${esc(when(e.at))}</span><span class="tag ${e.kind === "error" ? "warn" : ""}">${esc(ACT_KIND[e.kind] || e.kind || "")}</span>
          <span class="act-text">${esc(e.text)}</span>${e.actor ? `<span class="act-by">${esc(e.actor)}</span>` : ""}</li>`).join("")}</ul>
        ${all.length > 10 ? `<div class="row-start"><button class="btn secondary small" data-act="activity-all" aria-pressed="${S.actAll}">${S.actAll ? "רק 10 אחרונות" : `הכול (${all.length})`}</button></div>` : ""}`
      : `<p class="hint" style="margin:0">עוד לא קרה כאן כלום.</p>`;
    return `<div style="margin-top:18px">${panel("יומן פעילות", `<div class="panel-body">${body}</div>`, { lg: "activity", meta: all.length ? `${all.length} רשומות` : "", cls: "activity" })}</div>`;
  }

  // ---------- שלמות הנתונים (GET api/integrity) והתיקון של האדמין (POST api/integrity/fix) ----------
  // The banner shows when this assignment's report has problems (NM.integrityOf). "תיקון" asks the server what it would
  // change (dryRun), lists exactly that, and only "לתקן" changes it. The fix is the admin's: the others see it disabled
  function integrityHTML(A) {
    const I = NM.integrityOf(S.integrity, A);
    if (!I.problems.length) return "";
    const F = S.integ.fix && S.integ.fix.aid === A.id ? S.integ.fix : null, no = mayNot("admin");
    const shown = I.problems.slice(0, 12);
    const list = `<ul class="integrity-list">${shown.map((p) => `<li><span class="tag ${p.level === "reject" ? "warn" : ""}">${esc(NM.INTEGRITY_LEVEL[p.level] || p.level)}</span> ${esc(p.message)}</li>`).join("")}
      ${I.problems.length > shown.length ? `<li class="muted">ועוד ${I.problems.length - shown.length}…</li>` : ""}</ul>`;
    const wait = F && (F.stage === "asking" || F.stage === "busy");
    let act;
    if (F && F.stage === "plan") {
      act = F.plan.length
        ? `<div class="banner" role="alert">${ICON.warn}<div><b>אם לוחצים "לתקן", זה בדיוק מה שישתנה, ושום דבר אחר:</b>
            <ul class="integrity-plan">${F.plan.map((t) => `<li>${esc(String(t).replace(/^היה\s+/, "").trim())}</li>`).join("")}</ul></div></div>
          <div class="row-start" style="margin-top:10px"><button class="btn primary" data-act="integrity-fix-yes">${ICON.check}לתקן</button>
            <button class="btn secondary" data-act="integrity-fix-no">ביטול</button></div>`
        : `<p class="lead-line" style="margin:0 0 10px">אין כאן מה שהמערכת יכולה לתקן לבד: הבעיות האלה צריכות אדם.</p>
          <div class="row-start"><button class="btn secondary" data-act="integrity-fix-no">סגור</button></div>`;
    } else {
      act = I.fixable ? `<div class="row-start"><button class="btn secondary" data-act="integrity-fix" ${wait ? "disabled" : ""}>${wait ? ICON.spin : ICON.check}תיקון</button>
          ${no ? `<span class="hint">${esc(no)}</span>` : `<span class="hint">קודם יוצג מה בדיוק ישתנה, ורק אחרי "לתקן" זה ישתנה.</span>`}</div>`
        : `<p class="hint" style="margin:0">אין כאן מה שהמערכת יכולה לתקן לבד: אדם צריך לבדוק.</p>`;
    }
    return `<div style="margin-top:18px">${panel(`${ICON.warn} ${esc(I.text)}`, `<div class="panel-body">
        ${F && F.error ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(F.error)}</div></div>` : ""}${list}${act}</div>`,
      { lg: "integrity", meta: I.checkedAt ? `נבדק ${esc(when(I.checkedAt))}` : "", cls: "integrity" })}</div>`;
  }
  // GET api/integrity after the state, never in its way: a failure leaves what we had, and the page redraws only when the list changed
  function loadIntegrity() {
    return NA.integrity().then((list) => {
      if (!Array.isArray(list)) return;
      const sig = JSON.stringify(list);
      if (sig === S.integritySig) return;
      S.integrity = list; S.integritySig = sig;
      if (route() === "home" || route() === "course") render();
    }, () => {});
  }
  async function integrityFixGo() {
    const A = cur();
    if (!A || (S.integ.fix && S.integ.fix.stage === "busy")) return;
    S.integ.fix = { aid: A.id, stage: "asking" }; render();
    try {
      const out = await NA.integrityFix(A, true);
      S.integ.fix = { aid: A.id, stage: "plan", plan: out.done || [], shownAt: Date.now() };
    } catch (e) {
      S.integ.fix = { aid: A.id, stage: null, error: NA.describeError(e) };
    }
    render();
  }
  async function integrityFixYes() {
    const A = cur(), F = S.integ.fix;
    if (!A || !F || F.aid !== A.id || F.stage !== "plan" || Date.now() - (F.shownAt || 0) < YES_WAIT_MS) return;
    S.integ.fix = { ...F, stage: "busy" }; render();
    try {
      const out = await NA.integrityFix(A, false);
      S.integ.fix = null;
      toast(out.done && out.done.length ? out.done.map((t) => String(t).trim()).join(" · ") : "לא היה מה לתקן", ICON.check);
      await loadIntegrity();
      await loadFresh();
    } catch (e) {
      S.integ.fix = { aid: A.id, stage: null, error: NA.describeError(e) };
    }
    render();
  }

  // ---------- פתיחת התיקייה בסייר הקבצים של המחשב הזה (POST api/open) ----------
  const FOLDER_SAID = { assignment: "נפתחה תיקיית ההגשה", inbox: "נפתחה תיקיית ההורדות", upload: "נפתחה תיקיית ההעלאה למודל" };
  function folderHTML(A) {
    if (A.empty) return "";
    return `<div style="margin-top:18px">${panel("פתיחת התיקייה", `<div class="panel-body"><div class="row-start">
        <button class="btn secondary small" data-act="open-folder-assignment">${ICON.link}תיקיית ההגשה</button>
        <button class="btn secondary small" data-act="open-folder-inbox">${ICON.link}תיקיית ההורדות</button>
        <button class="btn secondary small" data-act="open-folder-upload">${ICON.link}<bdi>3 - Ready to upload to Moodle</bdi></button></div></div>`,
      { lg: "folder", meta: "בסייר הקבצים של המחשב הזה" })}</div>`;
  }
  async function openFolderGo(which) {
    const A = cur();
    if (!A || !FOLDER_SAID[which]) return;
    try { await NA.openFolder(A, which); toast(`${FOLDER_SAID[which]} בסייר הקבצים`); } catch (e) { toast(NA.describeError(e), ICON.warn); }
  }

  // ---------- סנכרון (POST api/refresh): קורא מחדש את התיקייה, ואומר מה השתנה ומה OneDrive אומר ----------
  // an old system answers 404 (website/app.js OLD_SYSTEM): it is told so, in a line
  async function syncGo() {
    if (S.sync.busy) return;
    S.sync.busy = true; render();
    const held = S.state;
    try {
      const rep = await NA.refresh();
      S.state = NA.mergeState(S.state, rep.state);
      if (rep.state && rep.state.me) S.me = rep.state.me;
      dropGone();
      pickDefaults();
      if (rep.sig) lastSig = rep.sig;
      const lines = NM.syncLines(held, S.state, rep), changed = lines.length - 1;
      S.sync.box = { warn: NM.syncWarn(rep), lines,
        title: changed > 0 ? `${plural(changed, "מטלה אחת התעדכנה", "מטלות התעדכנו")} מתיקיית OneDrive` : "הכול מעודכן: המספרים במסך זהים לתיקיית OneDrive" };
      loadIntegrity();
    } catch (e) {
      const old = e.status === 404;
      S.sync.box = { warn: true, title: old ? "המערכת במחשב הזה ישנה" : "הסנכרון לא הצליח",
        lines: [old ? "המערכת שרצה במחשב הזה מלפני כפתור הסנכרון והיא לא מתעדכנת לבד. היא מתעדכנת מ-GitHub כשהיא עולה, אז מפעילים מחדש את המחשב ואז הכפתור יעבוד." : NA.describeError(e)] };
    }
    S.sync.busy = false;
    render();
  }
  function renderSync() {
    const b = $("#sync-btn"), box = $("#sync-box"), x = S.sync.box;
    b.disabled = S.sync.busy;
    b.classList.toggle("busy", S.sync.busy);
    $("span", b).textContent = S.sync.busy ? "מסנכרן…" : "סנכרון";
    box.hidden = !x;
    box.innerHTML = !x ? "" : `<div class="sync-box ${x.warn ? "warn" : ""}" role="status"><div class="sb-head">${x.warn ? ICON.warn : ICON.check}<b>${esc(x.title)}</b>${lgBtn("sync")}
        <button type="button" class="btn ghost small" data-act="sync-close" aria-label="סגור">${ICON.close}</button></div>
      ${lgBox("sync")}<ul>${x.lines.map((l) => `<li>${esc(l)}</li>`).join("")}</ul></div>`;
  }

  // ---------- העתקות: לחצן, אף פעם לא אוטומטי (copying/check.py, GET/POST api/copying) ----------
  // a pair's number is a link to its work when that work can be opened on the review page (graded, or waiting for a person)
  function copyingHTML(A) {
    const C = S.copy, sj = S.state && S.state.copyCheck;
    if (sj && sj.running && !C.follow) { C.job = sj; setTimeout(followCopying, 0); }  // a check already running when the page opened
    const v = NM.copyingView(A, C.job), rep = A.copying, no = mayNot("grade");
    const openIds = new Set(NM.reviewable(A).map((x) => x.id));
    const num = (id) => (openIds.has(id) ? `<a class="link num" href="#review" data-copy-open="${esc(id)}">${esc(id)}</a>` : `<span class="num">${esc(id)}</span>`);
    const elsewhere = C.job && C.job.running && v.state !== "running";
    const busy = v.state === "running" || C.busy || elsewhere;
    const why = elsewhere ? ` title="בדיקת העתקות רצה עכשיו במטלה אחרת. אפשר להמשיך כשהיא תסתיים."` : "";
    const err = C.job && !C.job.running && C.job.error && C.job.course === A.courseFolder && C.job.assignment === A.folder ? C.job.error : "";
    const strong = v.pairs.filter((p) => p.strong).length;
    const pairs = v.pairs.length ? `<ul class="copy-pairs">${v.pairs.map((p) => `<li><span class="tag ${p.strong ? "warn" : ""}">${p.strong ? "חשד חזק" : "חשד חלש"}</span>
        ${num(p.a)} ו-${num(p.b)} <small class="muted">${esc(p.why)}</small></li>`).join("")}</ul>`
      : "";
    const warn = v.warnPolicy ? `<div class="banner warn" role="note">${ICON.warn}<div>במטלה הזו עבודה זהה לאחרת מקבלת 0 במודל, ובדיקת ההעתקות ${rep ? "לא כוללת הגשות שהגיעו מאז" : "לא רצה"}: אף עבודה לא מאופסת בגלל העתקה עד שבודקים.</div></div>` : "";
    const meta = rep && rep.checkedAt ? `נבדק ${esc(when(rep.checkedAt))}${rep.by ? ` על ידי ${esc(rep.by)}` : ""}` : "";
    return `<div style="margin-top:18px">${panel("העתקות", `<div class="panel-body">${warn}
        ${err ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(err)}</div></div>` : ""}
        <p class="lead-line" style="margin:0 0 10px" ${v.state === "running" ? `aria-live="polite"` : ""}>${esc(v.text)}</p>${pairs}
        <div class="row-start"><button class="btn ${v.state === "never" || v.state === "stale" ? "primary" : "secondary"}" data-act="copying-go" ${busy ? "disabled" : ""}${why}>${v.state === "running" ? ICON.spin : ICON.eye}${v.state === "never" ? "בדוק העתקות" : "בדוק העתקות שוב"}</button>
          ${strong ? `<span class="hint">זוג חשוד הוא סיבה לבדוק, לא הוכחה.</span>` : ""}</div></div>`,
      { lg: "copying", meta })}</div>`;
  }
  async function copyingGo() {
    const A = cur(), C = S.copy;
    if (!A || C.busy || (C.job && C.job.running)) return;
    C.busy = true; render();
    try {
      C.job = await NA.copyingStart(A);
      followCopying();
    } catch (e) {
      toast(NA.describeError(e), ICON.warn);
    } finally {
      C.busy = false; render();
    }
  }
  async function followCopying() {
    const C = S.copy;
    if (C.follow) return;
    C.follow = true;
    let job = C.job, failures = 0;
    try {
      while (job && job.running) {
        await sleep(COPY_POLL_MS);
        try { job = await NA.copyingStatus(); failures = 0; } catch (e) { if (++failures >= 3) throw e; continue; }
        C.job = job;
        if (route() === "home") quietRender();
      }
    } catch (e) {
      toast(`אי אפשר לקבל את מצב בדיקת ההעתקות: ${NA.describeError(e)}`, ICON.warn);
      C.job = null; job = null;
    } finally {
      C.follow = false;
    }
    await loadFresh();
    if (job && !job.running) toast(job.error || job.summary || "בדיקת ההעתקות הסתיימה", job.error ? ICON.warn : ICON.check);
  }

  // ---------- שלב 2: המחוון, המכוון של המרצה וההנחיות לבדיקה (website/app.js gradeInstr) ----------
  // what the grading of this assignment reads: the rubric (read only, from Assignment details.json), its PDF, the
  // lecturer's official key (saved here for the whole team), and the instructions and Claude settings kept in this
  // browser in the current site's keys. Building a rubric stays in the current site's way (the design's part 6)
  function rubricView() {
    const A = cur();
    if (!A) return chooseView();
    if (S.rb.aid !== A.id) rbLoad(A);
    const rubric = A.rubric || [], total = rubric.reduce((p, q) => p + (Number(q.points) || 0), 0), k = A.officialKey;
    const only = NM.pointsOnly(A);
    const kind = A.noRubric || only || (!rubric.length && !k) ? "todo" : "done";
    const status = A.noRubric ? "אין מחוון" : only ? `יש ניקוד (${total}), עוד אין מחוון` : rubric.length ? `${ICON.check}${rubric.length} שאלות, ${total} נקודות` : k ? `${ICON.check}הניקוד מהמכוון` : "אין מחוון";
    const desc = `${esc(course() ? course().name : "")} · ${esc(A.title)}. המחוון שלפיו נבדקות כל העבודות של ההגשה, המכוון של המרצה וההנחיות לבדיקה.`;
    return `${heroHTML(2, "מחוון והנחיות לבדיקה", desc, kind, `<span class="stage-status ${kind}">${status}</span>`, "rubric")}
      ${rbReadyHTML(A)}${rbHTML(A)}
      <div class="split wide-first">
        <div class="stack">${rubricPanel(A)}${refPanel(A)}${keyPanel(A)}${instrPanel()}</div>
        <div class="stack">${rubricFileHTML(A)}${claudePanel(A)}</div>
      </div>
      ${kind === "done" ? `<div class="row-end" style="margin-top:16px"><a class="btn primary" href="#grade">${ICON.grade}לשלב הבא: הבדיקה ←</a></div>` : ""}`;
  }
  // ---------- the rubric engine's state: one panel by phase (NM.rubricPhase) ----------
  const RUBRIC_POLL_MS = 3000;
  const rbForget = () => { S.dl.aid = null; S.sm.aid = null; S.rb.aid = null; S.rb.data = null; S.rb.error = ""; S.rb.tb = null; S.rb.busy = ""; S.rb.y = null; S.rb.imp = null; S.rb.stopAsked = false; clearTimeout(S.rb.timer); };  // read again each time the page opens
  async function rbLoad(A) {
    clearTimeout(S.rb.timer);
    if (S.rm.aid !== A.id) S.rm = { aid: A.id, text: "", q: "", letter: "", off: {}, ticks: {} };
    if (S.rb.imp && S.rb.imp.aid !== A.id) S.rb.imp = null;               // a chosen file and an unsaved text belong to the assignment they were made in
    S.rb = { ...S.rb, aid: A.id, data: null, error: "", loading: true };
    if (rmQueue().length) rmFlush(true).then(() => rbRead(A));
    await rbRead(A);
  }
  // reads the state; while a job runs here, or another computer holds the lock, it asks again in a few seconds
  // `draw`: draw the page also when the server's answer is the same as before (the page itself changed: the buttons were off while it worked)
  async function rbRead(A, draw) {
    const before = !draw && S.rb.data && !S.rb.loading ? JSON.stringify([S.rb.data, S.rb.error]) : "";
    try {
      const r = await NA.rubric(A);
      if (S.rb.aid !== A.id) return;
      S.rb.data = r; S.rb.error = "";
    } catch (e) {
      if (S.rb.aid === A.id) S.rb.error = NA.describeError(e);
    } finally {
      if (S.rb.aid === A.id) {
        S.rb.loading = false;
        const ph = S.rb.data ? NM.rubricPhase(S.rb.data) : "";
        if (route() === "rubric" && ph === "approve" && S.rb.data.draft && (!S.rb.tb || S.rb.tb.aid !== A.id)) tbLoad(A);
        if (route() === "rubric" && ph === "dilemmas" && S.dl.aid !== A.id) dlLoad(A);
        const smRun = !!(S.rb.data && S.rb.data.job && S.rb.data.job.running && S.rb.data.job.kind === "samples");
        if (route() === "rubric" && ph === "samples" && (S.sm.aid !== A.id || (S.sm.run && !smRun))) smLoad(A);   // and again when a run ended
        if (S.sm.aid === A.id) S.sm.run = smRun;
        // the page is drawn again only when something changed: a redraw every few seconds loses a click or a marked text
        const same = before && before === JSON.stringify([S.rb.data, S.rb.error]);
        if (route() === "rubric") { if (!same) quietRender(); if (["building", "publishing", "elsewhere", "importing"].includes(ph) || (S.rb.data && (NM.texBusy(S.rb.data.tex) || (S.rb.data.job && S.rb.data.job.running)))) S.rb.timer = setTimeout(() => { const B = cur(); if (route() === "rubric" && B && B.id === A.id) rbRead(A); }, RUBRIC_POLL_MS); }
      }
    }
  }
  // the phase → its title, its "מה קורה כאן" and what it shows
  const RUBRIC_PHASES = {
    start: { title: "מחוון חדש", lg: "rubricStart", body: (r) => rbStartHTML(r) },
    importing: { title: "מייבאים מחוון", lg: "rubricImporting", body: (r) => rbImportingHTML(r) },
    building: { title: "הבנייה רצה", lg: "rubricBuilding", body: (r) => rbBuildingHTML(r) },
    interrupted: { title: "הבנייה נקטעה", lg: "rubricBuilding", body: (r) => rbInterruptedHTML(r) },
    elsewhere: { title: "מחשב אחר בונה", lg: "rubricElsewhere", body: (r) => rbElsewhereHTML(r) },
    dilemmas: { title: "דילמות", lg: "rubricDilemmas", body: (r) => rbDilemmasHTML(r) },
    samples: { title: "5 עבודות לדוגמה", lg: "rubricSamples", body: (r) => rbSamplesHTML(r) },
    approve: { title: "ממתין לאישור", lg: "rubricApprove", body: (r) => rbApproveHTML(r) },
    publishing: { title: "המחוון נמסר עכשיו", lg: "rubricApprove", body: (r) => rbJobHTML(r, r.job && r.job.kind === "publish" ? "בונים את סקיל הבדיקה…" : "מוסרים את המחוון לתיקיית פדגוגי…") },
    delivered: { title: "נמסר, ממתין לאישור", lg: "rubricApprove", body: (r) => `<p class="lead-line" style="margin:0 0 10px">המחוון נמסר לתיקיית פדגוגי וממתין לאישור של אדם מהצוות.</p>${rbSkillHTML(r, false)}<p class="hint">${esc(NM.publishNote(r.skill))}</p>${r.imported ? rbReimportHTML(r, true) : rbReopenHTML(r, true)}${rbRemarksHTML(r)}` },
    approved: { title: "מחוון מאושר", lg: "rubricApproved", body: (r) => `<p class="lead-line" style="margin:0 0 10px">המחוון מאושר, והבדיקה הולכת לפיו.</p>${rbNextHTML()}${rbSkillHTML(r, true)}${stalePanelHTML(cur())}${rbCalibrationHTML(r)}${r.imported ? rbReimportHTML(r, false) : rbReopenHTML(r, false)}${rbRemarksHTML(r)}` },
  };
  const rbStepsHTML = (phase, r) => `<ol class="rb-steps" aria-label="שלבי בניית המחוון">${NM.rubricSteps(phase, r).map((st, i) => {
      const inner = `<span class="rb-n">${st.state === "done" ? ICON.check : i + 1}</span><span>${esc(st.label)}${st.note ? ` <small>· ${esc(st.note)}</small>` : ""}</span>`;
      return `<li class="${st.state}" ${st.state === "now" ? `aria-current="step"` : ""}>${st.go ? `<button type="button" data-act="rb-step" data-step="${st.key}" ${S.rb.busy ? "disabled" : ""}>${inner}</button>` : inner}</li>`;
    }).join("")}</ol>`;
  // ---------- start, follow, stop and resume a build (POST api/new/rubric/build and stop; rubric/build.py) ----------
  // the number of works typed (or the default for this many works pulled), as typed; NM.buildY says whether it is accepted
  const rbYText = (n) => (S.rb.y != null ? S.rb.y : String(NM.buildDefaultY(n)));
  // why a build cannot run here now, in one line: the materials and Claude Code of this computer (start and resume both need them)
  function rbRunBlock(r) {
    const m = NM.startItems(r.materials);
    if (!m.ready) return `עוד חסר: ${m.missing.join(", ")}`;
    if (readyStep().step !== "ok") return "Claude Code לא מוכן במחשב הזה (למעלה)";
    return S.rb.busy ? "רגע, הפעולה הקודמת עוד רצה" : "";
  }
  // why the start button is off, in one line: "" when a build may start
  function rbBlock(r) {
    const n = Number((r.materials || {}).submissions) || 0;
    if (n < 5 && NM.startItems(r.materials).ready) return "צריך לפחות 5 עבודות שנמשכו";
    return rbRunBlock(r) || (NM.buildY(rbYText(n), n) == null ? `מספר העבודות הוא מספר שלם מ-5 עד ${n}` : "");
  }
  // after a key in the number field: the cost line and the button follow, with no new drawing (the field keeps its focus)
  function rbYPaint() {
    const r = S.rb.data;
    if (!r) return;
    const n = Number((r.materials || {}).submissions) || 0, y = NM.buildY(rbYText(n), n), why = rbBlock(r);
    const cost = $("#rb-cost"), go = $('[data-act="rb-build"]');
    if (cost) cost.textContent = y == null ? "" : NM.buildCostLine(y);
    const left = $("#rb-left"); if (left) left.textContent = y == null ? "" : NM.buildLeftLine(y, n);
    const no = NM.actDenied(person(), "rb-build");                 // a person who may not build: off, whatever the number
    if (go) { go.disabled = !!why || !!no; go.title = no || why; }
    document.querySelectorAll("[data-rb-chip]").forEach((c) => c.setAttribute("aria-pressed", String(String(c.dataset.rbChip) === String(rbYText(n)).trim())));
  }
  const rbBuildError = (r) => {
    const j = r.job && r.job.kind === "build" && !r.job.running && r.job.error ? r.job : null;
    return j ? `<div class="banner warn" role="alert">${ICON.warn}<div style="white-space:pre-line">${esc(j.limit ? "המכסה של Claude נגמרה. " : "")}${esc(j.error)}</div></div>` : "";
  };
  function rbStartHTML(r) {
    const m = NM.startItems(r.materials), n = Number((r.materials || {}).submissions) || 0;
    const rows = m.items.map((i) => `<li class="${i.ok ? "ok" : "missing"}"><span class="rb-n">${i.ok ? ICON.check : ICON.warn}</span>
        <span>${esc(i.label)}</span>${i.ok ? "" : `<a class="link" href="${i.link}">להשלים</a>`}</li>`).join("");
    const w = r.work || {}, text = rbYText(n), y = NM.buildY(text, n), why = rbBlock(r);
    const chips = NM.buildChips(n).map((c) => `<button class="chip" type="button" data-act="rb-y" data-rb-chip="${esc(c.y)}" data-y="${esc(c.y)}" aria-pressed="${String(c.y) === text.trim()}">${esc(c.label)}</button>`).join("");
    const form = n >= 5 ? `<div class="field rb-y"><label for="rb-y">כמה עבודות לתת לוועדה</label>
        <div class="row-start" style="gap:8px"><input id="rb-y" type="number" min="5" max="${esc(n)}" value="${esc(text)}" inputmode="numeric" style="width:90px"><span class="muted">מתוך ${esc(n)} שנמשכו</span>${chips}</div></div>` : "";
    return `${rbBuildError(r)}<ul class="rb-list">${rows}</ul>
      <p class="hint">${m.ready ? "הכול מוכן: אפשר להתחיל." : `עוד חסר: ${esc(m.missing.join(", "))}.`}</p>
      ${form}
      <p class="rb-cost lead-line" style="margin:8px 0 4px"><b>עלות:</b> <span id="rb-cost">${y == null ? "" : esc(NM.buildCostLine(y))}</span></p>
      <p class="hint" id="rb-left">${y == null ? "" : esc(NM.buildLeftLine(y, n))}</p>
      <div class="rb-acts"><button class="btn primary" data-act="rb-build" ${why ? "disabled" : ""} title="${esc(why)}">בניית מחוון מעבודות</button>
        ${why ? `<span class="hint" id="rb-why">${esc(why)}</span>` : ""}</div>
      <p class="hint">הבנייה רצה במחשב הזה, מהמנוי של Claude שלך, ושום דבר לא נכנס לבדיקה לפני אישור. אפשר גם לבנות בסקיל rubric-builder.</p>
      ${rbImportZoneHTML(false)}
      ${w.pages ? `<p class="hint">במחשב הזה נשארו ${esc(w.pages)} עמודים של עבודות מבנייה קודמת${w.deletesOn ? `; הם יימחקו ב-${esc(w.deletesOn)}` : ""}.</p>` : ""}`;
  }
  // the yes before a build: the cost first (whoever clicks pays), then the question
  const rbBuild = (y, again) => {
    if (y == null || !confirm(again ? NM.resumeAsk(y) : NM.buildAsk(y))) return;
    rbDo("build", async (A) => { await NA.rubricBuild(A, y); S.rb.stopAsked = false; toast("הבנייה התחילה. אפשר לצאת מהעמוד."); });
  };
  const rbStop = () => rbDo("stop", async (A) => {
    const got = await NA.rubricStop(A);
    S.rb.stopAsked = !!got.stopped;
    toast(got.stopped ? "העצירה התבקשה: הבנייה נעצרת אחרי התפקיד שרץ עכשיו." : "שום בנייה לא רצה כאן.", got.stopped ? undefined : ICON.warn);
  });
  function rbJobHTML(r, fallback) {
    const j = r.job || {};
    const bar = j.total ? ` (${esc(j.current)} מתוך ${esc(j.total)})` : "";
    return `<div class="banner">${ICON.spin}<div>${esc(j.message || fallback)}${bar}</div></div>`;
  }
  function rbBuildingHTML(r) {
    const j = r.job || {}, line = NM.jobLine(j) || "הוועדה בונה את הטיוטה…";
    const bar = j.phase === "committee" && j.total ? `<progress max="${esc(j.total)}" value="${esc(j.current)}" aria-label="${esc(line)}"></progress>` : "";
    const stop = S.rb.stopAsked ? `<p class="hint">העצירה התבקשה: הבנייה נעצרת אחרי התפקיד שרץ עכשיו, ומה שהסתיים נשמר.</p>`
      : `<div class="rb-acts"><button class="btn secondary small" data-act="rb-stop" ${S.rb.busy ? "disabled" : ""}>עצירה</button></div>`;
    return `<div class="banner" role="status">${ICON.spin}<div id="rb-job-line">${esc(line)}</div></div>${bar}${stop}
      <p class="hint">אפשר לצאת מהעמוד: הבנייה ממשיכה, והדף מתעדכן כשחוזרים.</p>`;
  }
  function rbInterruptedHTML(r) {
    const d = r.draft || {}, why = NM.interruptedWhy(r), y = Number(d.y) || 0, block = rbRunBlock(r);
    return `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(why)}<br><small>מה שהסתיים נשמר בטיוטה${d.by ? ` של ${esc(d.by)}` : ""}${y ? `, שנבנית מ-${esc(y)} עבודות` : ""}.</small></div></div>
      <div class="rb-acts"><button class="btn primary" data-act="rb-resume" ${block || !y ? "disabled" : ""} title="${esc(block)}">להמשיך מאיפה שנעצר</button>${rbDiscardBtn()}</div>
      ${block ? `<p class="hint">${esc(block)}</p>` : ""}
      <p class="hint">ההמשך רץ שוב רק את מה שלא הסתיים, באותו מספר עבודות${y ? ` (${esc(y)})` : ""}, מהמנוי שלך. לבנות מחדש ממספר אחר: זורקים את הטיוטה.</p>`;
  }
  const rbElsewhereHTML = (r) => `<div class="banner" role="status">${ICON.warn}<div>${esc(NM.lockLine(r.lock, Date.now()))}</div></div>
    <p class="hint">ריצה אחת בכל פעם. כשהיא מסתיימת הדף מתעדכן מעצמו.</p>`;
  // what the build has to say to a person (rubric/build.py `report`): open where the draft is first met, folded at the approval
  function rbReportHTML(r, open) {
    const lines = ((r.draft || {}).report || []).filter((l) => typeof l === "string" && l.trim());
    return lines.length ? `<details class="rb-report" ${(S.rbReport[(cur() || {}).id] ?? open) ? "open" : ""}><summary>סיכום הבנייה</summary><ul>${lines.map((l) => `<li dir="auto">${pretty(l)}</li>`).join("")}</ul></details>` : "";
  }
  function rbDraftHTML(r, text) {
    const d = r.draft || {};
    return `<p class="lead-line" style="margin:0 0 6px">${esc(text)}</p>
      <p class="hint">טיוטה${d.by ? ` של ${esc(d.by)}` : ""}${d.at ? `, נפתחה ב-${esc(when(d.at))}` : ""}.</p>${rbReportHTML(r, !(r.samples && r.samples.count))}`;
  }
  // ---------- dilemmas (rubric/dilemmas.py; GET/POST api/new/rubric/dilemmas) ----------
  async function dlLoad(A) {
    S.dl = { aid: A.id, data: null, error: "", loading: true, cards: {}, editing: null, mine: null };
    const D = S.dl;
    try { D.data = await NA.dilemmas(A); }
    catch (e) { D.error = NA.describeError(e); }
    finally { if (S.dl === D) { D.loading = false; if (route() === "rubric") render(); } }
  }
  // what a person did with the list: the server answers with the list as it is now
  const dlTake = (got) => { S.dl.data = got; S.dl.error = ""; };
  const dlCard = (id) => (S.dl.cards[id] = S.dl.cards[id] || { pick: "", other: "", course: false });
  function dlCardHTML(d) {
    const c = dlCard(d.id), name = `dl-${d.id}`, opts = d.options || [];
    if (!opts.length) c.pick = "other";                          // nothing to choose from: the answer's box is simply there
    const where = [d.q, d.section ? `סעיף ${d.section.letter}` : ""].filter(Boolean).join(" · ");
    const radios = opts.map((o, i) => `<label class="dl-opt"><input type="radio" name="${esc(name)}" value="${i}" data-dl-pick="${esc(d.id)}" ${String(c.pick) === String(i) ? "checked" : ""}><span dir="auto">${pretty(o)}</span></label>`).join("");
    return `<div class="dl-card" data-dl-card="${esc(d.id)}">
      <div class="dl-head"><b>${esc(where || "כללי")}</b>${NM.sourceLabel(d.source) ? `<span class="tag">${esc(NM.sourceLabel(d.source))}</span>` : ""}
        ${d.file ? `<a class="link small" href="${esc(NA.fileUrl(d.file))}" target="_blank" rel="noopener" title="פתיחת העבודה בלשונית חדשה">${esc(NM.dilemmaSeen(d))}</a>` : NM.dilemmaSeen(d) ? `<span class="hint">${esc(NM.dilemmaSeen(d))}</span>` : ""}</div>
      <p class="dl-text" dir="auto">${pretty(d.text)}</p>
      <div class="dl-opts" role="radiogroup" aria-label="האפשרויות">${radios}
        ${opts.length ? `<label class="dl-opt"><input type="radio" name="${esc(name)}" value="other" data-dl-pick="${esc(d.id)}" ${c.pick === "other" ? "checked" : ""}><span>תשובה אחרת</span></label>` : ""}
        <textarea class="tb-in" rows="2" dir="auto" data-dl-other="${esc(d.id)}" aria-label="${opts.length ? "תשובה אחרת" : "ההכרעה"}" placeholder="כותבים את ההכרעה במילים שלכם" ${c.pick === "other" ? "" : "hidden"}>${esc(c.other)}</textarea></div>
      <label class="dl-course"><input type="checkbox" data-dl-course="${esc(d.id)}" ${c.course ? "checked" : ""}><span>נוגע לכל הקורס</span></label>
      <div class="rb-acts"><button class="btn primary small" data-act="dl-save" data-id="${esc(d.id)}" ${S.rb.busy ? "disabled" : ""}>${S.rb.busy === `dl:${d.id}` ? `${ICON.spin}שומר…` : "שמור הכרעה"}</button>
        ${S.dl.editing === d.id ? `<button class="btn ghost small" data-act="dl-cancel">ביטול</button>` : d.source === "manual" ? `<button class="btn ghost small" data-act="dl-remove" data-id="${esc(d.id)}" data-in-draft="0" ${S.rb.busy ? "disabled" : ""}>מחיקה</button>` : ""}</div></div>`;
  }
  function dlDecidedHTML(d) {
    const x = d.decision, inDraft = x.scope !== "course";
    return `<li class="dl-done"><div class="dl-head"><b>${esc([d.q, d.section ? `סעיף ${d.section.letter}` : ""].filter(Boolean).join(" · ") || "כללי")}</b>
        <span class="tag ${inDraft ? "ok" : ""}">${esc(NM.scopeLabel(x.scope))}</span></div>
      <p class="hint" dir="auto" style="margin:2px 0">${pretty(d.text)}</p>
      <p style="margin:2px 0" dir="auto"><b>${pretty(x.text)}</b> <small class="muted">${esc(x.by || "")}${x.at ? `, ${esc(when(x.at))}` : ""}</small></p>
      ${d.applied ? `<p class="hint" style="margin:2px 0">${esc(d.applied)}</p>` : ""}
      <div class="rb-acts">${inDraft ? "" : `<button class="btn ghost small" data-act="dl-edit" data-id="${esc(d.id)}" ${S.rb.busy ? "disabled" : ""}>עריכה</button>`}
        <button class="btn ghost small" data-act="dl-remove" data-id="${esc(d.id)}" data-in-draft="${inDraft ? 1 : 0}" ${S.rb.busy ? "disabled" : ""}>מחיקה</button></div></li>`;
  }
  const rbStepFoot = (buttons) => `<div class="rb-foot"><span class="hint" role="status">${S.rb.busy === "step" && !(((S.rb.data || {}).draft || {}).rendered) ? `${ICON.spin}בונים את ה-PDF עם ההכרעות (כ-10 שניות)…` : ""}</span><div class="rb-acts" style="margin:0">${buttons.map(([step, label, primary]) =>
    `<button class="btn ${primary ? "primary" : "ghost"}" data-act="rb-step" data-step="${step}" ${S.rb.busy ? "disabled" : ""}>${esc(label)}</button>`).join("")}</div></div>`;
  function rbDilemmasHTML(r) {
    const D = S.dl, head = rbDraftHTML(r, "אלה שאלות על המחוון שהבנייה (או אדם) העלו. מכריעים כאן, או מדלגים והבדיקה תכריע לפי הכללים.");
    if (D.loading || !D.data) {
      return `${head}${D.error ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(D.error)}</div></div>` : `<div class="banner">${ICON.spin}<div>קורא את הדילמות…</div></div>`}${rbStepFoot([["approve", "דלג לאישור"], ["samples", "המשך ל-5 עבודות לדוגמה", true]])}`;
    }
    const items = D.data.items || [], c = NM.dilemmaCounts(items);
    const cards = items.filter((d) => !d.decision || D.editing === d.id), done = items.filter((d) => d.decision && D.editing !== d.id);
    const mine = D.mine ? `<div class="dl-card" data-dl-form="mine">
        <label class="tb-note">על איזו שאלה<select class="tb-in" data-dl-mine="q"><option value="">כל המטלה</option>${NM.keyQuestions(cur()).map((q) => `<option value="${esc(q.label)}" ${q.label === D.mine.q ? "selected" : ""}>${esc(q.label)}</option>`).join("")}</select></label>
        <label class="tb-note">השאלה שלכם<textarea class="tb-in" rows="3" dir="auto" data-dl-mine="text">${esc(D.mine.text)}</textarea></label>
        <div class="rb-acts"><button class="btn primary small" data-act="dl-add" ${S.rb.busy ? "disabled" : ""}>הוספה</button><button class="btn ghost small" data-act="dl-mine-off">ביטול</button></div></div>`
      : `<div class="rb-acts"><button class="btn secondary small" data-act="dl-mine-on">דילמה משלי</button></div>`;
    return `${head}${D.error ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(D.error)}</div></div>` : ""}
      <p class="lead-line" style="margin:8px 0">${c.open ? `${esc(c.open)} דילמות פתוחות` : "אין דילמות פתוחות"}${c.decided ? `, ${esc(c.decided)} הוכרעו` : ""}.</p>
      ${cards.map(dlCardHTML).join("") || `<p class="hint">אין דילמות שמחכות להכרעה.</p>`}
      ${done.length ? `<h4 style="margin:14px 0 6px">הכרעות</h4><ul class="dl-list">${done.map(dlDecidedHTML).join("")}</ul>` : ""}
      ${mine}
      ${rbStepFoot([["approve", "דלג לאישור"], ["samples", "המשך ל-5 עבודות לדוגמה", true]])}`;
  }
  const dlSave = (id) => {
    const D = S.dl, item = ((D.data && D.data.items) || []).find((d) => d.id === id), got = NM.dilemmaDecision(D.cards[id], item);
    if (!item) return;
    if (!got) { toast("בוחרים אפשרות או כותבים תשובה", ICON.warn); return; }
    rbDo(`dl:${id}`, async (A) => {
      const sent = await NA.decideDilemma(A, id, got.text, got.scope);
      dlTake(sent); delete D.cards[id]; if (D.editing === id) D.editing = null;
      toast(got.scope === "course" ? "ההכרעה נשמרה כהצעה לכל הקורס." : "ההכרעה נכנסה לטיוטה.");
    });
  };
  const dlRemove = (id, inDraft) => {
    if (!confirm(inDraft ? "למחוק את הרישום של ההכרעה?\nמה שההכרעה שינתה בטיוטה נשאר: לשינוי עורכים את הטבלה." : "למחוק את הדילמה?")) return;
    rbDo("dilemma", async (A) => { dlTake(await NA.removeDilemma(A, id)); toast("הדילמה נמחקה."); });
  };
  const dlAdd = async () => {
    let id = "";
    const m = S.dl.mine || { q: "", text: "" };
    if (!String(m.text).trim()) { toast("כותבים את השאלה", ICON.warn); return; }
    await rbDo("dilemma", async (A) => { const got = await NA.addDilemma(A, m.q.trim(), m.text.trim()); dlTake(got); S.dl.mine = null; id = (got.item || {}).id || ""; toast("הדילמה נוספה."); });
    const box = id && document.querySelector(`textarea[data-dl-other="${CSS.escape(id)}"]`);   // its card is at the end of the open ones, above the form
    if (box) { box.closest(".dl-card").scrollIntoView({ block: "center" }); box.focus({ preventScroll: true }); }
  };

  // MiKTeX on this computer, in the phases that need a PDF: its one line (NM.texLine), "בדיקה" (a real build of a tiny rubric) and
  // "התקנה" (after a yes that names the size, the time and what gets installed; the server refuses without it)
  const TEX_PHASES = ["start", "approve"];
  function rbTexHTML(r) {
    const t = r.tex;
    if (!t) return "";
    const busy = NM.texBusy(t) || S.rb.texBusy;
    const line = NM.texLine(t), bad = !busy && (!t.found || (t.checked && !t.ok) || (t.install && t.install.error) || (t.check && t.check.error));
    return `<div class="rb-tex" role="group" aria-label="MiKTeX">
      <p class="rb-tex-line ${bad ? "warn-text" : "hint"}" ${busy ? `aria-live="polite"` : ""}>${busy ? ICON.spin : t.ok ? ICON.check : ICON.warn}${esc(line)}</p>
      <div class="rb-tex-acts">
        <button class="btn ghost small" data-act="tex-check" ${busy || !t.found ? "disabled" : ""}>בדיקה</button>
        ${t.found && t.ok ? "" : `<button class="btn secondary small" data-act="tex-install" ${busy ? "disabled" : ""}>התקנה</button>`}
      </div></div>`;
  }
  async function texAct(kind) {
    const A = cur();
    if (!A || S.rb.texBusy) return;
    if (kind === "install" && !confirm(NM.TEX_INSTALL_ASK)) return;
    S.rb.texBusy = true;
    render();
    try {
      await (kind === "install" ? NA.texInstall() : NA.texCheck());
      toast(kind === "install" ? "ההתקנה התחילה. אפשר להמשיך לעבוד." : "הבדיקה התחילה.");
    } catch (e) {
      toast(`${kind === "install" ? "ההתקנה" : "הבדיקה"} לא התחילה: ${NA.describeError(e)}`, ICON.warn);
    } finally {
      S.rb.texBusy = false;
      clearTimeout(S.rb.timer);
      await rbRead(A, true);
    }
  }

  // ---------- the table editor, reopening and approve (rubric/edit.py; GET/POST api/new/rubric/table, open, render, approve, discard) ----------
  // the grading skill of the assignment (state.skill): its line, why the last build left none, and "לבנות שוב"; shown where the rubric is
  // delivered or approved (the approval stands when the build fails)
  function rbSkillHTML(r, approved) {
    const s = r.skill || {}, behind = Object.keys(s.behind || {}).length > 0, fail = NM.skillFailure(r);
    const off = S.rb.busy || !s.canPublish;
    const button = approved
      ? `<button class="btn secondary small" data-act="rb-publish" ${off ? "disabled" : ""}>${esc(NM.publishLabel(s))}</button>` : "";
    const line = approved ? NM.skillLine(s) : `${NM.skillLine(s)} · ${NM.SKILL_AT_APPROVAL}`;
    return `<div class="rb-skill" role="group" aria-label="סקיל הבדיקה">
      ${fail ? `<div class="banner warn" role="alert">${ICON.warn}<div style="white-space:pre-line"><b>הסקיל לא נבנה.</b> ${esc(fail)}${(r.job && r.job.kind === "approve") ? "<br>האישור נשאר בתוקף." : ""}</div></div>` : ""}
      <div class="banner ${behind || s.error ? "warn" : ""}" role="status">${behind || s.error ? ICON.warn : ICON.check}<div id="rb-skill-line">${esc(line)}</div>${button}</div>
      ${approved && !s.published ? `<p class="hint">${esc(NM.publishNote(s))}</p>` : ""}</div>`;
  }
  // calibration from the works the current rubric graded (rubric/calibration.py): the line, its cost, and "לכיול ←" after a yes
  const rbNextHTML = () => (!cur() || NM.countsOf(cur()).graded ? "" : `<p style="margin:0 0 12px"><a class="btn primary" href="#grade">${ICON.grade}לשלב הבא: הבדיקה ←</a></p>`);   // nothing graded yet: this is what comes now
  function rbCalibrationHTML(r) {
    const c = r.calibration, st = NM.calibrationState(c, r.job);
    if (st === "none") return "";
    const j = r.job && r.job.kind === "calibrate" ? r.job : null;
    const off = S.rb.busy || st !== "ready";
    const fail = j && !j.running && j.error ? `<div class="banner warn" role="alert">${ICON.warn}<div style="white-space:pre-line">${esc(j.limit ? "המכסה של Claude נגמרה. " : "")}${esc(j.error)}</div></div>` : "";
    const none = j && !j.running && !j.error && j.result && j.result.n === 0
      ? `<div class="banner" role="status">${ICON.check}<div>הכיול לא מצא מה להוסיף למחוון.${j.result.voices ? ` ${esc(j.result.voices)}` : ""}</div></div>` : "";
    const run = st === "running" ? `<div class="banner" role="status">${ICON.spin}<div id="rb-job-line">${esc(NM.jobLine(j) || "הוועדה קוראת את דוחות הבדיקה…")}</div></div>` : "";
    const button = st === "imported" || st === "running" ? ""
      : `<button class="btn secondary small" data-act="rb-calibrate" ${off ? "disabled" : ""}>לכיול ←</button>`;
    return `<div class="rb-skill" role="group" aria-label="כיול מעבודות שנבדקו">${fail}${none}${run}
      <div class="banner ${st === "error" || st === "imported" || st === "open" ? "warn" : ""}" role="status">${st === "error" || st === "open" ? ICON.warn : st === "waiting" ? ICON.clock : ICON.check}<div id="rb-calibration-line">${esc(NM.calibrationLine(c, r.job))}</div>${button}</div>
      ${st === "ready" || st === "waiting" ? `<p class="hint">${esc(NM.CALIBRATE_COST)} מהמנוי שלכם. ההצעות מגיעות למסך הדילמות ונכנסות למחוון רק ב"כן".</p>` : ""}
      ${NM.calibrationUncounted(c) ? `<p class="hint" id="rb-calibration-uncounted">${esc(NM.calibrationUncounted(c))}</p>` : ""}</div>`;
  }
  const rbCalibrate = () => {
    const c = (S.rb.data || {}).calibration;
    if (!c || !c.ok || Number(c.open) > 0 || !confirm(NM.calibrateAsk(c))) return;
    rbDo("calibrate", async (A) => { await NA.rubricCalibrate(A); toast("הכיול התחיל. אפשר לצאת מהעמוד."); });
  };
  const rbPublish = () => {
    const ask = NM.publishAsk((S.rb.data || {}).skill);       // a first publish writes the standard grading options: a yes first
    if (ask && !confirm(ask)) return;
    rbDo("publish", async (A) => { await NA.publish(A); toast("בונים את הסקיל. אפשר לצאת מהעמוד."); });
  };
  const rbJobError = (r) => {
    const j = r.job && r.job.kind === "approve" ? r.job : null;
    const text = j && (j.error || (j.result && j.result.draftError));
    return text ? `<div class="banner warn" role="alert">${ICON.warn}<div style="white-space:pre-line">${esc(text)}</div></div>` : "";
  };
  const rbDiscardBtn = () => `<button class="btn ghost small" data-act="rb-discard" ${S.rb.busy ? "disabled" : ""}>זריקת הטיוטה</button>`;
  // "פתיחה לעריכה" (a draft from the rubric as delivered) for an approved or a delivered rubric; a delivered one can also be approved as it is
  const rbReopenHTML = (r, asIs) => `${rbJobError(r)}<div class="rb-acts">
      <button class="btn secondary" data-act="rb-open" ${S.rb.busy ? "disabled" : ""}>פתיחה לעריכה</button>
      ${asIs ? `<button class="btn secondary" data-act="rb-approve-asis" ${S.rb.busy ? "disabled" : ""}>אישור כמו שהוא</button>` : ""}</div>
    <p class="hint">${asIs ? "\"אישור כמו שהוא\" רושם אישור למחוון שנמסר, בלי לשנות בו כלום" : "פתיחה לעריכה פותחת טיוטה מהמחוון המאושר: שום דבר לא משתנה בבדיקה עד שמאשרים שוב"}.</p>`;
  async function tbLoad(A) {
    const old = S.rb.tb && S.rb.tb.aid === A.id ? S.rb.tb : {};      // the table on the screen stays (and cannot be typed in) until the new one is here
    S.rb.tb = { aid: A.id, data: old.data || null, edit: old.edit || null, base: old.base || "", error: "", msg: null, loading: true };
    const T = S.rb.tb;
    try {
      const d = await NA.rubricTable(A);
      if (S.rb.tb !== T) return;
      T.data = d;
      T.edit = d.rubric ? NM.withPoints(d.rubric) : null;
      T.base = JSON.stringify(T.edit);
    } catch (e) {
      if (S.rb.tb === T) T.error = NA.describeError(e);
    } finally {
      if (S.rb.tb === T) { T.loading = false; if (route() === "rubric") render(); }
    }
  }
  // "יש שינויים שלא נשמרו": in the bar above the table, and in the one that stays at the bottom of the window (the table is long)
  const tbMark = () => { for (const id of ["#tb-dirty", "#tb-float"]) { const x = $(id); if (x) x.hidden = !tbDirty(); } };
  const tbDirty = () => !!(S.rb.tb && S.rb.tb.edit && JSON.stringify(S.rb.tb.edit) !== S.rb.tb.base) || impDirty();
  // what is typed on the rubric page and not saved: the table (or the text of an imported rubric), an answer to a dilemma, a remark on a
  // sample work. Another page or assignment would drop it (rbForget), so openFirst refuses to leave, and dirtyDrafts counts it
  function rbUnsaved() {
    if (tbDirty()) return "קודם שומרים או מבטלים את השינויים בטבלת המחוון.";
    if (!(S.rb.data && S.rb.data.draft)) return "";                       // the draft is gone, and what was typed about it with it
    const items = (S.dl.data && S.dl.data.items) || [], card = (d) => (S.dl.cards || {})[d.id], mine = S.dl.mine;
    if (items.some((d) => card(d) && card(d).pick === "other" && card(d).other.trim() && card(d).other !== ((d.decision || {}).text || ""))
      || (mine && (mine.q.trim() || mine.text.trim()))) return "בשלב הדילמות יש תשובה שעוד לא נשלחה: קודם שולחים או מוחקים אותה.";
    const left = Object.keys(S.sm.text || {}).find((k) => String(S.sm.text[k] || "").trim());
    return left ? `בעבודה לדוגמה ${left.split("|")[0]} יש הערה שעוד לא נוספה: קודם מוסיפים או מוחקים אותה.` : "";
  }
  function tbRevert() {
    const T = S.rb.tb;
    if (!T || S.rb.busy) return;
    if (T.edit) T.edit = JSON.parse(T.base);
    if (S.rb.imp) S.rb.imp.md = null;
    T.msg = null;
    render();
  }
  const tbPath = (s) => s.split(".").map((k) => (/^\d+$/.test(k) ? Number(k) : k));
  const tbGet = (obj, path) => path.reduce((o, k) => (o == null ? o : o[k]), obj);
  function tbSet(path, value) {
    const P = tbPath(path), last = P.pop(), host = tbGet(S.rb.tb.edit, P);
    if (host) host[last] = value;
  }
  // the totals and the strict deductions follow an edit with no redraw, so the next field a person clicks keeps its click
  function tbSync() {
    const T = S.rb.tb;
    if (!T || !T.edit) return;
    T.edit = NM.withPoints(T.edit);
    const rows = NM.tableTotals(T.edit, T.data && T.data.points, T.data && T.data.matches);
    T.edit.questions.forEach((q, i) => {
      const row = rows[i], tot = $(`#tb-q-${i}`);
      if (tot) { tot.textContent = `${row.total} נק׳${row.expected != null && !row.ok ? ` (היום ${row.expected})` : ""}`; tot.classList.toggle("warn-text", !row.ok); }
      (q.sections || []).forEach((sec, j) => {
        const sp = $(`#tb-s-${i}-${j}`); if (sp) sp.textContent = String(sec.points);
        (sec.errors || []).forEach((er, k) => { const st = $(`#tb-e-${i}-${j}-${k}`); if (st) st.textContent = String(er.strict); });
      });
    });
    tbMark();
    const go = document.querySelector('[data-act="rb-approve"]'); if (go) go.disabled = true;
  }
  // a text of the table: shown whole, the math readable (plain-math.js); a click, or Enter on it, opens it as it is written ($...$)
  const tbText = (path, value, label, lines) => `<div class="tb-in tb-show" tabindex="0" role="button" title="${esc(label)}: לחיצה לעריכה" data-tb-show="${path}" data-label="${esc(label)}" ${lines ? `data-lines="1"` : ""} dir="auto">${value ? pretty(value) : `<span class="muted">${lines ? "אין הערה" : "ריק"}</span>`}</div>`;
  function tbOpen(el) {
    if (!S.rb.tb || !S.rb.tb.edit) return;
    const path = el.dataset.tbShow, t = document.createElement("textarea"), value = tbGet(S.rb.tb.edit, tbPath(path));
    t.className = "tb-in tb-edit"; t.dir = "auto"; t.dataset.tb = path; t.dataset.tbText = el.dataset.label; t.setAttribute("aria-label", el.dataset.label);
    if (el.dataset.lines) t.dataset.lines = "1";
    t.value = value == null ? "" : value;
    t.rows = Math.max(2, Math.ceil(t.value.length / 34));
    el.replaceWith(t); t.focus(); t.setSelectionRange(t.value.length, t.value.length);
  }
  // the field was left: its text again (after the click that left it, which a page that moves would lose)
  const tbClose = (t) => whenReleased(() => {
    if (!t.isConnected || document.activeElement === t || !S.rb.tb || !S.rb.tb.edit) return;
    t.outerHTML = tbText(t.dataset.tb, tbGet(S.rb.tb.edit, tbPath(t.dataset.tb)), t.dataset.tbText, !!t.dataset.lines);
  });
  function tbSectionHTML(q, i, sec, j) {
    const at = `questions.${i}.sections.${j}`;
    const steps = (sec.steps || []).map((st, k) => `<div class="tb-step">${tbText(`${at}.steps.${k}.desc`, st.desc, "מה בודקים")}
        <input class="tb-in tb-pts num" type="number" min="0" data-tb="${at}.steps.${k}.points" data-tb-num="1" value="${esc(st.points)}" aria-label="ניקוד">`).join("</div>") + ((sec.steps || []).length ? "</div>" : "");
    const errs = (sec.errors || []).map((er, k) => `<div class="tb-err">${tbText(`${at}.errors.${k}.desc`, er.desc, "ההורדה")}
        <select class="tb-in" data-tb="${at}.errors.${k}.type" aria-label="סוג">${NM.ERROR_TYPES.map((t) => `<option ${t === er.type ? "selected" : ""}>${esc(t)}</option>`).join("")}</select>
        <input class="tb-in tb-pts" data-tb="${at}.errors.${k}.regular" data-tb-regular="${at}" value="${esc(er.regular)}" aria-label="רגיל" title="רגיל">
        <span class="tb-strict" title="מחמיר: רגיל + 1, לא יותר מהסעיף">מחמיר <b id="tb-e-${i}-${j}-${k}" class="num">${esc(er.strict)}</b></span></div>`).join("");
    return `<div class="tb-sec">
        <div class="tb-sec-head"><b>סעיף ${esc(sec.letter)}</b>${Number(sec.count) > 1 ? ` <small>(כל אחד, ${esc(sec.count)} סעיפים)</small>` : ""}
          <span class="num tb-sec-pts"><span id="tb-s-${i}-${j}">${esc(sec.points)}</span> נק׳</span>${sec.title ? `<span class="tb-title" dir="auto">${pretty(sec.title)}</span>` : ""}</div>
        <div class="tb-cols"><div><h5>מה בודקים</h5>${steps || `<p class="hint">אין שלבים</p>`}</div>
          <div><h5>ההורדות העיקריות</h5>${errs || `<p class="hint">אין הורדות</p>`}</div></div>
        <div class="tb-note">הערה לסעיף${tbText(`${at}.note`, sec.note || "", "הערה לסעיף", true)}</div></div>`;
  }
  function tbTableHTML(T) {
    const rows = NM.tableTotals(T.edit, T.data.points, T.data.matches);
    return T.edit.questions.map((q, i) => `<div class="tb-q"><div class="tb-q-head"><h4>${esc(rows[i].label)}</h4>
        <span id="tb-q-${i}" class="num ${rows[i].ok ? "" : "warn-text"}">${esc(rows[i].total)} נק׳${rows[i].expected != null && !rows[i].ok ? ` (היום ${esc(rows[i].expected)})` : ""}</span></div>
        ${(q.sections || []).map((sec, j) => tbSectionHTML(q, i, sec, j)).join("")}</div>`).join("");
  }
  // ---------- an existing rubric brought in (POST api/new/rubric/import and import-text; rubric/importing.py) ----------
  // the drop zone: a file is chosen (or dropped), the cost line and the yes come before anything is sent; `restart` sets a stopped draft aside
  function rbImportZoneHTML(restart, title) {
    const f = S.rb.imp && S.rb.imp.file ? S.rb.imp : null, why = f ? NM.importCheck(f.name, f.size) : "";
    const block = rbImportBlock(), off = !!S.rb.busy || !f || !!why || !!block;
    return `<div class="rb-import" role="group" aria-label="העלאת מחוון קיים"><h4 style="margin:18px 0 6px">${esc(title || "יש כבר מחוון? העלאת מחוון קיים")}</h4>
      <label class="drop ${f ? "has" : ""}" data-imp-drop="1">${ICON.upload}<span>${f ? esc(f.name) : "גוררים לכאן קובץ, או לוחצים לבחירה"}</span>
        <small>${esc(NM.IMPORT_ACCEPT.join(" "))} · עד 30 MB</small>
        <input id="imp-file" type="file" accept="${esc(NM.IMPORT_ACCEPT.join(","))}"></label>
      ${why ? `<p class="warn-text" role="alert" style="margin:6px 0">${ICON.warn} ${esc(why)}</p>` : ""}
      ${f && !why ? `<p class="rb-cost lead-line" id="imp-cost" style="margin:8px 0 4px"><b>עלות:</b> ${esc(NM.importCostLine(f.name, f.size))}</p>` : ""}
      <div class="rb-acts"><button class="btn secondary" data-act="rb-import" data-restart="${restart ? 1 : 0}" ${off ? "disabled" : ""} title="${esc(block)}">תמלול המחוון והפיכתו לטיוטה</button>
        ${block ? `<span class="hint" id="imp-why">${esc(block)}</span>` : ""}</div>
      <p class="hint">Claude מתמלל את הקובץ מילה במילה, Python בודק אותו ומתאים את הניקוד לפרטי המטלה. הקובץ המקורי נשמר ונמסר יחד עם המחוון.</p></div>`;
  }
  // why an import cannot run here now: only Claude Code of this computer (the build's materials are not needed: the rubric is brought in)
  const rbImportBlock = () => (readyStep().step !== "ok" ? "Claude Code לא מוכן במחשב הזה (למעלה)" : S.rb.busy ? "רגע, הפעולה הקודמת עוד רצה" : "");
  function rbImportSet(file) {
    const A = cur();
    S.rb.imp = file ? { aid: A && A.id, file, name: file.name, size: file.size, md: null } : null;
    render();
  }
  function rbImport(restart) {
    const f = S.rb.imp && S.rb.imp.file;
    if (!f || NM.importCheck(f.name, f.size) || rbImportBlock() || !confirm(NM.importAsk(f.name, f.size, restart))) return;
    rbDo("import", async (A) => {
      const data = NM.b64(new Uint8Array(await f.arrayBuffer()));
      await NA.importRubric(A, f.name, data, restart);
      S.rb.imp = null; S.rb.tb = null;
      toast("הייבוא התחיל. אפשר לצאת מהעמוד.");
    });
  }
  // an imported rubric has no table to reopen and no round: it changes by importing again (the new file becomes a draft, the delivered one stays until it is approved)
  const rbReimportHTML = (r, asIs) => `${rbJobError(r)}<p class="hint" style="margin:0 0 8px">${esc(NM.REIMPORT_LINE)}</p>
    ${asIs ? `<div class="rb-acts"><button class="btn secondary" data-act="rb-approve-asis" ${S.rb.busy ? "disabled" : ""}>אישור כמו שהוא</button></div>` : ""}
    ${rbImportZoneHTML(true, "ייבוא מחדש")}`;
  function rbImportingHTML(r) {
    const j = r.job && r.job.kind === "import" ? r.job : null, d = r.draft || {};
    if (j && j.running) {
      const line = NM.jobLine(j) || "מתמללים את המחוון…";
      return `<div class="banner" role="status">${ICON.spin}<div id="rb-job-line">${esc(line)}</div></div><p class="hint">הריצה במחשב הזה. אפשר לצאת מהעמוד ולחזור.</p>`;
    }
    const err = j && j.error ? `<div class="banner warn" role="alert">${ICON.warn}<div style="white-space:pre-line">${esc(j.limit ? "המכסה של Claude נגמרה. " : "")}${esc(j.error)}</div></div>`
      : `<div class="banner warn" role="status">${ICON.warn}<div>הייבוא של ${esc(d.source || "הקובץ")} לא הסתיים. אפשר להעלות שוב.</div></div>`;
    return `${err}${rbImportZoneHTML(true)}<div class="rb-foot">${rbDiscardBtn()}</div>`;
  }
  const impDirty = () => !!(S.rb.tb && S.rb.tb.data && S.rb.tb.data.kind === "imported" && S.rb.imp && S.rb.imp.aid === S.rb.aid && S.rb.imp.md != null && S.rb.imp.md !== S.rb.tb.data.markdown);
  const impSave = () => rbDo("save", async (A) => {
    const md = S.rb.imp.md;
    try { await NA.importText(A, md); S.rb.imp.md = null; toast("הטקסט נשמר."); await tbLoad(A); }
    catch (e) { toast(NA.describeError(e), ICON.warn); }
  });
  // the review of an imported rubric: its points against the details, the [?] list, its text and the original file
  function rbImportedHTML(r, T, head) {
    const D = T.data, rows = NM.importRows(D, D.now), imp = S.rb.imp && S.rb.imp.aid === S.rb.aid ? S.rb.imp : (S.rb.imp = { aid: S.rb.aid, md: null });
    const text = imp.md != null ? imp.md : D.markdown;
    const kindText = { same: "זהה", differs: "ניקוד שונה", unmatched: "לא מתאים לשאלה במטלה", missing: "אין במחוון" };
    const tr = rows.map((x) => `<tr class="${x.kind === "same" ? "" : x.kind === "differs" ? "" : "bad"}"><td dir="auto">${esc(x.label)}${x.match && x.match !== x.label ? ` <small class="muted">← ${esc(x.match)}</small>` : ""}</td>
        <td class="num">${x.got == null ? "-" : esc(x.got)}</td><td class="num">${x.expected == null ? "-" : esc(x.expected)}</td>
        <td class="${x.ok ? "" : "warn-text"}">${esc(kindText[x.kind])}</td></tr>`).join("");
    const unsure = (D.unsure || []).length ? `<h5 style="margin:12px 0 4px">מה לא היה ברור ([?])</h5><ul class="rm-asks">${D.unsure.map((u) => `<li dir="auto">${esc(u)}</li>`).join("")}</ul>` : "";
    const problems = (D.problems || []).length ? `<div class="banner warn" role="alert">${ICON.warn}<div style="white-space:pre-line">${D.problems.map(esc).join("\n")}</div></div>` : "";
    const warns = (D.warnings || []).length ? `<div class="banner" role="status">${ICON.warn}<div>${D.warnings.map(esc).join("<br>")}</div></div>` : "";
    const diff = rows.filter((x) => x.kind === "differs");
    const diffLine = diff.length ? `<div class="banner" role="status">${ICON.warn}<div>ניקוד שונה מהפרטים (${diff.map((x) => `${esc(x.label)}: ${esc(x.got)} במקום ${esc(x.expected)}`).join("; ")}). זו לא חסימה: הניקוד משתנה באישור, אחרי שאומרים כן עם מספר העבודות שכבר נבדקו.</div></div>` : "";
    const orig = D.file ? `<a class="link" href="${esc(NA.fileUrl(D.file))}" target="_blank" rel="noopener">הקובץ המקורי (${esc(D.source || "")})</a>` : "";
    const pdf = D.pdf ? `<a class="link" href="${esc(NA.fileUrl(D.pdf) + "&v=" + (D.pdfAt || ""))}" target="_blank" rel="noopener">ה-PDF של המחוון</a>`
      : `<span class="hint">המחוון לא היה PDF: אחרי האישור אין PDF לאנשים (ה-PDF הקודם, אם יש, עובר לארכיון)</span>`;
    return `${head}${problems}${warns}${diffLine}
      <div class="tb-bar">${orig}${pdf}<span id="tb-dirty" class="warn-text" ${impDirty() ? "" : "hidden"}>יש שינויים שלא נשמרו<button type="button" class="btn ghost small" data-act="tb-revert">ביטול השינויים</button></span></div>
      <h4 style="margin:12px 0 6px">הניקוד במחוון מול פרטי המטלה</h4>
      <table class="tb-q" style="width:100%"><thead><tr><th>שאלה</th><th>במחוון</th><th>היום</th><th></th></tr></thead><tbody>${tr}</tbody></table>
      ${unsure}
      <label class="tb-note" style="margin-top:12px">Rubric.md (התמלול, אפשר לתקן)<textarea class="tb-in" id="imp-md" rows="16" dir="auto">${esc(text)}</textarea></label>
      <div class="rb-acts"><button class="btn secondary small" data-act="imp-save" ${S.rb.busy || !impDirty() ? "disabled" : ""}>שמירה</button>
        <span class="hint">שמירה קוראת מחדש את טבלת הניקוד שבטקסט ומסירה שמות.</span></div>
      ${rbRemarksHTML(r)}${rbApproveFoot(r, T)}`;
  }
  function rbApproveHTML(r) {
    if (!r.draft) return `${rbJobHTML(r, "הוועדה פותחת טיוטה מהמחוון המאושר…")}${rbRemarksHTML(r)}`;      // a round that opens the draft: no table yet
    const T = S.rb.tb, d = r.draft || {}, busy = !!S.rb.busy;
    const head = `<p class="hint" style="margin:0 0 10px">טיוטה${d.by ? ` של ${esc(d.by)}` : ""}${d.at ? `, נפתחה ב-${esc(when(d.at))}` : ""}.</p>${rbReportHTML(r, false)}`;
    if (!T || (T.loading && !T.data)) return `${head}<div class="banner">${ICON.spin}<div>קורא את הטבלה…</div></div>${rbApproveFoot(r, null)}`;
    if (T.error) return `${head}<div class="banner warn" role="alert">${ICON.warn}<div>${esc(T.error)}</div></div>${rbApproveFoot(r, T)}`;
    if (T.data && T.data.kind === "imported") return rbImportedHTML(r, T, head);
    const warns = NM.tableWarnings(T.data, T.msg);          // the save's warnings and the server's coverage lines (Ruling L1c), each once
    const notes = `${T.msg && T.msg.error ? `<div class="banner warn" role="alert">${ICON.warn}<div style="white-space:pre-line">${esc(T.msg.error)}</div></div>` : ""}
        ${warns.length ? `<div class="banner" role="status">${ICON.warn}<div>${warns.map(esc).join("<br>")}</div></div>` : ""}`;
    const standing = (T.data.problems || []).length ? `<div class="banner warn" role="alert">${ICON.warn}<div style="white-space:pre-line">${T.data.problems.map(esc).join("\n")}</div></div>` : "";
    const diff = NM.tableTotals(T.edit, T.data.points, T.data.matches).flatMap((x) => x.parts || [x]).filter((x) => !x.ok);
    const diffLine = diff.length ? `<div class="banner" role="status">${ICON.warn}<div>סך של שאלה בטבלה שונה מהניקוד היום (${diff.map((x) => `${esc(x.label)}: ${esc(x.total)} במקום ${esc(x.expected)}`).join("; ")}). זו לא חסימה: הניקוד משתנה באישור, אחרי שאומרים כן עם מספר העבודות שכבר נבדקו.</div></div>` : "";
    const pdf = T.data.pdf ? `<a class="link" href="${esc(NA.fileUrl(T.data.pdf) + "&v=" + (T.data.pdfAt || ""))}" target="_blank" rel="noopener">פתיחת ה-PDF של הטיוטה</a>` : "";
    const table = T.edit ? tbTableHTML(T) : `<p class="hint">בטיוטה אין rubric.json: אין טבלה לערוך. אפשר לאשר אותה כמו שהיא אם היא נבנתה מהחומר שיובא.</p>`;
    const wait = rmOpen(r).length;
    const jump = wait || rmRoundJob(r) ? `<div class="banner" role="status">${ICON.info || ""}<div>${wait ? `${wait === 1 ? "הערה אחת" : `${wait} הערות`} על המחוון ${wait === 1 ? "מחכה" : "מחכות"} לטיפול, מתחת לטבלה.` : "סבב ההערות מתחת לטבלה."} <button type="button" class="btn secondary small" data-act="rm-jump">להערות</button></div></div>` : "";
    return `${head}${notes}${standing}${diffLine}${jump}
      <div class="tb-bar"><span class="${d.rendered ? "hint" : "warn-text"}">${d.rendered ? ICON.check + "ה-PDF נבנה מהטבלה כמו שהיא" : ICON.warn + "ה-PDF לא נבנה מהטבלה כמו שהיא"}</span>${pdf}
        <span id="tb-dirty" class="warn-text" ${tbDirty() ? "" : "hidden"}>יש שינויים שלא נשמרו<button type="button" class="btn ghost small" data-act="tb-revert">ביטול השינויים</button></span>
        <button class="btn secondary small" data-act="tb-save" ${busy || !T.edit ? "disabled" : ""}>${S.rb.busy === "save" ? `${ICON.spin}שומרים ובונים את ה-PDF…` : "שמירה"}</button>
        ${d.rendered || !T.edit ? "" : `<button class="btn ghost small" data-act="tb-render" ${busy ? "disabled" : ""}>${S.rb.busy === "render" ? `${ICON.spin}בונים את ה-PDF…` : "בניית ה-PDF מחדש"}</button>`}</div>
      <div ${T.loading ? "inert" : ""}>${table}</div>
      <div id="tb-float" class="tb-float" role="group" aria-label="שינויים שלא נשמרו" ${tbDirty() ? "" : "hidden"}><span>יש שינויים שלא נשמרו בטבלה</span>
        <button class="btn primary small" data-act="tb-save" ${busy ? "disabled" : ""}>${S.rb.busy === "save" ? `${ICON.spin}שומרים ובונים את ה-PDF…` : "שמירה"}</button><button class="btn ghost small" data-act="tb-revert" ${busy ? "disabled" : ""}>ביטול השינויים</button></div>${rbRemarksHTML(r)}${rbApproveFoot(r, T)}`;
  }
  function rbApproveFoot(r, T) {
    const gates = NM.approveGates({ ...r, table: T && T.data });
    const blocked = gates.some((g) => g.blocking) || tbDirty() || !!S.rb.busy;
    const dirty = tbDirty() ? [{ text: "יש שינויים שלא נשמרו: שומרים לפני האישור", blocking: true }] : [];
    return `<div class="tb-gates">${[...dirty, ...gates].map((g) => `<p class="${g.blocking ? "warn-text" : "hint"}" style="margin:4px 0">${g.blocking ? ICON.warn : ICON.check} ${esc(g.text)}</p>`).join("")}</div>
      ${rbJobError(r)}
      <p class="hint" style="margin:6px 0">${esc(NM.publishNote(r.skill))}</p>
      <div class="rb-foot"><button class="btn ghost small" data-act="rb-discard" ${S.rb.busy ? "disabled" : ""}>זריקת הטיוטה</button>
        <button class="btn ghost" data-act="rb-step" data-step="samples" ${S.rb.busy ? "disabled" : ""}>← ל-5 עבודות לדוגמה</button>
        <button class="btn primary" data-act="rb-approve" ${blocked ? "disabled" : ""}>אישור המחוון ובניית סקיל הבדיקה</button></div>`;
  }
  // ---------- remarks on the rubric and the remark round (rubric/remarks.py, rubric/rounds.py; POST api/new/rubric/remark, round, patches) ----------
  const rmOpen = (r) => ((r.remarks || {}).open || []);
  const rmPicked = (r) => rmOpen(r).filter((x) => !S.rm.off[x.id]).map((x) => x.id);
  const rmTicks = (n) => (S.rm.ticks[n] = S.rm.ticks[n] || {});
  const rmRoundJob = (r) => (r.job && r.job.kind === "round" ? r.job : null);
  function rmRoundHTML(rd, busy) {
    const left = NM.patchesLeft(rd), ticks = rmTicks(rd.n), chosen = left.filter((i) => ticks[i]).length;
    const patches = (rd.patches || []).map((p, i) => {
      const done = (rd.accepted || []).includes(i);
      return `<label class="rm-patch ${done ? "done" : ""}"><input type="checkbox" data-rm-tick="${esc(rd.n)}:${i}" ${done || ticks[i] ? "checked" : ""} ${done || busy ? "disabled" : ""}>
        <span dir="auto">${pretty(NM.patchLine(p))}</span>${done ? `<span class="tag ok">נכנס לטיוטה</span>` : ""}</label>`;
    }).join("");
    const asks = (rd.questions || []).map((q) => `<li dir="auto">${pretty(q)}</li>`).join("");
    return `<div class="dl-card rm-round" data-rm-round="${esc(rd.n)}">
      <div class="dl-head"><b>סבב ${esc(rd.n)}</b><span class="hint">${esc(rd.by || "")}${rd.at ? `, ${esc(when(rd.at))}` : ""} · ${plural((rd.remarks || []).length, "הערה אחת", "הערות")}</span></div>
      ${(rd.withoutPages || []).length ? `<p class="hint">הסבב רץ בלי העמודים של עבודות ${esc(rd.withoutPages.join(", "))}: אי אפשר לקרוא אותם במחשב הזה.</p>` : ""}
      <details data-fold="round-${esc(rd.n)}" ${S.folds[`round-${rd.n}`] ? "open" : ""}><summary>מה אמרו הקולות</summary><p class="dl-text" dir="auto" style="white-space:pre-line">${pretty(rd.voices || "")}</p></details>
      ${patches ? `<div class="rm-patches" role="group" aria-label="תיקונים מוצעים">${patches}</div>
        <div class="rb-acts"><button class="btn primary small" data-act="rm-apply" data-n="${esc(rd.n)}" ${busy || !chosen ? "disabled" : ""}>${S.rb.busy === "patches" ? `${ICON.spin}מחילים ובונים את ה-PDF…` : `החלת התיקונים שסומנו${chosen ? ` (${chosen})` : ""}`}</button>
          <span class="hint">רק מה שסימנתם נכנס לטיוטה, וה-PDF נבנה מחדש (כ-10 שניות).</span></div>` : `<p class="hint">הוועדה לא הציעה תיקונים לטבלה.</p>`}
      ${asks ? `<h5 style="margin:10px 0 4px">שאלות אליכם (לא תיקונים: הניקוד של סעיף משתנה רק בטבלה שלמעלה)</h5><ul class="rm-asks">${asks}</ul>` : ""}</div>`;
  }
  function rbRemarksHTML(r) {
    const R = r.remarks || {}, open = rmOpen(r), job = rmRoundJob(r), running = !!(job && job.running), busy = !!S.rb.busy || running;
    const picked = rmPicked(r), why = NM.remarkCheck(S.rm.text);
    const jobError = job && !job.running && job.error ? `<div class="banner warn" role="alert">${ICON.warn}<div style="white-space:pre-line">${esc(job.limit ? "המכסה של Claude נגמרה. " : "")}${esc(job.error)}</div></div>` : "";
    const list = open.map((x) => `<li class="rm-item"><label><input type="checkbox" data-rm-pick="${esc(x.id)}" ${S.rm.off[x.id] ? "" : "checked"} ${busy ? "disabled" : ""}>
        <span dir="auto">${esc(x.text)}</span></label>
        <button class="icon-act" data-act="rm-del" data-id="${esc(x.id)}" ${busy ? "disabled" : ""} title="הסרת ההערה" aria-label="הסרת ההערה">${ICON.close}</button>
        <small class="muted">${esc([NM.remarkWhere(x), NM.remarkSource(x.source), x.by].filter(Boolean).join(" · "))}</small></li>`).join("");
    const rounds = (r.rounds || []).slice().reverse().filter((rd, i) => i < 3 || NM.patchesLeft(rd).length).map((rd) => rmRoundHTML(rd, busy)).join("");
    return `<div class="rm-box" role="group" aria-label="הערות על המחוון">
      <h4 style="margin:16px 0 6px">הערות על המחוון</h4>
      ${R.error ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(R.error)}</div></div>` : ""}${r.roundsError ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(r.roundsError)}</div></div>` : ""}
      ${rmWaiting(asg(S.rb.aid) || {}).length ? `<div class="banner warn" role="status">${ICON.warn}<div>${rmWaiting(asg(S.rb.aid)).length === 1 ? "הערה אחת שנכתבה בבדיקה עוד לא נשלחה" : `${rmWaiting(asg(S.rb.aid)).length} הערות שנכתבו בבדיקה עוד לא נשלחו`}:
        ${rmWaiting(asg(S.rb.aid)).map((b) => `<span dir="auto">"${esc(b.text.slice(0, 60))}"</span>`).join(", ")}
        <button class="btn secondary small" data-act="rm-flush">שליחה עכשיו</button></div></div>` : ""}
      ${running ? `<div class="banner" role="status">${ICON.spin}<div id="rb-job-line">${esc(NM.jobLine(job) || "הוועדה בסבב הערות…")}</div></div>` : ""}${jobError}
      ${open.length ? `<ul class="rm-list">${list}</ul>` : `<p class="hint">אין הערות פתוחות. הערות מגיעות מהבדיקה (עריכת ציון שמסומנת "זו הערה למחוון"), מעבודות לדוגמה, או מהתיבה כאן.</p>`}
      <div class="rm-add">
        <label class="tb-note">הערה חדשה על המחוון<textarea class="tb-in" id="rm-text" rows="2" dir="auto" maxlength="${NM.REMARK_MAX}" data-rm="text" placeholder="מה לשנות במחוון, ולמה">${esc(S.rm.text)}</textarea></label>
        <div class="row-start" style="gap:8px"><select class="tb-in" data-rm="q" aria-label="שאלה" style="max-width:220px"><option value="">כל המטלה</option>${NM.keyQuestions(cur()).map((q) => `<option value="${esc(q.label)}" ${q.label === S.rm.q ? "selected" : ""}>${esc(q.label)}</option>`).join("")}</select>
          <input class="tb-in" data-rm="letter" value="${esc(S.rm.letter)}" placeholder="סעיף" aria-label="סעיף" style="max-width:80px">
          <button class="btn secondary small" data-act="rm-add" ${busy || why ? "disabled" : ""} title="${esc(why)}">הוספת הערה</button></div></div>
      <div class="rb-acts"><button class="btn primary" data-act="rm-round" ${busy || !picked.length || r.imported ? "disabled" : ""}>לכנס את הוועדה${picked.length ? ` (${picked.length})` : ""}</button>
        <span class="hint">${r.imported ? esc(NM.REIMPORT_LINE) : `${esc(NM.ROUND_COST)} מהמנוי של Claude שלך. לפני הסבב תתבקשו לאשר.`}</span></div>
      ${rounds}</div>`;
  }
  // ---------- five sample works graded by the draft (rubric/samples.py; GET/POST api/new/rubric/samples; item 19) ----------
  // the results of the last run on this computer (by work number only); read when the phase shows and again when a run ends
  async function smLoad(A) {
    const keep = S.sm.aid === A.id;
    S.sm = { aid: A.id, data: keep ? S.sm.data : null, error: "", loading: true, open: keep ? S.sm.open : null, text: keep ? S.sm.text : {}, run: keep && S.sm.run };
    const M = S.sm;
    try { M.data = await NA.samples(A); }
    catch (e) { M.error = NA.describeError(e); }
    finally { if (S.sm === M) { M.loading = false; if (route() === "rubric") render(); } }
  }
  // the pages of a sample work (GET api/pages, the submission as it is in the folder; the marked PDF stays on the computer that graded)
  function smPages(A, n) {
    const key = workKey(A.id, n), known = S.pages[key];
    if (known !== undefined) return known;
    S.pages[key] = null;
    NA.pages(pagesQ(A, n)).then(
      (r) => { S.pages[key] = pagesFrom(r); },
      (e) => { S.pages[key] = { n: 0, sizes: [], v: "", error: NA.describeError(e) }; },
    ).then(() => { if (route() === "rubric" && S.sm.open === n) render(); });
    return null;
  }
  // why a run cannot start here now, in one line ("" = it may)
  function smBlock(r, n) {
    if (!n) return "אין עבודות לבדוק: עוד לא נמשכו עבודות";
    if (readyStep().step !== "ok") return "Claude Code לא מוכן במחשב הזה (למעלה)";
    if (r.lock) return "מחשב אחר עובד עכשיו על המחוון של המטלה";
    return S.rb.busy ? "רגע, הפעולה הקודמת עוד רצה" : "";
  }
  function rbSamplesHTML(r) {
    const A = cur(), M = S.sm, sv = r.samples || {}, j = r.job || {};
    const head = rbDraftHTML(r, "עבודות (קודם כול כאלה שהבנייה לא קראה) נבדקות כאן לפי הטיוטה, בדיוק כמו שהבדיקה תבדוק אותן אחרי האישור. שום ציון לא נשמר ושום דבר לא נכתב לתיקיית המטלה.");
    if (j.running && j.kind === "samples") {
      const line = j.message || "בודקים עבודות לדוגמה…";
      const bar = j.total ? `<progress max="${esc(j.total)}" value="${esc(j.current)}" aria-label="${esc(line)}"></progress>` : "";
      const stop = S.rb.stopAsked ? `<p class="hint">העצירה התבקשה: העבודות שכבר התחילו מסתיימות ונשמרות, ואחרות לא מתחילות.</p>`
        : `<div class="rb-acts"><button class="btn secondary small" data-act="sm-stop" ${S.rb.busy ? "disabled" : ""}>עצירה</button></div>`;
      return `${head}<div class="banner" role="status">${ICON.spin}<div>${esc(line)}</div></div>${bar}${stop}
        <p class="hint">אפשר לצאת מהעמוד: הבדיקה ממשיכה, והדף מתעדכן כשחוזרים.</p>`;
    }
    const data = A && M.aid === A.id ? M.data : null, results = (data && data.results) || [];
    const open = M.open && results.find((x) => x.number === M.open);
    if (open) return smWorkHTML(A, r, open);
    const rows = NM.sampleRows(results), next = sv.next || [], why = smBlock(r, next.length);
    const failed = Object.entries(sv.failed || {});
    const ran = NM.sampleRunState(sv, j);
    const notes = [
      ran === "touched" ? `<div class="banner warn" role="alert">${ICON.warn}<div><b>התוצאות נשמרו, אבל בזמן הריצה משהו שינה את קבצי הבדיקה של העבודות האלה</b> (ציון, הערות, קובץ מסומן או "לקחתי"; אולי בדיקה אמיתית שלהן, כאן או במחשב אחר). כדאי לבדוק מה השתנה, או לבדוק שוב.</div></div>` : "",
      ran === "error" ? `<div class="banner warn" role="alert">${ICON.warn}<div>הבדיקה האחרונה לא הסתיימה: ${esc(sv.error || j.error)}</div></div>` : "",
      ran === "interrupted" ? `<div class="banner warn" role="alert">${ICON.warn}<div><b>הריצה נקטעה</b> לפני שכל העבודות נבדקו (המחשב נסגר או נרדם, או שהמערכת הופעלה מחדש). מוצגות רק העבודות שנבדקו; אפשר לבדוק שוב.</div></div>` : "",
      M.error ? `<div class="banner warn" role="alert">${ICON.warn}<div>העבודות לדוגמה לא נקראו: ${esc(M.error)}</div></div>` : "",
      rows.length && sv.older ? `<div class="banner warn">${ICON.warn}<div>הטיוטה השתנתה מאז שהעבודות האלה נבדקו, ולכן הציונים כאן לפי טיוטה קודמת. אפשר לבדוק שוב.</div></div>` : "",
      failed.length ? `<p class="hint">לא נבדקו: ${failed.map(([n, e]) => `עבודה ${esc(n)} (${esc(e)})`).join(" · ")}</p>` : "",
      ran === "stopped" ? `<p class="hint">הבדיקה נעצרה לפני שכל העבודות נבדקו.</p>` : "",
    ].join("");
    const grid = M.loading && !data ? `<div class="banner">${ICON.spin}<div>קורא את העבודות לדוגמה…</div></div>`
      : rows.length ? `<div class="banner" style="margin-bottom:12px">${ICON.check}<div>בדיקת ניסיון: ${rows.length === 1 ? "עבודה אחת נבדקה" : `${rows.length} עבודות נבדקו`} לפי הטיוטה${sv.by ? `, ${esc(sv.by)}` : ""}${sv.at ? ` ב-${esc(when(sv.at))}` : ""}. לוחצים על עבודה כדי לראות אותה עם הסימונים.</div></div>
        <div class="samples">${rows.map((x) => {
          const res = results.find((y) => y.number === x.number) || {};
          return `<button type="button" class="sample" data-act="sm-open" data-n="${esc(x.number)}" aria-label="עבודה ${esc(x.number)}, ציון ${esc(num(x.grade))}">
            <span class="sn">עבודה ${esc(x.number)}</span><span class="sg num">${esc(num(x.grade))}<small> / ${esc(num(res.max_grade ?? 100))}</small></span>
            <span class="ss">${x.flagged ? "⚑ " : ""}${x.notes === 1 ? "הערה אחת" : `${x.notes} הערות`} · לפתוח</span></button>`;
        }).join("")}</div>`
      : `<p class="lead-line" style="margin:0 0 6px">עוד לא נבדקו עבודות לדוגמה לפי הטיוטה הזו.</p>`;
    const run = `<div class="rb-run" style="margin-top:14px">
        ${next.length ? `<p class="hint" style="margin:0">${rows.length ? "ריצה חדשה תחליף את הקודמת. " : ""}ייבדקו ${next.length === 1 ? "עבודה" : `${next.length} עבודות`}: ${next.map((n) => `<span class="num">${esc(n)}</span>`).join(", ")}</p>
        ${NM.samplesSeenLine(sv) ? `<p class="hint">${esc(NM.samplesSeenLine(sv))}</p>` : ""}
        <p class="hint">עלות: <b><bdi>${esc(NM.SAMPLE_COST)}</bdi></b>, מהמנוי של Claude שלך (נשאלים לפני).</p>` : ""}
        <div class="rb-acts"><button class="btn ${rows.length ? "secondary" : "primary"}" data-act="sm-run" ${why ? `disabled title="${esc(why)}"` : ""}>${rows.length ? "לבדוק שוב" : `לבדוק ${next.length === 1 ? "עבודה אחת" : `${next.length} עבודות`} לדוגמה`}</button>${why ? `<span class="hint" style="margin:0">${esc(why)}</span>` : ""}</div></div>`;
    return `${head}${notes}${grid}${run}${rbStepFoot([["dilemmas", "← חזרה לדילמות"], ["approve", rows.length ? "המשך לאישור" : "דלג לאישור", !!rows.length]])}`;
  }
  // one sample work, read only: its pages with the marks of the draft's grading, the points per question, and under each question
  // "מה לא נכון כאן?", a remark on the rubric (source "sample") that waits in the approve step for the next round
  function smWorkHTML(A, r, res) {
    const M = S.sm, pg = smPages(A, res.number), qs = res.questions || [], pts = res.points || [];
    const marks = NM.sampleMarks(res), labels = qs.map((q) => q.label);
    const qName = (part) => (part && labels.includes(part) ? part : part || "בלי סעיף");
    const markHTML = (x) => `<div class="mk" style="${boxStyle(x.m)}" title="${esc(x.m.text)}"><b>${x.n}</b></div>`;
    const noteCard = (x) => {
      const ded = Number(x.m.deduct) || 0;
      return `<div class="note"><div class="note-top"><span class="note-n">${x.n}</span><span class="note-q">${esc(qName(x.m.part))}</span>
        <span class="note-ded ${ded ? "" : "zero"}">${ded ? `−${num(ded)}` : "בלי הורדה"}</span></div><p>${esc(x.m.text) || `<span class="muted">(בלי טקסט)</span>`}</p></div>`;
    };
    const imgOf = (p) => NA.pageUrl({ ...pagesQ(A, res.number), page: p, v: pg.v });
    const onPage = (p) => marks.filter((x) => x.page === p);
    const pagesHTML = pg === null ? `<div class="rv-page loading">${ICON.spin}טוען את העבודה…</div>`
      : pg.error ? `<div class="rv-page empty">העמודים לא נטענו: ${esc(pg.error)}</div>`
      : !pg.n ? `<div class="rv-page empty">אין בהגשה עמודים שאפשר להציג.</div>`
      : Array.from({ length: pg.n }, (_, k) => k + 1).map((p) => {
        const size = pg.sizes[p - 1];
        return `<div class="wk-page">
          <div class="paper real"><img src="${esc(imgOf(p))}" alt="עבודה ${esc(res.number)}, עמוד ${p}" ${p === 1 ? 'fetchpriority="high"' : 'loading="lazy"'} draggable="false"${size ? ` style="aspect-ratio:${size[0]} / ${size[1]}"` : ""}>
            ${onPage(p).map(markHTML).join("")}</div>
          <div class="notes">${pg.n > 1 ? `<div class="page-no">עמוד ${p} מתוך ${pg.n}</div>` : ""}${onPage(p).map(noteCard).join("") || `<div class="notes-empty">אין הערות בעמוד ${p}</div>`}</div>
        </div>`;
      }).join("");
    const stray = pg && !pg.error ? marks.filter((x) => !(x.page >= 1 && x.page <= pg.n)) : [];
    const qCards = qs.map((q, i) => {
      const t = M.text[smKey(i)] || "", why = NM.remarkCheck(t), lost = pts[i] != null && Number(pts[i]) < Number(q.points);
      const comment = (res.comments || [])[i], unsure = (res.unsure || [])[i];
      return `<div class="note" style="border-inline-start-color:${lost ? "var(--red)" : "var(--ok)"}">
        <div class="note-top"><span class="note-q"><b>${esc(q.label)}</b></span><span class="num" dir="ltr">${esc(num(pts[i]))}/${esc(num(q.points))}</span>${unsure ? `<span class="note-who">לא בטוח</span>` : ""}</div>
        ${comment ? `<p>${esc(comment)}</p>` : ""}
        ${rmOpen(S.rb.data || {}).filter((x) => x.source === "sample" && x.number === res.number && x.q === q.label).map((x) => `<p class="hint" dir="auto">${ICON.check} ההערה שלכם: ${esc(x.text)}</p>`).join("")}
        <label class="tb-note">מה לא נכון כאן?<textarea class="tb-in" rows="2" dir="auto" maxlength="${NM.REMARK_MAX}" data-sm-q="${i}" placeholder="מה במחוון צריך להשתנות כדי שהסעיף ייבדק נכון, ולמה">${esc(t)}</textarea></label>
        <div class="rb-acts" style="margin-top:6px"><button class="btn secondary small" data-act="sm-remark" data-i="${i}" ${why || S.rb.busy ? "disabled" : ""} title="${esc(why)}">הוספה להערות על המחוון</button></div></div>`;
    }).join("");
    return `<div class="wk-head">
        <button type="button" class="wk-back" data-act="sm-back">${ICON.back}לכל העבודות לדוגמה</button>
        <h1>עבודה ${esc(res.number)}</h1><span class="st todo">לפי הטיוטה, לקריאה בלבד</span>
        <span class="num" dir="ltr" style="margin-inline-start:auto;font-weight:700">${esc(num(res.grade))} / ${esc(num(res.max_grade ?? 100))}</span>
      </div>
      <p class="hint" style="margin:0 0 10px">כך הבדיקה תבדוק את העבודה הזו אחרי שהטיוטה תאושר. הציון לא נשמר בשום מקום. משהו לא נכון? כותבים מתחת לסעיף, וזה נכנס להערות על המחוון שבשלב האישור.</p>
      ${res.review || res.not_graded ? `<div class="rv-issue" style="margin-bottom:10px"><span class="rv-kind">⚑ הבדיקה הייתה שולחת אותה לאדם</span><p>${esc(res.not_graded || res.review)}</p></div>` : ""}
      ${res.feedback ? `<p class="hint" style="margin:0 0 10px"><b>משוב:</b> ${esc(res.feedback)}</p>` : ""}
      <div class="notes" style="margin-bottom:12px">${qCards}</div>
      <div class="wk-pages">${pagesHTML}${stray.length ? `<div class="notes"><div class="page-no">הערות בלי מקום בעמודים</div>${stray.map(noteCard).join("")}</div>` : ""}</div>
      ${rbStepFoot([["approve", "המשך לאישור", true]])}`;
  }
  const smRun = () => {
    const r = S.rb.data || {}, next = (r.samples || {}).next || [];
    if (smBlock(r, next.length) || !confirm(NM.samplesAsk(next.length))) return;
    rbDo("samples", async (A) => { await NA.rubricSamples(A, next); S.rb.stopAsked = false; S.sm.open = null; toast("הבדיקה התחילה. אפשר לצאת מהעמוד."); });
  };
  const smStop = () => rbDo("stop", async (A) => {
    const got = await NA.rubricStop(A);
    S.rb.stopAsked = !!got.stopped;
    toast(got.stopped ? "העצירה התבקשה: העבודות שכבר התחילו מסתיימות ונשמרות." : "שום בדיקה לא רצה כאן.", got.stopped ? undefined : ICON.warn);
  });
  const smKey = (i) => `${S.sm.open}|${i}`;                             // a remark typed belongs to its work and its question
  function smRemark(i) {
    const A = cur(), res = ((S.sm.data || {}).results || []).find((x) => x.number === S.sm.open), q = res && (res.questions || [])[i];
    if (!A || !res || !q || S.rb.busy) return;
    const key = smKey(i), text = S.sm.text[key] || "", why = NM.remarkCheck(text);
    if (why) { toast(why, ICON.warn); return; }
    const body = NM.remarkBody(A, { text, number: res.number, q: q.label }, "sample");
    rbDo("remark", async () => { await NA.addRemark(body); S.sm.text[key] = ""; toast("ההערה נוספה להערות על המחוון, והיא מחכה בשלב האישור."); });
  }
  async function rmAdd() {
    const A = cur();
    if (!A || S.rb.busy) return;
    const why = NM.remarkCheck(S.rm.text);
    if (why) { toast(why, ICON.warn); return; }
    const body = NM.remarkBody(A, S.rm, "rubric");
    await rbDo("remark", async () => { await NA.addRemark(body); S.rm.text = ""; toast("ההערה נוספה."); });
  }
  const rmDel = (id) => {
    if (!confirm("להסיר את ההערה? היא לא תגיע לוועדה.")) return;
    rbDo("remark", async (A) => { await NA.removeRemark(A, id); toast("ההערה הוסרה."); });
  };
  const rmRound = () => {
    const ids = rmPicked(S.rb.data || {});
    if (!ids.length || !confirm(NM.roundAsk(ids.length))) return;
    rbDo("round", async (A) => { await NA.rubricRound(A, ids); toast("הסבב התחיל. אפשר לצאת מהעמוד."); });
  };
  const rmApply = (n) => {
    const idx = NM.patchesLeft(((S.rb.data || {}).rounds || []).find((x) => x.n === n)).filter((i) => rmTicks(n)[i]);
    if (!idx.length) return;
    if (tbDirty()) { toast("יש שינויים שלא נשמרו בטבלה: שומרים אותם לפני שמחילים תיקונים.", ICON.warn); return; }
    const card = () => document.querySelector(`[data-rm-round="${n}"]`), was = card() && card().getBoundingClientRect().top;
    rbDo("patches", async (A) => {
      const got = await NA.acceptPatches(A, n, idx);
      idx.forEach((i) => delete rmTicks(n)[i]);
      await tbLoad(A);                                          // the table changed: read it again
      const lastBad = (got.lines || []).find((l) => String(l).startsWith("ה-PDF לא נבנה"));
      toast(lastBad ? `התיקונים נכנסו לטיוטה. ${lastBad}` : `${idx.length === 1 ? "תיקון אחד נכנס" : `${idx.length} תיקונים נכנסו`} לטיוטה וה-PDF נבנה מחדש.`, lastBad ? ICON.warn : undefined);
    }).then(() => { if (card() && was != null) window.scrollBy(0, card().getBoundingClientRect().top - was); });   // the rows added above push the round down: the person stays at it
  };
  // Remarks waiting to be sent ("זו הערה למחוון" of an edited grade, or a box that failed): kept in this browser (localStorage), whole, with the
  // course, the assignment, the work's number, the question and the source "review", so a refusal (a conflict copy, a computer that
  // is off the network) loses nothing and a retry scrubs with that work's names exactly as the first try. Sent again whenever the
  // rubric screen opens, after the next save, and by the button of the remarks panel.
  const rmQueue = () => store.get("pendingRemarks", []);
  const rmWaiting = (A) => NM.pendingFor(rmQueue(), A.courseFolder, A.folder);
  let rmFlushing = false;
  async function rmFlush(quiet) {
    if (rmFlushing) return;
    rmFlushing = true;
    try {
      let sent = 0, failed = "";
      for (const b of rmQueue()) {
        let status = 200, data = {};
        try { await NA.addRemark(b); sent++; }
        catch (e) {
          status = e.status; data = e.data || {};
          if (status === 400 && data.kind === "content") toast(`ההערה על המחוון נדחתה ולכן לא תישלח שוב: ${NA.describeError(e)}`, ICON.warn);
          else failed = NA.describeError(e);
        }
        store.set("pendingRemarks", NM.pendingAfterSend(rmQueue(), b, status, data));    // the decision (keep or drop) is NM's
      }
      if (sent) toast(sent === 1 ? "ההערה על המחוון נשלחה לצוות." : `${sent} הערות על המחוון נשלחו לצוות.`);
      if (failed && !quiet) toast(`ההערה על המחוון עוד לא נשלחה: ${failed}. היא נשמרת כאן ונשלחת שוב בפתיחת מסך המחוון.`, ICON.warn);
    } finally { rmFlushing = false; }
  }
  function rmQueueAdd(body) {
    store.set("pendingRemarks", NM.pendingAdd(rmQueue(), body));
    return rmFlush(false);
  }
  // an action of this screen that asks the server and then reads the state again
  // a step opens from its top: the one before it may be thousands of pixels long
  const rbTop = () => { const p = route() === "rubric" && document.querySelector(".rb-panel"); if (p && p.getBoundingClientRect().top < 0) window.scrollTo(0, Math.max(0, p.getBoundingClientRect().top + window.scrollY - barHeight() - 12)); };
  const barHeight = () => { const b = document.querySelector(".topbar"); return b ? b.getBoundingClientRect().height : 0; };
  async function rbDo(label, fn, after) {
    const A = cur();
    if (!A || S.rb.busy) return;
    S.rb.busy = label; render();
    try { await fn(A); if (after) await after(A); }
    catch (e) { toast(NA.describeError(e), ICON.warn); }
    finally { S.rb.busy = ""; clearTimeout(S.rb.timer); await rbRead(A, true); }
  }
  const tbSave = () => rbDo("save", async (A) => {
    const T = S.rb.tb;
    try {
      const got = await NA.saveTable(A, T.edit);
      toast(got.rendered ? "הטבלה נשמרה וה-PDF נבנה." : "הטבלה נשמרה, אבל ה-PDF לא נבנה.", got.rendered ? undefined : ICON.warn);
      await tbLoad(A);
      S.rb.tb.msg = { error: got.rendered ? "" : got.error, warnings: got.warnings || [] };
    } catch (e) {
      T.msg = { error: NA.describeError(e), warnings: [] };
    }
  });
  const tbRender = () => rbDo("render", async (A) => {
    const got = await NA.renderTable(A);
    await tbLoad(A);
    S.rb.tb.msg = { error: got.rendered ? "" : got.error, warnings: [] };
    toast(got.rendered ? "ה-PDF נבנה." : "ה-PDF לא נבנה.", got.rendered ? undefined : ICON.warn);
  });
  // approve; a 409 with pointsChange asks for a yes that names the count of works, and sends again with it
  const rbApprove = () => rbDo("approve", async (A) => {
    let sent;
    try { sent = await NA.approve(A); }
    catch (e) {
      const pc = e && e.status === 409 && e.data && e.data.pointsChange;
      if (!pc) throw e;
      if (!confirm(NM.pointsAsk(pc))) return;
      sent = await NA.approve(A, pc.count);
    }
    S.rb.tb = null;
    toast("האישור התחיל: מוסרים את המחוון.");
    return sent;
  }).then(rbTop);
  const rbOpen = () => rbDo("open", async (A) => { await NA.openDraft(A); S.rb.tb = null; toast("נפתחה טיוטה מהמחוון המאושר."); });
  const rbDiscard = () => {
    if (!confirm(NM.discardAsk(S.rb.data))) return;      // with how many remarks its rounds handled come back open (Ruling F3)
    rbDo("discard", async (A) => {
      const got = await NA.discard(A);
      S.rb.tb = null;
      const n = Number(got && got.reopened) || 0;
      toast(n ? `הטיוטה נזרקה. ${n === 1 ? "הערה אחת חזרה" : `${n} הערות חזרו`} להיות פתוחות.` : "הטיוטה נזרקה.");
    });
  };
  // Claude Code of this computer (item 1's readiness panel, the same one the grading page shows) where a build may be started
  function rbReadyHTML(A) {
    const ph = S.rb.data && S.rb.aid === A.id ? NM.rubricPhase(S.rb.data) : "";
    return ["start", "interrupted", "importing", "samples"].includes(ph) || (S.rb.data && S.rb.data.imported && ["delivered", "approved"].includes(ph)) ? readyPanelHTML(A, "build") : "";
  }
  function rbHTML(A) {
    const R = S.rb;
    if (!R.data) {
      return panel("מחוון חדש", `<div class="panel-body">${R.error ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(R.error)}</div></div>`
        : `<div class="banner">${ICON.spin}<div>קורא את מצב המחוון…</div></div>`}</div>`);
    }
    const r = R.data, phase = NM.rubricPhase(r), P = RUBRIC_PHASES[phase];
    const bad = r.draft && r.draft.error
      ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(r.draft.error)}<br><small>אם הקובץ לא נקרא גם אחרי שהסנכרון נגמר, צריך לזרוק את הטיוטה.</small></div>${rbDiscardBtn()}</div>`
      : r.draft && r.draft.orphan
        ? `<div class="banner warn" role="alert">${ICON.warn}<div>בתיקיית הטיוטה יש קבצים בלי קובץ מצב: אולי OneDrive עוד מביא אותה ממחשב אחר, ואולי פתיחה שנקטעה.<br><small>אחרי שהסנכרון נגמר, אפשר לזרוק אותה.</small></div>${rbDiscardBtn()}</div>` : "";
    return panel(P.title, `<div class="panel-body">${rbStepsHTML(phase, r)}${bad}${P.body(r)}${TEX_PHASES.includes(phase) ? rbTexHTML(r) : ""}</div>`,
      { lg: P.lg, cls: "rb-panel" });
  }
  function rubricPanel(A) {
    const rubric = A.rubric || [], total = rubric.reduce((p, q) => p + (Number(q.points) || 0), 0);
    const rows = rubric.map((q) => `<div class="rubric-row">
        <span class="rq">${esc(q.label)}</span>
        <span class="rpts"><b class="num">${esc(q.points)}</b><span>נק׳</span></span>
        <span>${q.criteria ? esc(q.criteria) : ""}</span></div>`).join("");
    const body = A.noRubric ? `<div class="banner warn">${ICON.warn}<div><b>אין מחוון, ולכן אין ציונים.</b> ${esc(A.noRubric)}</div></div>`
      : rubric.length ? `${rows}<div class="total-line"><span>סך הכל</span><span class="num">${total} נק׳</span></div>`
      : `<p class="lead-line">${A.officialKey ? "אין מחוון בקובץ המטלה: הניקוד לכל שאלה מגיע מהמכוון של המרצה." : "עוד אין מחוון למטלה הזו."}</p>`;
    return panel("המחוון", `<div class="panel-body">${body}
        <p class="hint">כך הבדיקה קוראת את המחוון מהקובץ Assignment details.json שבתיקיית המטלה. ${esc(RUBRIC_RULE)}</p>
        <p class="hint">בונים מחוון ומשנים אותו בחלון שלמעלה. כשהוא מאושר, הוא מופיע כאן, וגם <a class="link" href="../">באתר הנוכחי</a>.</p>
        <p class="hint"><a class="link" href="#details">פרטי המטלה</a>: הסעיפים, הניקוד והציון המרבי, דף התרגיל והפתרון הרשמי.</p></div>`,
      { meta: `${esc(course() ? course().name : "")}, ${esc(A.title)}` });
  }
  // ---------- the team's wording of the questions and solutions (GET/POST api/reference), folded on the rubric page ----------
  const refKey = (label, field) => `${label}|${field}`;
  const refDirty = () => Object.keys(S.ref.edit).length > 0 || !!S.ref.busy;
  // read again each time the page opens, unless a draft waits
  function refForget() { if (!refDirty()) { S.ref.data = null; S.ref.error = ""; S.ref.aid = null; } }
  function refLoad(A) {
    if (S.ref.aid !== A.id) { S.ref = { ...S.ref, aid: A.id, data: null, error: "", edit: {}, busy: "" }; }
    if (S.ref.data || S.ref.error || S.ref.loading) return;
    S.ref.loading = true;
    NA.reference(A).then((r) => { S.ref.data = r; }, (e) => { S.ref.error = NA.describeError(e); })
      .then(() => { S.ref.loading = false; if (route() === "rubric" && S.ref.aid === A.id) render(); });
  }
  function refPanel(A) {
    const R = S.ref, no = mayNot("key");
    const head = `<summary>נוסח השאלות והפתרונות<span class="meta">${esc(A.title)}</span></summary>`;
    let body;
    if (!R.open) body = "";
    else {
      if (R.aid !== A.id || (!R.data && !R.error && !R.loading)) refLoad(A);
      const rows = R.data ? NM.refRows(A, R.data.questions) : [];
      body = `<div class="panel-body"><div class="row-start" style="gap:8px;margin-bottom:8px">${lgBtn("reference")}</div>${lgBox("reference")}
        ${no ? denyBanner(no) : ""}
        ${R.error ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(R.error)}</div></div>`
          : !R.data ? `<div class="banner">${ICON.spin}<div>טוען את הנוסח…</div></div>`
          : !rows.length ? `<p class="lead-line">אין מחוון למטלה הזו, ולכן אין שאלות.</p>`
          : rows.map(refRowHTML).join("")}</div>`;
    }
    return `<details class="panel ref-panel" data-ref-open${S.ref.open ? " open" : ""}>${head}${body}</details>`;
  }
  function refRowHTML(r) {
    if (!r.ref) return `<div class="ref-q"><h4>${esc(r.label)}</h4><p class="muted">השרת לא החזיר נוסח לסעיף הזה.</p></div>`;
    return `<div class="ref-q"><h4>${esc(r.label)}</h4>${NM.REF_FIELDS.map((f) => refFieldHTML(r.label, r.ref, f)).join("")}</div>`;
  }
  function refFieldHTML(label, ref, field) {
    const v = NM.refField(ref, field), k = refKey(label, field), draft = S.ref.edit[k], editing = draft !== undefined, busy = S.ref.busy === k;
    const who = v.team ? `<span class="tag ok">נוסח הצוות${v.team.by ? `: ${esc(v.team.by)}` : ""}${v.team.at ? `, ${esc(when(v.team.at))}` : ""}</span>` : `<span class="tag">נוסח המרצה</span>`;
    const at = `data-label="${esc(label)}" data-field="${esc(field)}"`;
    const restore = v.team ? `<button class="btn ghost small" data-act="ref-restore" ${at} ${busy ? "disabled" : ""}>חזרה לנוסח המרצה</button>` : "";
    if (!editing) {
      return `<div class="ref-f"><div class="ref-fh"><b>${esc(NM.REF_TITLES[field])}</b>${who}</div>
        <div class="ref-text" dir="auto">${v.text ? esc(v.text) : `<span class="muted">אין נוסח</span>`}</div>
        <div class="row-start" style="gap:8px"><button class="btn secondary small" data-act="ref-edit" ${at}>${ICON.pen}עריכה</button>${restore}</div></div>`;
    }
    return `<div class="ref-f editing"><div class="ref-fh"><b>${esc(NM.REF_TITLES[field])}</b>${who}</div>
      <label class="sr" for="ref-t">${esc(NM.REF_TITLES[field])}: ${esc(label)}</label>
      <textarea id="ref-t" rows="5" dir="auto" data-ref-draft="${esc(k)}" style="width:100%;box-sizing:border-box">${esc(draft)}</textarea>
      <p class="hint">נוסחאות בין $...$, שורה חדשה היא שורה חדשה. טקסט ריק מחזיר את נוסח המרצה.</p>
      <div class="row-start" style="gap:8px"><button class="btn primary small" data-act="ref-save" ${at} ${busy ? "disabled" : ""}>${busy ? ICON.spin : ICON.check}שמור</button>
        <button class="btn ghost small" data-act="ref-cancel" ${at}>ביטול</button>${restore}</div></div>`;
  }
  // "שמור" and "חזרה לנוסח המרצה" (text ""): POST api/reference; the answer is the wording as it is now
  async function refSave(A, label, field, text, restored) {
    const k = refKey(label, field);
    if (!A || S.ref.busy) return;
    S.ref.busy = k;
    render();
    try {
      const r = await NA.saveReference(A, label, field, text);
      S.ref.data = r;
      delete S.ref.edit[k];
      toast(restored || !String(text).trim() ? "הנוסח של המרצה חזר." : "הנוסח של הצוות נשמר.");
    } catch (e) {
      toast(`הנוסח לא נשמר: ${NA.describeError(e)}`, ICON.warn);
    } finally {
      S.ref.busy = "";
      render();
    }
  }
  function rubricFileHTML(A) {
    const r = A.rubricFile || {};
    if (!r.pdf) return panel("המחוון (PDF)", `<div class="panel-body"><p class="lead-line" style="margin:0">עוד אין PDF של מחוון למטלה הזו.${r.md === "council" ? ` יש בתיקייה "פדגוגי" Rubric.md ישן, והבדיקה עובדת לפיו בינתיים.` : ""}</p></div>`,
      { end: `<span class="tag warn">אין PDF</span>` });
    const url = NA.fileUrl(r.path);
    const bot = r.md === "rendered" ? "הבדיקה הולכת לפי אותו מחוון (Rubric.md מיוצר מאותו מקור)."
      : r.md === "council" ? "שימו לב: Rubric.md של הבדיקה ישן ולא מאותו מקור." : "אין Rubric.md לבדיקה.";
    return panel("המחוון (PDF)", `<div class="panel-body">
        <p class="lead-line" style="margin:0 0 8px">נבנה ${esc(when(r.pdfAt))}${r.rounds ? (Number(r.rounds) === 1 ? ", אחרי סבב ועדה אחד" : `, אחרי ${esc(r.rounds)} סבבי ועדה`) : ""}. ${bot}</p>
        <a class="btn secondary small" href="${esc(url)}" target="_blank" rel="noopener">${ICON.link}פתח את ה-PDF</a></div>`,
      { end: `<span class="tag ${r.approved ? "ok" : "warn"}">${r.approved ? "מאושר" : "ממתין לאישור"}</span>` });
  }
  // the official key's draft of an assignment: kept in S.key until saved or removed (a draft counts in dirtyDrafts)
  // (one never touched follows the key the system has, which someone else may change meanwhile)
  const keyDraftOf = (A) => (S.key[A.id] && S.key[A.id].changed ? S.key[A.id] : (S.key[A.id] = NM.keyDraft(A)));
  function keyPanel(A) {
    const k = A.officialKey, d = keyDraftOf(A), qs = NM.keyQuestions(A), busy = S.keyBusy === A.id, no = mayNot("key");
    const files = ((k && k.files) || []).map((f) => (f.path
      ? `<a class="btn secondary small" href="${esc(NA.fileUrl(f.path))}" target="_blank" rel="noopener">${ICON.link}${esc(f.name)}</a>`
      : `<span class="tag">${esc(f.name)}</span>`)).join(" ");
    return panel("המכוון של המרצה", `<div class="panel-body" id="official-key">
        <p class="lead-line" style="margin:0 0 10px">${k
          ? `הועלה${k.by ? ` על ידי ${esc(k.by)}` : ""}${k.at ? ` ב-${esc(when(k.at))}` : ""}. כל לחיצה על "בדוק" שולחת אותו ל-Claude עם כל עבודה, והוא גובר על המחוון ועל הפתרון.`
          : "כשהמכוון מגיע מהמרצה, מעלים אותו כאן (PDF, תמונה, Word או טקסט) או מדביקים את הטקסט שלו. מאותו רגע כל בדיקה הולכת לפיו."}</p>
        ${files ? `<div class="row-start" style="margin-bottom:10px;flex-wrap:wrap;gap:6px">${files}</div>` : ""}
        <fieldset class="plain-set" ${no ? "disabled" : ""}>
        <div class="field"><label for="ok-file">${k ? "להחליף בקובץ אחר" : "קובץ המכוון"}</label>
          <input id="ok-file" type="file" accept="${NM.KEY_ACCEPT}" data-key-file>
          ${d.file ? `<p class="hint">נבחר: <b>${esc(d.file.name)}</b> (${Math.ceil(d.file.size / 1024)} KB). יישמר בלחיצה על "שמור".</p>` : ""}
          <p class="hint">PDF ותמונות נשלחים ל-Claude כמו שהם. מ-Word נשלח הטקסט (נוסחאות מורכבות עדיף לשמור כ-PDF).</p></div>
        <div class="field"><label for="ok-text">טקסט המכוון${k && k.files && k.files.length ? " (לא חובה, נוסף לקובץ)" : ""}</label>
          <textarea id="ok-text" rows="6" data-key-text placeholder="אפשר להדביק כאן את המכוון, או הערות נוספות של המרצה לבדיקה">${esc(d.text)}</textarea></div>
        <div class="field"><label>ניקוד לכל שאלה לפי המכוון</label>
          ${qs.length ? qs.map((q) => `<div class="rubric-row">
              <span>${esc(q.label)}${q.points ? `<small class="muted" style="display:block">עכשיו: ${esc(q.points)} נק׳</small>` : ""}</span>
              <span class="rpts"><input type="number" min="0" step="0.5" style="width:80px" data-key-pt="${esc(q.label)}" aria-label="ניקוד ל${esc(q.label)}" value="${esc(d.points[q.label] ?? "")}" placeholder="${esc(q.points || "")}"><span>נק׳</span></span>
            </div>`).join("") : `<p class="muted">למטלה עוד אין רשימת שאלות.</p>`}
          <p class="hint" id="key-hint">${esc(NM.keyHint(A, d))}</p></div>
        </fieldset>
        ${no ? denyBanner(no) : `<div class="row-start" style="gap:8px">
          <button class="btn primary small" data-act="key-save" ${busy ? "disabled" : ""}>${busy ? ICON.spin : ICON.check}${k ? "שמור שינויים" : "שמור מכוון"}</button>
          ${k ? `<button class="btn ghost small" data-act="key-remove" ${busy ? "disabled" : ""}>הוצא את המכוון מהבדיקה</button>` : ""}
        </div>`}</div>`, { end: `<span class="tag ${k ? "ok" : "warn"}">${k ? "פעיל: הבדיקה לפיו" : "עוד לא הועלה"}</span>` });
  }
  // the grading instructions, in this browser under the current site's key (ac:instr.grade): the two sites read each other's
  function instrPanel() {
    const saved = store.get("instr.grade", null), text = saved != null ? saved : NM.GRADE_INSTR;
    return panel("הנחיות לבדיקה", `<div class="panel-body">
        <p class="lead-line">ההנחיות הכלליות שנשלחות ל-Claude עם כל עבודה, יחד עם המחוון. כדאי לכתוב כאן כל מה שהייתם אומרים למתרגל חדש לפני שהוא מתחיל לבדוק. הן נשמרות בדפדפן הזה, באותו מקום שהאתר הנוכחי שומר אותן, ונשלחות בכל לחיצה על "בדוק".</p>
        <label class="sr" for="instr-grade">הנחיות לבדיקה</label>
        <textarea id="instr-grade" data-instr="grade" rows="9" class="instr-text" style="width:100%;box-sizing:border-box">${esc(text)}</textarea>
        <div class="row-end"><button class="btn ghost small" data-act="instr-reset">החזר לברירת המחדל</button></div></div>`,
      { end: `<span class="muted" id="saved-grade">${saved != null ? "נשמר בדפדפן הזה" : "ברירת המחדל"}</span>` });
  }
  // the model, how many in parallel and the official solution, in this browser under the current site's key (ac:claude)
  function claudePanel(A) {
    const c = NM.claudeOf(store.get("claude", null));
    return panel("Claude", `<div class="panel-body">
        <div class="field"><label for="c-model">מודל</label>
          <select id="c-model" dir="ltr" data-claude="model">${NM.GRADE_MODELS.map((m) => `<option ${c.model === m ? "selected" : ""}>${esc(m)}</option>`).join("")}</select>
          <p class="hint">Opus לבדיקה מעמיקה של הוכחות. Haiku לבדיקות מהירות וזולות.</p></div>
        <div class="field"><label for="c-par">עבודות במקביל</label><input id="c-par" type="number" min="1" max="20" value="${esc(c.parallel)}" data-claude="parallel"></div>
        <div class="switch-row"><div><b id="c-sol-l">לצרף את הפתרון הרשמי</b><small>Claude משווה כל עבודה ל-Official solution.pdf של המטלה, אם יש. ${A.solution ? "למטלה הזו יש." : "למטלה הזו עוד אין."}</small></div>
          <span class="switch"><input type="checkbox" id="c-sol" ${c.sendSolution === false ? "" : "checked"} aria-labelledby="c-sol-l" data-claude="sendSolution"><i></i></span></div>
        <p class="hint">נשמר בדפדפן הזה, באותו מקום שהאתר הנוכחי שומר אותו ("חיבור ל-Claude"), ונשלח בכל לחיצה על "בדוק".</p></div>`);
  }
  // "שמור מכוון" / "הוצא את המכוון מהבדיקה": POST api/official-key, as website/app.js saveOfficialKey (the same body,
  // the same question before a removal, the same words after)
  async function saveKey(remove) {
    const A = cur();
    if (!A || S.keyBusy) return;
    const d = keyDraftOf(A);
    if (remove && !confirm(NM.KEY_REMOVE_CONFIRM)) return;
    S.keyBusy = A.id;
    render();
    try {
      const file = !remove && d.file ? { name: d.file.name, data: NM.b64(new Uint8Array(await d.file.arrayBuffer())) } : null;
      await NA.officialKey(NM.keyBody(A, d, { remove, file }));
      delete S.key[A.id];
      await loadFresh();
      toast(remove ? "המכוון הוצא מהבדיקה." : "המכוון נשמר. מעכשיו כל בדיקה הולכת לפיו.");
    } catch (e) {
      toast(`${remove ? "המכוון לא הוצא" : "המכוון לא נשמר"}: ${NA.describeError(e)}`, ICON.warn);
    } finally {
      S.keyBusy = null;
      render();
    }
  }

  function toast(msg, icon = ICON.check) {
    const el = document.createElement("div");
    el.className = "toast";
    el.innerHTML = `${icon}<span>${esc(msg)}</span>`;
    $("#toasts").append(el);
    setTimeout(() => el.remove(), 3600);
  }

  // ---------- השלבים שהאתר הנוכחי מריץ: משיכה, בדיקה והחזרה ----------
  // the current site's choices saved on this computer (website/app.js store: the same origin and keys): how many to
  // grade or take, and what goes with a grading run (the model, the instructions)
  const store = {
    get(k, d) { try { const v = localStorage.getItem("ac:" + k); return v == null ? d : JSON.parse(v); } catch { return d; } },
    set(k, v) { try { localStorage.setItem("ac:" + k, JSON.stringify(v)); } catch {} },
  };
  S.grade.count = store.get("gradeCount", 100);
  S.grade.teamCount = store.get("teamCount", 20);
  const savedGrade = () => ({ claude: store.get("claude", null), instr: store.get("instr.grade", null) });
  const myName = () => (S.me && S.me.name) || "";
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const COPY_POLL_MS = 2000, GRADE_POLL_MS = 2000, PULL_POLL_MS = 1000, SEND_POLL_MS = 2000;
  const asgOf = (course, folder) => (S.state ? S.state.assignments.find((a) => a.courseFolder === course && a.folder === folder) : null);

  // the prototype's stage head (heroHTML), and the steps under it
  function heroHTML(no, title, desc, kind, side, lg) {
    return `<section class="stage-hero" data-state="${kind}">
        <span class="stage-mark lg ${kind === "done" ? "done" : ""}">${kind === "done" ? ICON.check : no}</span>
        <div class="sh-text"><p class="sh-kicker">שלב ${no} מתוך 4 &nbsp;${lgBtn(lg)}</p><h1>${title}</h1><p>${desc}</p></div>
        <div class="sh-side">${side}</div>
      </section>${lgBox(lg, true)}`;
  }
  function runStepsHTML(label, steps) {
    return `<ol class="run-steps" aria-label="${label}">${steps.map(([t, st, note], i) => `<li class="${st}">
        <span class="rs-icon">${st === "done" ? ICON.check : st === "running" ? ICON.spin : `<span>${i + 1}</span>`}</span>
        <span class="rs-text"><b>${t}</b><small>${esc(note || (st === "done" ? "הושלם" : st === "running" ? "רץ עכשיו…" : "ממתין"))}</small></span></li>`).join("")}</ol>`;
  }

  // GET api/health, once (and again from "לנסות שוב"): pullByScript / uploadByScript say the system here pulls and
  // uploads by a pasted script. null while it is asked
  let healthP = null, healthTimer = null;
  function healthOf() {
    if (S.health || S.healthErr || healthP) return S.health;
    healthP = NA.health().then((h) => { S.health = h; S.healthErr = null; if (h.checking || !h.claude) followHealth(); }, (e) => { S.healthErr = e; })
      .finally(() => { healthP = null; render(); });
    return null;
  }
  // while the system still checks Claude Code (checking: true), it is asked again every 2.5 seconds, and "בדוק" waits
  // for the answer only when it says no (website/app.js followHealth). After a "no" every 15 seconds: someone who signs
  // in to Claude Code now can go on without loading the page again
  function followHealth() {
    if (healthTimer) return;
    healthTimer = setTimeout(async () => {
      healthTimer = null;
      const h = await NA.health().catch(() => null);
      if (!h) return;
      const was = S.health, same = was && was.checking === h.checking && was.claudeVia === h.claudeVia;
      S.health = h;
      if (!same) render();
      if (h.checking || !h.claude) followHealth();
    }, S.health && S.health.checking ? 2500 : 15000);
  }

  // One run of an assignment at a time (website/app.js stageButton: state.run[A.id]): what runs now for it on this
  // computer. A stage whose button waits says why (NM.runBlock)
  const runsOf = (A) => ({
    pull: !!(S.pull.run && S.pull.run.aid === A.id),
    grade: !!gradeRunOf(A) || (S.grade.busy && S.grade.aid === A.id),
    upload: !!(S.up.job && S.up.job.running && upJobHere(A)) || (S.up.busy && S.up.aid === A.id),
  });
  const blockBanner = (why) => (why ? `<div class="banner">${ICON.spin}<div>${esc(why)}</div></div>` : "");
  // an action that is not theirs (mayNot): one line on the page, where its buttons are
  const denyBanner = (why) => (why ? `<div class="banner perm-note" role="note">${ICON.warn}<div>${esc(why)}</div></div>` : "");
  // after a page or the upload window is drawn: every button of an action that is not theirs is disabled, with the
  // reason as its title (NM.actDenied). The click listener skips a disabled button
  function guard(root) {
    const m = person();
    if (!m || !root) return;
    root.querySelectorAll("button[data-act]").forEach((b) => {
      const why = NM.actDenied(m, b.dataset.act);
      if (why) { b.disabled = true; b.title = why; }
    });
  }
  // what to show instead of a script button: asking, no answer, or a system from before the scripts
  function healthBlock(A, what) {
    const h = healthOf();
    if (S.healthErr) return `<div class="banner warn" role="alert">${ICON.warn}<div><b>לא הצלחתי לשאול את המערכת במחשב הזה אם היא ${what === "pull" ? "מושכת" : "מעלה"} בסקריפט.</b> ${esc(NA.describeError(S.healthErr))}.</div><button class="btn secondary small" data-act="health-retry">לנסות שוב</button></div>`;
    if (!h) return `<div class="banner">${ICON.spin}<div>בודק מה המערכת במחשב הזה יודעת…</div></div>`;
    if (!(what === "pull" ? h.pullByScript : h.uploadByScript)) return manualHTML(A, what);
    return "";
  }
  // A system without pullByScript / uploadByScript in api/health: the current site would pull or upload through Claude in
  // Chrome. Here: say it needs an update, and the manual protocol (docs/Protocol - manual pull and return.md)
  function manualHTML(A, what) {
    const id = A.moodleId || "<מזהה>";
    const steps = what === "pull" ? [
      `בעמוד ההגשות של המטלה במודל${A.moodleId ? ` (<a href="https://moodle.bgu.ac.il/moodle/mod/assign/view.php?id=${encodeURIComponent(A.moodleId)}&action=grading" target="_blank" rel="noopener">פתיחה</a>)` : ""}: פעולות ← "הורדת כל ההגשות", לתיקיית ההורדות.`,
      `בתיקיית המערכת במחשב הזה (assignment-checker): <code dir="ltr">${esc(NM.pullManualCmd(A))}</code>${A.empty ? `. במקום <span dir="ltr">&lt;מזהה&gt;</span>: המספר שאחרי <span dir="ltr">id=</span> בכתובת של המטלה במודל` : ""}`,
      "הדוח בסוף (Pull report.txt) אומר כמה נקלטו. ההגשות מופיעות כאן לבד.",
    ] : [
      `בתיקיית המערכת במחשב הזה (assignment-checker): <code dir="ltr">python -m moodle upload ${esc(id)}</code>. הוא מכין את קובצי ה-ZIP ב-"3 - Ready to upload to Moodle".`,
      `במודל, בעמוד ההגשות של המטלה: פעולות ← "העלאת מספר קובצי משוב כקובץ 7Zip אחד", ZIP אחרי ZIP.`,
      `אחרי כל ZIP: <code dir="ltr">python -m moodle record ${esc(id)} "&lt;שם ה-ZIP&gt;"</code>`,
    ];
    return `<div class="banner warn manual">${ICON.warn}<div><b>צריך עדכון של המערכת במחשב הזה</b> כדי ${what === "pull" ? "למשוך" : "להעלות"} מכאן בסקריפט, כמו באתר הנוכחי. בינתיים, לפי הפרוטוקול הידני:
        <ol class="how-to">${steps.map((t) => `<li>${t}</li>`).join("")}</ol></div></div>`;
  }

  // the clipboard (website/app.js copyText): without leave to use it, the old way
  async function copyText(text) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch (e) {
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
  // what to do on Moodle's page, step by step (website/app.js PASTE_STEPS, UPLOAD_PASTE_STEPS)
  const pasteSteps = (third) => `<ol class="paste-steps">
      <li>בלשונית של מודל שנפתחה: לוחצים <kbd>F12</kbd> ובוחרים בלשונית <b>Console</b>.</li>
      <li>מדביקים (<kbd>Ctrl</kbd>+<kbd>V</kbd>) ולוחצים <kbd>Enter</kbd>. בפעם הראשונה Chrome מבקש להקליד <span class="ltr">allow pasting</span> ואז <kbd>Enter</kbd>, ומדביקים שוב.</li>
      <li>${third}</li>
      <li>פס בראש העמוד של מודל מראה את ההתקדמות. לא סוגרים את הלשונית עד שהוא ירוק. כאן הכול ממשיך לבד.</li>
    </ol>`;
  const PASTE_STEPS = pasteSteps("אם Chrome שואל אם לאפשר לאתר להוריד כמה קבצים: מאשרים.");
  const UPLOAD_PASTE_STEPS = pasteSteps("אם Chrome שואל אם לאפשר למודל גישה לרשת המקומית או לאפליקציות במחשב הזה: מאשרים. כך הסקריפט מקבל את הקבצים מהמערכת שבמחשב.");

  // ---------- שלב 3: בדיקה וציון ----------
  // The grading run of this computer (GET api/grade; at load, `grading` of api/state): one at a time, of one assignment
  const gradeRunOf = (A) => { const j = S.grade.job; return j && j.running && A && j.course === A.courseFolder && j.assignment === A.folder ? j : null; };
  const otherGradeRun = (A) => !!(S.grade.job && S.grade.job.running) && !gradeRunOf(A);

  // the course settings (GET api/new/course-settings), once per course while on the page
  function settingsOf(A) {
    const key = A.courseFolder, known = S.cset[key];
    if (known !== undefined) return known;
    S.cset[key] = null;
    NA.courseSettings(key).then((r) => { S.cset[key] = { data: r }; }, (e) => { S.cset[key] = { error: NA.describeError(e) }; })
      .then(() => { if (route() === "grade" || S.up.open) render(); });
    return null;
  }
  // the course says "רק הערות, בלי ציון" for A (NM.feedbackOnly): the return draws its grades line from it
  const feedbackOnlyOf = (A) => { const cs = settingsOf(A), d = cs && cs.data; return !!d && NM.feedbackOnly(d, d.ownPolicy || S.csOwn[A.courseFolder], A.folder); };

  // "כמה לבדוק עכשיו?" (website/app.js gradePickHTML): first my works not graded yet, then free ones, taken by the server
  function gradePlan(I) {
    const max = I.canTake, n = NM.gradeCount(S.grade.count, max), mine = I.myLeft.length;
    const more = Math.max(0, n - mine), others = I.toGrade - max;
    const plan = more
      ? `${mine ? `${plural(mine, "עבודה אחת כבר שלך", "עבודות כבר שלך")}, ו-` : ""}${plural(more, "עבודה פנויה אחת תסומן", "עבודות פנויות ייבחרו באקראי ויסומנו")} עליך כשהבדיקה מתחילה.`
      : `ייבדקו ${n === 1 ? "עבודה אחת" : `${n} עבודות`} מתוך ${mine} שכבר שלך. לא נלקחות עבודות חדשות.`;
    return `${plan} ${others > 0 ? `${others} עבודות שמישהו אחר לקח לא ייבדקו כאן.` : ""} מי שבודק במחשב אחר רואה את הסימון תוך כמה שניות, ולא יבדוק אותן.`;
  }
  function gradePickHTML(A, I) {
    const max = I.canTake, n = NM.gradeCount(S.grade.count, max);
    return `<div class="grade-pick" role="dialog" aria-label="כמה עבודות לבדוק">
      <label class="team-count">כמה לבדוק עכשיו? <input type="number" id="grade-count" min="1" max="${max}" value="${n}"></label>
      <div class="chips">${NM.gradeChips(max).map((c) => `<button type="button" class="chip" data-grade-chip="${c}" aria-pressed="${c === n}">${c === max ? `הכל (${c})` : c}</button>`).join("")}</div>
      <p class="hint" id="grade-plan">${gradePlan(I)}</p>
      <div class="gp-act">
        <button class="btn primary small" data-act="grade-go">${ICON.grade}<span id="grade-go-n">בדוק ${n}</span></button>
        <button class="btn ghost small" data-act="grade-pick-close">ביטול</button>
      </div>
    </div>`;
  }

  function teamHTML(A, I) {
    const free = I.free, count = Math.max(1, Math.min(S.grade.teamCount || 1, free || 1)), busy = S.grade.claimBusy;
    return panel("חלוקת העבודה בצוות", `<div class="panel-body">
        <div class="team-people">
          <span class="person mine"><b class="num">${I.mine.all}</b> שלך${I.mine.left ? ` · ${I.mine.left} עוד לא נבדקו` : ""}</span>
          <span class="person free"><b class="num">${free}</b> פנויות</span>
          ${I.others.map((p) => `<span class="person"><b class="num">${p.all}</b> ${esc(p.who)}${p.left ? ` · ${p.left} עוד לא נבדקו` : ""}</span>`).join("")}
        </div>
        <div class="team-act">
          <label class="team-count">קח <input type="number" id="team-count" min="1" max="${free || 1}" value="${count}" ${free ? "" : "disabled"}> עבודות פנויות</label>
          <button class="btn primary small" data-act="claim-next" ${free && !busy ? "" : "disabled"}>${busy ? ICON.spin : ""}סמן אותן עליי</button>
          ${I.mine.left ? `<button class="btn secondary small" data-act="release-mine" ${busy ? "disabled" : ""}>שחרר ${plural(I.mine.left, "עבודה אחת שלי", "עבודות שלי")} שלא נבדקו</button>` : ""}
        </div>
        <p class="team-note">הסימון נשמר בתיקיית OneDrive ומגיע לשאר הצוות תוך כמה שניות עד דקה. "בדוק" שואל כמה עבודות לבדוק, משלים מהפנויות, והן מסומנות עליך כשהבדיקה מתחילה.</p>
      </div>`, { lg: "gradeTeam", meta: `בודק/ת במחשב הזה: <b>${esc(myName())}</b>`, cls: "team" });
  }

  function basisHTML(A) {
    const rubric = A.rubric || [], total = rubric.reduce((p, q) => p + (Number(q.points) || 0), 0), rf = A.rubricFile || {};
    const key = A.officialKey, cs = settingsOf(A), saved = savedGrade(), body = NM.gradeBody(A, [], saved);
    const lines = String(body.instructions || "").split("\n").filter((l) => l.trim()).length;
    const rubricText = A.noRubric ? `אין: ${esc(A.noRubric)}`
      : NM.pointsOnly(A) ? `${rubric.length} שאלות, ${total} נקודות · ${esc(NM.POINTS_ONLY)}`
      : rubric.length ? `${rubric.length} שאלות, ${total} נקודות${rf.approved ? " · אושר" : ""}` : "הניקוד מהמכוון של המרצה";
    const keyText = key ? [key.files && key.files.length ? plural(key.files.length, "קובץ אחד", "קבצים") : "", key.text ? "טקסט" : "",
      key.by ? `${esc(key.by)}${key.at ? `, ${esc(when(key.at))}` : ""}` : ""].filter(Boolean).join(" · ") + " · גובר על המחוון" : "לא הועלה";
    const csText = cs === null ? `${ICON.spin}טוען…` : cs.error ? `לא נטענו: ${esc(cs.error)}`
      : esc(NM.settingsLine(cs.data) + (feedbackOnlyOf(A) ? " · רק הערות, בלי ציון" : ""));
    return panel("לפי מה הבדיקה הולכת", `<div class="panel-body"><dl class="kv basis">
        <div><dt>המחוון</dt><dd>${rubricText}</dd></div>
        <div><dt>המכוון של המרצה</dt><dd>${keyText} · <a class="link" href="#rubric">${key ? "לשנות" : "להעלות"}</a></dd></div>
        <div><dt>הגדרות הקורס</dt><dd><span class="cs-line">${csText}</span> · <a class="link" href="#course-settings">הגדרות הקורס</a></dd></div>
        <div><dt>ההנחיות לבדיקה</dt><dd>${saved.instr != null ? `${plural(lines, "שורה אחת", "שורות")}, כמו שנשמרו בדפדפן הזה` : `ברירת המחדל (${plural(lines, "שורה אחת", "שורות")})`} · <a class="link" href="#rubric">לשנות</a></dd></div>
        <div><dt>Claude</dt><dd><span dir="ltr">${esc(body.model)}</span> · ${esc(body.parallel)} במקביל${body.sendSolution === false ? "" : " · עם הפתרון הרשמי"}</dd></div>
      </dl></div>`, { lg: "gradeBasis" });
  }

  // ---------- המחשב הזה מוכן לבדיקה: Claude Code מותקן ומחובר (GET api/ready, NM.readyStep) ----------
  // Asked when the grading page opens for an assignment, and again every READY_POLL_MS while an install or a sign-in
  // runs; it stops when the page is left, after READY_GIVE_UP_MS, or when nothing runs any more. Never api/ready/check
  const readyStep = () => NM.readyStep(S.ready.data);
  function readyReset() {
    clearTimeout(S.ready.timer);
    S.ready = { aid: null, data: null, error: null, ask: false, msg: "", busy: false, since: 0, timer: null, gaveUp: false };
  }
  async function readyLoad(A) {
    const R = S.ready;
    if (R.busy) return;
    R.busy = true;
    try { R.data = await NA.ready(A); R.error = null; } catch (e) { R.error = NA.describeError(e); }
    if (S.ready !== R) return;  // the page was left (or the assignment changed) meanwhile
    R.busy = false;
    render();
    readyPoll(A);
  }
  function readyPoll(A) {
    const R = S.ready;
    clearTimeout(R.timer);
    if (!readyStep().busy) { R.since = 0; return; }
    R.since = R.since || Date.now();
    if (Date.now() - R.since >= NM.READY_GIVE_UP_MS) { R.gaveUp = true; render(); return; }
    R.timer = setTimeout(() => { if (["grade", "rubric"].includes(route()) && cur() && cur().id === A.id) readyLoad(A); }, NM.READY_POLL_MS);
  }
  // the panel: nothing for a person who may not grade (api/ready is for staff), and nothing once Claude Code is ready
  function readyPanelHTML(A, thing = "grade") {
    if (mayNot(thing)) return "";
    const R = S.ready;
    if (R.aid !== A.id) { readyReset(); S.ready.aid = A.id; setTimeout(() => readyLoad(A), 0); }
    const st = readyStep();
    if (st.step === "ok") return "";
    const off = R.busy && !st.busy ? "disabled" : "";
    let acts = "";
    if (st.step === "install") {
      acts = R.ask ? `<span class="ready-ask">להתקין את Claude Code במחשב הזה? ההתקנה הרשמית של Anthropic, כדקה.</span>
          <button class="btn primary small" data-act="ready-install-yes" ${off}>כן, התקן</button><button class="btn ghost small" data-act="ready-install-no">לא</button>`
        : `<button class="btn primary small" data-act="ready-install" ${off}>התקנת Claude Code</button>`;
    } else if (st.step === "login") acts = `<button class="btn primary small" data-act="ready-login" ${off}>התחברות ל-Claude</button>`;
    else if (st.step === "logging") acts = `<button class="btn secondary small" data-act="ready-login-again" ${off}>נסה שוב</button>`;
    const spin = st.busy ? ICON.spin : st.step === "unknown" ? "" : ICON.warn;
    return panel("המחשב הזה מוכן לבדיקה", `<div class="panel-body"><p class="ready-line">${spin}<b>${esc(st.text)}</b></p>
      ${R.error ? `<p class="hint">${esc(R.error)}</p>` : ""}${R.msg ? `<p class="hint">${esc(R.msg)}</p>` : ""}
      ${R.gaveUp ? `<p class="hint">זה לא התעדכן תוך כמה דקות. אפשר לרענן את הדף ולבדוק שוב.</p>` : ""}
      ${acts ? `<div class="row ready-acts">${acts}</div>` : ""}</div>`, { lg: "ready", cls: "ready-panel" });
  }
  // after the person's click: the install (only after "כן, התקן") or the sign-in; the page then asks until it is done
  async function readyAct(A, run, flag) {
    const R = S.ready;
    if (R.busy) return;
    R.ask = false; R.msg = ""; R.busy = true;
    render();
    try {
      const r = await run();
      if (!r.started && !r.running) R.msg = r.message || "";
      else R.data = { ...(R.data || {}), [flag]: true };  // until the next answer of the system
    } catch (e) { R.msg = NA.describeError(e); }
    if (S.ready !== R) return;
    R.busy = false; R.since = 0; R.gaveUp = false;
    render();
    readyPoll(A);
  }

  function gradeView() {
    const A = cur();
    if (!A) return chooseView();
    const G = S.grade, I = NM.gradeInfo(A, myName()), n = NM.countsOf(A), job = gradeRunOf(A);
    const p = job ? NM.gradeProgress(job) : null, other = otherGradeRun(A), stopping = G.stopping || !!(job && job.stopping);
    const kind = job ? "running" : KIND[NM.stageOf(A).grade];
    const off = NM.gradeOff(S.state, S.health), block = NM.runBlock("grade", runsOf(A)), no = mayNot("grade");
    const can = !!I.canTake && !A.noRubric && !other && !G.busy && !off && !block && !no;
    const status = job ? `${ICON.spin}${esc(p.text)}` : I.toGrade ? `${plural(I.toGrade, "עבודה אחת מחכה", "עבודות מחכות")} לבדיקה`
      : n.pulled ? `${ICON.check}${n.graded >= n.pulled ? "הכל נבדק" : "אין עבודות שמחכות לבדיקה"}` : "עוד אין עבודות";
    const btn = job
      ? `<button class="btn danger lg" data-act="grade-stop" ${stopping ? "disabled" : ""} title="העבודות שכבר נשלחו ל-Claude יסתיימו ויישמרו. השאר יחכו ללחיצה הבאה על 'בדוק'">${stopping ? ICON.spin : ICON.stop}${stopping ? "עוצר…" : "עצור בדיקה"}</button>`
      : `<span class="pick-wrap"><button class="btn ${can ? "primary" : "secondary"} lg" data-act="grade-pick" aria-expanded="${G.pick === A.id}" aria-haspopup="dialog" ${can ? "" : "disabled"}${off ? ` title="${esc(NM.GRADE_NO_KEY)}"` : ""}>${G.busy ? ICON.spin : ICON.grade}${G.busy ? "מתחיל…" : off && I.canTake ? "צריך מפתח Claude" : I.canTake ? "בדוק עבודות" : I.toGrade ? "הכל אצל אחרים" : "אין מה לבדוק"}${can ? `<span class="caret" aria-hidden="true">▾</span>` : ""}</button>${can && G.pick === A.id ? gradePickHTML(A, I) : ""}</span>`;
    const toReview = n.graded ? `<a class="btn ${!I.toGrade && !job ? "primary" : "secondary"}" href="#review">${ICON.eye}לסקירה של ${n.graded === 1 ? "העבודה הבדוקה" : `${n.graded} העבודות הבדוקות`} ←</a>` : "";
    const side = `<span class="stage-status ${kind}">${status}</span>${btn}`;
    const otherA = other && asgOf(G.job.course, G.job.assignment);
    const notes = [
      denyBanner(no),
      A.noRubric && I.toGrade ? `<div class="banner warn">${ICON.warn}<div><b>אין מחוון, ולכן אי אפשר לבדוק.</b> ${esc(A.noRubric)}</div><a class="btn secondary small" href="#rubric">לעמוד המחוון</a></div>` : "",
      NM.pointsOnly(A) && I.toGrade ? `<div class="banner warn">${ICON.warn}<div><b>${esc(NM.POINTS_ONLY)}</b> אפשר לבדוק, אבל הבדיקה תחליט לבד כמה כל טעות מורידה. עדיף קודם לבנות מחוון.</div><a class="btn secondary small" href="#rubric">לעמוד המחוון</a></div>` : "",
      other ? `<div class="banner">${ICON.spin}<div>במחשב הזה רצה עכשיו בדיקה של ${esc(otherA ? otherA.title : "מטלה אחרת")}. אפשר לבדוק כאן כשהיא תסתיים.</div></div>` : "",
      // what the server answered when "בדוק" did not start (its NO_KEY has lines), or the same text before any click
      G.error && G.error.aid === A.id ? `<div class="banner warn" role="alert">${ICON.warn}<div class="pre-line">${ltrHTML(G.error.text)}</div><button class="icon-act" data-act="grade-error-close" aria-label="סגירה">${ICON.close}</button></div>`
        : off && !job && I.toGrade ? `<div class="banner warn">${ICON.warn}<div class="pre-line">${ltrHTML(NM.GRADE_NO_KEY)}</div></div>` : "",
      !job && !other ? blockBanner(block) : "",
    ].join("");
    // after a run (here or on another computer): what was graded so far, of all the works pulled
    const ran = n.graded > 0;
    const steps = [
      ["קריאת המחוון, המכוון וההגדרות", job ? "done" : ran ? "done" : "pending"],
      ["בדיקת העבודות ב-Claude", job ? "running" : ran ? "done" : "pending", job ? `${p.done} מתוך ${p.total}` : ran && I.toGrade ? `נבדקו ${n.graded} מתוך ${n.pulled}` : ""],
      ["סימון ההערות על ה-PDF", job ? (p.done ? "running" : "pending") : ran ? "done" : "pending", job && p.done ? "לכל עבודה שנבדקה" : ""],
      ["שמירת הציונים", job ? (p.done ? "running" : "pending") : ran ? "done" : "pending", job && p.done ? "לכל עבודה שנבדקה" : ""],
    ];
    const left = NM.gradeLeft(job, Date.now());
    const progress = job ? `<section class="panel report send-panel" aria-live="polite">
        <div class="panel-head"><h3>הבדיקה רצה · <span class="num">${p.pct}%</span></h3><span class="meta">התחילה ${esc(when(job.started_at))}</span></div>
        <div class="panel-body">
          <p class="send-line">${ICON.spin}<b>${esc(p.text)}</b>${left ? ` ${esc(left)}` : ""}</p>
          <div class="send-bar" role="progressbar" aria-label="התקדמות הבדיקה" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${p.pct}"><i style="width:${p.pct}%"></i></div>
          <p class="hint">${left ? "" : `בדרך כלל 1–4 דקות לעבודה${p.total > 1 ? ": הראשונה נבדקת לבד, והשאר אחריה כמה ביחד" : ""}. `}הבדיקה רצה במחשב הזה ברקע: אפשר לעבור לעמוד אחר. "עצור" לא שולח עוד עבודות ל-Claude; מה שכבר נשלח מסתיים ונשמר.</p>
        </div></section>` : "";
    return `${heroHTML(3, "בדיקה וציון", "כל עבודה נבדקת לפי המחוון, המכוון של המרצה והגדרות הקורס, ומקבלת ציון, הערה במקום של כל טעות ומשוב קצר. עבודה שהבדיקה מבקשת שאדם יסתכל בה מסומנת ⚑ בסקירה.", kind, side, "grade")}
      <div class="stage-stack">${usageHTML()}${readyPanelHTML(A)}${stalePanelHTML(A)}${notes}${progress}
      ${toReview ? `<div class="row-end">${toReview}</div>` : ""}
      ${runStepsHTML("שלבי הבדיקה", steps)}
      <div class="split wide-first">${teamHTML(A, I)}${basisHTML(A)}</div>
      </div>`;
  }

  // s.claim as the server read it from the folder now, without waiting for the next load (website/app.js applyClaims)
  const applyClaims = (A, view) => { (A.subs || []).forEach((s) => { s.claim = (view.claims && view.claims[s.id]) || null; }); };
  async function changeClaims(body) {
    const A = cur(), G = S.grade;
    if (!A || G.claimBusy) return;
    G.claimBusy = true; render();
    try {
      const rep = await NA.claim({ course: A.courseFolder, assignment: A.folder, ...body });
      applyClaims(A, rep);
      const others = Object.keys(rep.others || {}).length, taken = (rep.taken || []).length, released = (rep.released || []).length;
      const done = released ? `${plural(released, "עבודה אחת חזרה", "עבודות חזרו")} לפנויות`
        : taken ? `${plural(taken, "עבודה אחת סומנה", "עבודות סומנו")} עליך` : "לא נמצאו עבודות פנויות";
      toast(others ? `${done}. ${plural(others, "עבודה אחת כבר נלקחה", "עבודות כבר נלקחו")} על ידי מישהו אחר.` : done, others || !(taken || released) ? ICON.warn : ICON.check);
    } catch (e) {
      toast(NA.describeError(e), ICON.warn);
    } finally {
      G.claimBusy = false; render();
    }
  }

  // "בדוק N" (website/app.js gradePicked + runLocalGrade, with the current site's body): my works not graded yet, then
  // free ones picked at random (NM.gradeIds). Nothing is claimed and no work changes here before the server takes the
  // run: the run itself claims what it grades and leaves what someone else took in the meantime (grading/grade.py). So
  // a run the server refuses (no Claude, no rubric, another run) leaves no claims and no works stuck "בבדיקה"
  async function gradeGo() {
    const A = cur(), G = S.grade;
    if (!A || G.busy || gradeRunOf(A) || otherGradeRun(A)) return;
    G.pick = null;
    if (NM.gradeOff(S.state, S.health)) { G.error = { aid: A.id, text: NM.GRADE_NO_KEY }; render(); return; }
    if (A.noRubric) { render(); toast(A.noRubric, ICON.warn); return; }
    if (NM.runBlock("grade", runsOf(A))) { render(); return; }
    const ids = NM.gradeIds(A, myName(), G.count);
    if (!ids.length) { render(); return; }
    G.busy = true; G.aid = A.id; G.error = null; render();
    try {
      G.job = await NA.grade(NM.gradeBody(A, ids, savedGrade()));
      // the server took the run: only now its works show as being graded here
      (A.subs || []).filter((s) => ids.includes(s.id) && s.status === "pulled").forEach((s) => { s.status = "grading"; });
      followGrade();
    } catch (e) {
      // the server's own words on the page (NO_KEY has lines), and the state as the server and the folder have it now
      G.error = { aid: A.id, text: NA.describeError(e) };
      await loadFresh();
    } finally {
      G.busy = false; render();
    }
  }
  // asks GET api/grade every 2 seconds until the run ends; also a run that began before this page loaded
  async function followGrade() {
    const G = S.grade;
    if (G.follow) return;
    G.follow = true;
    let job = G.job, failures = 0;
    try {
      while (job && job.running) {
        await sleep(GRADE_POLL_MS);
        try { job = await NA.gradeStatus(); failures = 0; } catch (e) { if (++failures >= 3) throw e; continue; }
        G.job = job;
        if (route() === "grade") quietRender();
      }
    } catch (e) {
      toast(`אי אפשר לקבל את מצב הבדיקה: ${NA.describeError(e)}`, ICON.warn);
      G.job = null; job = null;
    } finally {
      G.follow = false; G.stopping = false;
    }
    S.rq = null;
    await loadFresh();
    if (job && !job.running) { const end = NM.gradeEnd(job); toast(end.text, end.warn ? ICON.warn : ICON.check); }
  }
  async function gradeStop() {
    const G = S.grade;
    if (!G.job || !G.job.running || G.stopping) return;
    G.stopping = true; render();
    try {
      await NA.gradeStop({});
      toast("הבדיקה נעצרת: העבודות שכבר נשלחו ל-Claude יסתיימו ויישמרו");
    } catch (e) {
      G.stopping = false; render();
      toast(NA.describeError(e), ICON.warn);
    }
  }

  // "לבדוק שוב עם Claude" (one work) and "בדוק שוב את כל התור" (the manual queue): POST api/new/regrade, then the same follow
  // as "בדוק". The new grade and notes replace the old ones; the server refuses an approved work and one another grader holds
  // (the queue's works stay registered to their holders), and says so here
  async function regradeGo(ids) {
    const A = cur(), G = S.grade;
    if (!A || !ids.length || G.busy || gradeRunOf(A) || otherGradeRun(A)) return;
    if (NM.gradeOff(S.state, S.health)) { toast(NM.GRADE_NO_KEY, ICON.warn); return; }
    if (A.noRubric) { toast(A.noRubric, ICON.warn); return; }
    const block = NM.runBlock("grade", runsOf(A));
    if (block) { toast(block, ICON.warn); return; }
    G.busy = true; G.aid = A.id; S.rq = null; render();
    try {
      G.job = await NA.regrade(NM.regradeBody(A, ids, savedGrade()));
      (A.subs || []).filter((x) => ids.includes(x.id)).forEach((x) => { x.status = "grading"; });
      followGrade();
    } catch (e) {
      toast(NA.describeError(e), ICON.warn);
      await loadFresh();
    } finally {
      G.busy = false; render();
    }
  }
  // the queue's count for the review page, asked again when the assignment changed (its sig) or a run ended
  function loadRegradeQueue(A) {
    if (mayNot("grade") || S.newApi === false || (S.rq && S.rq.aid === A.id && S.rq.sig === A.sig)) return;
    const aid = A.id, sig = A.sig;
    S.rq = { aid, sig, queue: [], error: "", confirm: false, loading: true };
    NA.regradeQueue(A).then(
      (r) => { if (S.rq && S.rq.aid === aid && S.rq.sig === sig) S.rq = { aid, sig, queue: r.queue || [], error: "", confirm: false }; },
      (e) => { if (S.rq && S.rq.aid === aid && S.rq.sig === sig) S.rq = { aid, sig, queue: [], error: NA.describeError(e), confirm: false }; },
    ).then(() => { if (route() === "review") render(); });
  }
  function regradeQueueHTML(A) {
    loadRegradeQueue(A);
    const Q = S.rq;
    if (!Q || Q.aid !== A.id || Q.loading || !Q.queue.length) return "";
    const running = !!gradeRunOf(A) || otherGradeRun(A) || S.grade.busy;
    const why = running ? ` title="רצה עכשיו בדיקה. אפשר להמשיך כשהיא תסתיים."` : "";
    if (Q.confirm) return `<div class="banner" role="alertdialog" aria-label="בדיקה חוזרת של התור">${ICON.warn}<div><b>לבדוק שוב ${Q.queue.length === 1 ? "עבודה אחת" : `${Q.queue.length} עבודות`} מתור הבדיקה הידנית?</b>
      הציון וההערות שלהן יוחלפו בבדיקה החדשה. גם עבודות שבודקים אחרים לקחו; הן נשארות רשומות עליהם.</div>
      <button class="btn primary small" data-act="regrade-queue-yes" ${running ? "disabled" : ""}${why}>${ICON.grade}כן, לבדוק שוב</button>
      <button class="btn ghost small" data-act="regrade-queue-no">ביטול</button></div>`;
    return `<div class="rq-bar"><button class="btn secondary" data-act="regrade-queue" ${running ? "disabled" : ""}${why}>${ICON.grade}בדוק שוב את כל התור (${Q.queue.length})</button>
      <span class="hint">עבודות שנכשלו או שמחכות לבדיקה ידנית, בבדיקה חדשה של Claude</span></div>`;
  }

  // "N עבודות לא מאושרות נבדקו במחוון קודם" (item 21, the grade page and the approved rubric): read again when the assignment changed
  // (its sig). Reading never starts a grading: "לבדוק שוב" asks first (the works, the cost) and only its yes goes to regradeGo
  function loadStale(A) {
    if (mayNot("grade") || S.newApi === false) return;
    const aid = A.id, sig = A.sig, model = NM.gradeBody(A, [], savedGrade()).model;
    const run = !!gradeRunOf(A) || otherGradeRun(A) || S.grade.busy;
    if (!NM.staleNeeds(S.stale, { aid, sig, model, run })) return;
    const keep = NM.staleKeep(S.stale, aid), unknown = S.stale && S.stale.aid === aid ? S.stale.unknown : false;
    const mine = () => S.stale && S.stale.aid === aid && S.stale.sig === sig && S.stale.model === model;
    S.stale = { aid, sig, model, data: keep, error: "", loading: true, confirm: false, unknown };   // the old answer stays on screen meanwhile
    NA.rubricStale(A, model).then(
      (r) => { if (mine()) S.stale = { aid, sig, model, data: r, error: "", loading: false, confirm: false, unknown }; },
      (e) => { if (mine()) S.stale = { aid, sig, model, data: keep, error: NA.describeError(e), loading: false, confirm: false, unknown }; },
    ).then(() => { if (["grade", "rubric"].includes(route())) render(); });
  }
  function stalePanelHTML(A) {
    if (!A) return "";
    loadStale(A);
    const T = S.stale;
    if (!T || T.aid !== A.id) return "";
    if (T.error) return `<section class="panel stale-panel" role="alert"><div class="panel-body"><p class="send-line">${ICON.warn}<b>לא הצלחתי לבדוק אילו עבודות נבדקו במחוון קודם:</b> ${esc(T.error)}</p></div></section>`;
    if (!T.data) return "";
    const d = T.data, line = NM.staleLine(d), ids = NM.staleIds(d, T.unknown), held = NM.staleHolders(d);
    if (!line && !(d.unknown || []).length) return "";
    const running = !!gradeRunOf(A) || otherGradeRun(A) || S.grade.busy;
    const why = running ? ` title="רצה עכשיו בדיקה. אפשר להמשיך כשהיא תסתיים."` : "";
    const unknown = (d.unknown || []).length
      ? `<label class="check"><input type="checkbox" data-act="stale-unknown" ${T.unknown ? "checked" : ""}> ${NM.STALE_UNKNOWN} (${d.unknown.length})</label>` : "";
    const holders = held.length ? `<p class="hint">${held.map(([who, k]) => `${esc(who)}: ${k}`).join(" · ")}. העבודות האלה נשארות אצל מי שלקח אותן.</p>` : "";
    const ask = T.confirm && ids.length
      ? `<div class="banner" role="alertdialog" aria-label="בדיקה חוזרת במחוון החדש">${ICON.warn}<div><b>${esc(NM.staleAsk(ids.length, d.perWorkUsd))}</b></div>
          <button class="btn primary small" data-act="stale-yes" ${running ? "disabled" : ""}${why}>${ICON.grade}כן, לבדוק שוב ${ids.length}</button>
          <button class="btn ghost small" data-act="stale-no">ביטול</button></div>` : "";
    const button = ids.length && !T.confirm
      ? `<button class="btn secondary" data-act="stale" ${running ? "disabled" : ""}${why}>${ICON.grade}לבדוק שוב ${ids.length}</button>` : "";
    const none = !ids.length ? `<p class="hint">${line ? "אין כאן עבודות שאפשר לבדוק שוב: הן אצל בודקים אחרים." : "סמנו כדי לבדוק גם אותן."}</p>` : "";
    return `<section class="panel stale-panel" aria-label="עבודות שנבדקו במחוון קודם"><div class="panel-body">
      <p class="send-line">${ICON.warn}<b>${esc(line || `${d.unknown.length} עבודות לא מאושרות בלי רישום של המחוון שבדק אותן`)}</b></p>
      ${holders}${unknown}${none}
      <div class="rq-bar">${button}<span class="hint">רק עבודות שלי ועבודות חופשיות. שום דבר לא נבדק בלי "כן".</span></div>${ask}</div></section>`;
  }

  // ---------- שלב 1: משיכת הגשות ----------
  // "כמה הגשות למשוך" (website/app.js pullPickHTML): the first ones of Moodle's table that have a submission
  const PULL_CHIPS = [10, 25, 50, 100];
  const pullGoLabel = () => (S.pull.limit > 0 ? `משוך ${S.pull.limit}` : "משוך הכול");
  function pullPickHTML(A) {
    const n = S.pull.limit > 0 ? S.pull.limit : 0, known = n && !PULL_CHIPS.includes(n);
    const chip = (v, label) => `<button type="button" class="chip" data-pull-chip="${v}" aria-pressed="${n === v}">${label}</button>`;
    const again = A.pulledAt
      ? "המשיכה הזו כבר נעשתה פעם: נמשכים רק מי שההגשה שלו השתנתה מאז, ובתוכם לא יותר מהמספר שבחרת."
      : "נמשכות ההגשות הראשונות בטבלת ההגשות במודל. משיכה בלי מספר מביאה אחר כך את כל השאר, והמספרים של מי שכבר נמשך נשמרים.";
    return `<div class="grade-pick pull-pick" role="dialog" aria-label="כמה הגשות למשוך">
      <div class="pp-title">כמה הגשות למשוך?</div>
      <div class="chips pp-chips">${PULL_CHIPS.map((c) => chip(c, c)).join("")}${chip(0, "הכול")}</div>
      <label class="team-count pp-custom">או מספר אחר
        <input type="number" id="pull-limit" min="1" step="1" inputmode="numeric" placeholder="למשל 30" value="${known ? n : ""}"></label>
      <p class="hint">${again}</p>
      <div class="gp-act">
        <button class="btn primary small" data-act="pull-go">${ICON.pull}<span id="pull-go-label">${pullGoLabel()}</span></button>
        <button class="btn ghost small" data-act="pull-pick-close">ביטול</button>
      </div>
    </div>`;
  }
  // an empty slot: its first pull needs the Moodle link (website/app.js draftMoodleId). undefined: not given yet
  function draftMoodleId(A) {
    const moodleId = A.empty ? NM.parseMoodleId(S.pull.draft[A.id]) : null;
    if (A.empty && !moodleId) {
      toast("קודם מדביקים את הקישור למטלה במודל (או את המספר שאחרי id=), ואז מושכים.", ICON.warn);
      setTimeout(() => $("#moodle-id")?.focus(), 50);
      return undefined;
    }
    return moodleId;
  }
  // "משוך" (website/app.js startPullFlow): the server gives the script and the grading page; nothing starts yet
  async function startPull({ full = false, limit = 0 } = {}) {
    const A = cur(), P = S.pull;
    if (!A || P.run || P.busy || !(S.state && S.state.root) || !(S.health && S.health.pullByScript) || NM.runBlock("pull", runsOf(A))) return;
    const moodleId = draftMoodleId(A);
    if (moodleId === undefined) return;
    P.busy = true; P.script = null; render();
    try {
      const s = await NA.pull(NM.pullBody(A, { script: true, moodleId, full, limit }));
      if (!s.script) throw Object.assign(new Error(), { status: 200, error: "המערכת במחשב הזה לא החזירה סקריפט. כדאי לרענן את הדף." });
      P.script = { ...s, aid: A.id, full, limit, started: false };
    } catch (e) {
      toast(NA.describeError(e), ICON.warn);
    } finally {
      P.busy = false; render();
    }
  }
  async function pullScriptCopy() {
    const ok = !!S.pull.script && await copyText(S.pull.script.script);
    toast(ok ? "הסקריפט הועתק. מדביקים ב-Console של מודל." : "ההעתקה לא הצליחה. כדאי לאשר ל-Chrome גישה ללוח ולנסות שוב.", ok ? ICON.check : ICON.warn);
    return ok;
  }
  // one click: copies the script, opens Moodle's grading page, and waits for the parts in Downloads (website/app.js pullScriptGo)
  async function pullScriptGo() {
    const A = cur(), s = S.pull.script;
    if (!A || !s || s.aid !== A.id || s.started || S.pull.run) return;
    if (!(await pullScriptCopy())) return;
    window.open(s.url, "_blank", "noopener");
    s.started = true;
    await runPull(A, s.full, s.limit);
    if (S.pull.script === s) S.pull.script = null;
    render();
  }
  // POST api/pull {byScript} answers only when the pull ends; meanwhile GET api/pull every second (website/app.js runLocalPull)
  async function runPull(A, full, limit) {
    const P = S.pull;
    if (P.run || !(S.state && S.state.root)) return;
    const moodleId = draftMoodleId(A);
    if (moodleId === undefined) return;
    const run = (P.run = { aid: A.id, startedAt: Date.now(), p: { phase: "paste" } });
    render();
    let settled = false;
    const post = NA.pull(NM.pullBody(A, { moodleId, full, limit, byScript: true })).finally(() => { settled = true; });
    followPull(A, run, () => settled);
    try {
      const rep = await post, total = (rep.result || {}).total;
      P.report = { ...rep, aid: A.id };
      if (P.run === run) P.run = null;
      await loadFresh();
      // the ZIP was another assignment's: go to it, to see what came in
      const other = !total && (rep.routed || []).find((x) => x.total);
      const target = other && asgOf(other.course, other.assignment);
      if (target) {
        setSel(NM.chooseAssignment(S.state, sel(), target.id)); P.report.aid = target.id;
        render();
        toast(`ה-ZIP שייך ל${target.title}, אז עברתי אליה: ${plural(other.total, "הגשה אחת נקלטה", "הגשות נקלטו")}`);
      } else {
        toast(total ? `המשיכה הסתיימה: ${rep.summary}` : "המשיכה הסתיימה: לא נמצאו הגשות חדשות");
      }
    } catch (e) {
      if (P.run === run) P.run = null;
      // the Moodle id of an empty slot is saved even when the download failed: reload, so the field becomes a link
      if (moodleId) await loadFresh(); else render();
      toast(NA.describeError(e), ICON.warn);
    }
  }
  async function followPull(A, run, over) {
    while (!over()) {
      await sleep(PULL_POLL_MS);
      const p = await NA.pullStatus().catch(() => null);
      if (over() || S.pull.run !== run) return;
      if (p && p.running && p.course === A.courseFolder && p.assignment === A.folder) run.p = p;
      if (route() === "pull") render();
    }
  }
  // a pull that runs when the page loads (a reload, the current site in another tab): its bar until it ends
  async function resumePull() {
    const P = S.pull;
    if (P.run || P.resuming) return;
    P.resuming = true;
    try {
      let p = await NA.pullStatus().catch(() => null);
      const A = p && p.running && asgOf(p.course, p.assignment);
      if (!A || P.run) return;
      const run = (P.run = { aid: A.id, startedAt: Date.parse(p.started_at) || Date.now(), p });
      while (p.running) {
        run.p = p;
        if (route() === "pull") render();
        await sleep(PULL_POLL_MS);
        p = (await NA.pullStatus().catch(() => null)) || { running: false, error: "החיבור למערכת נפל באמצע המשיכה." };
      }
      if (P.run === run) P.run = null;
      await loadFresh();
      toast(p.error || `המשיכה הסתיימה: ${p.summary}`, p.error ? ICON.warn : ICON.check);
    } finally {
      P.resuming = false;
    }
  }
  const elapsed = (since) => { const sec = Math.max(0, Math.round((Date.now() - since) / 1000)); return `${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, "0")}`; };

  function pullScriptHTML(A) {
    const s = S.pull.script;
    if (!s || s.aid !== A.id || s.started) return "";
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
  function pullRunHTML(A, run) {
    const v = NM.pullProgress(run.p), known = v.pct != null, s = S.pull.script;
    const paste = run.p.phase === "paste" && s && s.aid === A.id ? `${PASTE_STEPS}
        <div class="gp-act">
          <button class="btn secondary small" data-act="pull-script-copy">העתק שוב</button>
          <a class="btn secondary small" href="${esc(s.url)}" target="_blank" rel="noopener">פתח שוב את מודל</a>
          <button class="btn ghost small" data-act="pull-script-cancel">ביטול</button>
        </div>` : run.p.phase === "paste" ? `<div class="gp-act"><button class="btn ghost small" data-act="pull-script-cancel">ביטול ההמתנה</button></div>` : "";
    return `<section class="panel report send-panel pull-progress" aria-live="polite">
      <div class="panel-head"><h3>המשיכה רצה${known ? ` · <span class="num">${v.pct}%</span>` : ""}</h3><span class="meta num">עברו ${elapsed(run.startedAt)} דקות</span></div>
      <div class="panel-body">
        <p class="send-line">${ICON.spin}<b>${esc(v.text)}</b></p>
        <div class="send-bar ${known ? "" : "indet"}" role="progressbar" aria-label="התקדמות המשיכה" aria-valuemin="0" aria-valuemax="100" ${known ? `aria-valuenow="${v.pct}"` : ""}><i style="width:${known ? v.pct : 30}%"></i></div>
        ${paste}
        <p class="hint">${esc(v.hint)}</p>
      </div>
    </section>`;
  }
  // what came of the last pull from this page (website/app.js pullReportHTML)
  function pullReportHTML(A) {
    const r = S.pull.report;
    if (!r || r.aid !== A.id) return "";
    const lines = [...(r.notes || []), ...((r.result && r.result.problems) || []).map((p) => `דורשת טיפול: ${p}`)];
    return `<section class="panel report">
      <div class="panel-head"><h3>המשיכה האחרונה</h3><span class="meta">${esc(when(r.pulled_at))}</span><span class="end"><span class="tag ${r.result && r.result.total ? "ok" : ""}">${esc(r.summary)}</span></span></div>
      ${lines.length ? `<ul class="report-lines">${lines.map((l) => `<li>${esc(l)}</li>`).join("")}</ul>` : ""}
    </section>`;
  }

  // the pull's owner row: "העבר אליי" when someone else holds it, "שחרר" when it is mine (NA.task, as takeReturn does it);
  // a person who may not pull sees both disabled, with the reason (guard)
  const pullTaskHTML = (A, owner, me) => {
    const busy = !!S.pull.taking, spin = busy ? ICON.spin : "";
    if (NM.pullOwner(A, me)) return ` <button class="btn ghost small" data-act="pull-take" ${busy ? "disabled" : ""}>${spin}העבר אליי</button>`;
    return owner ? ` <button class="btn ghost small" data-act="pull-release" ${busy ? "disabled" : ""}>${spin}שחרר</button>` : "";
  };
  async function setPullTask(A, take) {
    if (!A || S.pull.taking) return;
    S.pull.taking = true; render();
    try {
      const rep = await NA.task({ course: A.courseFolder, assignment: A.folder, stage: "pull", take });
      A.owners = { ...(A.owners || {}) };
      if (rep.owner) A.owners.pull = rep.owner; else delete A.owners.pull;
      toast(take ? `המשיכה של ${A.title} אצלך עכשיו` : `המשיכה של ${A.title} שוחררה`);
    } catch (e) {
      toast(NA.describeError(e), ICON.warn);
    } finally {
      S.pull.taking = false; render();
    }
  }
  function pullView() {
    const A = cur();
    if (!A) return chooseView();
    const P = S.pull, h = S.health, n = NM.countsOf(A), run = P.run && P.run.aid === A.id ? P.run : null;
    const other = !!P.run && !run, otherA = other && asg(P.run.aid);
    const v = run ? NM.pullProgress(run.p) : null;
    const kind = run ? "running" : n.pulled ? "done" : "todo";
    const block = run ? "" : NM.runBlock("pull", runsOf(A)), no = mayNot("pull");
    const can = !!(h && h.pullByScript) && !P.run && !P.busy && !!(S.state && S.state.root) && !block && !no;
    const status = run ? `${ICON.spin}${esc(v.short)}` : A.pulledAt ? `${ICON.check}נמשכה ${esc(when(A.pulledAt))}` : "עוד לא נמשכה";
    const btn = `<span class="pick-wrap"><button class="btn ${n.pulled ? "secondary" : "primary"} lg" data-act="pull-pick" aria-expanded="${P.pick === A.id}" aria-haspopup="dialog" ${can ? "" : "disabled"}>${run || P.busy ? ICON.spin : ICON.pull}${run ? "מושך…" : P.busy ? "מכין סקריפט…" : "משוך הגשות"}${can ? `<span class="caret" aria-hidden="true">▾</span>` : ""}</button>${can && P.pick === A.id ? pullPickHTML(A) : ""}</span>`;
    const side = `<span class="stage-status ${kind}">${status}</span>${btn}`;
    const warnings = (A.warnings || []).length ? `<div class="banner warn">${ICON.warn}<div>${A.warnings.map((w) => `<div>${esc(w)}</div>`).join("")}</div></div>` : "";
    const idField = A.empty && !run ? panel("המטלה במודל", `<div class="panel-body"><p class="lead-line">${esc(A.title)} עוד לא נמשכה. בפעם הראשונה המערכת צריכה לדעת איזו מטלה במודל זו: מדביקים כאן את הקישור לעמוד המטלה. מהפעם הבאה הוא כבר שמור.</p>
        <div class="field moodle-id"><label for="moodle-id">הקישור למטלה במודל, או רק המספר שאחרי <span dir="ltr">id=</span></label>
          <input id="moodle-id" dir="ltr" inputmode="url" autocomplete="off" value="${esc(P.draft[A.id] || "")}" placeholder="https://moodle.bgu.ac.il/moodle/mod/assign/view.php?id=…"></div></div>`) : "";
    const st = run ? v.step : n.pulled ? 4 : -1;
    const steps = ["הורדה ממודל (סקריפט בדפדפן שלך)", "בדיקה שה-ZIP שלם", "חילוץ ה-ZIP (במחשב הזה בלבד)", "מספור ההגשות ועדכון טבלת המפתח"]
      .map((t, i) => [t, i < st ? "done" : i === st ? "running" : "pending", i === st && run ? v.short : ""]);
    const pulls = NM.pullsOf(A), owner = A.owners && A.owners.pull, me = myName();
    const moodleUrl = A.moodleId ? `https://moodle.bgu.ac.il/moodle/mod/assign/view.php?id=${encodeURIComponent(A.moodleId)}&action=grading` : "";
    const status2 = panel("מצב המשיכה", `<div class="panel-body"><dl class="kv basis">
        <div><dt>עבודות בתיקייה</dt><dd class="num">${n.pulled}</dd></div>
        <div><dt>המשיכה האחרונה</dt><dd>${A.pulledAt ? esc(when(A.pulledAt)) : "עוד לא"}</dd></div>
        <div><dt>משיכות שנרשמו</dt><dd class="num">${pulls.length}</dd></div>
        <div><dt>אחראי/ת על המשיכה</dt><dd>${owner ? `${owner.who === me ? "את/ה" : esc(owner.who)}${owner.at ? `, מ-${esc(when(owner.at))}` : ""}` : "אף אחד עוד לא: מי שמושך ראשון נרשם"}${pullTaskHTML(A, owner, me)}</dd></div>
        <div><dt>המטלה במודל</dt><dd>${A.moodleId ? `<a class="link" href="${moodleUrl}" target="_blank" rel="noopener"><span dir="ltr">${esc(A.moodleId)}</span> · עמוד ההגשות</a>` : "עוד לא ידוע"}</dd></div>
      </dl>
      ${A.pulledAt && can ? `<div class="row-end"><button class="btn secondary small" data-act="pull-full">משוך הכול מחדש</button></div>` : ""}</div>`, { lg: "pull" });
    const log = panel("המשיכות האחרונות", pulls.length ? `<ul class="report-lines pull-log">${pulls.slice(0, 10).map((l) => `<li><b>${esc(when(l.at))}</b> · ${esc(l.text)}${l.actor ? ` · ${esc(l.actor)}` : ""}</li>`).join("")}</ul>`
      : `<div class="empty slim">עוד לא נרשמה משיכה של ההגשה הזו.</div>`, { meta: pulls.length > 10 ? `10 מתוך ${pulls.length}` : "" });
    return `${heroHTML(1, "משיכת הגשות", "סקריפט שמדביקים בעמוד ההגשות של מודל מוריד את ההגשות, בדפדפן שלך ובחיבור שלך. המערכת במחשב הזה קולטת אותן לתיקיית הקורס, ממוספרות ובלי שמות. בכל משיכה חוזרת רק מה שחדש או השתנה.", kind, side, "pull")}
      <div class="stage-stack">${denyBanner(no)}${warnings}${healthBlock(A, "pull")}${blockBanner(block)}
      ${other ? `<div class="banner">${ICON.spin}<div>במחשב הזה רצה עכשיו משיכה של ${esc(otherA ? otherA.title : "מטלה אחרת")}. אפשר למשוך כאן כשהיא תסתיים.</div></div>` : ""}
      ${idField}${pullScriptHTML(A)}${run ? pullRunHTML(A, run) : ""}${pullReportHTML(A)}
      ${runStepsHTML("שלבי המשיכה", steps)}
      <div class="split wide-first">${status2}${log}</div>
      ${n.pulled && !run ? `<div class="row-end"><a class="btn primary" href="#rubric">${ICON.check}לשלב הבא: המחוון ←</a></div>` : ""}</div>`;
  }

  // ---------- שלב 4: ההחזרה למודל (חלון מעמוד הסקירה) ----------
  // As the current site uploads (website/app.js prepareLocalSend, startLocalSend, followSend, sendPanelHTML): prepare a
  // batch (ZIPs on this computer, nothing goes up), a confirm panel, and only after the person's yes there the server
  // gives the script to paste on Moodle's page. Only "all": a part of the works waits for a decision about Moodle
  const upAsg = () => asg(S.up.aid);
  const upJobHere = (A) => NM.sendFor(S.up.job, A);
  function openUpload(A) {
    const U = S.up;
    if (U.aid !== A.id) { U.batch = null; U.grades = null; U.scope = "all"; }
    U.open = true; U.aid = A.id; U.ended = null;
    render();
  }
  // why the return of A can't start here now: someone else holds it, or another run of A is on ("": it can)
  const upLock = (A) => { const o = NM.returnOwner(A, myName()); return o ? `ההחזרה של המטלה הזו אצל ${o.who}.` : NM.runBlock("upload", runsOf(A)); };
  async function uploadPrepare() {
    const A = upAsg(), U = S.up;
    if (!A || U.busy || (U.job && U.job.running) || !NM.uploadScopeOk(U.scope) || !(S.health && S.health.uploadByScript) || upLock(A)) return;
    U.busy = true; U.batch = null; U.ended = null; render();
    try {
      const rep = await NA.uploadPrepare({ course: A.courseFolder, assignment: A.folder, byScript: true });
      const only = NM.gradesOnly(rep);  // every marked work is already in Moodle: only grades wait (website/app.js prepareLocalSend)
      if (only) U.grades = { count: only, aid: A.id, summary: NM.gradesOnlyText(only), shownAt: Date.now() };
      else U.batch = { ...rep, aid: A.id, shownAt: Date.now() };  // its yes counts only after YES_WAIT_MS (a double click)
    } catch (e) {
      toast(NA.describeError(e), ICON.warn);
    } finally {
      U.busy = false; render();
    }
  }
  // after the yes on the batch (or "המשך" after a stop): the server starts, and gives the script to paste
  async function uploadStart(batchId, dryRun = false) {
    const A = upAsg(), U = S.up;
    if (!A || !batchId || U.busy || (U.job && U.job.running) || upLock(A)) return;
    U.busy = true; U.ended = null; render();
    try {
      const rep = await NA.uploadStart({ course: A.courseFolder, assignment: A.folder, batchId, byScript: true, dryRun: !!dryRun });
      U.script = rep.script ? { script: rep.script, url: rep.url, batchId } : null;
      delete rep.script;
      U.job = rep;
      if (!dryRun) U.batch = null;  // after a dry run the confirm panel stays, for the upload itself
      U.stopping = false;
      followSend();
    } catch (e) {
      toast(NA.describeError(e), ICON.warn);
    } finally {
      U.busy = false; render();
    }
  }
  // "בדיקה מול מודל": only the check after an upload (POST api/upload/verify/start). Nothing is prepared or uploaded: the
  // server gives the script, the person pastes it in Moodle's console, and it only reads what Moodle holds
  async function verifyStart() {
    const A = upAsg(), U = S.up;
    if (!A || U.busy || (U.job && U.job.running) || NM.returnOwner(A, myName()) || NM.runBlock("upload", runsOf(A)) || !(S.health && S.health.uploadByScript)) return;
    U.busy = true; U.batch = null; U.grades = null; U.ended = null; render();
    try {
      const rep = await NA.verifyStart(A);
      U.script = rep.script ? { script: rep.script, url: rep.url, batchId: "" } : null;
      delete rep.script;
      U.job = rep;
      U.stopping = false;
      followSend();
    } catch (e) {
      toast(NA.describeError(e), ICON.warn);
    } finally {
      U.busy = false; render();
    }
  }
  // "העלה N ציונים" (website/app.js gradesButton → prepareLocalGrades): how many wait, and the confirm panel
  async function gradesPrepare() {
    const A = upAsg(), U = S.up;
    // feedbackOnlyOf: the count of grades waiting may be older than the course's settings (the server's view of an
    // assignment does not watch the course's settings folder); its button is off, and the click is refused here too
    if (!A || U.busy || (U.job && U.job.running) || upLock(A) || feedbackOnlyOf(A)) return;
    U.busy = true; U.batch = null; U.ended = null; render();
    try {
      const g = await NA.grades(A.courseFolder, A.folder);
      if (g.uploading) toast(`${g.uploading} מעלה את המטלה הזו עכשיו.`, ICON.warn);
      else if (!g.count) toast("אין ציונים חדשים להעלאה.", ICON.check);
      else U.grades = { ...g, aid: A.id, shownAt: Date.now() };
    } catch (e) {
      toast(NA.describeError(e), ICON.warn);
    } finally {
      U.busy = false; render();
    }
  }
  // after the yes on the grades (website/app.js startLocalGrades): the server starts and gives the script to paste
  async function gradesStart() {
    const A = upAsg(), U = S.up;
    if (!A || !U.grades || U.grades.aid !== A.id || U.busy || (U.job && U.job.running) || upLock(A)) return;
    U.busy = true; U.ended = null; render();
    try {
      const rep = await NA.gradesStart({ course: A.courseFolder, assignment: A.folder, byScript: true });
      U.script = rep.script ? { script: rep.script, url: rep.url, batchId: "" } : null;
      delete rep.script;
      U.job = rep;
      U.grades = null;
      U.stopping = false;
      followSend();
    } catch (e) {
      toast(NA.describeError(e), ICON.warn);
    } finally {
      U.busy = false; render();
    }
  }
  async function followSend() {
    const U = S.up;
    if (U.follow) return;
    U.follow = true;
    let job = U.job, shown = job && job.done, failures = 0;
    try {
      while (job && job.running) {
        await sleep(SEND_POLL_MS);
        try { job = await NA.uploadStatus(); failures = 0; } catch (e) { if (++failures >= 3) throw e; continue; }
        U.job = job;
        quietRender();
        if (job.done !== shown) { shown = job.done; await loadFresh(); }  // every ZIP that went up marks its works "הוחזרה"
      }
    } catch (e) {
      toast(`אי אפשר לקבל את מצב ההעלאה: ${NA.describeError(e)}`, ICON.warn);
    } finally {
      U.follow = false; U.stopping = false;
    }
    await loadFresh();
    if (job && !job.running) {
      const verifying = job.phase === "verify";
      let text = [job.message || (verifying ? (job.stopped ? "הבדיקה נעצרה" : "הבדיקה הסתיימה") : job.stopped ? "ההעלאה נעצרה" : "ההעלאה הסתיימה"), NM.verifyAdvice(job)].filter(Boolean).join(" ");
      const A = asgOf(job.course, job.assignment);
      if (A && !verifying && !job.dry_run && feedbackOnlyOf(A)) text = `${text} ${NM.NO_GRADES_LINE}.`;
      if (A) U.ended = { aid: A.id, text, warn: !!job.stopped || (verifying && !(job.verify && job.verify.ok && job.verify.complete)) };
      if (!job.stopped) U.script = null;
      render();
      toast(text, job.stopped ? ICON.warn : ICON.check);
    }
  }
  async function uploadStop() {
    const U = S.up;
    if (!U.job || !U.job.running || U.stopping) return;
    U.stopping = true; render();
    try {
      const j = await NA.uploadStop();
      if (!U.follow) U.job = j;
    } catch (e) {
      U.stopping = false; render();
      toast(NA.describeError(e), ICON.warn);
    }
  }
  // "העבר אליי" (website/app.js changeTask, from its task board): the return of A becomes mine, with the same body
  async function takeReturn(A) {
    if (!A || S.up.taking) return;
    S.up.taking = true; render();
    try {
      const rep = await NA.task({ course: A.courseFolder, assignment: A.folder, stage: "return", take: true });
      A.owners = { ...(A.owners || {}), return: rep.owner };
      toast(`ההחזרה של ${A.title} אצלך עכשיו`);
    } catch (e) {
      toast(NA.describeError(e), ICON.warn);
    } finally {
      S.up.taking = false; render();
    }
  }
  // the return held by someone else: whose, since when, and taking it over
  const ownerBanner = (A, o) => `<div class="banner warn">${ICON.warn}<div><b>ההחזרה של המטלה הזו אצל ${esc(o.who)}</b>${o.at ? `, מ-${esc(when(o.at))}` : ""}. רק מי שהיא אצלו מעלה אותה למודל. אפשר להעביר אותה אליך.</div>
      <button class="btn secondary small" data-act="return-take" ${S.up.taking ? "disabled" : ""}>${S.up.taking ? ICON.spin : ""}העבר אליי</button></div>`;
  const YES_WAIT_MS = 600;
  async function sendScriptCopy() {
    const sc = S.up.script;
    if (!sc) return false;
    const ok = await copyText(sc.script);
    toast(ok ? "הסקריפט הועתק. מדביקים ב-Console של מודל." : "ההעתקה נכשלה. לוחצים שוב על הכפתור.", ok ? ICON.check : ICON.warn);
    return ok;
  }
  async function sendScriptGo() {
    const sc = S.up.script;
    if (!sc || !(await sendScriptCopy())) return;
    window.open(sc.url, "_blank");  // no noopener: the script on Moodle's page asks the system through this tab
  }
  // Moodle's page may not connect to this computer (Content-Security-Policy), so the script there asks through this
  // tab (website/app.js, the same listener): only Moodle's page, only the four addresses of the script upload
  // (NM.relayAsk), and the server checks the run's token
  window.addEventListener("message", async (e) => {
    const ask = NM.relayAsk(e.data, e.origin, S.health && S.health.moodleOrigin, !!e.source);
    if (!ask) return;
    const out = { bodekReply: ask.id, ...(await NA.scriptRelay(ask.path, ask.post, ask.body)) };
    e.source.postMessage(out, e.origin, out.body ? [out.body] : []);
  });

  // the window's body, by where the return is: running (its script to paste, or its progress), a batch waiting for the
  // yes, how it ended, or the choice of what goes up. foot: its buttons
  function uploadBody(A) {
    const U = S.up, job = U.job, busy = U.busy;
    if (job && job.running && !upJobHere(A)) {
      const o = asgOf(job.course, job.assignment);
      return { body: `<div class="banner">${ICON.spin}<div>העלאה למודל רצה עכשיו ב${esc(o ? o.title : "מטלה אחרת")}. אפשר להכין העלאה חדשה כשהיא תסתיים.</div></div>`,
        foot: `<button class="btn secondary" data-act="modal-close">סגירה</button>` };
    }
    if (job && job.running) {
      if (job.by_script && job.script_state === "paste") {
        const sc = U.script && U.script.batchId === (job.batch_id || "") ? U.script : null;
        return { title: `${job.phase === "verify" ? "בדיקה מול מודל" : job.dry_run ? "בדיקה יבשה מול מודל" : job.phase === "grades" ? "העלאת ציונים למודל" : "העלאה למודל"}: הסקריפט מוכן`, body: `
          <p class="send-line">${ICON.spin}<b>${sc ? "לחיצה אחת מעתיקה את הסקריפט ופותחת את עמוד ההגשות במודל. אחריה:" : "ההעלאה מחכה לסקריפט, אבל העמוד נטען מחדש והסקריפט כבר לא כאן. מבטלים ולוחצים שוב על כפתור ההעלאה."}</b></p>
          ${sc ? UPLOAD_PASTE_STEPS : ""}
          <p class="hint">${job.phase === "verify" ? "הסקריפט רק קורא ממודל (גיליון ציונים טרי, וקובצי המשוב וההגשות של כל סטודנט) והמערכת משווה למה שנשלח. הוא לא מעלה ולא משנה כלום, ו-Claude לא פותח את מודל. אחרי 10 דקות בלי הדבקה ההמתנה נגמרת." : job.dry_run ? "בבדיקה יבשה הסקריפט בודק את הטופס של מודל ומצרף את הקובץ הראשון, בלי לייבא. שום דבר לא משתנה במודל." : "הסקריפט מעלה רק את מה שאישרת (קובצי ה-ZIP, ואחריהם הציונים), למטלה הזו בלבד, בחיבור שלך למודל. הוא לא משנה שום הגדרה, ו-Claude לא פותח את מודל."} אחרי 10 דקות בלי הדבקה ההמתנה נגמרת, ושום דבר לא עולה.</p>`,
          foot: `<span class="tag warn">מחכה שתדביקו</span>
            <button class="btn ghost" data-act="send-stop" ${U.stopping ? "disabled" : ""}>ביטול</button>
            ${sc ? `<button class="btn secondary" data-act="send-script-copy">העתק שוב</button>
            <button class="btn primary" data-act="send-script-go">${ICON.upload}העתק את הסקריפט ופתח את מודל</button>` : ""}` };
      }
      const pct = NM.sendPct(job);
      return { title: job.phase === "verify" ? "בדיקה מול מודל" : job.phase === "grades" ? "העלאת ציונים למודל" : "העלאה למודל", body: `
          <p class="send-line">${ICON.spin}<b>${esc(NM.sendText(job))}</b></p>
          <div class="send-bar" role="progressbar" aria-label="התקדמות ההעלאה" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}"><i style="width:${pct}%"></i></div>
          ${job.by_script ? `<p class="hint">הסקריפט רץ בלשונית של מודל: לא סוגרים אותה עד שהפס שבראשה ירוק.</p>` : ""}
          ${U.stopping ? `<p class="hint">ביקשת לעצור: ההעלאה תיעצר אחרי הקובץ הנוכחי.</p>` : ""}`,
        foot: `${job.phase === "grades" || job.phase === "verify" ? "" : `<span class="tag">${esc(job.done || 0)} מתוך ${esc(job.total)} הועלו</span>
          <button class="btn secondary" data-act="send-stop" ${U.stopping ? "disabled" : ""}>עצור אחרי הקובץ הנוכחי</button>`}
          <button class="btn ghost" data-act="modal-close">להמשיך ברקע</button>` };
    }
    const owner = NM.returnOwner(A, myName()), runBlk = NM.runBlock("upload", runsOf(A));
    const locked = owner ? ownerBanner(A, owner) : blockBanner(runBlk);
    const g = U.grades && U.grades.aid === A.id ? U.grades : null;
    if (g) {
      return { title: "אישור העלאת ציונים", body: `${locked}
          <p class="send-line"><b>${esc(g.summary)}</b></p>
          <p class="hint">אחרי האישור מקבלים סקריפט להדבקה בעמוד ההגשות במודל. הוא מביא ממודל את גיליון הציונים, המערכת ממלאת את הציונים לפי המספרים, והסקריפט מעלה אותו בחיבור שלך. לפני השמירה מודל מראה רשימה של כל השינויים, והם נשמרים רק אם הרשימה מראה בדיוק את מה שציפינו. אחרת שום ציון לא משתנה.</p>`,
        foot: `<span class="tag warn">ממתין לאישור</span>
          <button class="btn secondary" data-act="grades-cancel" ${busy ? "disabled" : ""}>ביטול</button>
          <button class="btn primary" data-act="grades-confirm" ${busy || locked ? "disabled" : ""}>${busy ? ICON.spin : ICON.upload}העלה ציונים</button>` };
    }
    const b = U.batch && U.batch.aid === A.id ? U.batch : null;
    if (b) {
      const notes = NM.batchNotes(b), noteList = notes.length ? `<ul class="report-lines send-notes">${notes.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : "";
      if (!(b.zips || []).length) {
        return { body: `<p class="send-line"><b>אין עבודות חדשות להעלאה</b></p>${noteList}`, foot: `<button class="btn secondary" data-act="send-cancel">סגור</button>` };
      }
      return { title: "אישור העלאה למודל", body: `${locked}
          <p class="send-line"><b>${esc(b.summary)}</b></p>
          <div class="up-what"><dl class="kv">
            <div><dt>המטלה</dt><dd>${esc(b.title || A.title)}${b.assignment_id ? ` · מודל <span dir="ltr">${esc(b.assignment_id)}</span>` : ""}</dd></div>
            <div><dt>קובצי ZIP</dt><dd class="num">${b.zips.length}</dd></div>
            <div><dt>סטודנטים</dt><dd class="num">${esc(b.students)}</dd></div>
            <div><dt>קבצים</dt><dd class="num">${esc(b.files)}</dd></div>
          </dl></div>
          <ul class="send-zips" dir="ltr">${b.zips.map((z) => `<li><code>${esc(z.name)}</code><span>${esc(z.count)} files, ${esc(z.mb)} MB</span></li>`).join("")}</ul>
          ${noteList}
          ${feedbackOnlyOf(A) ? `<p class="send-line">${esc(NM.NO_GRADES_LINE)}</p>` : ""}
          ${b.by_script ? `<p class="hint">אחרי האישור מקבלים סקריפט להדבקה בעמוד ההגשות במודל, והוא מעלה את הקבצים בחיבור שלך, ואחריהם את הציונים. בפעם הראשונה כדאי להתחיל ב"בדיקה יבשה": היא בודקת את הטופס של מודל ולא מייבאת כלום.</p>` : ""}
          <p class="send-warn">${ICON.warn}<span>${b.by_script ? "אחרי שמדביקים את הסקריפט הקבצים נכנסים למודל מיד, בלי מסך אישור נוסף." : "אחרי הלחיצה הקבצים נכנסים למודל מיד, בלי מסך אישור נוסף."}</span></p>`,
        foot: `<span class="tag warn">ממתין לאישור</span>
          <button class="btn secondary" data-act="send-cancel" ${busy ? "disabled" : ""}>ביטול</button>
          ${b.by_script ? `<button class="btn secondary" data-act="send-dry" ${busy || locked ? "disabled" : ""}>בדיקה יבשה</button>` : ""}
          <button class="btn primary" data-act="send-confirm" ${busy || locked ? "disabled" : ""}>${busy ? ICON.spin : ICON.upload}כן, להעלות</button>` };
    }
    const block = healthBlock(A, "upload");
    if (block) return { body: block, foot: `<button class="btn secondary" data-act="modal-close">סגירה</button>` };
    // what goes up: the choice, how many of each, and what each student gets
    const V = rvOf(A), seen = seenSet(A), sel = selSet(V), subs = A.subs || [];
    const sets = Object.fromEntries(["all", "seen", "sel"].map((k) => [k, NM.uploadNumbers(subs, k, seen, sel)]));
    const pick = sets[U.scope] || [], notSeen = pick.filter((id) => !seen.has(id)).length, ok = NM.uploadScopeOk(U.scope);
    const opt = (k, label, small) => `<label class="rcard" ${sets[k].length || k === U.scope ? "" : 'aria-disabled="true"'}><input type="radio" name="up-pick" data-up-pick="${k}" ${U.scope === k ? "checked" : ""} ${sets[k].length || k === U.scope ? "" : "disabled"}>
      <div><b>${label}</b><small>${small}</small></div><span class="n num">${sets[k].length}</span></label>`;
    const resume = upJobHere(A) ? NM.sendResume(job) : null;
    const stopped = upJobHere(A) && job.stopped && job.phase === "grades"
      ? `<div class="banner warn">${ICON.warn}<div><b>העלאת הציונים נעצרה.</b> ${esc(job.stopped === "needs_login" ? "צריך להתחבר שוב למודל בכרום, ואז ללחוץ שוב על כפתור ההעלאה: הוא יעלה את הציונים." : `${job.message || ""} לחיצה נוספת על כפתור ההעלאה תנסה שוב את הציונים.`)}</div></div>`
      : upJobHere(A) && job.stopped ? `<div class="banner warn">${ICON.warn}<div><b>${job.dry_run ? "הבדיקה היבשה נעצרה" : "ההעלאה הקודמת נעצרה"}: ${esc(job.done || 0)} מתוך ${esc(job.total)} ${job.dry_run ? "נבדקו" : "הועלו"}.</b> ${esc(job.stopped === "needs_login" ? `צריך להתחבר שוב למודל בכרום. אחרי ההתחברות לוחצים '${resume ? resume.label : "המשך"}'.` : job.message || "")}</div>
        ${resume ? `<button class="btn primary small" data-act="send-resume" ${busy || locked ? "disabled" : ""}>${ICON.redo}${esc(resume.label)}</button>` : ""}</div>` : "";
    const ended = U.ended && U.ended.aid === A.id ? `<div class="notice ${U.ended.warn ? "" : "ok"}">${U.ended.warn ? ICON.warn : ICON.check}<div><b>${esc(U.ended.text)}</b></div></div>` : "";
    return { body: `${locked}${ended}${stopped}
        <div class="up-pick">
          ${opt("all", "כל העבודות הבדוקות", "כולל עבודות שלא עברת עליהן")}
          ${opt("seen", "רק העבודות שעברת עליהן", 'מה שסימנת "עברתי"')}
          ${opt("sel", "רק מה שסימנת בטבלה", "תיבות הסימון בעמוד הסקירה")}
        </div>
        ${ok ? "" : `<p class="send-warn" role="status">${ICON.warn}<span>מחכה להחלטה על מודל: העלאה של חלק מהעבודות עוד לא נתמכת</span></p>`}
        <div class="up-what"><dl class="kv">
          <div><dt>עולות למודל</dt><dd>${ok && pick.length ? "עד " : ""}${plural(pick.length, "עבודה אחת", "עבודות")}${ok ? ": רק מה שחדש או השתנה מאז ההעלאה האחרונה" : ""}</dd></div>
          <div><dt>מתוכן לא עברת עליהן</dt><dd class="${notSeen ? "warn" : ""}">${notSeen ? `${notSeen} (הן יעלו כמו שהמערכת בדקה)` : "אין: עברת על כולן"}</dd></div>
          <div><dt>מה מקבל כל סטודנט</dt><dd>ה-PDF שלו עם ההערות</dd></div>
          <div><dt>הציונים</dt><dd>${feedbackOnlyOf(A) ? esc(NM.NO_GRADES_LINE) : `עולים אחרי הקבצים, באותה הדבקה${A.gradesToSend ? ` · ${esc(A.gradesToSend)} ציונים של עבודות שכבר במודל מחכים להעלאה` : ""}`}</dd></div>
          <div><dt>לאן</dt><dd>מודל · ${esc(A.title)}${A.moodleId ? ` (<span dir="ltr">${esc(A.moodleId)}</span>)` : ""}</dd></div>
        </dl></div>
        <p class="hint">"הכנת הקבצים" בונה במחשב הזה את קובצי ה-ZIP ומראה בדיוק מה יעלה. עוד לא עולה כלום.</p>`,
      foot: `<span class="hint">שום דבר לא עולה לפני "כן, להעלות".</span>
        <button class="btn secondary" data-act="modal-close">ביטול</button>
        <button class="btn secondary" data-act="verify-go" ${busy || locked || !(S.health && S.health.uploadByScript) ? "disabled" : ""} title="${esc(upLock(A) || "קורא ממודל מה יש אצל כל סטודנט ומשווה למה שנשלח. לא מעלה כלום")}">בדיקה מול מודל</button>
        ${A.gradesToSend && feedbackOnlyOf(A) ? `<button class="btn secondary" data-act="grades-flow" disabled title="${esc(NM.NO_GRADES_LINE)}">${ICON.upload}העלה ציונים</button>`
          : A.gradesToSend ? `<button class="btn secondary" data-act="grades-flow" ${busy || locked ? "disabled" : ""} title="הציונים עולים רק בלחיצה הזו, של עבודות שהקבצים הבדוקים שלהן כבר במודל">${ICON.upload}העלה ${esc(A.gradesToSend)} ציונים</button>` : ""}
        <button class="btn primary" data-act="send-prepare" ${ok && pick.length && !busy && !locked ? "" : "disabled"}>${busy ? ICON.spin : ICON.upload}${busy ? "מכין…" : "הכנת הקבצים"}</button>` };
  }
  function uploadModalHTML() {
    const A = upAsg();
    if (!A) return "";
    const x = uploadBody(A), c = course(A.courseId);
    return `<div class="modal" role="dialog" aria-modal="true" aria-labelledby="up-title">
      <div class="modal-head"><div><h2 id="up-title">${esc(x.title || "העלאה למודל")}</h2><p>${esc(A.title)}${c ? ` · ${esc(c.name)}` : ""}</p></div>
        <span class="end" style="display:flex;gap:8px;align-items:center;margin-inline-start:auto">${lgBtn("upload")}
        ${S.up.busy ? "" : `<button class="icon-act" data-act="modal-close" aria-label="סגירה">${ICON.close}</button>`}</span></div>
      ${lgBox("upload", true)}
      <div class="modal-body">${x.body}</div>
      <div class="modal-foot">${x.foot}</div></div>`;
  }
  function renderModal() {
    const m = $("#modal");
    if (!m) return;
    const html = S.add ? addModalHTML() : S.up.open ? uploadModalHTML() : "";
    m.hidden = !html;
    m.innerHTML = html;
    guard(m);
  }
  // the review page's "העלאה למודל" (website/app.js stageButton "ret"): someone else's return is "אצל <name>" with
  // "העבר אליי"; while another run of the assignment is on, it waits; my upload that runs opens its window
  function upButtonHTML(A, V) {
    const owner = NM.returnOwner(A, myName()), mine = !!(S.up.job && S.up.job.running && upJobHere(A));
    if (owner && !mine) return `<button class="btn secondary" disabled title="${esc(`ההחזרה של המטלה הזו אצל ${owner.who}`)}">${ICON.upload}אצל ${esc(owner.who)}</button>
      <button class="btn ghost small" data-act="return-take" ${S.up.taking ? "disabled" : ""}>${S.up.taking ? ICON.spin : ""}העבר אליי</button>`;
    const block = mine ? "" : NM.runBlock("upload", runsOf(A));
    const why = mayNot("upload") || (!V.finished ? "קודם לוחצים 'סיימתי'" : block);
    return `<button class="btn primary" data-act="upload-open" ${why ? `disabled title="${esc(why)}"` : ""}>${mine ? ICON.spin : ICON.upload}העלאה למודל</button>`;
  }
  // on the review page: the upload of this assignment, running or stopped, also with the window closed
  function uploadBanner(A) {
    const job = S.up.job;
    if (!upJobHere(A) || S.up.open) return "";
    if (job.running) return `<div class="banner">${ICON.spin}<div><b>${job.by_script && job.script_state === "paste" ? "ההעלאה למודל מחכה שתדביקו את הסקריפט בעמוד ההגשות של מודל." : esc(NM.sendText(job))}</b></div><button class="btn secondary small" data-act="upload-view">לחלון ההעלאה</button></div>`;
    if (job.stopped) return `<div class="banner warn">${ICON.warn}<div><b>${job.dry_run ? "הבדיקה היבשה מול מודל נעצרה" : job.phase === "grades" ? "העלאת הציונים נעצרה" : `ההעלאה למודל נעצרה: ${esc(job.done || 0)} מתוך ${esc(job.total)} הועלו`}.</b></div><button class="btn secondary small" data-act="upload-view">לחלון ההעלאה</button></div>`;
    return "";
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
    if (!NM.sees(person(), "works", A.courseFolder)) return;  // the server would refuse it (sees:works): never asked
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
    if (!A) return chooseView();
    // a viewer who does not see works and grades: one calm line, and no call for "עברתי", pages or notes
    if (!NM.sees(person(), "works", A.courseFolder)) return `<div class="page-head"><div><h1>סקירה והעלאה למודל</h1><p>${esc(A.title)}</p></div></div>
      ${denyBanner(NM.NO_WORKS)}`;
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
    const rubric = A.rubric || [], short = NM.shortLabels(rubric.map((r) => r.label));
    return `<header class="rv-top"><div><h1>סקירה והעלאה למודל</h1><p>${esc(A.title)}: ${W.length === 1 ? "העבודה הבדוקה" : `כל ${W.length} העבודות הבדוקות`}. עוברים, מתקנים ומוסיפים הערות.</p></div><span style="margin-inline-start:auto">${lgBtn("rvStats")}</span></header>
      ${uploadBanner(A)}
      ${regradeQueueHTML(A)}
      ${n.graded && n.returned >= n.graded ? `<div class="done-banner">${ICON.check}<div><b>כל העבודות הבדוקות הוחזרו למודל.</b>שינוי בעבודה מכאן מעדכן את הציון ואת ה-PDF במערכת, והוא יעלה למודל בהחזרה הבאה.</div></div>` : ""}
      <div class="rv-stats">
        <div class="stat"><span class="stat-l">ממוצע</span><span class="stat-v num">${NM.mean(g) ?? "—"}</span><span class="stat-s">מתוך ${max}</span></div>
        <div class="stat"><span class="stat-l">חציון</span><span class="stat-v num">${NM.median(g) ?? "—"}</span><span class="stat-s">מתוך ${max}</span></div>
        <div class="rv-progress"><div class="rv-progress-top"><b>${R.loading ? "טוען מה שעברת עליו…" : `עברת על ${seenN} מתוך ${W.length}`}</b><small>${counts.person} שהמערכת התלבטה בהן · ${counts.edited} שנערכו</small></div>
          <div class="rv-meter"><i style="width:${W.length ? (100 * seenN) / W.length : 0}%"></i></div></div>
      </div>
      ${lgBox("rvStats", true)}
      ${denyBanner(mayNot("upload"))}
      ${R.error ? `<div class="banner warn" role="alert">${ICON.warn}<div><b>לא נטען על מה עברת.</b> ${esc(R.error)}. הסינונים "עברתי" ו"עוד לא עברתי" ריקים עד שזה נטען.</div><button class="btn secondary small" data-act="reviewed-retry">לנסות שוב</button></div>` : ""}
      <section class="panel">
        <div class="rv-tools">
          <label class="search">${ICON.search}<input id="rv-q" type="search" placeholder="מספר עבודה" value="${esc(V.q)}" inputmode="numeric" aria-label="חיפוש לפי מספר עבודה"></label>
          <div class="chips">${NM.FILTERS.map((k) => `<button type="button" class="chip" data-filter="${k}" aria-pressed="${V.filter === k}">${k === "person" ? "⚑ " : ""}${RV_FILTERS[k]}<span class="c">${counts[k]}</span></button>`).join("")}</div>
          <span class="end">${lgBtn("rvTable")}
            ${V.finished ? `<span class="tag ok">סיימת · <button type="button" class="link" data-act="unfinish" style="background:none;border:0;padding:0">ביטול</button></span>`
              : `<button class="btn secondary" data-act="finish">${ICON.check}סיימתי</button>`}
            ${upButtonHTML(A, V)}
            ${lgBtn("rvUpload")}</span>
        </div>
        ${lgBox("rvTable")}${lgBox("rvUpload")}
        ${sel.size ? `<div class="sel-bar">נבחרו <b>${sel.size}</b> עבודות להעלאה חלקית · <button type="button" class="link" data-act="sel-clear">ניקוי הבחירה</button></div>` : ""}
        <div class="table-wrap"><table class="rv-table"><thead><tr>
          <th class="cb"><input type="checkbox" data-sel-all ${allSel ? "checked" : ""} aria-label="סמן את כל העבודות שמוצגות"></th>
          <th>עבודה</th><th>ציון</th><th>סעיפים שירדו בהם נקודות</th><th>הערות</th><th>צריך אדם</th><th>מצב</th></tr></thead><tbody>
          ${shown.map((s) => {
            const lost = rubric.map((q, i) => (s.q && Number(s.q[i]) < Number(q.points) ? short[i] : "")).filter(Boolean);
            const low = s.score != null && Number(s.score) < 0.6 * max;
            return `<tr class="clickable ${V.sel[s.id] ? "sel" : ""}" data-open="${esc(s.id)}" tabindex="0" role="button" aria-label="פתיחת עבודה ${esc(s.id)}">
              <td class="cb"><input type="checkbox" data-sel="${esc(s.id)}" ${V.sel[s.id] ? "checked" : ""} aria-label="סמן את עבודה ${esc(s.id)}"></td>
              <td class="wn">${esc(s.id)}</td>
              <td class="gr ${low ? "low" : ""} num">${s.score != null ? `${esc(s.score)}<small>/${max}</small>` : `<span class="muted">—</span>`}</td>
              <td><div class="lost-qs">${lost.map((x) => `<span>${esc(x)}</span>`).join("") || `<span class="muted" style="background:none;color:var(--ink-3)">—</span>`}</div></td>
              <td class="num">${(s.marks || []).length}</td>
              <td>${NM.needsPerson(s) ? `<span class="flag-i" title="${esc(s.failed || s.review || "")}">${ICON.flag}${esc(kindTitle(s))}</span>`
                : NM.flagged(s) ? `<span class="kind-was" title="${esc(s.failed || s.review || "")}">סומנה: ${esc(kindTitle(s))}</span>` : ""}</td>
              <td>${seen.has(s.id) ? `<span class="st seen">${ICON.check}עברתי</span>` : `<span class="st todo">עוד לא</span>`}${s.status === "returned" ? ` <span class="st up" title="ה-PDF המסומן עלה למודל">${ICON.upload}עלתה</span>` : ""}${s.approved ? ` <span class="edited" title="${esc(editedTitle(s))}">· נערכה</span>` : ""}${S.retry[workKey(A.id, s.id)] ? ` <span class="tag warn" title="${esc(NM.partialTitle(NM.partialSaved(S.retry[workKey(A.id, s.id)])))} בעבודה לוחצים &quot;שמור שוב&quot;">נשמרה חלקית</span>` : ""}</td></tr>`;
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
    // read again when the work was graded again while the page was open (an edit from here forgets it by itself)
    const key = workKey(A.id, s.id);
    if (S.logsOf[key] !== s.gradedAt) { delete S.logs[key]; S.logsOf[key] = s.gradedAt; }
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

  // ready-made comments for the note being added (NM.readyComments): a click fills the text and, where points may be set, the deduction
  const CHIP_SRC = { rubric: "מהמחוון", common: "נפוצה בהגשה", claude: "של Claude" };
  function chipsHTML(A, s, qi, busy) {
    const list = NM.readyComments(A, qi, s);
    if (!list.length) return "";
    return `<div class="chips-box"><label>הערות מוכנות</label><div class="chips" role="group" aria-label="הערות מוכנות לסעיף">${list.map((c, i) =>
      `<button type="button" class="chip ${c.src}" data-act="chip" data-i="${i}" ${busy ? "disabled" : ""} title="${esc(CHIP_SRC[c.src])}${c.n ? `, ${c.n} עבודות` : ""}">${pretty(c.text)}${c.pts != null ? ` <b class="num">−${num(c.pts)}</b>` : ""}${c.n ? ` <small class="num">×${c.n}</small>` : ""}</button>`).join("")}</div></div>`;
  }
  function pickChip(i) {
    const W = S.work, A = W && asg(W.aid), s = curSub(), e = W && W.edit;
    if (!e || !e.add || W.busy || !s) return;
    const q = (A.rubric || [])[e.qi], c = q && NM.readyComments(A, e.qi, s)[i];
    if (!c) return;
    e.text = window.PlainMath ? window.PlainMath.plain(NM.mathReady(c.text)) : c.text;  // the student reads A=B, not $A=B$
    if (c.pts != null && canPoints()) e.deduct = Math.min(Number(c.pts) || 0, Number(q.points));
    render();
    $("#ne-text")?.focus();
  }

  function noteEditHTML(A, s, x) {
    const e = S.work.edit, rubric = A.rubric || [], busy = S.work.busy, qi = questionOfEdit(A, s, e), q = rubric[qi];
    let after = "";
    if (q) {
      const pts = NM.pointsAfterEdits(A, s, NM.draftEdits(s, draftOf(A, s, e))), was = Number((s.q || [])[qi]) || 0;
      const grade = NM.gradeFor(A, pts);
      after = pts[qi] !== was || (s.score != null && grade !== Number(s.score))
        ? `אחרי השמירה: ${esc(q.label)} <b class="num">${num(was)} ← ${num(pts[qi])}</b> מתוך ${num(q.points)} · הציון ${grade === Number(s.score) ? `נשאר <b class="num">${grade}</b>` : `<b class="num">${num(s.score)} ← ${grade}</b>`}`
        : "הציון לא משתנה.";
    }
    return `<div class="note-edit">
      <label for="ne-text">טקסט ההערה (כך יופיע על העבודה)</label>
      <textarea id="ne-text" rows="3" placeholder="מה הסטודנט צריך לדעת" ${busy ? "disabled" : ""}>${esc(e.text)}</textarea>
      ${e.add ? `<label for="ne-q">סעיף</label><select id="ne-q" ${busy ? "disabled" : ""}>${qi < 0 ? `<option value="-1" selected>בחרו סעיף</option>` : ""}${rubric.map((r, i) => `<option value="${i}" ${i === qi ? "selected" : ""}>${esc(r.label)}</option>`).join("")}</select>` : ""}
      ${e.add && q ? chipsHTML(A, s, qi, busy) : ""}
      <label>נקודות שירדו בגלל ההערה</label>
      ${q && !canPoints() ? `<p class="ne-after"><b class="num">${num(e.deduct)}</b> מתוך ${num(q.points)}. נקודות של הערה משנים אחרי עדכון של המערכת במחשב הזה; כאן אפשר לשנות את הטקסט או למחוק את ההערה.</p>`
        : q ? `<div class="pts-row"><span class="stepper"><button type="button" id="ne-minus" data-act="pts" data-d="-0.5" aria-label="פחות" ${busy || e.deduct <= 0 ? "disabled" : ""}>−</button><span id="ne-pts" class="num">${num(e.deduct)}</span><button type="button" id="ne-plus" data-act="pts" data-d="0.5" aria-label="יותר" ${busy || e.deduct >= Number(q.points) ? "disabled" : ""}>+</button></span>
        <small>מתוך ${num(q.points)} בסעיף. 0 = הערה בלי הורדה</small></div>`
        : e.add ? `<p class="ne-after">קודם בוחרים סעיף, ואז נקודות.</p>`
        : `<p class="ne-after">הסעיף של ההערה (${esc(x.m.part || "—")}) לא נמצא במחוון, ולכן כאן משנים רק את הטקסט.</p>`}
      ${after ? `<p class="ne-after ne-sum">${after}</p>` : ""}
      <label class="ne-rm"><input type="checkbox" id="ne-rm" ${e.rm && e.rm.on ? "checked" : ""} ${busy ? "disabled" : ""}> זו הערה למחוון</label>
      ${e.rm && e.rm.on ? `<textarea id="ne-rm-text" rows="2" dir="auto" maxlength="${NM.REMARK_MAX}" placeholder="מה במחוון צריך להשתנות, ולמה" aria-label="הערה למחוון" ${busy ? "disabled" : ""}>${esc(e.rm.text)}</textarea>
        <p class="hint" style="margin:2px 0 8px">אחרי השמירה היא נשלחת לצוות כהערה על המחוון, עם מספר העבודה והשאלה. ועדה בוחנת אותה במסך המחוון.</p>` : ""}
      <div class="row"><button class="btn primary small" data-act="note-save" ${busy ? "disabled" : ""}>${busy ? ICON.spin : ICON.check}${busy ? "שומר…" : "שמור"}</button>
        <button class="btn ghost small" data-act="note-cancel" ${busy ? "disabled" : ""}>ביטול</button>
        ${e.add ? "" : `<button class="btn ghost small del" data-act="note-del" ${busy ? "disabled" : ""}>${ICON.trash}מחק הערה</button>`}</div>
    </div>`;
  }

  function workView() {
    const W = S.work, A = asg(W.aid), s = curSub(), rubric = A.rubric || [], short = NM.shortLabels(rubric.map((r) => r.label)), max = maxOf(A);
    const at = W.ids.indexOf(s.id), prev = W.ids[at - 1], next = at >= 0 ? W.ids[at + 1] : undefined;
    const seen = seenSet(A).has(s.id), q = s.q || [], notes = notesOf(A, s), pg = pagesFor(A, s.id);
    const R = S.retry[workKey(A.id, s.id)];  // written only partly: nothing else is changed until it is saved again
    // no points per question yet (failed, never finished): a first grade from the form; the notes wait for it
    const first = !R && NM.firstGrade(A, s);
    const block = first || (R && NM.firstGrade(A, s)) ? "" : NM.saveBlock(A, s, q), noRv = mayNot("review");
    const canEdit = !block && !first && !W.busy && !R && !noRv;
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
      ${R ? `<div class="banner warn wk-msg" role="alert">${ICON.warn}<div><b>${esc(NM.partialTitle(NM.partialSaved(R)))}</b> ${esc(R.why)}
        <div class="row" style="margin-top:8px"><button type="button" class="btn primary small" data-act="resave" ${W.busy ? "disabled" : ""}>${W.busy ? ICON.spin : ICON.check}שמור שוב</button>
        <span class="muted" style="font-size:13px">נשלח שוב אותו ניקוד, אותו משוב ואותן הערות. הערה שכבר נשמרה לא תתווסף פעמיים.</span></div></div></div>` : ""}
      ${W.error ? `<div class="banner warn wk-msg" role="alert">${ICON.warn}<div>${esc(W.error)}</div><button type="button" class="icon-act" data-act="msg-close" aria-label="סגירת ההודעה">${ICON.close}</button></div>` : ""}
      ${W.notice ? `<div class="banner wk-msg" role="status">${ICON.warn}<div>${esc(W.notice)}</div><button type="button" class="icon-act" data-act="msg-close" aria-label="סגירת ההודעה">${ICON.close}</button></div>` : ""}
      ${denyBanner(noRv)}
      ${block ? `<div class="banner warn wk-msg">${ICON.warn}<div><b>את העבודה הזו לא משנים מכאן.</b> ${esc(block)} <a href="../">לאתר הנוכחי</a></div></div>` : ""}
      ${NM.needsPerson(s) ? `<div class="rv-issue ${s.reviewKind === "failed" ? "k-failed" : ""}" style="margin-bottom:10px"><span class="rv-kind ${s.reviewKind === "failed" ? "k-failed" : ""}">⚑ ${esc(kindTitle(s))}</span>${s.failed || s.review ? `<p>${esc(s.failed || s.review)}</p>` : ""}</div>`
        : NM.flagged(s) ? `<p class="hint kind-was" style="margin:0 0 10px">סומנה: ${esc(kindTitle(s))}${s.failed || s.review ? ` · ${esc(s.failed || s.review)}` : ""}</p>` : ""}
      ${rubric.length ? `<div class="rv-map" style="margin-bottom:10px"><span class="rv-map-t">סעיפים</span>${rubric.map((r, i) => {
        const c = notes.filter((x) => NM.questionOf(A, x.m.part) === i).length, lost = q[i] != null && Number(q[i]) < Number(r.points);
        return `<span class="qm ${lost ? "lost" : "full"}" title="${esc(r.label)}"><b>${esc(short[i])}</b><span class="num">${num(q[i])}/${num(r.points)}</span>${c ? `<em>${c}</em>` : ""}</span>`;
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
            ${first ? (noRv ? `<fieldset class="plain-set" disabled>${firstGradeHTML(A, s)}</fieldset>` : firstGradeHTML(A, s)) : `<div class="wk-grade"><span class="big num">${num(s.score)}</span><span class="of">/ ${max}</span></div>
            ${rubric.length ? `<ul class="q-rows real">${rubric.map((r, i) => {
              const v = Number(q[i]), has = q[i] != null && Number.isFinite(v), lost = has && v < Number(r.points);
              return `<li class="${lost ? "lost" : ""}"><b>${esc(r.label)}</b><span class="track"><i style="width:${has && r.points ? Math.max(0, Math.min(100, (100 * v) / r.points)) : 0}%"></i></span><span class="num">${num(q[i])} / ${num(r.points)}</span></li>`;
            }).join("")}</ul>` : ""}
            ${s.approved ? `<p class="hint" style="margin:0">${esc(editedTitle(s))}.</p>` : ""}
            ${A.coursePolicy ? handedHTML(A, s, canEdit && !W.edit && !W.placing) : ""}
            <div class="wk-fb"><label for="wk-fb">משוב כללי לסטודנט (בעמוד הראשון של ה-PDF)</label><textarea id="wk-fb" rows="3" ${block || W.busy || noRv ? "disabled" : ""}>${esc(fb)}</textarea>
              ${fbDirty ? `<div class="fb-dirty"><span>המשוב השתנה ועוד לא נשמר.</span><button type="button" class="btn secondary small" data-act="fb-save" ${canEdit && !W.edit ? "" : "disabled"}>שמור משוב</button><button type="button" class="link" data-act="fb-undo" style="background:none;border:0;padding:0">ביטול</button></div>` : ""}</div>`}
            ${NM.regradable(s, myName()) ? `<div class="wk-regrade"><button type="button" class="btn secondary" data-act="regrade-one" ${W.busy || W.edit || W.placing || R || S.grade.busy || gradeRunOf(A) || otherGradeRun(A) ? "disabled" : ""}>${ICON.grade}לבדוק שוב עם Claude</button>
              <p class="hint" style="margin:0">הציון וההערות של העבודה יוחלפו בבדיקה החדשה</p></div>` : ""}
            <div class="wk-done">
              <button class="btn ${first ? "secondary" : "primary"}" data-act="wk-done" ${W.busy || W.edit || W.placing || R || noRv ? "disabled" : ""}>${W.busy ? ICON.spin : ICON.check}${seen ? "עברתי" : "סיימתי עם העבודה"}${next ? " · לבאה" : ""}</button>
              <p class="hint" style="margin:0">${R ? `קודם "שמור שוב": העבודה נשמרה רק בחלק מהמקומות.` : first ? `"סיימתי" רק רושם שעברת על העבודה. הציון נשמר ב"שמור ציון" שלמעלה.` : W.edit || W.placing ? "קודם שומרים או מבטלים את ההערה הפתוחה." : `"שמור" בהערה נשמר מיד במערכת. "סיימתי" רק רושם שעברת על העבודה${fbDirty ? ", ושומר קודם את המשוב" : ""}.`}</p>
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
  async function saveWork(d, okMsg, remark) {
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
      if (remark) rmQueueAdd(remark);                       // the edit is saved: the reason goes to the team (kept and retried if refused)
      return true;
    } catch (e) {
      const why = NA.describeError(e), dot = /[.!?]$/.test(why) ? "" : ".";
      if (e.status === 0) { W.error = `לא נשמר: ${why}${dot} מה שכתבת נשאר כאן; שומרים שוב כשהמערכת עונה.`; return false; }
      if (e.status === 409 && body && s) {
        // grade_edit.EditIncomplete: the places before the failed one were written (the notes come before the grade).
        // What was sent is kept, to save again (NM.resendBody); nothing else changes on this work until then
        S.retry[key] = { body, before: s, why: `${why}${dot}`, updated: (e.data && e.data.updated) || [] };
        if (remark) rmQueueAdd(remark);                     // partly saved (EditIncomplete): the reason is kept too, never dropped with the edit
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
    if (body.submitted) delete S.hd[key];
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
      if (e.status === 409) {  // still partly: again. A place written by the first try still holds what this one sent
        R.why = `${why}${dot}`; R.updated = [...new Set([...(R.updated || []), ...((e.data && e.data.updated) || [])])];
        delete S.logs[key]; await loadFresh(); return;
      }
      delete S.retry[key]; delete S.logs[key];
      W.error = `עבודה ${id} לא נשמרה: ${why}${dot} העבודה נטענה מחדש, כמו שהיא עכשיו.`;
      await loadFresh();
    } finally {
      W.busy = false;
      render();
    }
  }

  // ---------- ציון ראשון: עבודה שעוד אין לה ניקוד לכל סעיף (website/app.js: הבדיקה הידנית, saveReview) ----------
  // the form of a work, kept in S.first until saved: made from the work as it is (NM.firstDraft); one made on an older
  // version of the work and never touched is made again
  function firstOf(A, s) {
    const key = workKey(A.id, s.id), d = S.first[key];
    if (d && (d.changed || d.base === NM.subSig(s))) return d;
    return (S.first[key] = NM.firstDraft(A, s));
  }
  // "מה הוגש" on a graded work of an assignment whose Moodle grade is by what was handed in: the chips of the first grade
  // (rv-handed), the grade that goes to Moodle, and a save through the same save as a note (saveWork -> POST api/review)
  function handedHTML(A, s, can) {
    const key = workKey(A.id, s.id), hd = S.hd[key], handed = hd ? hd.handed : NM.handedOf(A, s), groups = NM.courseGroups(A);
    if (!handed || !groups.length) return "";
    const course = hd ? NM.courseOf(A, s, hd) : s.courseGrade;
    const dis = can ? "" : "disabled";
    return `<div class="fg-handed wk-handed"><b>מה הוגש</b> <small class="muted">קובע את הציון במודל</small>
        <div class="row-start" role="group" aria-label="אילו שאלות הוגשו" style="margin-top:6px;gap:6px">${groups.map((g, gi) => {
          const n = g.at.filter((i) => handed[i]).length;
          return `<button type="button" class="btn ${n ? "secondary" : "ghost"} small" data-act="rv-handed" data-which="${gi}" aria-pressed="${n > 0}" title="${n ? "הוגשה. לחיצה מסמנת שלא הוגשה" : "לא הוגשה. לחיצה מסמנת שהוגשה"}" ${dis}>${n ? ICON.check : ICON.close}${esc(/^\d+$/.test(g.name) ? `שאלה ${g.name}` : g.name)}${n && n < g.at.length ? " (חלקית)" : ""}</button>`;
        }).join("")}<button type="button" class="link" data-act="rv-handed" data-which="all" style="background:none;border:0;padding:0" ${dis}>הכול הוגש</button></div>
        <p class="hint">הציון שיעלה למודל: <b class="num" id="wk-course">${course == null ? "—" : num(course)}</b> מתוך ${esc(maxOf(A))}${s.courseWhy && !hd ? ` · ${esc(s.courseWhy)}` : ""}.</p>
        ${hd ? `<div class="fb-dirty"><span>מה שסימנת כמוגש עוד לא נשמר.</span><button type="button" class="btn secondary small" data-act="rv-handed-save" ${dis}>שמור מה הוגש</button><button type="button" class="link" data-act="rv-handed-undo" style="background:none;border:0;padding:0" ${W_busy()}>ביטול</button></div>` : ""}</div>`;
  }
  const W_busy = () => (S.work && S.work.busy ? "disabled" : "");
  function firstGradeHTML(A, s) {
    const d = firstOf(A, s), rubric = A.rubric || [], busy = S.work.busy, max = maxOf(A);
    const course = NM.courseOf(A, s, d), groups = NM.courseGroups(A);
    const ready = !NM.firstCheck(A, d);
    const handed = A.coursePolicy && d.handed ? `<div class="fg-handed"><b>מה הוגש</b> <small class="muted">קובע את הציון במודל</small>
        <div class="row-start" role="group" aria-label="אילו שאלות הוגשו" style="margin-top:6px;gap:6px">${groups.map((g, gi) => {
          const n = g.at.filter((i) => d.handed[i]).length;
          return `<button type="button" class="btn ${n ? "secondary" : "ghost"} small" data-act="fg-handed" data-g="${gi}" aria-pressed="${n > 0}" title="${n ? "הוגשה. לחיצה מסמנת שלא הוגשה" : "לא הוגשה. לחיצה מסמנת שהוגשה"}" ${busy ? "disabled" : ""}>${n ? ICON.check : ICON.close}${esc(/^\d+$/.test(g.name) ? `שאלה ${g.name}` : g.name)}${n && n < g.at.length ? " (חלקית)" : ""}</button>`;
        }).join("")}<button type="button" class="link" data-act="fg-handed" data-g="all" style="background:none;border:0;padding:0" ${busy ? "disabled" : ""}>הכול הוגש</button></div>
        <p class="hint">הציון שיעלה למודל: <b class="num" id="fg-course">${course == null ? "—" : num(course)}</b> מתוך ${esc(max)}${s.courseWhy && !d.handedChanged ? ` · ${esc(s.courseWhy)}` : ""}. במטלה הזו הציון במודל נקבע לפי השאלות שהוגשו, לא לפי הניקוד.</p></div>` : "";
    return `<div class="first-grade" id="first-grade">
        <div class="banner wk-msg" style="margin:0 0 10px">${ICON.warn}<div><b>ציון ראשון.</b> לעבודה הזו עוד אין ניקוד לכל סעיף (הבדיקה שלה נכשלה או לא הסתיימה). הציון ניתן כאן, כמו בבדיקה הידנית באתר הנוכחי: ניקוד לכל סעיף, הערה לכל סעיף ומשוב.</div></div>
        <div class="wk-grade"><span class="big num" id="fg-total">${ready ? num(NM.gradeFor(A, d.points)) : "—"}</span><span class="of">/ ${max}</span></div>
        ${rubric.map((r, i) => `<div class="fg-q" style="padding:8px 0;border-bottom:1px solid var(--rule)">
          <div style="display:flex;align-items:center;gap:8px"><b style="flex:1">${esc(r.label)}</b>
            <span class="rpts"><input type="number" min="0" max="${esc(r.points)}" step="0.5" style="width:80px" data-fg-pt="${i}" aria-label="ניקוד ל${esc(r.label)}, מ-0 עד ${esc(r.points)}" value="${d.points[i] == null ? "" : esc(d.points[i])}" ${busy ? "disabled" : ""}><span>/ ${num(r.points)}</span></span></div>
          <textarea rows="2" data-fg-comment="${i}" aria-label="הערה ל${esc(r.label)}" placeholder="הערה לסעיף (לא חובה)" style="margin-top:6px;width:100%;box-sizing:border-box" ${busy ? "disabled" : ""}>${esc(d.comments[i])}</textarea></div>`).join("")}
        ${handed}
        <div class="wk-fb"><label for="fg-fb">משוב כללי לסטודנט (בעמוד הראשון של ה-PDF)</label><textarea id="fg-fb" rows="3" data-fg-fb ${busy ? "disabled" : ""}>${esc(d.feedback)}</textarea></div>
        <div class="row-start" style="gap:8px">
          <button type="button" class="btn primary" data-act="fg-save" ${busy ? "disabled" : ""}>${busy ? ICON.spin : ICON.check}${busy ? "שומר…" : "שמור ציון"}</button>
          <button type="button" class="link" data-act="fg-zero" style="background:none;border:0;padding:0" title="0 בכל הסעיפים${A.coursePolicy ? ", ושום שאלה לא נחשבת כמוגשת" : ""}" ${busy ? "disabled" : ""}>הגשה לא תקינה: ציון 0</button></div>
        <p class="hint" id="fg-check">${esc(NM.firstCheck(A, d) || `"שמור ציון" שומר מיד במערכת, כמו "שמור" בבדיקה הידנית באתר הנוכחי: הציון, ה-PDF המסומן והמשוב מתעדכנים, והציון נרשם כמאושר בשמך.`)}</p>
      </div>`;
  }
  // the parts of the form that follow a number typed, without drawing the page again (the field keeps its caret)
  function firstLive(A, s, d) {
    const bad = NM.firstCheck(A, d), tot = $("#fg-total"), chk = $("#fg-check");
    if (tot) tot.textContent = bad ? "—" : num(NM.gradeFor(A, d.points));
    if (chk) chk.textContent = bad || `"שמור ציון" שומר מיד במערכת, כמו "שמור" בבדיקה הידנית באתר הנוכחי: הציון, ה-PDF המסומן והמשוב מתעדכנים, והציון נרשם כמאושר בשמך.`;
  }
  // "שמור ציון": POST api/review with the form (NM.firstBody), on the work as the system has it now
  async function saveFirst() {
    const W = S.work;
    if (!W || W.busy) return;
    const aid = W.aid, id = W.id, key = workKey(aid, id), d = S.first[key];
    let A = asg(aid), s = A && (A.subs || []).find((x) => x.id === id);
    if (!d || !A || !s) return;
    const bad = NM.firstCheck(A, d);
    if (bad) { W.error = `לא נשמר: ${bad}`; render(); return; }
    W.busy = true; W.error = ""; W.notice = "";
    render();
    let body = null;
    try {
      await freshState();
      A = asg(aid); s = A && (A.subs || []).find((x) => x.id === id);
      if (!s) { W.error = `עבודה ${id} כבר לא בתיקייה, ולכן שום דבר לא נשמר.`; delete S.first[key]; return; }
      if (NM.subSig(s) !== d.base || !NM.firstGrade(A, s)) {
        W.error = "העבודה השתנתה מאז שהתחלת לתת לה ציון (נבדקה, או נשמרה במחשב אחר), ולכן שום דבר לא נשמר. זו העבודה כמו שהיא עכשיו.";
        delete S.first[key];
        return;
      }
      body = NM.firstBody(A, s, d);
      const r = await NA.review(body);
      delete S.first[key];
      await saved(aid, id, body, r, "", false);
    } catch (e) {
      const why = NA.describeError(e), dot = /[.!?]$/.test(why) ? "" : ".";
      if (e.status === 0) { W.error = `לא נשמר: ${why}${dot} מה שכתבת נשאר כאן; שומרים שוב כשהמערכת עונה.`; return; }
      if (e.status === 409 && body && s) {  // written only partly: kept to save again, as a note's save
        S.retry[key] = { body, before: s, why: `${why}${dot}`, updated: (e.data && e.data.updated) || [] };
        delete S.first[key]; delete S.logs[key];
        await loadFresh();
        return;
      }
      W.error = `עבודה ${id} לא נשמרה: ${why}${dot} מה שכתבת נשאר פתוח.`;
      delete S.logs[key];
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
    delete S.hd[key];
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
    if (W && !W.edit && !W.placing && !(A && s && fbOf(A, s) !== (s.feedback ?? "")) && !(s && S.hd[workKey(W.aid, s.id)])) W.base = null;
  };
  const OPEN_FIRST = "קודם שומרים או מבטלים את ההערה הפתוחה.";
  // what holds the page on this work: a note open or being placed, or feedback not saved ("" = nothing). The course
  // settings form not saved holds every page but its own two tabs (`to`: the route asked for; none: any move)
  const openFirst = (to, picked) => {
    if (picked || to !== "rubric") { const why = rbUnsaved(); if (why) return why; }
    if (csDirtyAny() && !CS_ROUTES.includes(to)) return csOpenRule(csOf()) ? LEARN_FIRST : CS_FIRST;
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
    let remark = null;                                   // "זו הערה למחוון": the reason goes to the team once the edit is saved
    if (e.rm && e.rm.on) {
      const why = NM.remarkCheck(e.rm.text);
      if (why) { toast(why, ICON.warn); $("#ne-rm-text")?.focus(); return; }
      remark = NM.remarkBody(A, { text: e.rm.text, number: s.id, q: (A.rubric || [])[questionOfEdit(A, s, e)]?.label }, "review");
    }
    saveWork(d, e.add ? "ההערה שלך נוספה לעבודה." : (Number(m.deduct) || 0) !== e.deduct
      ? `ההורדה שונתה מ-${num(Number(m.deduct) || 0)} ל-${num(e.deduct)}.` : "ההערה עודכנה.", remark);
  }
  function deleteNote() {
    const W = S.work, A = W && asg(W.aid), s = curSub(), e = W && W.edit;
    if (!e || e.add || W.busy || !s) return;
    const ded = Number(s.marks[e.i].deduct) || 0;
    saveWork(draftOf(A, s, { ...e, remove: true }), `ההערה נמחקה${ded ? `, ו${ded === 1 ? "הנקודה חזרה" : ded === 0.5 ? "חצי הנקודה חזר" : `-${num(ded)} הנקודות חזרו`} לסעיף` : ""}.`);
  }
  function saveHanded() {
    const W = S.work, A = W && asg(W.aid), s = curSub(), hd = W && s && S.hd[workKey(W.aid, W.id)];
    if (!hd || W.busy || W.edit || W.placing) return;
    touchBase();
    saveWork({ edits: {}, adds: [], feedback: fbOf(A, s), handed: hd.handed, handedChanged: true }, "מה שהוגש נשמר.");
  }
  function saveFeedback() {
    const W = S.work, A = W && asg(W.aid), s = curSub();
    if (!W || W.busy || W.edit || !s) return;
    touchBase();
    saveWork({ edits: {}, adds: [], feedback: fbOf(A, s) }, "המשוב נשמר.");
  }

  // ---------- הגדרות הקורס ו"במילים שלי" ----------
  // One form per course folder (S.csEdit), on both tabs, saved whole by "שמור" (POST api/new/course-settings): the
  // server writes it as my file in the course's "Course settings" folder and answers with what is in effect now
  // (moodle/course_settings.read: the newest file wins). Before a save the page asks again, and someone else's save since
  // the form was read stops it (E.conflict) until the person chooses. An unsaved form holds the page like an open note.
  const CS_ROUTES = ["course-settings", "course-free"];
  const CS_FIRST = "קודם שומרים או מבטלים את השינויים בהגדרות הקורס.";
  const LEARN_FIRST = "קודם מוסיפים או מבטלים את הכלל הפתוח.";
  // grading reads the course settings once, when a run starts (grading.load_context before its loop)
  const SAVED_NEXT = "בדיקה שכבר רצה, כאן או אצל מישהו אחר בצוות, ממשיכה עם ההגדרות שהיו כשהתחילה. החדשות חלות מהבדיקה הבאה.";
  const SAVED = `ההגדרות נשמרו. ${SAVED_NEXT}`;
  const courseFolder = () => { const c = course(); return c ? c.folder || ((c.assignments || [])[0] || {}).courseFolder || null : null; };
  const csOf = (folder = courseFolder()) => (folder ? S.csEdit[folder] || null : null);
  const csOpenRule = (E) => !!E && (E.adding || E.editI != null);
  // what leaving or reloading the page would lose: a save under way, a form not saved, a rule typed and not added
  const csDirtyOf = (E) => !!E && !!E.draft && (E.busy || NM.csDirty(E.draft, E.base)
    || (E.adding && E.newText.trim() !== "") || (E.editI != null && E.editText !== (E.draft.learned[E.editI] || {}).text));
  const csDirtyAny = () => Object.values(S.csEdit).some(csDirtyOf);
  const csFresh = (r) => ({ base: r, draft: NM.csDraft(r), busy: false, error: "", notice: "", conflict: null, adding: false, newText: "", editI: null, editText: "" });
  // GET course-settings says which assignments keep their own Moodle policy; the save's answer doesn't, so it is kept apart
  const csKeepOwn = (folder, r) => { S.csOwn[folder] = r && Array.isArray(r.ownPolicy) ? r.ownPolicy : null; };
  // coming to the page from elsewhere reads the settings again (another computer's save doesn't reload the state)
  const csForget = () => {
    Object.keys(S.csEdit).forEach((k) => { const E = S.csEdit[k]; if (!E.loading && !csDirtyOf(E)) delete S.csEdit[k]; });
    Object.keys(S.lrn).forEach((k) => { if (!S.lrn[k].loading && !S.lrn[k].busy) delete S.lrn[k]; });
    Object.keys(S.undReady).forEach((k) => { if (!S.undReady[k].loading) delete S.undReady[k]; });  // installed or signed in meanwhile
  };
  function csLoad(folder) {
    S.csEdit[folder] = { loading: true };
    NA.courseSettings(folder).then((r) => { S.csEdit[folder] = csFresh(r); S.cset[folder] = { data: r }; csKeepOwn(folder, r); },
      (e) => { S.csEdit[folder] = { loadError: NA.describeError(e) }; })
      .then(() => { if (CS_ROUTES.includes(route())) render(); });
  }
  const csChanged = (E) => { E.error = ""; E.notice = ""; };
  const numOf = (v) => (String(v).trim() === "" || !Number.isFinite(Number(v)) ? null : Number(v));
  const nums = (v) => `<span class="num">${esc(v)}</span>`;
  // "21/12 16:42" stays in that order inside a Hebrew sentence (two numbers in a row flip there)
  const whenLtr = (at) => `\u2066${when(at)}\u2069`;

  // the table as Moodle gets it, under the rows (NM.tableRanges)
  function rangesHTML(table) {
    const R = NM.tableRanges(table);
    if (!R.rows.length) return "";
    return `<span class="muted">כך יעלה למודל:</span><ul>${R.under != null ? `<li>מתחת ל-${nums(R.under)} ← הציון עצמו</li>` : ""}${R.rows.map((r) => `<li>${r.until == null ? `${nums(r.from)} ומעלה` : `${nums(r.from)} עד פחות מ-${nums(r.until)}`} ← <b>${nums(NM.gNum(r.to))}</b></li>`).join("")}</ul>`;
  }
  // "נסו ציון": what Moodle gets for the grade typed, or that it doesn't go up (NM.moodleTry)
  const tryOutHTML = (s, raw) => { const got = NM.moodleTry(s, raw); return got === null
    ? `<b class="warn-text">לא עולה למודל</b> <span class="muted">(רק ציון מ-0 עד 100)</span>` : `<b>${nums(got)}</b> במודל`; };
  // the assignments of the course that keep their own Moodle policy, as the server lists them (NM.ownMoodlePolicy): no
  // mode here touches them. An older server sends no list, and then nothing is said
  function ownPolicyHTML() {
    const own = NM.ownMoodlePolicy(S.csOwn[courseFolder()]);
    if (!own || !own.length) return "";
    return `<p class="muted cs-own">לא חל על: ${own.map(esc).join(", ")} (${own.length === 1 ? "מדיניות ציון משלה במודל" : "לכל אחת מדיניות ציון משלה במודל"}).</p>`;
  }
  // a few grades and what Moodle gets for each under the form as it is; under share, what share does to works graded before
  function csPreviewHTML(E) {
    const s = NM.csBody(E.draft), m = s.moodle, own = ownPolicyHTML();
    if (m.mode === "share") return `<p class="cs-share">${ICON.warn}<span>${CS_SHARE}</span></p>${own}`;
    if (m.mode === "none") return `<p class="cs-share">${ICON.warn}<span>${noneText(E)}</span></p>${own}`;
    if (m.mode === "fixed" && m.fixed == null) return `<p class="muted cs-wait">כתבו את הציון הקבוע, וכאן יופיע מה עולה למודל.</p>${own}`;
    if (m.mode === "table" && !NM.tableRanges(m.table).rows.length) return `<p class="muted cs-wait">מלאו שורה בטבלה, וכאן יופיע מה עולה למודל.</p>${own}`;
    return `<div class="cs-samples">${NM.moodleSamples(s).map((x) => `<span class="cs-sample">${nums(x.grade)} בבדיקה ← <b>${nums(x.moodle)}</b> במודל</span>`).join("")}</div>
      <div class="example">נסו ציון: <input type="number" id="cs-try" value="${esc(S.csTry)}" min="0" max="100" step="any" aria-label="ציון לדוגמה"> בבדיקה ← <span id="cs-try-out">${tryOutHTML(s, S.csTry)}</span></div>${own}`;
  }

  // "רק הערות, בלי ציון" chosen: what it does, and (before it is saved) how many works already graded keep their pages
  // with the grade: there is no redraw of the summary page alone, they change when they are graded again
  function noneText(E) {
    const was = NM.csDraft(E.base).moodle.mode === "none";
    const n = was ? 0 : NM.gradedBefore(courseAsgs(), S.csOwn[courseFolder()]);
    const kept = n === 1 ? " עבודה אחת שכבר נבדקה בקורס שומרת את דף הסיכום שלה, עם הציון והניקוד, וכך היא תעלה למודל עד שבודקים אותה שוב."
      : n ? ` ${n} עבודות שכבר נבדקו בקורס שומרות את דף הסיכום שלהן, עם הציון והניקוד, וכך הן יעלו למודל עד שבודקים אותן שוב.` : "";
    return `שום ציון לא עולה למודל, גם של עבודות שכבר נבדקו. עבודה שנבדקת אחרי השמירה יוצאת בלי ציון ובלי נקודות.${kept}`;
  }

  function csSettingsHTML(E) {
    const d = E.draft, m = d.moodle, dis = E.busy ? "disabled" : "";
    const lvl = (k, t, desc, isNew) => `<label class="rcard"><input type="radio" name="cs-level" data-cs="level" value="${k}" ${d.level === k ? "checked" : ""} ${dis}><b>${t}${isNew ? `<span class="new-badge">חדש</span>` : ""}</b><small>${desc}</small></label>`;
    const sw = (k, t, desc, label) => `<div class="switch-row"><div><b>${t}</b><small>${desc}</small></div><label class="switch"><input type="checkbox" data-cs="${k}" ${d.ignore[k] ? "checked" : ""} aria-label="${label}" ${dis}><i></i></label></div>`;
    const md = (k, t, desc, extra = "") => `<label class="rcard"><input type="radio" name="cs-md" data-cs="mode" value="${k}" ${m.mode === k ? "checked" : ""} ${dis}><div><b>${t}</b><small>${desc}</small></div>${m.mode === k ? extra : ""}</label>`;
    const fixedExtra = `<div class="md-extra">ציון במודל: <input type="number" id="cs-fixed" value="${esc(m.fixed ?? "")}" min="0" max="100" step="any" aria-label="הציון הקבוע" ${dis}> <span class="muted">(למשל 100, או 1)</span></div>`;
    const tableExtra = `<div class="map-rows">${m.table.map((r, i) => `<div class="map-row">מציון <input type="number" id="map-${i}-from" data-map="${i}" data-k="from" value="${esc(r.from ?? "")}" min="0" max="100" step="any" aria-label="מציון, שורה ${i + 1}" ${dis}> ומעלה <span class="arrow">←</span> במודל <input type="number" id="map-${i}-to" data-map="${i}" data-k="to" value="${esc(r.to ?? "")}" min="0" max="100" step="any" aria-label="הציון במודל, שורה ${i + 1}" ${dis}>
        ${m.table.length > 1 ? `<button type="button" class="icon-act del" data-act="map-del" data-i="${i}" title="הסר שורה" aria-label="הסרת שורה ${i + 1}" ${dis}>${ICON.trash}</button>` : ""}</div>`).join("")}
        <div><button type="button" class="btn ghost small" data-act="map-add" ${dis}>${ICON.plus}שורה</button></div>
        <div class="map-ranges" id="cs-ranges">${rangesHTML(m.table)}</div></div>`;
    return `<div class="cs-grid">
        ${panel("רמת הבדיקה", `<div class="panel-body"><div class="levels">
            ${lvl("lenient", "מקלה", "כל ניכוי של \"רגיל\" פחות נקודה, ולא פחות מ-0.", true)}
            ${lvl("normal", "רגילה", "כמו עמודת \"רגיל\" במחוון.")}
            ${lvl("strict", "מחמירה", "כמו עמודת \"מחמיר\": רגיל + 1.")}</div></div>`, { lg: "csLevel" })}
        ${panel("ממה להתעלם", `<div class="panel-body tight">
            ${sw("calc", "טעות חישוב", "טעות חשבון באמצע דרך נכונה לא מורידה נקודות", "להתעלם מטעות חישוב")}
            ${sw("copy", "טעות בהעתקת השאלה", "נתון שהועתק לא נכון מהשאלה: בודקים לפי מה שהסטודנט העתיק", "להתעלם מטעות בהעתקת השאלה")}
          </div>`, { lg: "csIgnore" })}
        ${panel("הציון שמתפרסם במודל", `<div class="panel-body"><div class="md-opts">
            ${md("grade", "הציון של הבדיקה", "מה שהעבודה קיבלה לפי המחוון.")}
            ${md("fixed", "ציון קבוע לכל הגשה שהציון שלה לא 0", "כל עבודה שהציון שלה מעל 0 מקבלת במודל את אותו ציון, ועבודה עם 0 מקבלת 0.", fixedExtra)}
            ${md("share", "לפי החלק שהוגש", "לכל שאלה חלק שווה מהציון, לפי החלק מהסעיפים שלה שהוגש (כמו בהגשה 0 באלגברה לינארית). עבודה מוקלדת או זהה לעבודה אחרת מקבלת 0.")}
            ${md("table", "טבלת המרה (כלל כללי)", "כל טווח של ציונים בבדיקה מקבל ציון במודל, כמו שתגדירו.", tableExtra)}
            ${md("none", "רק הערות, בלי ציון", "הסטודנטים מקבלים את העבודה המסומנת עם ההערות, בלי ציון ובלי נקודות. שום ציון לא עולה למודל. הצוות עדיין רואה את הציונים באתר ובסטטיסטיקה.")}
          </div>
          <div class="cs-preview" id="cs-preview">${csPreviewHTML(E)}</div></div>`, { lg: "csMoodle", cls: "full" })}
        ${csProposalsHTML()}
        ${csLearnedHTML(E)}
      </div>`;
  }

  // "הצעות לכללים": what the team decided for the whole course or edited again and again (rubric/learned.py). A course manager adds one
  // to the rules in her own wording, or sets it aside; anyone else sees it wait. Hidden for a person the server does not let read it
  // a rule is read by people and by the grading as words: "s=0", not the "$s=0$" the rubric's builder wrote
  const lpText = (L, p) => (p.id in L.texts ? L.texts[p.id] : window.PlainMath ? window.PlainMath.plain(NM.mathReady(p.text)) : p.text);
  function csProposalsHTML() {
    const folder = courseFolder(), L = S.lrn[folder];
    if (!L || L.hidden) return "";
    const may = NM.learnedMay(person(), folder), busy = !!L.busy, dis = busy ? "disabled" : "";
    const err = L.error ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(L.error)}</div></div>` : "";
    const items = L.loading ? `<li><span class="muted">${ICON.spin} טוען…</span></li>`
      : (L.proposals || []).map((p, i) => {
        const text = lpText(L, p);
        const why = (p.reasons || []).length ? `<ul class="lp-reasons">${p.reasons.map((r) => `<li>${esc(r)}</li>`).join("")}</ul>` : "";
        const act = may
          ? `<div class="add-form" style="margin:8px 0 0"><label for="lp-text-${i}">הנוסח של הכלל</label>
              <textarea id="lp-text-${i}" rows="2" data-lp-text="${esc(p.id)}" ${dis}>${esc(text)}</textarea>
              <div class="row"><button class="btn ghost small" data-act="lp-dismiss" data-id="${esc(p.id)}" ${dis}>לא עכשיו</button>
                <button class="btn primary small" data-act="lp-accept" data-id="${esc(p.id)}" ${dis}>${L.busy === p.id ? ICON.spin : ICON.plus}להוסיף לכללים</button></div></div>`
          : `<div class="lp-wait"><span class="tag warn">${NM.WAITING_FOR_MANAGER}</span> <span class="muted">${esc(text)}</span></div>`;
        return `<li data-prop="${esc(p.id)}"><div class="lt"><b>${esc(NM.proposalLine(p))}</b>${p.question ? `<div class="muted">${pretty(p.question)}</div>` : ""}${why}${act}</div></li>`;
      }).join("") || `<li><span class="muted">אין הצעות כרגע.</span></li>`;
    return panel("הצעות לכללים", `<div class="panel-body tight">${err}<ul class="learned proposals">${items}</ul></div>`,
      { lg: "csProposals", cls: "full", meta: L.loading ? "" : (L.proposals || []).length ? plural(L.proposals.length, "אחת ממתינה", "ממתינות") : "" });
  }
  function lrnLoad(folder) {
    S.lrn[folder] = { loading: true, hidden: false, proposals: [], texts: {}, busy: "", error: "" };
    const L = S.lrn[folder];
    NA.learned(folder).then((r) => { L.proposals = Array.isArray(r.proposals) ? r.proposals : []; },
      (e) => { if (e && (e.status === 403 || e.status === 404)) L.hidden = true; else L.error = NA.describeError(e); })   // an older system has no such address: no panel
      .then(() => { L.loading = false; if (CS_ROUTES.includes(route())) render(); });
  }
  const LRN_SAVE_FIRST = "יש בטופס שינויים שעוד לא נשמרו. שמרו או בטלו אותם לפני שמוסיפים כלל להגדרות.";
  async function lrnAct(act, id) {
    const folder = courseFolder(), L = S.lrn[folder], E = csOf(folder);
    if (!L || L.busy || L.loading || !E || !E.draft) return;
    const p = (L.proposals || []).find((x) => x.id === id);
    if (!p) return;
    const accept = act === "lp-accept", text = lpText(L, p).trim();
    if (accept) {
      if (!text) { toast("כתבו את הכלל.", ICON.warn); return; }
      if ([...text].length > NM.CS_MAX.learnedText) { toast(`הכלל ארוך מדי: ${[...text].length} תווים, עד ${NM.CS_MAX.learnedText}.`, ICON.warn); return; }
      if (csDirtyOf(E)) { toast(LRN_SAVE_FIRST, ICON.warn); return; }
    }
    L.busy = id; L.error = ""; render();
    try {
      const r = await NA.learnedAct(folder, id, accept ? "accept" : "dismiss", text);
      L.proposals = Array.isArray(r.proposals) ? r.proposals : []; delete L.texts[id];
      if (accept && r.settings) {
        S.csEdit[folder] = { ...csFresh(r.settings), skillsBehind: Array.isArray(r.skillsBehind) ? r.skillsBehind : [] };   // the rules list and the "skills behind" line, as after a save
        S.cset[folder] = { data: r.settings };
        toast("הכלל נוסף לכללי הקורס. הוא בתוקף מהבדיקה הבאה.");
      } else toast("ההצעה הוסרה.");
    } catch (e) {
      L.error = NA.describeError(e);
      NA.learned(folder).then((r) => { L.proposals = Array.isArray(r.proposals) ? r.proposals : L.proposals; }, () => {}).then(() => render());   // maybe someone handled it first
    } finally {
      L.busy = "";
      render();
    }
  }

  function csLearnedHTML(E) {
    const d = E.draft, dis = E.busy ? "disabled" : "";
    const saved = new Set(NM.csDraft(E.base).learned.map((x) => JSON.stringify(x)));
    const inForce = d.learned.filter((x) => saved.has(JSON.stringify(x))).length;
    const items = d.learned.map((l, i) => (E.editI === i
      ? `<li><div class="add-form" style="flex:1;margin:0"><label for="learn-edit">שינוי הכלל</label><textarea id="learn-edit" rows="2">${esc(E.editText)}</textarea>
          <div class="row"><button class="btn ghost small" data-act="learn-cancel">ביטול</button><button class="btn primary small" data-act="learn-save" data-i="${i}">עדכן</button></div></div></li>`
      : `<li><div class="lt">${esc(l.text)}<small>${[l.by, l.at ? whenLtr(l.at) : ""].filter(Boolean).map(esc).join(" · ")}${l.by || l.at ? " · " : ""}${saved.has(JSON.stringify(l)) ? "בתוקף" : `<span class="warn-text">עוד לא נשמר</span>`}</small></div>
          <button class="icon-act" data-act="learn-edit" data-i="${i}" title="עריכה" aria-label="עריכת כלל ${i + 1}" ${dis}>${ICON.pen}</button><button class="icon-act del" data-act="learn-del" data-i="${i}" title="מחיקה" aria-label="מחיקת כלל ${i + 1}" ${dis}>${ICON.trash}</button></li>`)).join("")
      || `<li><span class="muted">עוד אין כללים בקורס הזה.</span></li>`;
    const add = E.adding
      ? `<div class="add-form" style="margin-bottom:14px"><label for="learn-new">הגדרה חדשה לכל הקורס</label><textarea id="learn-new" rows="2" placeholder="למשל: מקבלים גם סימון [v]B לווקטור קואורדינטות">${esc(E.newText)}</textarea>
          <div class="row"><button class="btn ghost small" data-act="learn-add-cancel">ביטול</button><button class="btn primary small" data-act="learn-add">הוסף</button></div></div>`
      : `<div style="padding:4px 0 14px"><button class="btn secondary small" data-act="learn-add-open" ${dis}>${ICON.plus}הוספת הגדרה</button></div>`;
    return panel("כללים לקורס", `<div class="panel-body tight"><ul class="learned">${items}</ul>${add}</div>`, { lg: "csLearned", cls: "full", meta: `${inForce} בתוקף` });
  }

  // "במילים שלי": the text, and its lines one by one (NM.freeLines), only to read it: the grader gets the whole text
  const freeMeta = (lines) => { const qs = lines.filter((r) => r.kind === "question").length; return lines.length ? `${plural(lines.length - qs, "הגדרה אחת", "הגדרות")}${qs ? ` · ${plural(qs, "שאלה אחת", "שאלות")}` : ""}` : ""; };
  const freeRulesHTML = (lines) => (lines.length ? `<ul class="free-rules">${lines.map((r, i) => `<li class="${r.kind}">
      <span class="fr-n">${i + 1}</span>
      <div class="fr-t">${esc(r.text)}<small>${r.kind === "question"
        ? `<span class="tag warn">${ICON.q}נשמע כמו שאלה</span>הבודק יקבל אותה כמו שהיא. כדאי לכתוב מה עושים.`
        : `<span class="tag ok">${ICON.check}הגדרה</span>חל על: ${esc(r.scope)}`}</small></div></li>`).join("")}</ul>`
    : `<div class="empty slim">כשתכתבו, כאן תופיע כל שורה לחוד, כדי שיהיה קל לוודא שהיא ברורה. הבודק מקבל את הטקסט כולו, כמו שנכתב.</div>`);
  const freeCountHTML = (text) => { const n = [...text].length, max = NM.CS_MAX.freeText; return `<span class="${n > max ? "warn-text" : "muted"}" id="cs-free-n">${n} / ${max} תווים</span>`; };
  function csFreeHTML(E, c) {
    const text = E.draft.free.text, lines = NM.freeLines(text);
    return `<div class="cs-grid">
      ${panel("מה אני מגדיר, במילים שלי", `<div class="panel-body">
          <p class="lead" style="margin:0 0 12px">כתבו כאן בחופשיות מה חשוב לכם בבדיקה של ${esc(c.name)}, כמו שהייתם מסבירים לבודק חדש. כל שורה היא הגדרה. אין צורך בניסוח מיוחד.</p>
          <textarea id="cs-free" class="free-text" rows="9" aria-label="המלל החופשי" ${E.busy ? "disabled" : ""} placeholder="למשל:&#10;מי שכתב את ההסבר במילים במקום בסימונים לא מאבד נקודות.&#10;בהגשה 3 לא להוריד על סדר השורות במטריצה.&#10;מה עושים עם מי שהגיש את הדף הלא נכון?">${esc(text)}</textarea>
          <div class="free-foot">${freeCountHTML(text)}</div>
        </div>`, { lg: "csFree", cls: "full" })}
      ${panel("הטקסט, שורה אחרי שורה", `<div class="panel-body tight" id="cs-free-rules">${freeRulesHTML(lines)}</div>`, { cls: "full", meta: `<span id="cs-free-meta">${freeMeta(lines)}</span>` })}
      ${panel("Claude, מה הבנת?", `<div class="panel-body" id="cs-und">${undHTML(E)}</div>`, { lg: "understand", cls: "full" })}
    </div>`;
  }

  // "Claude, מה הבנת?" (NA.understand): this computer's Claude reads the text in the box (saved or not) and says what each
  // line is; "להחיל" puts a setting into the form, and "שמור" saves it as always. Nothing is saved by asking
  function undReady(folder) {
    if (S.undReady[folder]) return S.undReady[folder];
    const R = S.undReady[folder] = { loading: true, data: null, error: "" };
    const A = courseAsgs().find((a) => a.courseFolder === folder && !a.empty) || courseAsgs().find((a) => a.courseFolder === folder);
    if (!A) { R.loading = false; return R; }  // no assignment to ask by: the server says it when Claude is not ready
    NA.ready(A).then((d) => { R.data = d; }, (e) => { R.error = NA.describeError(e); })
      .then(() => { R.loading = false; if (route() === "course-free") render(); });
    return R;
  }
  // why the button is off now ("": it is on), and whether the reason is Claude Code of this computer
  function undWhy(folder, text) {
    const t = text.trim();
    if (!t) return { why: "כתבו קודם משהו במלל החופשי, ואז Claude יקרא אותו." };
    if ([...t].length > NM.CS_MAX.freeText) return { why: `המלל החופשי ארוך מדי: ${[...t].length} תווים, עד ${NM.CS_MAX.freeText}.` };
    const R = undReady(folder);
    if (R.loading) return { why: "בודק אם Claude Code מותקן ומחובר במחשב הזה…", claude: true };
    const st = R.data ? NM.readyStep(R.data) : null;  // no answer (an older system, no assignment): the server says why
    return st && st.step !== "ok" ? { why: st.text, claude: true } : { why: "" };
  }
  function undHTML(E) {
    const folder = courseFolder(), U = S.und[folder] || {}, text = E.draft.free.text;
    const W = undWhy(folder, text), off = !!W.why || U.busy || E.busy;
    const rows = U.rows || [];
    const list = rows.length ? `<ul class="free-rules und-rows">${rows.map((r, i) => `<li class="${r.kind}">
        <span class="fr-n">${i + 1}</span>
        <div class="fr-t">${esc(r.line)}<small><span class="tag ${r.kind === "question" ? "warn" : r.kind === "rule" ? "ok" : "info"}">${r.kind === "question" ? ICON.q : ICON.check}${esc(r.label)}</span>${r.setting ? `<b class="und-set">${esc(r.text)}</b>` : ""}${r.note ? `<span>${esc(r.note)}</span>` : ""}</small></div>
        ${r.setting ? (NM.settingIn(E.draft, r.setting) ? `<span class="tag ok und-in">${ICON.check}בטופס</span>`
          : `<button type="button" class="btn secondary small" data-act="free-apply" data-i="${i}" ${E.busy ? "disabled" : ""}>להחיל</button>`) : ""}</li>`).join("")}</ul>`
      : U.rows ? `<div class="empty slim">Claude לא מצא בטקסט שורות לסווג.</div>` : "";
    const stale = U.rows && U.asked !== text.trim() ? `<p class="hint">הטקסט השתנה מאז ש-Claude קרא אותו. אפשר לשאול שוב.</p>` : "";
    return `<div class="und-head">
        <button type="button" class="btn secondary" data-act="free-understand" ${off ? "disabled" : ""} ${W.why ? `title="${esc(W.why)}"` : ""}>${U.busy ? ICON.spin : ICON.q}${U.busy ? "Claude קורא…" : "Claude, מה הבנת?"}</button>
        <span class="muted">${W.why ? `${esc(W.why)}${W.claude && !U.busy ? ` <a class="link" href="#grade">ללוח "המחשב הזה מוכן לבדיקה"</a>` : ""}` : "Claude קורא את הטקסט שבתיבה ואומר מה כל שורה. שום דבר לא נשמר מהשאלה."}</span>
      </div>
      ${U.error ? `<div class="banner warn" role="alert">${ICON.warn}<div><b>Claude לא קרא את הטקסט.</b> ${esc(U.error)}</div></div>` : ""}
      ${stale}${list}`;
  }
  async function undAsk() {
    const folder = courseFolder(), E = csOf(folder);
    if (!folder || !E || !E.draft || E.busy) return;
    const U = S.und[folder] || (S.und[folder] = {}), text = E.draft.free.text.trim();
    if (U.busy || undWhy(folder, text).why) return;
    U.busy = true; U.error = ""; render();
    try {
      const r = await NA.understand(folder, text);
      U.rows = NM.understandRows(r); U.asked = text;
    } catch (e) {
      U.error = NA.describeError(e);
    } finally {
      U.busy = false; render();
    }
  }
  function undApply(i) {
    const folder = courseFolder(), E = csOf(folder), U = S.und[folder], r = U && U.rows && U.rows[i];
    if (!E || !E.draft || E.busy || !r || !r.setting) return;
    E.draft = NM.applySetting(E.draft, r.setting);
    csChanged(E); render();
    toast(`${r.text}: סומן בטופס. בתוקף אחרי "שמור".`);
  }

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
  function csLearned(act, i) {
    const E = csOf(), d = E && E.draft;
    if (!d || E.busy) return;
    const tooLong = (t) => [...t].length > NM.CS_MAX.learnedText;
    switch (act) {
      case "learn-add-open":
        if (csOpenRule(E)) { toast(LEARN_FIRST, ICON.warn); return; }
        E.adding = true; E.newText = ""; render(); $("#learn-new")?.focus(); return;
      case "learn-add-cancel": E.adding = false; E.newText = ""; render(); return;
      case "learn-add": {
        const text = E.newText.trim();
        if (!text) { toast("כתבו את הכלל.", ICON.warn); $("#learn-new")?.focus(); return; }
        if (tooLong(text)) { toast(`הכלל ארוך מדי: ${[...text].length} תווים, עד ${NM.CS_MAX.learnedText}.`, ICON.warn); return; }
        d.learned.push({ text, at: NM.localIso(new Date()), by: myName() });
        E.adding = false; E.newText = ""; csChanged(E); render();
        return;
      }
      case "learn-edit":
        if (csOpenRule(E)) { toast(LEARN_FIRST, ICON.warn); return; }
        if (!d.learned[i]) return;
        E.editI = i; E.editText = d.learned[i].text; render(); $("#learn-edit")?.focus(); return;
      case "learn-cancel": E.editI = null; E.editText = ""; render(); return;
      case "learn-save": {
        const text = E.editText.trim(), old = d.learned[E.editI];
        if (!old) { E.editI = null; render(); return; }
        if (!text) { toast("הטקסט ריק. כדי להוריד את הכלל לוחצים על סמל המחיקה.", ICON.warn); $("#learn-edit")?.focus(); return; }
        if (tooLong(text)) { toast(`הכלל ארוך מדי: ${[...text].length} תווים, עד ${NM.CS_MAX.learnedText}.`, ICON.warn); return; }
        if (text !== old.text) { d.learned[E.editI] = { text, at: NM.localIso(new Date()), by: myName() }; csChanged(E); }
        E.editI = null; E.editText = ""; render();
        return;
      }
      case "learn-del":
        if (csOpenRule(E)) { toast(LEARN_FIRST, ICON.warn); return; }
        d.learned.splice(i, 1); csChanged(E); render();
        return;
      default:
    }
  }

  // ---------- עריכת קורסים: קורס בשנים ובסמסטרים שנבחרו, ומטלות שרק גדלות (the logic is NM.edit*; it extends NM.add*) ----------
  // GET api/course/options and POST api/course are the admin's on the server; the three buttons are disabled for the others
  // (ACT_THING). Names are made on the server (moodle/new_folders.py): here a person picks what exists or types a new course.
  // Every ticked cell is one POST api/course, sent one after another; a cell that fails does not stop the others
  async function editOpen(courseName) {
    if (S.add) return;
    S.add = { opts: null, form: null, loading: true, busy: false, error: "", summary: null };
    render();
    const X = S.add;
    try {
      X.opts = await NA.courseOptions();
      X.form = NM.editInit(X.opts, period(), courseName || "");
    } catch (e) { X.error = NA.describeError(e); }
    X.loading = false;
    if (S.add === X) render();
  }
  function addClose() { if (S.add && !S.add.busy) { S.add = null; render(); } }
  function addModalHTML() {
    const X = S.add, foot = (go) => `<span class="hint">פותח תיקיות בדרייב. שום דבר לא נמחק.</span>
      <button class="btn secondary" data-act="add-close" ${X.busy ? "disabled" : ""}>${X.summary ? "סגירה" : "ביטול"}</button>${go}`;
    const head = `<div class="modal-head"><div><h2 id="add-title">עריכת קורסים</h2><p>קורס בשנים ובסמסטרים שתבחרו, ומספר המטלות שלו</p></div>
        <span class="end" style="display:flex;gap:8px;align-items:center;margin-inline-start:auto">${lgBtn("courses-edit")}
        ${X.busy ? "" : `<button class="icon-act" data-act="add-close" aria-label="סגירה">${ICON.close}</button>`}</span></div>${lgBox("courses-edit", true)}`;
    if (X.loading || !X.form) {
      return `<div class="modal" role="dialog" aria-modal="true" aria-labelledby="add-title">${head}
        <div class="modal-body">${X.loading ? `<p class="muted">${ICON.spin} טוען…</p>` : `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(X.error)}</div></div>`}</div>
        <div class="modal-foot">${foot("")}</div></div>`;
    }
    const o = X.opts, f = NM.addResolve(X.opts, X.form), c = NM.editCheck(o, f, S.state);
    const known = o.courses.find((x) => x.name === f.course);
    const sel = (v, cur) => (v === cur ? " selected" : "");
    const max = o.maxAssignments || 15;
    const cell = (year, semester) => {
      const key = `${year}/${semester}`, have = known ? (known.counts || {})[key] ?? null : null, on = !!f.cells[key];
      return `<td><label class="edit-cell${on ? " on" : ""}"><input type="checkbox" data-cell="${key}" ${on ? "checked" : ""} ${X.busy || !f.course ? "disabled" : ""}>
        <span>${have ? `קיים · ${have} מטלות` : have === 0 ? "קיים · עוד בלי מטלות" : "עוד אין"}</span></label>
        ${on ? `<input class="edit-over" type="number" min="1" max="${max}" data-over="${key}" value="${esc((f.over || {})[key] || "")}" placeholder="${esc(f.count || "כמה")}" aria-label="כמה מטלות ב${esc(key)}" ${X.busy ? "disabled" : ""}>` : ""}</td>`;
    };
    const fresh = c.lines.some((l) => !known || !(known.counts || {})[l.key]);
    return `<div class="modal add-modal" role="dialog" aria-modal="true" aria-labelledby="add-title">${head}
      <div class="modal-body add-form">
        ${X.error ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(X.error)}</div></div>` : ""}
        <label>הקורס<select id="add-course" data-add="course" ${X.busy ? "disabled" : ""}><option value=""${sel("", f.course)} disabled>בחירת קורס…</option>
          ${o.courses.map((x) => `<option value="${esc(x.name)}"${sel(x.name, f.course)}>${esc(x.title || x.name)} (${esc(x.name)})</option>`).join("")}
          <option value="__new"${sel("__new", f.course)}>קורס חדש…</option></select></label>
        ${known ? `<p class="hint">${esc(known.title || "")} · <span dir="ltr">${esc(known.name)}</span> — שני השמות קבועים בכל השנים.</p>` : ""}
        ${f.course === "__new" ? `<div class="add-new">
          <p class="hint">קורס שכבר קיים בשנה אחרת? כותבים את שמו או בוחרים מההצעות, והשם השני יתמלא לבד.</p>
          <label>שם הקורס בעברית (כך הוא מוצג באתר)<input id="add-title-he" data-add="title" maxlength="60" autocomplete="off" list="add-titles" value="${esc(f.title)}" placeholder="למשל: חדוא 1"></label>
          <label>שם הקורס באנגלית (שם התיקייה בדרייב: אותיות, ספרות, רווח ומקף)<input id="add-name" data-add="name" maxlength="60" dir="ltr" autocomplete="off" list="add-names" value="${esc(f.name)}" placeholder="Calculus 1"></label>
          <datalist id="add-names">${o.courses.map((x) => `<option value="${esc(x.name)}">${esc(x.title || "")}</option>`).join("")}</datalist>
          <datalist id="add-titles">${o.courses.filter((x) => x.title).map((x) => `<option value="${esc(x.title)}">${esc(x.name)}</option>`).join("")}</datalist></div>` : ""}
        <fieldset class="edit-grid"><legend>באילו שנים וסמסטרים</legend><table><thead><tr><th></th>${NM.SEMESTERS.map((x) => `<th>${esc(NM.SEM_TITLE[x].replace("סמסטר ", ""))}</th>`).join("")}</tr></thead><tbody>
          ${NM.editRows(o).map((r) => `<tr><th scope="row">${esc(r.year)}${r.isNew ? " (שנה חדשה)" : ""}</th>${NM.SEMESTERS.map((x) => cell(r.year, x)).join("")}</tr>`).join("")}
        </tbody></table></fieldset>
        <div class="add-row">
          <label>כמה מטלות (סך הכול, בכל תא מסומן)
            <select id="add-count" data-add="count" ${X.busy ? "disabled" : ""}><option value=""${sel("", f.count)}>בחירה…</option>
              ${Array.from({ length: max }, (_, i) => i + 1).map((n) => `<option value="${n}"${sel(String(n), String(f.count))}>${n}</option>`).join("")}</select></label>
          ${fresh && f.course ? `<fieldset class="add-start"><legend>המספור מתחיל ב-</legend>
            ${["0", "1"].map((v) => `<label><input type="radio" name="add-start" data-add="start" value="${v}"${f.start === v ? " checked" : ""}> ${v}</label>`).join("")}</fieldset>` : ""}
        </div>
        <ul class="edit-preview" id="add-preview">${c.lines.map((l) => `<li>${esc(l.text)}</li>`).join("")}</ul>
        <ul class="edit-errs warn-text" id="add-errs">${f.course && c.lines.length ? c.errs.map((e) => `<li>${esc(e)}</li>`).join("") : ""}</ul>
        ${X.summary ? `<div class="edit-summary" role="status">${X.summary.done.map((t) => `<p>✓ ${esc(t)}</p>`).join("")}${X.summary.failed.map((t) => `<p class="warn-text">✗ ${esc(t)}</p>`).join("")}</div>` : ""}
      </div>
      <div class="modal-foot">${foot(`<button class="btn primary" id="add-go" data-act="course-edit-go" ${c.ok && !X.busy ? "" : "disabled"}>${X.busy ? ICON.spin : ICON.plus}${X.busy ? "פותח…" : "שמירה"}</button>`)}</div></div>`;
  }
  // a letter typed in a name: only the preview and the button change (the field keeps its caret)
  function editPatch() {
    const X = S.add, c = X && X.form ? NM.editCheck(X.opts, X.form, S.state) : null;
    if (!c) return;
    const p = $("#add-preview"), e = $("#add-errs"), go = $("#add-go");
    if (p) p.innerHTML = c.lines.map((l) => `<li>${esc(l.text)}</li>`).join("");
    if (e) e.innerHTML = c.lines.length ? c.errs.map((x) => `<li>${esc(x)}</li>`).join("") : "";
    if (go) go.disabled = !c.ok || X.busy || !!NM.actDenied(person(), "course-edit-go");
  }
  async function editGo() {
    const X = S.add;
    if (!X || !X.form || X.busy) return;
    const form = NM.addResolve(X.opts, X.form), check = NM.editCheck(X.opts, form, S.state);
    if (!check.ok) return;
    const bodies = NM.editBodies(X.opts, form, S.state);
    X.busy = true; X.error = ""; X.summary = null;
    render();
    const results = [];
    for (let i = 0; i < bodies.length; i++) {
      const { year, semester } = bodies[i];
      try { results.push({ year, semester, res: await NA.addCourse(bodies[i]) }); }
      catch (e) { results.push({ year, semester, error: NA.describeError(e) }); }
    }
    const sum = NM.editSummary(results), ok = results.filter((r) => r.res);
    try { await loadFresh(); } catch (e) { X.error = NA.describeError(e); }
    if (!sum.failed.length && results.length === 1) {   // one course opened or grown: the pickers go to it
      S.add = null;
      setSel(NM.addLanding(S.state, sel(), ok[0].res));
      S.work = null;
      toast(NM.addToast(ok[0].res));
      if (route() === "courses") render(); else location.hash = "#course";
      return;
    }
    X.busy = false; X.summary = sum;
    if (ok.length) { X.form = { ...X.form, cells: Object.fromEntries(results.filter((r) => r.error).map((r) => [`${r.year}/${r.semester}`, true])) }; try { X.opts = await NA.courseOptions(); } catch (e) { /* the grid keeps the old counts */ } }
    if (S.add === X) render();
  }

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

  // ---------- סטטיסטיקה (GET api/stats) והדוח לסגל (website/report.js) ----------
  // The numbers of the viewed assignment from the statistics database (stats/), never computed here; the usage line under them
  const pretty = (t) => (window.PlainMath ? window.PlainMath.html(NM.mathReady(t), esc) : esc(t));
  const reportBtn = (A, cls = "secondary") => `<button class="btn ${cls}" data-act="report-open">${ICON.rubric}הפקת דוח לסגל</button>`;
  function loadStats() {
    return NA.stats().then((list) => {
      S.statsErr = null;
      const sig = JSON.stringify(list);
      if (sig === S.statsSig) return;
      S.stats = Array.isArray(list) ? list : []; S.statsSig = sig;
      if (route() === "stats") render();
    }, (e) => { S.statsErr = e; if (route() === "stats") render(); });
  }
  function statsDetail(A, E) {
    const k = E.counts || {}, g = E.grade || {}, bars = NM.histBars(E), most = Math.max(...bars.map((b) => b.count), 1);
    const tiles = NM.statsTiles(E).map((t) => `<div class="stat ${t.warn ? "warn" : ""}"><span class="stat-l">${esc(t.label)}</span><b class="stat-v num">${esc(t.value)}</b>${t.sub ? `<span class="stat-s">${esc(t.sub)}</span>` : ""}</div>`).join("");
    const hist = `<div class="dist" role="img" aria-label="התפלגות ציונים">${bars.map((b, i) => `<div class="bar ${b.low ? "low" : ""} ${b.count ? "" : "zero"}"><span class="v num">${b.count || ""}</span><i style="height:${(b.count / most) * 100}%"></i><span class="l num">${esc(`${b.from}–${i === bars.length - 1 ? b.to : b.to - (Number.isInteger(b.to) ? 1 : 0)}`)}</span></div>`).join("")}</div>`;
    const qRows = (E.per_question || []).map((q) => `<tr><td><b>${esc(q.label || `שאלה ${q.index}`)}</b></td><td class="num">${num(q.points)}</td><td class="num">${num(q.mean)}</td>
        <td><span class="track"><i style="width:${q.success_pct ?? 0}%"></i></span></td><td class="num">${q.success_pct == null ? "—" : `${q.success_pct}%`}</td>
        <td class="num">${q.unsure ? `<span class="st-warn">${q.unsure}</span>` : "0"}</td></tr>`).join("");
    const all = NM.topMistakes(E), top = all.slice(0, 15), most2 = top[0] ? top[0].count : 1;
    const qOf = (i) => { const q = (E.per_question || []).find((x) => x.index === i); return q ? q.label || `שאלה ${i}` : `שאלה ${i}`; };
    const mk = top.length ? `<ol class="mk-list">${top.map((m) => `<li><div class="mk-row"><span class="mk-text"><b>${pretty(m.text)}</b><small>${esc(qOf(m.q))}</small></span>
        <span class="track"><i style="width:${(m.count / most2) * 100}%"></i></span><span class="mk-n num">${m.count}<small>${m.pct}%</small></span></div></li>`).join("")}</ol>
      ${all.length > top.length ? `<p class="hint">ועוד ${all.length - top.length} סוגי טעויות פחות נפוצים.</p>` : ""}` : `<p class="muted empty-line">אין טעויות רשומות.</p>`;
    return `<div class="stat-row">${tiles}</div>
      ${panel("התפלגות ציונים", `<div class="panel-body">${g.n ? hist : `<p class="muted empty-line">אין ציונים.</p>`}</div>`, { meta: g.n ? `${g.n} ציונים · מינימום ${num(g.min)} · מקסימום ${num(g.max)}` : "", cls: "st-panel" })}
      ${qRows ? panel("לפי שאלה", `<div class="table-wrap"><table class="st-table"><thead><tr><th>שאלה</th><th>נקודות</th><th>ממוצע</th><th>הצלחה</th><th></th><th>לא בטוח</th></tr></thead><tbody>${qRows}</tbody></table></div>`, { cls: "st-panel" }) : ""}
      ${panel("הטעויות הנפוצות", `<div class="panel-body">${mk}</div>`, { meta: "15 הנפוצות ביותר", cls: "st-panel" })}`;
  }
  function statsView() {
    const A = cur();
    if (!A) return chooseView();
    const head = `<div class="page-head"><div><h1>סטטיסטיקה</h1><p>${esc(A.title)}</p></div>
      <span style="margin-inline-start:auto;display:flex;gap:8px;align-items:center">${reportBtn(A)}${lgBtn("stats")}</span></div>${lgBox("stats", true)}`;
    if (!NM.sees(person(), "stats", A.courseFolder)) return `${head}<div class="banner perm-note" role="note">${ICON.warn}<div>אין לך הרשאה לראות סטטיסטיקה בקורס הזה. אפשר לבקש אותה מהאדמין או ממנהל הקורס.</div></div>`;
    if (S.stats == null) {
      if (!S.statsErr) loadStats();
      return `${head}${S.statsErr ? `<div class="banner warn" role="alert">${ICON.warn}<div>הסטטיסטיקה לא נקראה: ${esc(NA.describeError(S.statsErr))}.</div><button class="btn secondary small" data-act="stats-retry">לנסות שוב</button></div>` : `<div class="banner">${ICON.spin}<div>קורא את הסטטיסטיקה…</div></div>`}`;
    }
    const E = NM.statsOf(S.stats, A);
    if (E && E.error) return `${head}<div class="notice">${ICON.warn}<div>הסטטיסטיקה של ההגשה לא חושבה. ${esc(E.error)}</div></div>`;
    if (!E || !(E.counts && E.counts.graded)) return `${head}<section class="rv-empty">${ICON.check}<b>עוד אין עבודות בדוקות</b><p>אחרי הבדיקה הראשונה יופיעו כאן הממוצע, ההתפלגות והטעויות הנפוצות.</p></section>${usageHTML()}`;
    return `${head}<p class="muted">חושב ${esc(when(E.computed_at))}${E.computed_by ? ` על ידי ${esc(E.computed_by)}` : ""}</p>${statsDetail(A, E)}${usageHTML()}`;
  }
  // the report dialog is the current site's own (website/report.js): drawn over the page, asks this page's api()
  function reportOpen() {
    const A = cur();
    if (!A) return;
    if (!window.ReportDialog) { toast("חלון הדוח לא נטען. מרעננים את הדף.", ICON.warn); return; }
    window.ReportDialog.open(NA.reportCtx(A));
  }
  // Back while it is open: it closes with its own key (it has no close of its own to call), unless a summary was typed in it
  function reportLeft() {
    const w = document.querySelector(".rp-overlay");
    if (!w || [...w.querySelectorAll("textarea, input")].some((f) => /^(checkbox|radio)$/.test(f.type) ? false : f.value !== f.defaultValue)) return;
    document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
  }

  // ---------- "פרטי המטלה" (#details): the questions, rules, max grade and points; the exercise sheet and the official solution ----------
  const DET_WHY = { key: NM.POINTS_KEY, table: NM.POINTS_TABLE };
  const detDirty = () => !!(S.det.view && S.det.draft && (NM.detailsDirty(S.det.draft, S.det.view) || S.det.draft.confirm)) || !!S.det.busy || !!S.det.matBusy;
  function detForget() { if (!detDirty()) { S.det.aid = null; } }
  // every path that drops the question being asked also drops what was answered to it: a tick or an ack never outlives the sum / count it was given for
  function detDrop() { S.det.prompt = null; S.det.ack = null; S.det.sumTick = false; }
  function detReset(A) {
    S.det = { ...S.det, aid: A.id, view: null, mat: null, draft: null, error: "", matError: "", loading: true, busy: false, matBusy: "", prompt: null, ack: null, sumTick: false, raw: {}, sheet: { no: "", topic: "" }, pages: "" };
  }
  async function detLoad(A) {
    detReset(A);
    try {
      const [view, mat] = await Promise.all([NA.details(A), NA.material(A)]);
      if (S.det.aid !== A.id) return;
      S.det.view = view; S.det.mat = mat; S.det.draft = NM.detailsDraft(view);
    } catch (e) {
      if (S.det.aid === A.id) S.det.error = NA.describeError(e);
    } finally {
      if (S.det.aid === A.id) { S.det.loading = false; if (route() === "details") render(); }
    }
  }
  function detailsView() {
    const A = cur();
    if (!A) return chooseView();
    if (S.det.aid !== A.id) detLoad(A);
    const D = S.det, v = D.view, d = D.draft, no = mayNot("material");
    const head = `<div class="page-head"><div><h1>פרטי המטלה</h1><p>${esc(course() ? course().name : "")} · ${esc(A.title)}. מה שהבדיקה קוראת על המטלה, ודף התרגיל והפתרון הרשמי שלה.</p></div>
        <span style="margin-inline-start:auto">${lgBtn("details")}</span></div>${lgBox("details", true)}`;
    if (!v || !d) {
      return `${head}${D.error ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(D.error)}</div></div>` : `<div class="banner">${ICON.spin}<div>טוען את פרטי המטלה…</div></div>`}`;
    }
    const lockedQ = v.graded ? `כבר נבדקו ${v.graded} עבודות לפי הסעיפים האלה, ולכן הם לא משתנים.` : "";
    const qRows = d.questions.map((q, i) => `<div class="det-row">
        <label class="sr" for="det-sheet-${i}">שם הדף, שורה ${i + 1}</label>
        <input id="det-sheet-${i}" type="text" dir="auto" data-det="sheet" data-i="${i}" value="${esc(q.sheet)}" placeholder="דף קבוצות" ${lockedQ ? "disabled" : ""}>
        <label class="sr" for="det-nums-${i}">מספרי השאלות, שורה ${i + 1}</label>
        <input id="det-nums-${i}" type="text" dir="ltr" data-det="nums" data-i="${i}" value="${esc(D.raw["n" + i] ?? q.numbers.join(", "))}" placeholder="11, 12" ${lockedQ ? "disabled" : ""}>
        <button type="button" class="btn ghost small" data-act="details-del-q" data-i="${i}" ${lockedQ ? "disabled" : ""} title="הסרת הדף">${ICON.trash}</button></div>`).join("");
    const questions = panel("הסעיפים", `<div class="panel-body">${no ? denyBanner(no) : ""}
        ${lockedQ ? `<div class="banner">${ICON.warn}<div>${esc(lockedQ)} שום עבודה לא נבדקת מחדש מעצמה.</div></div>` : ""}
        <p class="hint">שורה לכל דף שאלות: שם הדף, ומספרי השאלות שנבדקות ממנו, מופרדים בפסיק. הסעיפים של כל שאלה (א, ב, ג) והניקוד שלהם נקבעים במחוון.</p>
        <div id="det-q">${qRows}</div>
        <div class="row-start" style="gap:8px"><button type="button" class="btn secondary small" data-act="details-add-q" ${lockedQ ? "disabled" : ""}>${ICON.plus}דף שאלות</button></div></div>`);
    const rules = panel("כללי ההגשה", `<div class="panel-body">
        <label class="sr" for="det-rules">כללי ההגשה</label>
        <textarea id="det-rules" rows="4" dir="auto" data-det="rules" style="width:100%;box-sizing:border-box">${esc(d.rules.join("\n"))}</textarea>
        <p class="hint">כלל בכל שורה. הבדיקה שולחת אותם ל-Claude עם כל עבודה.</p></div>`);
    const max = panel("ציון מרבי", `<div class="panel-body">
        <label class="sr" for="det-max">ציון מרבי</label>
        <input id="det-max" type="number" min="1" max="1000" step="any" dir="ltr" data-det="max" value="${esc(d.maxGrade)}" style="width:8em">
        <p class="hint">הציון הסופי נקבע לפי הנקודות שהתקבלו חלקי סכום הנקודות, כפול הציון המרבי. אין בונוס: אי אפשר לקבל יותר ממנו.</p></div>`);
    const ready = NM.materialsReady(v, D.mat || {});
    const readyLine = ready.missing.length && v.pedagogyRubric ? "" : ready.missing.length ? `<div class="banner perm-note" role="note">${ICON.warn}<div>עוד חסר כדי לבנות מחוון: ${esc(ready.missing.join(", "))}.</div></div>`
      : `<div class="banner">${ICON.check}<div>יש דף תרגיל, פתרון רשמי וניקוד מאושר.</div></div>`;
    return `${head}${D.error ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(D.error)}</div></div>` : ""}${readyLine}
      <div class="split wide-first">
        <div class="stack">${questions}${rules}${max}<div id="det-points-box">${detPointsHTML(A)}</div>${detSaveHTML(A)}</div>
        <div class="stack">${detSheetHTML(A)}${detSolutionHTML(A)}</div>
      </div>`;
  }
  // the points of each question, read-only when a key or a rubric holds them (with the server's reason)
  function detPointsHTML(A) {
    const D = S.det, v = D.view, d = D.draft, why = NM.pointsLocked(v), labels = NM.labelsOf(d.questions);
    const rows = labels.map((l, i) => {
      const at = v.points.find((p) => p.label === l) || {}, src = at.from;
      const parts = (at.parts || []).map((p) => `${p.label.slice(-1)} ${p.points}`).join(" · ");
      return `<div class="det-row"><span class="rq">${esc(l)}</span>
        <label class="sr" for="det-pt-${i}">ניקוד: ${esc(l)}</label>
        <input id="det-pt-${i}" type="number" min="0.5" max="1000" step="0.5" dir="ltr" data-det="pt" data-i="${i}" value="${esc(d.points[i] ?? "")}" ${why ? "readonly" : ""} style="width:7em" placeholder="—">
        <span class="muted">נק׳</span>${parts ? `<span class="muted">לפי סעיף: ${esc(parts)}</span>` : ""}${src ? `<span class="tag">${src === "key" ? "מהמכוון" : src === "table" ? "מהמחוון" : "מפרטי המטלה"}</span>` : ""}</div>`;
    }).join("");
    const by = v.pointsConfirmed ? `<span class="tag ok">הניקוד אושר${v.pointsConfirmed.by ? `: ${esc(v.pointsConfirmed.by)}` : ""}${v.pointsConfirmed.at ? `, ${esc(when(v.pointsConfirmed.at))}` : ""}</span>` : `<span class="tag">הניקוד עוד לא אושר</span>`;
    return panel("הניקוד לכל סעיף", `<div class="panel-body">
        ${why ? `<div class="banner perm-note" role="note">${ICON.warn}<div>${esc(why)}</div></div>` : ""}
        ${labels.length ? rows : `<p class="lead-line">${NM.detailsCheck(d) ? "קודם מגדירים סעיפים." : "אין סעיפים."}</p>`}
        <div id="det-sum" class="total-line">${detSumHTML()}</div>
        <label id="det-confirm" class="det-confirm" ${NM.confirmSettled(d, v) ? "hidden" : ""}><input type="checkbox" data-det="confirm" ${d.confirm ? "checked" : ""}> הניקוד נכון: מאשר/ת אותו לפי המטלה</label> ${by}</div>`);
  }
  function detSumHTML() {
    const d = S.det.draft, v = S.det.view;
    const all = d.points.length && d.points.every((p) => p !== "" && p != null && Number.isFinite(Number(p)));
    const sum = d.points.reduce((t, p) => t + (Number(p) || 0), 0);
    return all || sum ? `<span>סך הכל</span><span class="num">${sum} נק׳${Number(d.maxGrade) && sum !== Number(d.maxGrade) ? ` · ציון מרבי ${esc(d.maxGrade)}: הציון יחושב באופן יחסי` : ""}</span>` : "";
  }
  // the save bar: the first problem, and the two questions the server may ask (409)
  function detSaveHTML(A) {
    const D = S.det, p = D.prompt;
    let ask = "";
    if (p && p.type === "ack") {
      ask = `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(`${p.n} עבודות נבדקו לפי הניקוד הקודם${p.approved ? ` (${p.approved} מהן אושרו, ונשארות כמו שהן)` : ""}. הן לא נבדקות מחדש מעצמן. לשמור?`)}</div>
        <button type="button" class="btn primary small" data-act="details-ack-yes">${ICON.check}כן, לשמור</button>
        <button type="button" class="btn ghost small" data-act="details-ack-no">ביטול</button></div>`;
    } else if (p && p.type === "sum") {
      ask = `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(`סכום הנקודות (${p.sum}) שונה מהציון המרבי (${p.maxGrade}): הציון יחושב באופן יחסי, הנקודות שהתקבלו חלקי ${p.sum}, כפול ${p.maxGrade}. אין בונוס מעבר ל-${p.maxGrade}.`)}
        <label class="det-confirm"><input type="checkbox" data-det="sumtick" ${D.sumTick ? "checked" : ""}> הבנתי, הציון יחושב ביחס</label></div></div>`;
    }
    return `<div id="det-save" class="stack">${ask}<div id="det-status"></div>
      <div class="row-start" style="gap:8px"><button type="button" class="btn primary" data-act="details-save">${D.busy ? ICON.spin : ICON.check}${D.busy ? "שומר…" : "שמירה"}</button>
        <button type="button" class="btn ghost" data-act="details-reset">ביטול שינויים</button></div></div>`;
  }
  // the status line and the buttons, with no new page (so a field keeps its focus while it is typed in)
  function detPatch(points) {
    const D = S.det;
    if (!D.view || !D.draft) return;
    if (points) { const b = $("#det-points-box"); if (b) b.innerHTML = detPointsHTML(cur()); }
    const sum = $("#det-sum"); if (sum) sum.innerHTML = detSumHTML();
    const tick = $("#det-confirm"); if (tick) tick.hidden = NM.confirmSettled(D.draft, D.view);
    const bad = NM.detailsCheck(D.draft, D.view), dirty = NM.detailsDirty(D.draft, D.view) || D.draft.confirm;
    const st = $("#det-status");
    if (st) st.innerHTML = bad ? `<p class="hint" role="alert">${ICON.warn} ${esc(bad)}</p>` : "";
    const save = document.querySelector('[data-act="details-save"]');
    if (save) {
      const waits = D.prompt && (D.prompt.type === "ack" || (D.prompt.type === "sum" && !D.sumTick));
      const denied = NM.actDenied(person(), "details-save");
      save.disabled = !!(D.busy || !dirty || bad || waits || denied);
      save.title = denied || (!dirty ? "אין שינוי לשמור" : bad || (waits ? "קודם עונים על השאלה למעלה" : ""));
    }
  }
  // a field of the form: the draft follows each key; `final` (the field was left) re-reads the numbers and draws the points again
  function detEdit(t, final) {
    const D = S.det, d = D.draft, i = Number(t.dataset.i);
    if (!d) return;
    const kind = t.dataset.det;
    if (kind === "sheet") { d.questions[i].sheet = t.value; if (final) detPatch(true); else detPatch(false); }
    else if (kind === "nums") {
      D.raw["n" + i] = t.value;
      const toks = t.value.split(/[,\s]+/).filter(Boolean);
      const nums = toks.map((x) => (/^\d+$/.test(x) ? Number(x) : NaN));
      const next = NM.detailsQuestions(d, d.questions.map((q, k) => (k === i ? { ...q, numbers: nums } : q)));
      D.draft = next;
      if (final) { delete D.raw["n" + i]; if (!nums.some(Number.isNaN)) t.value = nums.join(", "); }
      detPatch(final);
    } else if (kind === "rules") { d.rules = t.value.split("\n").map((r) => r.trim()).filter(Boolean); detPatch(false); }
    else if (kind === "max") { d.maxGrade = t.value === "" ? "" : Number(t.value); detPatch(false); }
    else if (kind === "pt") { d.points[i] = t.value === "" ? "" : Number(t.value); detPatch(false); }
    else if (kind === "confirm") { d.confirm = t.checked; detPatch(false); }
    else if (kind === "sumtick") { D.sumTick = t.checked; detPatch(false); return; }
    if (kind !== "confirm") { detDrop(); const box = $("#det-save"); if (box) { const had = box.querySelector(".banner"); if (had) { box.outerHTML = detSaveHTML(cur()); detPatch(false); } } }
  }
  async function detSave() {
    const A = cur(), D = S.det;
    if (!A || D.busy || !D.draft) return;
    const bad = NM.detailsCheck(D.draft, D.view);
    if (bad) { D.error = bad; render(); return; }
    D.busy = true; D.error = "";
    render();
    try {
      const body = NM.detailsBody(D.draft, D.view, D.ack, D.sumTick);
      const view = await NA.saveDetails(body);
      D.view = view; D.draft = NM.detailsDraft(view); detDrop(); D.raw = {};
      toast("פרטי המטלה נשמרו. שום עבודה לא נבדקה מחדש.");
      loadFresh();
    } catch (e) {
      const x = (e && e.data) || {};
      if (e.status === 409 && x.needsAck != null) D.prompt = { type: "ack", n: x.needsAck, approved: x.approved || 0 };
      else if (e.status === 409 && x.needsSumAck) { D.prompt = { type: "sum", sum: x.sum, maxGrade: x.maxGrade }; D.sumTick = false; }
      else D.error = NA.describeError(e);
    } finally {
      D.busy = false;
      render();
    }
  }
  // ----- the exercise sheet and the official solution (POST api/new/material) -----
  function detSheetHTML(A) {
    const D = S.det, m = D.mat || { sheets: [], solution: null, earlier: 0 }, no = mayNot("material");
    const list = m.sheets.length ? m.sheets.map((s) => `<div class="det-row"><span class="rq">דף ${esc(s.sheet)}</span><span dir="auto">${esc(s.topic)}</span><span class="muted" dir="ltr">${esc(s.file)}</span></div>`).join("") : `<p class="lead-line">עוד לא הועלה דף תרגיל.</p>`;
    return panel("דף התרגיל", `<div class="panel-body">${list}
        <div class="det-up"><label for="det-sheet-file">קובץ PDF</label><input id="det-sheet-file" type="file" accept="application/pdf,.pdf">
          <div class="det-row"><label class="sr" for="det-sheet-no">מספר הדף</label><input id="det-sheet-no" type="number" min="0" max="99" dir="ltr" data-det-mat="no" value="${esc(D.sheet.no)}" placeholder="מספר" style="width:6em">
            <label class="sr" for="det-sheet-topic">נושא הדף</label><input id="det-sheet-topic" type="text" dir="auto" data-det-mat="topic" value="${esc(D.sheet.topic)}" placeholder="נושא" ></div>
          <button type="button" class="btn secondary" data-act="material-sheet" ${D.matBusy ? "disabled" : ""}>${D.matBusy === "sheet" ? ICON.spin : ICON.upload}העלאת דף תרגיל</button></div>
        <p class="hint">דף במספר שכבר קיים מוחלף, והקודם נשמר ב-Earlier material. רק PDF.</p>
        ${D.matError && D.matKind === "sheet" ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(D.matError)}</div></div>` : ""}</div>`);
  }
  function detSolutionHTML(A) {
    const D = S.det, m = D.mat || { solution: null, earlier: 0 }, sol = m.solution;
    const now = sol ? `<p class="lead-line"><b dir="ltr">${esc(sol.file)}</b> · ${esc(sol.pages)} עמודים · ${esc(when(sol.at))}</p>` : `<p class="lead-line">עוד לא הועלה פתרון רשמי.</p>`;
    return panel("הפתרון הרשמי", `<div class="panel-body">${now}
        <div class="det-up"><label for="det-sol-file">קובץ PDF</label><input id="det-sol-file" type="file" accept="application/pdf,.pdf">
          <div class="det-row"><label for="det-sol-pages">עמודים</label><input id="det-sol-pages" type="text" dir="ltr" data-det-mat="pages" value="${esc(D.pages)}" placeholder="1-2, 5 (ריק: כולו)" style="width:12em"></div>
          <button type="button" class="btn secondary" data-act="material-solution" ${D.matBusy ? "disabled" : ""}>${D.matBusy === "solution" ? ICON.spin : ICON.upload}העלאת פתרון רשמי</button></div>
        <p class="hint">נשמרים רק העמודים שנבחרו. הפתרון נקרא בכל בדיקה, ולכן לא מחליפים אותו בזמן שבדיקה של המטלה רצה.${m.earlier ? ` ${esc(m.earlier)} קבצים קודמים שמורים ב-Earlier material.` : ""}</p>
        ${D.matError && D.matKind === "solution" ? `<div class="banner warn" role="alert">${ICON.warn}<div>${esc(D.matError)}</div></div>` : ""}</div>`);
  }
  async function detUpload(kind) {
    const A = cur(), D = S.det;
    if (!A || D.matBusy) return;
    const input = $(kind === "sheet" ? "#det-sheet-file" : "#det-sol-file");
    const f = input && input.files && input.files[0];
    D.matKind = kind; D.matError = "";
    const fail = (t) => { D.matError = t; render(); };
    if (!f) return fail("בוחרים קובץ PDF.");
    if (f.size > 30_000_000) return fail("הקובץ גדול מדי (עד 30 MB)");
    const body = { course: A.courseFolder, assignment: A.folder, kind, fileName: f.name };
    if (kind === "sheet") {
      const no = Number(D.sheet.no), topic = String(D.sheet.topic || "").trim();
      if (D.sheet.no === "" || !Number.isInteger(no) || no < 0 || no > 99) return fail("מספר הדף צריך להיות מספר שלם בין 0 ל-99.");
      if (!topic) return fail("כותבים את נושא הדף.");
      Object.assign(body, { sheet: no, topic });
    } else if (String(D.pages).trim()) {
      const pages = NM.parsePages(D.pages);
      if (!pages) return fail("העמודים נכתבים כך: 1-3, 7 (מספרים מ-1, וטווח עולה).");
      body.pages = pages;
    }
    D.matBusy = kind;
    render();
    try {
      body.data = NM.b64(new Uint8Array(await f.arrayBuffer()));
      D.mat = await NA.uploadMaterial(body);
      D.matError = "";
      toast(kind === "sheet" ? "דף התרגיל נשמר." : "הפתרון הרשמי נשמר.");
    } catch (e) {
      D.matError = NA.describeError(e);
    } finally {
      D.matBusy = "";
      render();
    }
  }

  // ---------- ניווט ----------
  const VIEWS = {
    courses: coursesView, course: courseView, home: homeView,
    pull: pullView,
    rubric: rubricView, details: detailsView,
    grade: gradeView,
    review: reviewView,
    stats: statsView,
    "course-settings": courseSettingsView, "course-free": courseSettingsView,
    access: accessView,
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
        ${k === "review" && n.review ? `<span class="nav-badge warn" title="מחכות לאדם">${n.review}</span>` : ""}</a>`).join("")}
      ${NM.sees(person(), "stats", A.courseFolder) ? item("stats", ICON.chart, "סטטיסטיקה") : ""}` : ""}
      ${course() ? `<p class="nav-group">הקורס</p>
      ${item("course", ICON.book, "ההגשות של הקורס")}
      ${item("course-settings", ICON.sliders, "הגדרות הקורס", r === "course-free" ? 'aria-current="page"' : "")}` : ""}
      <p class="nav-group">מערכת</p>
      ${NM.accManages(person()) ? item("access", ICON.users, "הרשאות") : ""}
      <a href="../">${ICON.chart}האתר הנוכחי</a>`;
    // who is signed in (the permissions list), with the role as the current site words it; with no list, the name of
    // this computer (GRADER_NAME) as before
    const who = person(), name = S.me && S.me.name;
    $("#me").innerHTML = who
      ? `<span class="avatar">${esc(initials(who.name || who.email))}</span><span class="me-text"><b title="${esc(who.email)}">${esc(who.name || who.email)}</b><small>${esc(NM.roleName(who))}</small></span>
      <button type="button" class="link" data-act="sign-out">התנתקות</button>`
      : `<span class="avatar">${esc(initials(name))}</span><span class="me-text"><b>${esc(NM.greeting(name))}</b><small>בודק/ת תרגילים</small></span>
      <button type="button" class="link" data-act="rename">שינוי שם</button>`;
    const s = S.state || {};
    const conn = (ok, label, text, href = "../") => `<a class="conn ${ok ? "ok" : ""}" href="${href}"><span class="dot ${ok ? "ok" : ""}"></span><span>${label}</span><em>${text}</em></a>`;
    $("#conn").innerHTML = `${conn(!!s.root, "OneDrive", s.root ? "התיקייה נמצאה" : "לא נמצאה")}
      ${conn(!!NM.claudeVia(s, S.health), "Claude", NM.claudeVia(s, S.health) ? "מחובר" : S.health && !S.health.checking ? "לא מחובר במחשב הזה" : "בודק…", "#grade")}
      <a class="conn cap" href="../"><span class="dot"></span><span>מודל</span><em>${!S.health ? "בודק…" : S.health.pullByScript && S.health.uploadByScript ? "משיכה והחזרה בסקריפט: זמין" : "משיכה והחזרה בסקריפט: צריך עדכון"}</em></a>
      <p class="proto-note">ממשק חדש: המספרים והשמירות אמיתיים. הכול נשמר באותה תיקייה, ואפשר לעבוד גם <a href="../">באתר הנוכחי</a>.</p>`;
  }
  // התפריט בצד סגור תמיד, ונפתח רק בכפתור שלושת הקווים שלמעלה
  function menu(open) {
    $("#sidebar").classList.toggle("open", open);
    $("#menu-btn").setAttribute("aria-expanded", open);
    const s = $("#scrim");
    s.hidden = !open;
    requestAnimationFrame(() => s.classList.toggle("on", open));
  }
  // year, semester, course, assignment (NM.pickers, as the current site's renderPickers): written again only when they
  // changed, so a reload from OneDrive does not close a list that is open now
  function renderPickers() {
    const P = NM.pickers(S.state || {}, sel());
    for (const [id, pk] of [["year-select", P.year], ["semester-select", P.semester], ["course-select", P.course], ["assignment-select", P.assignment]]) {
      const el = $("#" + id);
      const html = pk.options.map((o) => `<option value="${esc(o.value)}" ${o.selected ? "selected" : ""} ${o.placeholder ? "disabled" : ""}>${esc(o.label)}</option>`).join("");
      if (el.dataset.html !== html) { el.innerHTML = html; el.dataset.html = html; }
      const picked = pk.options.find((o) => o.selected);
      if (picked && el.value !== picked.value) el.value = picked.value;
      el.disabled = pk.disabled;
    }
  }

  let lastView = "";
  // a redraw that a timer asks for (a job's progress): never between the press and the release of a click, which the new
  // page would lose; it waits for the release
  let pressed = false;
  const after = new Set();
  const release = () => setTimeout(() => { pressed = false; const todo = [...after]; after.clear(); todo.forEach((f) => f()); }, 0);
  const whenReleased = (f) => { if (pressed) after.add(f); else f(); };
  addEventListener("pointerdown", () => { pressed = true; }, true);
  for (const type of ["pointerup", "pointercancel"]) addEventListener(type, release, true);
  addEventListener("blur", (e) => { if (e.target === window) release(); }, true);   // the window lost the focus, not a field in it
  const quietRender = () => whenReleased(render);
  function render() {
    const gate = S.loading ? "loading" : S.error ? "offline" : (S.me && !S.me.set) || S.naming ? "name" : "";
    $("#login").hidden = !gate;
    $("#shell").hidden = !!gate;
    $("#logic-all").setAttribute("aria-pressed", S.logicAll);
    const ae = document.activeElement;
    const cell = ae && ae.dataset && ae.dataset.tb;              // a field of the rubric table has a path, not an id
    const field = ae && !ae.id && !cell ? NM.fieldSelector(ae) : "";   // any other field a person is in (a dilemma's answer, a remark) is known by its data
    const keep = ae && (ae.id || cell || field) ? { id: ae.id, cell, field, s: ae.selectionStart, e: ae.selectionEnd } : null;
    if (gate) {
      menu(false);
      $("#modal").hidden = true;
      $("#login").innerHTML = gate === "loading" ? loadingHTML() : gate === "offline" ? offlineHTML() : nameHTML();
    } else {
      pickDefaults();
      syncWork();
      const main = $("#main");
      const view = `${route()}|${S.assignmentId}|${S.work ? S.work.id : ""}`, y = window.scrollY;
      main.innerHTML = VIEWS[route()]();
      guard(main);
      if (route() === "details") detPatch(false);
      window.scrollTo({ top: view === lastView ? y : 0, behavior: "instant" });
      lastView = view;
      renderNav();
      renderPickers();
      renderModal();
      renderSync();
      $("#folder-badge").hidden = !(S.state && S.state.root);
    }
    if (keep && keep.cell) { const show = document.querySelector(`[data-tb-show="${CSS.escape(keep.cell)}"]`); if (show) tbOpen(show); }
    if (keep) { const el = keep.cell ? document.querySelector(`[data-tb="${CSS.escape(keep.cell)}"]`) : keep.field ? document.querySelector(keep.field) : document.getElementById(keep.id); if (el && (keep.cell || el !== document.activeElement)) { el.focus({ preventScroll: true }); try { el.setSelectionRange(keep.s, keep.e); } catch {} } }
  }

  // ---------- המערכת: טעינה, ועדכון לבד כשהתיקייה משתנה ----------
  // one load at a time: a second call while one runs gets that one (settle() waits for it). Never throws.
  function load() {
    if (loadP) return loadP;
    const gen = meGen;
    loadP = (async () => {
      try {
        await signIn();
        const next = await NA.state(NA.haveOf(S.state));
        S.state = NA.mergeState(S.state, next);
        dropGone();
        if (gen === meGen) S.me = next.me || S.me;  // a name saved while this load ran stays (loadFresh brings it)
        S.error = null;
        changesFailed = 0;
        if (S.nameErrorNet) { S.nameError = ""; S.nameErrorNet = false; }  // "no connection" from a name save: there is one now
        pickDefaults();
        // a grading run or an upload of this computer that began before this page (or in the current site): follow it
        if (!S.grade.follow) S.grade.job = next.grading || null;
        if (S.grade.job && S.grade.job.running) setTimeout(followGrade, 0);
        if (!S.up.follow) S.up.job = next.sending || null;
        if (S.up.job && S.up.job.running) setTimeout(followSend, 0);
        setTimeout(resumePull, 0);
        healthOf();
        loadIntegrity();  // after the state, and never in its way
        if (route() === "stats") loadStats();  // recomputed after grading and approvals: read again when the folder changed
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
  // Sign-in (website/auth.js), as website/app.js connect() does it: once the system answers, and before anything is
  // loaded, a system with a permissions list (health.access) shows the sign-in screen over the page, and the load goes on
  // only after someone signed in (BodekAuth.ensure). Asked once; a system that did not answer (NA.health throws: "no
  // connection") or a sign-in that did not come back is asked again by the next load ("לנסות שוב", the poll)
  let signedIn = false;
  async function signIn() {
    const AUTH = window.BodekAuth;
    if (signedIn || !AUTH) return;
    const h = await NA.health();
    if (h && h.access && !(await AUTH.ensure(NA.BASE))) return;
    signedIn = true;
  }
  // a retry, feedback or a first grade kept for a work that left the state (and a key draft for an assignment that
  // did) can never be saved: dropped, so the page does not stay "not saved" for ever
  function dropGone() {
    for (const k of NM.goneKeys(S.state, S.retry)) delete S.retry[k];
    for (const k of NM.goneKeys(S.state, S.fb)) delete S.fb[k];
    for (const k of NM.goneKeys(S.state, S.first)) delete S.first[k];
    for (const k of NM.goneKeys(S.state, S.hd)) delete S.hd[k];
    for (const k of NM.goneAssignments(S.state, S.key)) delete S.key[k];
  }
  // every 5 s while the page is visible: NA.changes() gives {sig, version}; a new sig reloads the state, a new version the page
  const editing = () => {
    const el = document.activeElement;
    return !!el && /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName) && Date.now() - touchedAt < FIELD_IDLE_MS;
  };
  // something typed and not saved, that reloading the page would lose (website/app.js dirtyDrafts): a name being typed,
  // a note being edited or placed, a save under way, feedback not saved, the course settings form not saved, the
  // official key changed and not saved, a first grade being given, the rubric page (rbUnsaved), the assignment's details
  const keyDirtyAny = () => Object.entries(S.key).some(([aid, d]) => d.changed && NM.keyDirty(asg(aid), d)) || !!S.keyBusy;
  const firstDirtyAny = () => Object.keys(S.first).some((k) => S.first[k].changed);
  const dirtyDrafts = () => !!(S.naming || S.nameBusy || (S.me && !S.me.set && S.nameDraft.trim()) || csDirtyAny() || keyDirtyAny() || refDirty() || firstDirtyAny()
    || rbUnsaved() || (S.rm.text || "").trim() || detDirty()
    || (S.work && (S.work.edit || S.work.placing || S.work.busy)) || Object.keys(S.fb).length || Object.keys(S.hd).length || Object.keys(S.retry).length
    || S.up.batch || S.up.busy || (S.up.script && S.up.job && S.up.job.running) || S.pull.script || S.pull.run || S.pull.busy || S.grade.busy);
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
  document.addEventListener("focusout", (e) => { if (e.target.dataset && e.target.dataset.tbText != null) tbClose(e.target); });
  document.addEventListener("click", (e) => {
    const cell = e.target.closest && e.target.closest("[data-tb-show]");
    if (cell) { tbOpen(cell); return; }
    const t = e.target;
    const rsm = t.closest("details[data-ref-open] > summary");  // folded until opened; stays as it was on the next drawing
    if (rsm) {  // the body is drawn only while open (refPanel), so every toggle draws the page again: the loading line, or the cached wording
      e.preventDefault();  // the page is redrawn: the browser must not fold the old <details> as well
      S.ref.open = !S.ref.open;
      if (S.ref.open) { const A = cur(); if (A) refLoad(A); }
      render(); return;
    }
    const rep = t.closest("details.rb-report > summary");
    const fold = t.closest("details[data-fold] > summary");
    if (fold) { const d = fold.parentElement; S.folds[d.dataset.fold] = !d.open; return; }   // the same: a redraw keeps it as the person left it
    if (rep) { S.rbReport[(cur() || {}).id] = !rep.parentElement.open; return; }  // the browser folds it; the next drawing keeps it so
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
    if (act && act.dataset.act === "sign-out") { menu(false); if (window.BodekAuth) window.BodekAuth.signOut(); return; }
    if (route() === "access" && accClick(t)) { e.preventDefault(); return; }

    const cc = t.closest("[data-course]");
    if (cc) { setSel(NM.chooseCourse(S.state, sel(), cc.dataset.course)); S.work = null; }
    const sk = t.closest("[data-skill-rubric]");     // a skill that is behind (course settings): that assignment's rubric screen, where "לבנות שוב" is
    if (sk) {
      const to = courseAsgs().find((a) => a.folder === sk.dataset.skillRubric);
      if (to) { setSel(NM.chooseAssignment(S.state, sel(), to.id)); S.work = null; location.hash = "#rubric"; }
      return;
    }
    const ar = t.closest("[data-asg]");
    // a row of the course page goes to the assignment's board; on the board itself (chooseView) the hash is already #home
    if (ar) { setSel(NM.chooseAssignment(S.state, sel(), ar.dataset.asg)); S.work = null; if (route() === "home") render(); else location.hash = "#home"; return; }
    const navA = t.closest("#sidebar a");
    if (navA) {
      const why = openFirst((navA.getAttribute("href") || "").replace(/^#/, ""));
      if (why) { e.preventDefault(); toast(why, ICON.warn); return; }
      S.work = null;
    }
    if (t.closest("#sidebar a, #sidebar [data-act]")) menu(false);

    // the stage pages: the chips of the picks; a click outside a pick closes it
    const gChip = t.closest("[data-grade-chip]");
    if (gChip) { S.grade.count = Number(gChip.dataset.gradeChip); store.set("gradeCount", S.grade.count); render(); return; }
    const pChip = t.closest("[data-pull-chip]");
    if (pChip) { S.pull.limit = Number(pChip.dataset.pullChip); render(); return; }
    if (S.grade.pick && !t.closest(".grade-pick") && !t.closest('[data-act="grade-pick"]')) { S.grade.pick = null; render(); }
    if (S.pull.pick && !t.closest(".pull-pick") && !t.closest('[data-act="pull-pick"]')) { S.pull.pick = null; render(); }
    if (t.id === "modal" && S.add) { addClose(); return; }
    if (t.id === "modal" && !S.up.busy) { S.up.open = false; render(); return; }  // the dimmed page around the window

    // the review: choosing, filtering, opening a work
    const A = cur(), W = S.work;
    const selBox = t.closest("[data-sel]");
    if (selBox && A) { rvOf(A).sel[selBox.dataset.sel] = selBox.checked; render(); return; }
    if (t.closest("[data-sel-all]") && A) { const V = rvOf(A), on = t.checked; visibleWorks(A).slice(0, V.show).forEach((s) => { V.sel[s.id] = on; }); render(); return; }
    const fl = t.closest("[data-filter]");
    if (fl && A) { const V = rvOf(A); V.filter = fl.dataset.filter; V.show = 30; render(); return; }
    const cp = t.closest("[data-copy-open]");
    if (cp && A) { e.preventDefault(); openAfter = cp.dataset.copyOpen; location.hash = "#review"; return; }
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
      case "upload-open": case "upload-view": if (A) openUpload(A); return;
      case "modal-close": if (!S.up.busy) { S.up.open = false; render(); } return;
      case "send-prepare": uploadPrepare(); return;
      case "send-cancel": S.up.batch = null; render(); return;
      case "grades-flow": gradesPrepare(); return;
      case "grades-cancel": S.up.grades = null; render(); return;
      case "grades-confirm": if (S.up.grades && Date.now() - (S.up.grades.shownAt || 0) >= YES_WAIT_MS) gradesStart(); return;
      // the yes counts for the batch of the window's assignment only (website/app.js), and not as the second click of
      // a double click on "הכנת הקבצים"
      case "send-confirm": case "send-dry": {
        const b = S.up.batch;
        if (b && b.aid === S.up.aid && Date.now() - (b.shownAt || 0) >= YES_WAIT_MS) uploadStart(b.id, btn.dataset.act === "send-dry");
        return;
      }
      case "send-stop": uploadStop(); return;
      case "verify-go": verifyStart(); return;
      case "pull-take": setPullTask(A, true); return;
      case "pull-release": setPullTask(A, false); return;
      case "send-resume": { const r = NM.sendResume(S.up.job); if (r) uploadStart(r.batchId, r.dryRun); return; }  // a dry run stays dry
      case "return-take": if (S.up.open ? upAsg() : A) takeReturn(S.up.open ? upAsg() : A); return;
      case "grade-error-close": S.grade.error = null; render(); return;
      case "send-script-go": sendScriptGo(); return;
      case "send-script-copy": sendScriptCopy(); return;
      case "health-retry": S.healthErr = null; render(); return;
      // the grading page
      case "grade-pick": if (A) { S.grade.pick = S.grade.pick === A.id ? null : A.id; render(); $("#grade-count")?.select(); } return;
      case "grade-pick-close": S.grade.pick = null; render(); return;
      case "grade-go": gradeGo(); return;
      case "grade-stop": gradeStop(); return;
      case "copying-go": copyingGo(); return;
      case "sync-go": syncGo(); return;
      case "sync-close": S.sync.box = null; render(); return;
      case "open-folder-assignment": openFolderGo("assignment"); return;
      case "open-folder-inbox": openFolderGo("inbox"); return;
      case "open-folder-upload": openFolderGo("upload"); return;
      case "integrity-fix": integrityFixGo(); return;
      case "integrity-fix-yes": integrityFixYes(); return;
      case "courses-edit": S.editMode = !S.editMode; render(); return;
      case "course-edit-open": editOpen(btn.dataset.editCourse); return;
      case "course-edit-go": editGo(); return;
      case "add-close": addClose(); return;
      case "integrity-fix-no": S.integ.fix = null; render(); return;
      case "regrade-one": if (S.work) regradeGo([S.work.id]); return;
      case "regrade-queue": if (S.rq) { S.rq.confirm = true; render(); } return;
      case "regrade-queue-no": if (S.rq) { S.rq.confirm = false; render(); } return;
      case "stale": if (S.stale) { S.stale.confirm = true; render(); } return;
      case "stale-no": if (S.stale) { S.stale.confirm = false; render(); } return;
      case "stale-unknown": if (S.stale) { S.stale.unknown = !!btn.checked; S.stale.confirm = false; render(); } return;
      case "stale-yes": {      // the person's yes: the works of the panel go through the same regrade as "בדוק שוב את כל התור"
        const ids = S.stale && S.stale.data ? NM.staleIds(S.stale.data, S.stale.unknown) : [];
        if (ids.length) { S.stale.confirm = false; if (route() !== "grade") location.hash = "#grade"; regradeGo(ids); }
        return;
      }
      case "regrade-queue-yes": if (S.rq) regradeGo(S.rq.queue.slice()); return;
      case "ready-install": S.ready.ask = true; render(); return;
      case "ready-install-no": S.ready.ask = false; render(); return;
      case "ready-install-yes": if (A && S.ready.ask) readyAct(A, () => NA.claudeInstall(), "installing"); return;  // only after the in-place yes
      case "ready-login": if (A) readyAct(A, () => NA.claudeLogin(false), "login_running"); return;
      case "ready-login-again": if (A) readyAct(A, () => NA.claudeLogin(true), "login_running"); return;
      case "claim-next": changeClaims({ next: Math.max(1, S.grade.teamCount || 1) }); return;
      case "release-mine": if (A) changeClaims({ release: NM.gradeInfo(A, myName()).myLeft }); return;
      // the pull page
      case "pull-pick": if (A) { S.pull.pick = S.pull.pick === A.id ? null : A.id; render(); } return;
      case "pull-pick-close": S.pull.pick = null; render(); return;
      case "pull-go": S.pull.pick = null; startPull({ limit: S.pull.limit }); S.pull.limit = 0; return;  // the flow keeps how many
      case "pull-full": startPull({ full: true }); return;
      case "pull-script-go": pullScriptGo(); return;
      case "pull-script-copy": pullScriptCopy(); return;
      case "pull-script-close": S.pull.script = null; render(); return;
      case "pull-script-cancel": NA.pullCancel().catch(() => {}); return;
      case "wk-back":
        if (!W || W.busy) return;
        if (openFirst()) { toast(openFirst(), ICON.warn); return; }
        S.work = null; render();
        return;
      case "wk-done": workDone(); return;
      case "resave": resave(); return;
      // a first grade (a work with no points yet)
      case "fg-save": saveFirst(); return;
      case "fg-zero": case "fg-handed": {
        const A2 = W && asg(W.aid), s = W && curSub(), key = A2 && s && workKey(A2.id, s.id);
        if (!key || W.busy || !S.first[key]) return;
        const d = S.first[key];
        S.first[key] = { ...(btn.dataset.act === "fg-zero" ? NM.firstZero(d) : NM.handedSet(A2, d, btn.dataset.g)), changed: true };
        render();
        if (btn.dataset.act === "fg-zero") { toast("הציון אופס. כדאי לכתוב במשוב הכללי למה ההגשה לא תקינה, ואז לשמור"); $("#fg-fb")?.focus({ preventScroll: true }); }
        return;
      }
      // the rubric page
      case "key-save": saveKey(false); return;
      case "key-remove": saveKey(true); return;
      case "ref-edit": { const f = NM.refField(((S.ref.data && NM.refRows(A, S.ref.data.questions).find((r) => r.label === btn.dataset.label)) || {}).ref, btn.dataset.field); S.ref.edit[refKey(btn.dataset.label, btn.dataset.field)] = f.text; render(); return; }
      case "details-save": detSave(); return;
      case "details-reset": if (S.det.view) { S.det.draft = NM.detailsDraft(S.det.view); detDrop(); S.det.raw = {}; S.det.error = ""; render(); } return;
      case "details-add-q": if (S.det.draft) { S.det.draft.questions.push({ sheet: "", numbers: [] }); S.det.raw = {}; detDrop(); render(); $("#det-sheet-" + (S.det.draft.questions.length - 1))?.focus(); } return;
      case "details-del-q": if (S.det.draft) { const i = Number(btn.dataset.i); S.det.draft = NM.detailsQuestions(S.det.draft, S.det.draft.questions.filter((_, k) => k !== i)); S.det.raw = {}; detDrop(); render(); } return;
      case "details-ack-yes": if (S.det.prompt) { const n = S.det.prompt.n; detDrop(); S.det.ack = n; detSave(); } return;
      case "details-ack-no": detDrop(); render(); return;
      case "material-sheet": detUpload("sheet"); return;
      case "material-solution": detUpload("solution"); return;
      case "ref-cancel": delete S.ref.edit[refKey(btn.dataset.label, btn.dataset.field)]; render(); return;
      case "ref-save": refSave(A, btn.dataset.label, btn.dataset.field, S.ref.edit[refKey(btn.dataset.label, btn.dataset.field)] ?? "", false); return;
      case "ref-restore": delete S.ref.edit[refKey(btn.dataset.label, btn.dataset.field)]; refSave(A, btn.dataset.label, btn.dataset.field, "", true); return;
      case "instr-reset": store.set("instr.grade", NM.GRADE_INSTR); render(); toast("ההנחיות חזרו לברירת המחדל"); return;
      case "msg-close": if (W) { W.error = ""; W.notice = ""; render(); } return;
      case "dl-save": dlSave(btn.dataset.id); return;
      case "dl-edit": { const d = ((S.dl.data && S.dl.data.items) || []).find((x) => x.id === btn.dataset.id); if (d && d.decision) { S.dl.editing = d.id; S.dl.cards[d.id] = { pick: "other", other: d.decision.text, course: d.decision.scope === "course" }; render(); } return; }
      case "dl-cancel": if (S.dl.editing) { delete S.dl.cards[S.dl.editing]; S.dl.editing = null; render(); } return;
      case "dl-remove": dlRemove(btn.dataset.id, btn.dataset.inDraft === "1"); return;
      case "dl-mine-on": S.dl.mine = { q: "", text: "" }; render(); return;
      case "dl-mine-off": S.dl.mine = null; render(); return;
      case "dl-add": dlAdd(); return;
      case "rm-add": rmAdd(); return;
      case "rm-del": rmDel(t.dataset.id); return;
      case "sm-run": smRun(); return;
      case "sm-stop": smStop(); return;
      case "rm-jump": { const b = document.querySelector(".rm-box"); if (b) window.scrollTo({ top: b.getBoundingClientRect().top + window.scrollY - barHeight() - 12, behavior: "smooth" }); return; }
      case "sm-open": S.sm.open = btn.dataset.n; render(); window.scrollTo(0, 0); return;
      case "sm-back": S.sm.open = null; render(); return;
      case "sm-remark": smRemark(Number(btn.dataset.i)); return;
      case "rm-flush": rmFlush(false).then(() => { const A = cur(); if (A) rbRead(A); }); return;
      case "rm-round": rmRound(); return;
      case "rm-apply": rmApply(Number(btn.dataset.n)); return;
      case "rb-y": { S.rb.y = String(btn.dataset.y); render(); return; }
      case "rb-build": { const n = Number(((S.rb.data || {}).materials || {}).submissions) || 0; rbBuild(NM.buildY(rbYText(n), n)); return; }
      case "rb-resume": if (S.rb.data && !rbRunBlock(S.rb.data)) rbBuild(Number((S.rb.data.draft || {}).y) || null, true); return;
      case "rb-stop": rbStop(); return;
      case "rb-step": { const step = btn.dataset.step; if (tbDirty()) { toast("יש שינויים שלא נשמרו בטבלה: שומרים אותם לפני שעוברים שלב.", ICON.warn); return; } rbDo("step", async (A) => { const got = await NA.setStep(A, step); if (got.error) toast(`ה-PDF לא נבנה: ${got.error}`, ICON.warn); }).then(rbTop); return; }
      case "tb-save": tbSave(); return;
      case "tb-revert": tbRevert(); return;
      case "rb-import": rbImport(btn.dataset.restart === "1"); return;
      case "imp-save": impSave(); return;
      case "tb-render": tbRender(); return;
      case "rb-approve": case "rb-approve-asis": rbApprove(); return;
      case "rb-open": rbOpen(); return;
      case "rb-publish": rbPublish(); return;
      case "rb-calibrate": rbCalibrate(); return;
      case "rb-discard": rbDiscard(); return;
      case "tex-check": texAct("check"); return;
      case "tex-install": texAct("install"); return;
      case "pages-retry": if (W) { delete S.pages[workKey(W.aid, W.id)]; render(); } return;
      case "place": if (W && !W.busy && !W.edit) { W.placing = !W.placing; if (W.placing) touchBase(); else releaseBase(); render(); } return;
      case "note-edit": openEdit(btn.dataset.key); return;
      case "pts": stepPoints(Number(btn.dataset.d)); return;
      case "chip": pickChip(Number(btn.dataset.i)); return;
      case "note-save": saveNote(); return;
      case "report-open": reportOpen(); return;
      case "stats-retry": S.statsErr = null; S.stats = null; render(); return;
      case "activity-all": S.actAll = !S.actAll; render(); return;
      case "note-cancel": if (W && !W.busy) { W.edit = null; W.sel = null; releaseBase(); render(); } return;
      case "note-del": deleteNote(); return;
      case "rv-handed": {
        const A2 = W && asg(W.aid), s = W && curSub();
        if (!A2 || !s || W.busy || W.edit || W.placing || S.retry[workKey(A2.id, s.id)]) return;
        touchBase();
        S.hd[workKey(A2.id, s.id)] = NM.reviewHanded(A2, s, S.hd[workKey(A2.id, s.id)] || {}, btn.dataset.which);
        render();
        return;
      }
      case "rv-handed-save": saveHanded(); return;
      case "rv-handed-undo": if (W && !W.busy) { delete S.hd[workKey(W.aid, W.id)]; releaseBase(); render(); } return;
      case "fb-save": saveFeedback(); return;
      case "fb-undo": if (W && !W.busy) { delete S.fb[workKey(W.aid, W.id)]; releaseBase(); render(); } return;
      // the course settings
      case "cs-save": csSave(); return;
      case "cs-force": csSave(true); return;
      case "cs-undo": { const E = csOf(); if (E && E.draft && !E.busy) csUndo(E); return; }
      case "cs-take": {
        const E = csOf();
        if (E && E.conflict && !E.busy) { S.cset[courseFolder()] = { data: E.conflict }; csUndo(E, E.conflict); }
        return;
      }
      case "cs-retry": delete S.csEdit[courseFolder()]; render(); return;
      case "cs-notice-close": { const E = csOf(); if (E) { E.notice = ""; render(); } return; }
      case "free-understand": undAsk(); return;
      case "free-apply": undApply(Number(btn.dataset.i)); return;
      case "map-add": {
        const E = csOf();
        if (!E || !E.draft || E.busy) return;
        E.draft.moodle.table.push({ from: null, to: null });
        csChanged(E); render();
        $(`#map-${E.draft.moodle.table.length - 1}-from`)?.focus();
        return;
      }
      case "map-del": {
        const E = csOf();
        if (!E || !E.draft || E.busy) return;
        E.draft.moodle.table.splice(Number(btn.dataset.i), 1);
        csChanged(E); render();
        return;
      }
      case "learn-add-open": case "learn-add": case "learn-add-cancel": case "learn-edit": case "learn-save": case "learn-cancel": case "learn-del":
        csLearned(btn.dataset.act, Number(btn.dataset.i));
        return;
      case "lp-accept": case "lp-dismiss":
        lrnAct(btn.dataset.act, btn.dataset.id);
        return;
      default:
    }
  });
  document.addEventListener("dragover", (e) => { if (e.target.closest && e.target.closest("[data-imp-drop]")) e.preventDefault(); });
  document.addEventListener("drop", (e) => {
    const z = e.target.closest && e.target.closest("[data-imp-drop]");
    if (!z) return;
    e.preventDefault();
    const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (f) rbImportSet(f);
  });
  document.addEventListener("change", (e) => {
    const t = e.target;
    if (t.id === "imp-file") { rbImportSet(t.files && t.files[0]); return; }
    if (t.dataset && t.dataset.det) { detEdit(t, true); return; }
    if (t.dataset && t.dataset.detMat) { const k = t.dataset.detMat; if (k === "pages") S.det.pages = t.value; else S.det.sheet[k] = t.value; return; }
    if (S.add && S.add.form && t.dataset && (t.dataset.add || t.dataset.cell || t.dataset.over)) {  // a field of the course window
      const X = S.add;
      let next = { ...X.form };
      if (t.dataset.cell) next.cells = { ...next.cells, [t.dataset.cell]: t.checked };
      else if (t.dataset.over) next.over = { ...next.over, [t.dataset.over]: t.value };
      else next[t.dataset.add] = t.value;
      if (t.dataset.add === "name" || t.dataset.add === "title") next = NM.addResolve(X.opts, next);
      if (t.dataset.add === "course") next = { ...next, name: "", title: "" };
      X.form = next;
      X.error = ""; X.summary = null;
      render();
      return;
    }
    // the course settings are per course: another assignment of the same course keeps the form, another course waits for it
    const to = t.id === "assignment-select" ? route() : undefined;
    const PICKERS = ["year-select", "semester-select", "course-select", "assignment-select"];
    if (PICKERS.includes(t.id) && openFirst(to, true)) { toast(openFirst(to, true), ICON.warn); renderPickers(); return; }
    if (t.dataset && t.dataset.cs) {  // the radios and switches of the course settings
      const E = csOf();
      if (!E || !E.draft || E.busy) return;
      const d = E.draft, k = t.dataset.cs;
      if (k === "level") d.level = t.value;
      else if (k === "mode") { d.moodle.mode = t.value; if (t.value === "table" && !d.moodle.table.length) d.moodle.table.push({ from: null, to: null }); }
      else if (k === "calc" || k === "copy") d.ignore[k] = t.checked;
      csChanged(E); render();
      return;
    }
    // another year or semester: the same course and assignment there if they exist, else "יש לבחור…" (NM.goToPeriod)
    if (t.id === "year-select" || t.id === "semester-select") {
      const here = period() || {};
      setSel(t.id === "year-select" ? NM.goToPeriod(S.state, sel(), t.value, null) : NM.goToPeriod(S.state, sel(), here.year, t.value));
      S.work = null;
      if (CS_ROUTES.includes(route())) csForget();
      render(); return;
    }
    if (t.id === "course-select") {
      setSel(NM.chooseCourse(S.state, sel(), t.value)); S.work = null;
      if (CS_ROUTES.includes(route())) csForget();  // the other course's settings are read again, so its header is current
      render(); return;
    }
    if (t.id === "assignment-select") { setSel(NM.chooseAssignment(S.state, sel(), t.value)); S.work = null; render(); return; }
    if (t.dataset && t.dataset.upPick) { S.up.scope = t.dataset.upPick; render(); return; }
    if (t.matches && t.matches("[data-key-file]")) { const A = cur(); if (A) { const d = keyDraftOf(A); d.file = (t.files && t.files[0]) || null; d.changed = true; render(); } return; }
    if (t.dataset && t.dataset.keyPt != null) {  // "חסר ניקוד" follows when the field is left (not drawn again: the next field keeps its click)
      const A = cur(), h = $("#key-hint");
      if (A && h) h.textContent = NM.keyHint(A, keyDraftOf(A));
      return;
    }
    if (t.dataset && t.dataset.claude && (t.type === "checkbox" || t.tagName === "SELECT")) {
      store.set("claude", NM.claudeWith(store.get("claude", null), t.dataset.claude, t.type === "checkbox" ? t.checked : t.value));
      return;
    }
    if (t.dataset && t.dataset.fgPt != null && S.work) {  // a number left: to half points within the question's points
      const A = asg(S.work.aid), s = curSub(), d = A && s && S.first[workKey(A.id, s.id)], i = Number(t.dataset.fgPt);
      if (d && A.rubric[i]) {  // the field shows the number kept; nothing is drawn again, so the next field keeps its click
        d.points[i] = NM.halfPoint(t.value, A.rubric[i].points); d.changed = true;
        t.value = d.points[i] == null ? "" : String(d.points[i]);
        firstLive(A, s, d);
      }
      return;
    }
    if (t.dataset && t.dataset.dlPick != null) { dlCard(t.dataset.dlPick).pick = t.value; const ta = document.querySelector(`[data-dl-other="${CSS.escape(t.dataset.dlPick)}"]`); if (ta) { ta.hidden = t.value !== "other"; if (t.value === "other") ta.focus(); } return; }
    if (t.dataset && t.dataset.dlCourse != null) { dlCard(t.dataset.dlCourse).course = t.checked; return; }
    if (t.dataset && t.dataset.rmPick != null) { S.rm.off[t.dataset.rmPick] = !t.checked; render(); return; }
    if (t.dataset && t.dataset.rmTick != null) { const [n, i] = t.dataset.rmTick.split(":"); rmTicks(Number(n))[Number(i)] = t.checked; render(); return; }
    if (t.id === "ne-rm" && S.work && S.work.edit) { S.work.edit.rm = { on: t.checked, text: (S.work.edit.rm || {}).text || "" }; render(); if (t.checked) $("#ne-rm-text")?.focus(); return; }
    if (t.dataset && t.dataset.tb != null && S.rb.tb && S.rb.tb.edit) {  // a number or a regular deduction left, or a select picked: the totals follow
      if (t.dataset.tbNum) tbSet(t.dataset.tb, Math.max(0, Math.floor(Number(t.value) || 0)));
      else if (t.dataset.tbRegular != null) {
        const P = tbPath(t.dataset.tbRegular), sec = tbGet(S.rb.tb.edit, P), idx = Number(t.dataset.tb.split(".").slice(-2)[0]);
        sec.errors[idx] = NM.setRegular(sec.errors[idx], t.value, tbGet(NM.withPoints(S.rb.tb.edit), P).points);
      } else tbSet(t.dataset.tb, t.value);
      tbSync();
      return;
    }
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
    if (t.dataset && t.dataset.det && t.dataset.det !== "sumtick") { detEdit(t, false); return; }
    if (t.dataset && t.dataset.lpText !== undefined) { const L = S.lrn[courseFolder()]; if (L) L.texts[t.dataset.lpText] = t.value; return; }   // a proposal's wording: kept, no new drawing (the field keeps its caret)
    if (t.dataset && t.dataset.detMat) { const k = t.dataset.detMat; if (k === "pages") S.det.pages = t.value; else S.det.sheet[k] = t.value; return; }
    if (t.id === "imp-md" && S.rb.imp) {                                  // the text: no new drawing (the field keeps its focus); the save and the approve follow
      S.rb.imp.md = t.value;
      const dirty = impDirty(), mark = $("#tb-dirty"), save = $('[data-act="imp-save"]'), ok = $('[data-act="rb-approve"]');
      if (mark) mark.hidden = !dirty;
      if (save) save.disabled = !dirty || !!S.rb.busy || !!NM.actDenied(person(), "imp-save");
      if (ok) ok.disabled = dirty || !!S.rb.busy || NM.approveGates({ ...S.rb.data, table: S.rb.tb && S.rb.tb.data }).some((g) => g.blocking)
        || !!NM.actDenied(person(), "rb-approve");
      return;
    }
    if (t.id === "nm-name") S.nameDraft = t.value;
    if (S.add && S.add.form && t.dataset && (t.dataset.add === "name" || t.dataset.add === "title")) { S.add.form[t.dataset.add] = t.value; editPatch(); return; }
    const accForm = t.closest && t.closest("[data-acc-form]");
    if (accForm) { const into = accForm.dataset.accForm === "course" ? ACC.course : ACC.draft; if (t.name in into) into[t.name] = t.value; }
    if (t.id === "grade-count") {
      S.grade.count = Math.max(1, parseInt(t.value, 10) || 1);
      store.set("gradeCount", S.grade.count);
      const go = $("#grade-go-n");
      const n = Math.min(S.grade.count, Number(t.max) || S.grade.count), A = cur();
      if (go) go.textContent = `בדוק ${n}`;
      if (A && $("#grade-plan")) $("#grade-plan").textContent = gradePlan(NM.gradeInfo(A, myName()));       // the words under the box follow the number too
      document.querySelectorAll("[data-grade-chip]").forEach((c) => c.setAttribute("aria-pressed", Number(c.dataset.gradeChip) === n));
    }
    if (t.id === "rb-y") { S.rb.y = t.value; rbYPaint(); return; }
    if (t.id === "team-count") { S.grade.teamCount = Math.max(1, parseInt(t.value, 10) || 1); store.set("teamCount", S.grade.teamCount); }
    if (t.id === "pull-limit") {
      S.pull.limit = Math.max(0, parseInt(t.value, 10) || 0);
      const go = $("#pull-go-label");
      if (go) go.textContent = pullGoLabel();
      document.querySelectorAll("[data-pull-chip]").forEach((c) => c.setAttribute("aria-pressed", String(Number(c.dataset.pullChip) === S.pull.limit)));
    }
    if (t.id === "moodle-id") { const A = cur(); if (A) S.pull.draft[A.id] = t.value; }
    if (t.id === "rv-q") { const A = cur(); if (A) { const V = rvOf(A); V.q = t.value; V.show = 30; render(); } }
    if (t.id === "ne-text" && S.work && S.work.edit) S.work.edit.text = t.value;
    if (t.id === "ne-rm-text" && S.work && S.work.edit && S.work.edit.rm) { S.work.edit.rm.text = t.value; return; }
    if (t.dataset && t.dataset.smQ != null) {                   // "מה לא נכון כאן?" under a question of a sample work: kept as typed, the button follows
      S.sm.text[smKey(t.dataset.smQ)] = t.value;
      const go = document.querySelector(`[data-act="sm-remark"][data-i="${t.dataset.smQ}"]`), why = NM.remarkCheck(t.value) || NM.actDenied(person(), "sm-remark");
      if (go) { go.disabled = !!why || !!S.rb.busy; go.title = why; }
      return;
    }
    if (t.dataset && t.dataset.rm != null) {                    // the new remark's box: kept as typed; the button follows with no new drawing
      S.rm[t.dataset.rm] = t.value;
      const go = document.querySelector('[data-act="rm-add"]'), why = NM.remarkCheck(S.rm.text) || NM.actDenied(person(), "rm-add");
      if (go) { go.disabled = !!why || !!S.rb.busy; go.title = why; }
      return;
    }
    if (t.dataset && t.dataset.dlOther != null) { dlCard(t.dataset.dlOther).other = t.value; return; }
    if (t.dataset && t.dataset.dlMine && S.dl.mine) { S.dl.mine[t.dataset.dlMine] = t.value; return; }
    if (t.dataset && t.dataset.tb != null && S.rb.tb && S.rb.tb.edit && !t.dataset.tbNum && t.dataset.tbRegular == null) { tbSet(t.dataset.tb, t.value); tbMark(); }
    // the rubric page: the key's draft, and what the current site keeps in this browser (the same keys, website/app.js)
    if (t.matches && t.matches("[data-key-text]")) { const A = cur(); if (A) { const d = keyDraftOf(A); d.text = t.value; d.changed = true; } return; }
    if (t.dataset && t.dataset.refDraft != null) { S.ref.edit[t.dataset.refDraft] = t.value; return; }
    if (t.dataset && t.dataset.keyPt != null) { const A = cur(); if (A) { const d = keyDraftOf(A); d.points[t.dataset.keyPt] = t.value; d.changed = true; } return; }
    if (t.dataset && t.dataset.instr === "grade") {
      store.set("instr.grade", t.value);
      const lbl = $("#saved-grade");
      if (lbl) lbl.textContent = "נשמר בדפדפן הזה";
      return;
    }
    if (t.dataset && t.dataset.claude === "parallel") {
      if (t.value.trim() !== "") store.set("claude", NM.claudeWith(store.get("claude", null), "parallel", NM.parallelOf(t.value)));
      return;
    }
    // the first-grade form: kept as typed; the total and the check follow without drawing the form again
    if (t.dataset && (t.dataset.fgPt != null || t.dataset.fgComment != null || t.dataset.fgFb != null) && S.work) {
      const A = asg(S.work.aid), s = curSub(), d = A && s && S.first[workKey(A.id, s.id)];
      if (!d) return;
      if (t.dataset.fgPt != null) {
        const i = Number(t.dataset.fgPt), v = t.value.trim() === "" ? null : Number(t.value);
        d.points[i] = v != null && Number.isFinite(v) ? v : null;
      } else if (t.dataset.fgComment != null) d.comments[Number(t.dataset.fgComment)] = t.value;
      else d.feedback = t.value;
      d.changed = true;
      firstLive(A, s, d);
      return;
    }
    // the course settings: the numbers, the free text and a rule being written go into the form; the rest of the page
    // that depends on them is drawn again, not the field (csRefresh)
    if (t.id === "cs-try") {
      S.csTry = t.value;
      const E = csOf(), out = $("#cs-try-out");
      if (E && E.draft && out) out.innerHTML = tryOutHTML(NM.csBody(E.draft), t.value);
      return;
    }
    if (t.id === "cs-fixed" || t.dataset.map !== undefined || t.id === "cs-free" || t.id === "learn-new" || t.id === "learn-edit") {
      const E = csOf();
      if (!E || !E.draft) return;
      if (t.id === "cs-fixed") E.draft.moodle.fixed = numOf(t.value);
      else if (t.dataset.map !== undefined) { const r = E.draft.moodle.table[Number(t.dataset.map)]; if (r) r[t.dataset.k] = numOf(t.value); }
      else if (t.id === "cs-free") E.draft.free.text = t.value;
      else if (t.id === "learn-new") E.newText = t.value;
      else E.editText = t.value;
      if (t.id !== "learn-new" && t.id !== "learn-edit") csChanged(E);
      csRefresh();
    }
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
    const accForm = e.target.closest && e.target.closest("[data-acc-form]");
    if (accForm) { e.preventDefault(); accSubmit(accForm); return; }
    if (e.target.id !== "name-form") return;
    e.preventDefault();
    if (!S.nameBusy) saveName($("#nm-name").value);
  });
  document.addEventListener("keydown", (e) => {
    const d = (e.target && e.target.dataset) || {};
    if (d.tbShow != null && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); tbOpen(e.target); return; }
    if (d.tbText != null && ((e.key === "Enter" && !d.lines) || e.key === "Escape")) { e.preventDefault(); e.target.blur(); return; }   // one line in the rubric: Enter ends it
    touched(e);
    // a row of the table opens from the keyboard too
    if ((e.key === "Enter" || e.key === " ") && e.target.matches && e.target.matches("tr[data-open]")) {
      e.preventDefault();
      const A = cur();
      if (A) openWork(A, e.target.dataset.open);
      return;
    }
    if (e.key === "Enter" && e.target.id === "pull-limit") { e.preventDefault(); S.pull.pick = null; startPull({ limit: S.pull.limit }); S.pull.limit = 0; return; }
    if (e.key === "Enter" && e.target.id === "grade-count") { e.preventDefault(); gradeGo(); return; }
    if (e.key === "Escape" && S.add) { addClose(); return; }
    if (e.key === "Escape" && S.up.open && !S.up.busy) { S.up.open = false; render(); return; }
    if (e.key === "Escape" && (S.grade.pick || S.pull.pick)) { S.grade.pick = null; S.pull.pick = null; render(); return; }
    if (e.key === "Escape" && $("#sidebar").classList.contains("open")) menu(false);
    else if (e.key === "Escape" && S.work && S.work.placing) { S.work.placing = false; releaseBase(); render(); }
  });
  document.addEventListener("visibilitychange", poll);
  // back, forward or a typed address: refused like the menu while a note or feedback is open on this work
  // closing or reloading the tab with something not saved (dirtyDrafts): the browser asks in its own words
  window.addEventListener("beforeunload", (e) => {
    if (!dirtyDrafts()) return;
    e.preventDefault();
    e.returnValue = "";
  });
  let lastHash = location.hash;
  let openAfter = null;  // a work asked for from the copying panel: opened once the review page is up
  window.addEventListener("hashchange", () => {
    const why = openFirst(route());
    if (why) { history.replaceState(null, "", lastHash || location.pathname + location.search); toast(why, ICON.warn); return; }
    const was = lastHash.replace(/^#/, "");
    lastHash = location.hash;
    S.work = null; S.grade.pick = null; S.pull.pick = null;
    if (!S.up.busy) S.up.open = false;  // the browser's Back: the window of the page that was left does not stay over another one
    if (S.add && !S.add.busy) S.add = null;
    reportLeft();
    if (route() === "grade") { S.cset = {}; readyReset(); }  // asked again each time the grading page opens
    if (route() === "rubric" && was !== "rubric") readyReset();  // and each time the rubric page opens: a build needs Claude Code here
    if (route() === "rubric" && was !== "rubric") { refForget(); rbForget(); }  // read again each time the page opens, unless a draft waits
    if (route() !== "rubric" && was === "rubric") clearTimeout(S.rb.timer);
    if (route() === "details" && was !== "details") detForget();  // read again each time the page opens, unless a draft waits
    if (route() === "stats" && was !== "stats") { S.stats = null; S.statsErr = null; S.statsSig = ""; }  // read again each time the screen opens
    if (route() === "access" && was !== "access") { ACC.data = null; ACC.error = ""; }
    if (CS_ROUTES.includes(route()) && !CS_ROUTES.includes(was)) csForget();  // read again, unless a form waits
    const want = openAfter; openAfter = null;
    if (want && route() === "review" && cur()) { openWork(cur(), want); return; }
    render();
  });

  render();
  load();
  setInterval(poll, POLL_MS);
})();
