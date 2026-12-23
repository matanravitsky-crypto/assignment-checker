// אב-טיפוס של בודק חכם לכל הבודקים: כניסה, הקורסים שלי, יצירת מחוון בלי שיחה עם Claude, סקירה של כל העבודות
// והעלאה למודל, והגדרות הקורס. רק ממשק: כל "פעולה" כאן מדומה (setTimeout), והנתונים מ-proto-data.js.
// נכתב באותה צורה כמו website/app.js (פונקציות שמחזירות HTML, state אחד, האזנה אחת ללחיצות), כדי שבחיבור
// למערכת כל מסך יעבור ל-app.js כמו שהוא, ורק מקורות הנתונים יוחלפו ב-api/... (ראו README.md שבתיקייה).
(() => {
  const PD = window.PD;
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const pad = (n) => String(n).padStart(4, "0");
  const plural = (n, one, many) => (n === 1 ? one : `${n} ${many}`);

  const ICON = {
    pull: '<svg viewBox="0 0 24 24"><path d="M12 4v11M7 10l5 5 5-5M5 20h14"/></svg>',
    grade: '<svg viewBox="0 0 24 24"><path d="M12 3l1.9 4.6L18.5 9l-4.6 1.9L12 15.5l-1.9-4.6L5.5 9l4.6-1.4z"/><path d="M18 15l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8z"/></svg>',
    upload: '<svg viewBox="0 0 24 24"><path d="M12 16V5M7 10l5-5 5 5M5 19h14"/></svg>',
    spin: '<svg class="spin" viewBox="0 0 24 24"><path d="M12 3a9 9 0 1 0 9 9"/></svg>',
    check: '<svg viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>',
    close: '<svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg>',
    chev: '<svg viewBox="0 0 24 24"><path d="M15 6l-6 6 6 6"/></svg>',
    back: '<svg viewBox="0 0 24 24" style="transform:scaleX(-1)"><path d="M15 6l-6 6 6 6"/></svg>',
    chart: '<svg viewBox="0 0 24 24"><path d="M4 19h16M7 16V9M12 16V5M17 16v-6"/></svg>',
    dash: '<svg viewBox="0 0 24 24"><path d="M4 13h5v7H4zM10 4h5v16h-5zM16 9h4v11h-4z"/></svg>',
    grid: '<svg viewBox="0 0 24 24"><rect x="4" y="4" width="7" height="7" rx="1.5"/><rect x="13" y="4" width="7" height="7" rx="1.5"/><rect x="4" y="13" width="7" height="7" rx="1.5"/><rect x="13" y="13" width="7" height="7" rx="1.5"/></svg>',
    book: '<svg viewBox="0 0 24 24"><path d="M12 7c-2-1.6-4.5-2-8-2v12.5c3.5 0 6 .4 8 2 2-1.6 4.5-2 8-2V5c-3.5 0-6 .4-8 2zM12 7v12.5"/></svg>',
    sliders: '<svg viewBox="0 0 24 24"><path d="M4 7h10M18 7h2M4 17h4M12 17h8"/><circle cx="16" cy="7" r="2"/><circle cx="10" cy="17" r="2"/></svg>',
    clock: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><path d="M12 7v5l3 2"/></svg>',
    pen: '<svg viewBox="0 0 24 24"><path d="M4 20l4-1 11-11-3-3L5 16z"/></svg>',
    warn: '<svg viewBox="0 0 24 24"><path d="M12 4l9 16H3z"/><path d="M12 10v4M12 17v.5"/></svg>',
    q: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><path d="M9.6 9.4a2.5 2.5 0 1 1 3.4 2.4c-.7.3-1 .8-1 1.5v.4M12 16.6v.4"/></svg>',
    plus: '<svg viewBox="0 0 24 24"><path d="M12 5v14M5 12h14"/></svg>',
    trash: '<svg viewBox="0 0 24 24"><path d="M5 7h14M10 7V5h4v2M7 7l1 13h8l1-13"/></svg>',
    flag: '<svg viewBox="0 0 24 24"><path d="M6 21V4M6 4h11l-2 4 2 4H6"/></svg>',
    rubric: '<svg viewBox="0 0 24 24"><rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4h6v3H9zM8.5 11.5l1.5 1.5 2.5-2.5M14 12h2M8.5 16.5l1.5 1.5 2.5-2.5M14 17h2"/></svg>',
    file: '<svg viewBox="0 0 24 24"><path d="M6 3h9l4 4v14H6z"/><path d="M14 3v5h5"/></svg>',
    search: '<svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/></svg>',
    link: '<svg viewBox="0 0 24 24"><path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/></svg>',
    eye: '<svg viewBox="0 0 24 24"><path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="2.8"/></svg>',
  };

  // ---------- "מה קורה כאן": הלוגיקה של כל חלון, במילים. במערכת האמיתית זה גם המפרט של מה שכל כפתור עושה ----------
  const LG = {
    login: ["כניסה", [
      `<b>"כניסה באמצעות Google"</b> → בוחרים חשבון בדף של Google. הסיסמה מוקלדת רק שם, והמערכת מקבלת רק שם ומייל.`,
      "נכנס רק מי שהמייל שלו ברשימת ההרשאות. מי שלא ברשימה מקבל \"אין לך הרשאה למערכת\" ולא רואה שום נתון.",
      "<b>התפקיד</b> קובע מה רואים: אדמין את הכול, מנהל קורס ובודק תרגילים רק את הקורסים שלהם.",
      "הכניסה נשמרת 24 שעות בדפדפן הזה.",
      `באב-טיפוס כל לחיצה נכנסת. "כניסה לדוגמה" בוחרת בשם מי.`]],
    roles: ["תפקידים", [
      "<b>אדמין</b>: הכול, בכל הקורסים. גם קורס חדש, תפקידים, והעברת האדמין.",
      "<b>מנהל קורס</b>: כל העבודה בקורסים שלו, וגם מוסיף ומסיר בודקי תרגילים בהם.",
      "<b>בודק תרגילים</b>: כל העבודה בקורסים שלו (משיכה, מחוון, בדיקה, סקירה, העלאה). לא נותן הרשאות.",
      "<b>צופה</b>: רק מסתכל על ההתקדמות. תפקיד ישן שקיים בשרת, והאתר לא מציע אותו.",
      "מה שאין עליו הרשאה לא מופיע בתפריט, וכפתור שאין עליו הרשאה כבוי. ההחלטה עצמה בשרת.",
      `<b>"לראות כמו"</b> הוא כלי של האב-טיפוס בלבד: מחליף את התפקיד שלך כדי לראות את ההבדל.`]],
    access: ["הרשאות", [
      "נכנס למערכת רק מי שמופיע כאן, עם חשבון Google של המייל הזה.",
      "<b>לחיצה על תפקיד או קורס</b> בכרטיס של אדם → נשמר מיד ונרשם ביומן. אין כפתור שמירה, ואפשר לשנות שוב.",
      `<b>"הוספת אדם"</b> → מייל, שם, תפקיד וקורסים. בלי קורס: כל הקורסים. האדמין מוסיף את המייל גם ב-Google (Test users), אחרת Google חוסם את הכניסה.`,
      `<b>"הסר מהמערכת"</b> → הכניסה נחסמת מיד. אי אפשר להסיר את האדמין האחרון.`,
      "<b>מנהל קורס</b> רואה כאן רק את בודקי התרגילים של הקורסים שלו, ומוסיף רק בודקים.",
      `<b>"אפס חשבון"</b>: רק כשהמייל עבר לחשבון Google אחר.`]],
    courses: ["הקורסים שלי", [
      "<b>כל כרטיס</b> הוא קורס שלך. אדמין רואה את כל הקורסים, וכל השאר רק את הקורסים שלהם.",
      "<b>לחיצה על כרטיס</b> פותחת את ההגשות שלו.",
      `השורה "עכשיו" מראה את ההגשה הפתוחה ומה מחכה בה. המספרים מתעדכנים לבד.`,
      "הפס הירוק: כמה מההגשות של הקורס כבר הועלו למודל עד הסוף."]],
    course: ["ההגשות של הקורס", [
      "<b>לחיצה על שורה</b> פותחת את לוח הבקרה של ההגשה.",
      `<b>"הגדרות הקורס"</b> חלות על כל ההגשות בטבלה: לא מגדירים אותן מחדש בכל הגשה.`]],
    pipeline: ["לוח הבקרה של ההגשה", [
      "ארבעה שלבים לפי הסדר: <b>משיכה ← יצירת מחוון ← בדיקה ← סקירה והעלאה למודל</b>.",
      "שלב שהושלם מקבל ✓. כל ריבוע הוא עבודה של סטודנט.",
      `הכפתור בתחתית כל שלב עושה אותו מכאן, ו"פרטים" פותח את העמוד שלו.`]],
    pull: ["משיכת הגשות", [
      `<b>"משוך הגשות"</b> → המערכת נכנסת למודל לבד, דרך התוסף Claude in Chrome בכרום שלך. אין רשימת חיבור ואין שלבים ידניים.`,
      "מושכים רק מה שחדש או השתנה מאז המשיכה הקודמת, וכל סטודנט שומר על המספר שלו.",
      "ההגשות נשמרות ממוספרות (0001, 0002…) בתיקיית הקורס, בלי שמות.",
      `<b>"הגישו X מתוך Y"</b> מתעדכן לבד מטבלת ההגשות של מודל, גם בלי ללחוץ.`]],
    rbStart: ["חומרים ובנייה", [
      "<b>החומרים</b>: דף התרגיל (מהמודל) והפתרון הרשמי. המערכת כותבת פתרון מלא לכל סעיף רק מהם, לא מהזיכרון.",
      "<b>המכוון של המרצה</b> (רשות): אם יש, הניקוד והפתרון נלקחים ממנו, והוא גובר על כל מחוון אחר בבדיקה.",
      "<b>הניקוד לכל סעיף</b> מאשרים לפני הבנייה: ניקוד שגוי מקלקל כל עבודה שנבדקת.",
      `<b>"בנה מחוון"</b> → 30 עבודות אקראיות (בקורס של פחות מ-50 סטודנטים בוחרים כמה). המערכת קוראת אותן ובונה ניקוד לכל שלב, הטעויות שחוזרות וכמה מורידים על כל אחת.`,
      `<b>"העלאת קובץ מחוון"</b> → המחוון שלכם מועתק מילה במילה, וממשיכים באותו מסלול.`,
      "המחוון נבנה גם לפי <b>הגדרות הקורס</b> (רמת הבדיקה, ממה להתעלם, ההכרעות הקבועות של הצוות)."]],
    rbBuild: ["בונים את המחוון", [
      "המערכת עובדת לבד. אפשר לצאת מהעמוד ולחזור.",
      "בסוף <b>בודק חדש</b> מנסה את המחוון על 4 עבודות אחרות, בלי הפתרון. כל מקום שבו הוא צריך לנחש הופך לדילמה."]],
    rbDil: ["דילמות", [
      `<b>כל דילמה</b> היא מקום שהמחוון לא מכריע לבד. בוחרים תשובה, או "תשובה אחרת" וכותבים. אין צ'אט.`,
      `<b>"שמור הכרעה"</b> → ההכרעה נכנסת לרשימה, והטיוטה של המחוון והסקיל מתעדכנת מיד.`,
      "הכרעה שנוגעת לכל הקורס (למשל עבודה מוקלדת) נשמרת גם ב<b>הגדרות הקורס</b> ותחול על כל ההגשות.",
      `<b>"דילמה משלי"</b> → שאלה שאתם מעלים. המערכת מציעה תשובות, ואתם מכריעים.`,
      "השלב רשות. על דילמה שלא הוכרעה המערכת מכריעה לבד, לפי השורה הקרובה במחוון."]],
    rbDec: ["הכרעות", [
      "כל מה שהמחוון יודע מעבר לטבלת הניקוד: מהדילמות, מה שהוספתם ידנית ומה שבא מהגדרות הקורס.",
      `<b>"הוספת הכרעה"</b> → כלל שלכם, למשל "מקבלים גם פתרון בדטרמיננטה". נכנס לטיוטה מיד.`,
      "עריכה או מחיקה מעדכנות את הטיוטה של המחוון והסקיל מיד."]],
    rbSamples: ["חמש עבודות לדוגמה", [
      "בדיקת ניסיון: הטיוטה של הסקיל בודקת 5 עבודות <b>שלא שימשו לבנייה</b>, ומציגה אותן בדיוק כמו בסקירה.",
      "לפני שהן מוצגות הן עוברות בדיקת איכות אוטומטית: דיו שלא נעלם, מלבן על כל טעות, כתיב מתמטי.",
      "<b>כל שינוי שלכם</b> (טקסט של הערה, נקודות, הערה חדשה) נכנס למחוון ולסקיל, והעבודות שהוא נוגע בהן נבדקות שוב.",
      "לכן 5 העבודות האלה קובעות את <b>האופי</b> של המחוון: כמה הוא מחמיר ואיך מנוסחות ההערות.",
      "השלב רשות: אפשר לעבור רק על חלק, או לדלג לאישור."]],
    rbApprove: ["אישור", [
      "כאן רואים את המחוון עצמו, פעם אחת בסוף: הסעיפים, הניקוד וההורדות.",
      `<b>"לפני האישור"</b>: מה נבדק ומה עוד פתוח. דבר פתוח לא חוסם, רק אומר מה יקרה בלעדיו.`,
      `<b>"אישור"</b> → המחוון ננעל כגרסה, ונבנה ממנו <b>סקיל הבדיקה</b> של ההגשה (למשל grade-linear-7). "בדוק עבודות" בודק לפיו, וכל מחשב בצוות מקבל אותו בהפעלה הבאה.`,
      `אפשר לשנות גם אחר כך: "פתיחה לעריכה" מחזיר לדילמות. עבודות שכבר נבדקו לא משתנות עד שבודקים אותן מחדש.`]],
    rbCalib: ["כיול", [
      "אחרי שנבדקו לפחות 50 עבודות, המערכת אוספת טעויות שחזרו ואין להן שורה במחוון, או שורה שלא הכריעה.",
      `<b>"לכיול"</b> → הן עולות כדילמות. הניקוד לכל סעיף לא משתנה בכיול.`,
      "אחרי האישור: גרסה חדשה של המחוון ושל הסקיל. עבודות שכבר נבדקו לא משתנות עד בדיקה חוזרת."]],
    grade: ["בדיקה וציון", [
      `<b>"בדוק עבודות"</b> → כל הגשה נבדקת בסקיל הבדיקה של ההגשה: המחוון המאושר, ההכרעות והגדרות הקורס.`,
      "כל עבודה מקבלת ציון, הערה במקום של כל טעות ומשוב קצר.",
      "עבודה שהמערכת התלבטה בה (ספק של יותר מ-3 נקודות) מסומנת ⚑ בעמוד הסקירה, כדי שתסתכלו עליה קודם.",
      "בלי מחוון אין בדיקה. עם טיוטה שעוד לא אושרה אפשר לבדוק, עם אזהרה."]],
    gradeBasis: ["לפי מה בודקים", [
      "שלושה דברים ביחד: <b>המחוון</b> של ההגשה, <b>ההכרעות</b> שלה ו<b>הגדרות הקורס</b> (כולל מה שכתבתם במילים שלכם).",
      "שינוי באחד מהם חל על העבודות שנבדקות אחריו."]],
    rvStats: ["ממוצע וחציון", [
      "לפי הציון של הבדיקה (המחוון), לא לפי הציון שיופיע במודל.",
      "מתעדכנים מיד כשמשנים הערה או נקודות בעבודה."]],
    rvTable: ["כל העבודות הבדוקות", [
      "<b>לחיצה על שורה</b> פותחת את העבודה: הדף עם ההערות, והציון בצד.",
      "<b>סינון</b>: עוד לא עברתי, עברתי, המערכת התלבטה (⚑), שיניתי, מה שסימנתי.",
      "<b>תיבת הסימון</b> בוחרת עבודות להעלאה חלקית.",
      `"עברתי" נרשם כשלוחצים "סיימתי עם העבודה" בתוך עבודה.`]],
    rvUpload: ["סיימתי והעלאה למודל", [
      `<b>"סיימתי"</b> → נפתח כפתור ההעלאה. אפשר ללחוץ גם בלי לעבור על אף עבודה.`,
      `<b>"העלאה למודל"</b> → חלון שמראה בדיוק מה עולה: כמה עבודות, על כמה מהן לא עברת, ואיזה ציון יופיע במודל.`,
      `אחרי <b>"כן, להעלות"</b> המערכת מעלה לבד דרך התוסף: ה-PDF המסומן של כל עבודה ואחריו הציון, ובודקת מול מודל שהכול נקלט.`]],
    wkNotes: ["ההערות על העבודה", [
      "<b>+ ליד הערה</b> → עורכים את הטקסט ואת הנקודות שירדו בגללה, או מוחקים אותה (הנקודות חוזרות).",
      `<b>"הערה משלי"</b> → לוחצים על המקום בדף, כותבים, ובוחרים סעיף ונקודות (0 = הערה בלי הורדה).`,
      "כל שינוי מעדכן את הציון ואת ה-PDF המסומן שהסטודנט יקבל, <b>ואת המחוון והסקיל</b>: הבדיקות הבאות יכתבו כך."]],
    wkGrade: ["הציון", [
      "הציון הוא סכום הסעיפים, ומתעדכן עם כל שינוי בהערות.",
      `"במודל" = מה שיופיע במודל, לפי הגדרות הקורס.`,
      `<b>"סיימתי עם העבודה"</b> → מסמן "עברתי" ועובר לעבודה הבאה.`]],
    csScope: ["הגדרות הקורס", [
      "חלות על <b>כל ההגשות</b> של הקורס (0, 1, 2…): מגדירים פעם אחת.",
      "הבדיקה הולכת לפי המחוון והסקיל של כל הגשה, <b>ולפי ההגדרות כאן</b>.",
      "כל שינוי נשמר לבד ומעדכן את המחוון ואת הסקיל של כל ההגשות בקורס. עבודות שכבר נבדקו לא משתנות עד בדיקה חוזרת."]],
    csLevel: ["רמת הבדיקה", [
      `קובעת כמה מורידים על כל טעות. במחוון יש עמודת "רגיל" ועמודת "מחמיר" (רגיל + 1).`,
      `<b>"מקלה"</b> היא רמה חדשה: פחות מ"רגיל". הכלל המדויק ייקבע כשנחבר למערכת.`]],
    csIgnore: ["ממה להתעלם", [
      "<b>מסומן</b> → טעות כזו לא מורידה נקודות כשהדרך נכונה. הסטודנט עדיין מקבל הערה במקום.",
      "טעות חישוב: למשל 3·4 = 13 באמצע פתרון נכון. העתקה: הסטודנט העתיק נתון לא נכון מהשאלה ופתר נכון לפיו."]],
    csMoodle: ["הציון שמתפרסם במודל", [
      "קובע מה נכתב בגיליון הציונים של מודל. הציון לפי המחוון נשמר תמיד אצלנו ומוצג בסקירה.",
      "<b>ציון קבוע</b>: כל הגשה שהציון שלה לא 0 מקבלת אותו מספר (100, 1…), כמו היום באלגברה לינארית.",
      "<b>טבלת המרה</b> היא האפשרות הכללית: כל טווח של ציונים → ציון במודל.",
      `"נסו ציון" מראה מה יקרה לציון אחד.`]],
    csLearned: ["נלמד מהבדיקה", [
      "כשבדילמות או בבדיקה הידנית נקבע כלל שנוגע לכל הקורס, הוא נכנס לכאן <b>ובתוקף מיד</b>.",
      "אפשר לכבות, לערוך או למחוק. כל שינוי מעדכן את המחוון ואת הסקיל של כל ההגשות בקורס.",
      `<b>"הוספת הגדרה"</b> → כלל שלכם לכל הקורס.`]],
    csFree: ["במילים שלי", [
      "<b>כותבים בחופשיות</b> מה אתם מגדירים לבדיקה בקורס, כמו שהייתם מסבירים לבודק חדש. כל שורה היא הגדרה.",
      `<b>"שמור"</b> → המערכת קוראת את הטקסט, מתרגמת כל שורה לכלל בדיקה, ומראה מתחת מה הבינה, כדי שתוכלו לוודא שהבינה נכון.`,
      "הטקסט חל על <b>כל ההגשות</b> של הקורס: הוא נשלח לבדיקה של כל עבודה יחד עם המחוון וההגדרות, והמחוון והסקיל מתעדכנים מיד. שורה שמזכירה הגשה מסוימת חלה רק עליה.",
      "שורה שהמערכת לא בטוחה בה, או שאלה שלכם (עם ?), הופכת ל<b>דילמה</b> ביצירת המחוון של ההגשה הפתוחה.",
      "סתירה בין הטקסט להגדרה אחרת בעמוד ההגדרות: המערכת מסמנת אותה ושואלת מה נכון, ולא בוחרת לבד."]],
    csAsk: ["Claude, מה הבנת?", [
      `<b>"Claude, מה הבנת?"</b> שולח את הטקסט שבתיבה (שמור או לא) ל-Claude שעל המחשב הזה, והוא עונה שורה אחרי שורה מה הבין. Claude רואה רק את הטקסט והרשימה של ההגדרות הידועות: לא עבודות, לא שמות ולא קבצים, ואין לו כלים, אז הוא לא יכול לשנות שום דבר בעצמו. <b>שום דבר לא נשמר כששואלים.</b>`,
      "<b>כלל לבדיקה</b>: נשאר בטקסט והבודק קורא אותו כמו שהוא. <b>הגדרה</b>: השורה אומרת הגדרה ידועה של הקורס (למשל \"מה הסטודנטים מקבלים → רק הערות, בלי ציון\"), ו<b>\"להחיל\"</b> קובע אותה בהגדרות. <b>לא ברור</b>: Claude אומר מה לא ברור, ואתם מנסחים מחדש.",
      "הגדרות ידועות הן רק מה שיש במסך ההגדרות (רמת הבדיקה, ממה להתעלם, מה הסטודנטים מקבלים). כל דבר אחר שורה כמו כלל או \"לא ברור\". Claude אף פעם לא מציע שינוי של נקודות או מחוון: אלה שייכים למחוון.",
      "הבודק קורא את כל הטקסט החופשי בכל מקרה, גם שורות שהוחלו."]],
    "courses-edit": ["עריכת קורסים", [
      "<b>לא נמחק ולא משתנה שום דבר</b>: אפשר רק לפתוח קורס בשנה וסמסטר, או להגדיל את מספר המטלות של קורס שכבר קיים שם.",
      "<b>לקורס אותו שם בכל שנה</b>: שם בעברית (מה שרואים באתר) ושם באנגלית (שם התיקייה). קורס שכבר קיים נבחר מהרשימה והשמות שלו נעולים.",
      "המטלות <b>ממוספרות הלאה</b> מהגבוהה ביותר: קורס עם 7 מטלות (0–6) שמגדילים ל-10 מקבל את 7–9. \"כמה מטלות\" הוא הסך הכול, ומספר קטן או שווה למה שיש נדחה.",
      "התיקיות מופיעות בתיקייה המשותפת לכולם. שנה חדשה נפתחת עם שלושת הסמסטרים. רק אדמין עורך; לכל השאר הכפתור כבוי, עם הסיבה.",
      "באב-טיפוס זה משנה רק את מה שרואים כאן, ונעלם בטעינה מחדש."]],
    same: ["המסך הזה", ["באב-טיפוס הוא נשאר כמו היום. השינוי היחיד: החיבור למודל נעשה לבד דרך התוסף, בלי רשימת מוכנות."]],
  };
  const lgOpen = (k) => S.logicAll || !!S.logicOpen[k];
  const lgBtn = (k) => `<button type="button" class="lg-btn" data-logic="${k}" aria-expanded="${lgOpen(k)}">${ICON.q}מה קורה כאן</button>`;
  const lgBox = (k, loose = false) => !lgOpen(k) ? "" : `<div class="lg-box ${loose ? "loose" : ""}">
      <h4>${ICON.q}${LG[k][0]}: מה קורה כאן</h4><ul>${LG[k][1].map((t) => `<li>${t}</li>`).join("")}</ul></div>`;

  // ---------- state ----------
  const clone = (x) => JSON.parse(JSON.stringify(x));
  const S = {
    me: null, roleAs: null, loginErr: false, courseId: "la", assignmentId: "la7",
    logicAll: false, logicOpen: {},
    settings: clone(PD.settings), people: clone(PD.people), accLog: clone(PD.accessLog), newCourses: [],
    acc: { draft: { email: "", name: "", role: "editor", courses: [] }, course: { name: "", title: "", manager: "" }, rename: null, err: "" },
    rb: {}, rv: {}, works: {}, samples: {}, counts: {},
    work: null, edit: null, placing: false, selMark: null,
    year: "2026-2027", sem: "A", years: [...PD.years], cedit: false, cw: null,
    modal: null, pullRun: {}, gradeRun: {},
    csSaved: 0, csTry: 73, csEditLearn: null, csAdd: false, csFresh: null, freeBusy: false,
  };

  // ---------- מי מחובר ומה מותר לו (כמו dashboard/permissions.py ו-website/access.js; באב-טיפוס ההחלטה כאן, במערכת בשרת) ----------
  const ROLES = { admin: "אדמין", manager: "מנהל קורס", editor: "בודק תרגילים", viewer: "צופה" };
  const ROLE_TEXT = {
    editor: "עובד בקורסים שלו: משיכה, מחוון, בדיקה, סקירה והעלאה. לא נותן הרשאות.",
    manager: "כמו בודק, וגם מוסיף ומסיר בודקים בקורסים שלו.",
    admin: "הכול, בכל הקורסים: קורס חדש, מנהלי קורס, והמסך הזה כולו.",
    viewer: "רק מסתכל. תפקיד ישן: אפשר להחליף אותו בלחיצה.",
  };
  const NO_RIGHT = "אין לך הרשאה לפעולה הזו. האדמין או מנהל הקורס יכולים להוסיף אותה.";
  const person = (email) => S.people.find((p) => p.email === email);
  // "לראות כמו" (S.roleAs) מחליף רק את התפקיד שמוצג, לא את רשימת ההרשאות: כלי של האב-טיפוס
  const me = () => { const p = person(S.me); return p ? { ...p, role: S.roleAs || p.role } : null; };
  const isAdmin = () => me()?.role === "admin";
  const manages = () => ["admin", "manager"].includes(me()?.role);
  const staff = () => ["admin", "manager", "editor"].includes(me()?.role);
  const can = () => staff();  // משיכה, מחוון, בדיקה, סקירה, העלאה: כל מי שעובד. צופה: אף אחת
  const allCourses = () => [...PD.courses, ...S.newCourses];
  const myCourseIds = () => (isAdmin() ? allCourses().map((c) => c.id) : me()?.courses || []);
  const myCourses = () => PD.courses.filter((c) => myCourseIds().includes(c.id));
  // מסך → מה הוא דורש. מה שלא ברשימה פתוח לכל מי שמחובר (ההתקדמות)
  const ROUTE_NEED = { pull: can, rubric: can, grade: can, review: can, "course-settings": staff, "course-free": staff, runs: staff, connections: staff, access: manages };
  const routeOk = (r) => (ROUTE_NEED[r] ? ROUTE_NEED[r]() : true);
  // כפתור של פעולה: כבוי למי שאין לו הרשאה, עם הסיבה
  const offAttr = () => (can() ? "" : `disabled title="${NO_RIGHT}"`);

  // מה שמשתנה במטלה (הגישו, נמשכו, נבדקו...) נשמר ב-S.counts, כדי שיחזור אחרי טעינה מחדש של הדף
  const asg = (id) => {
    const A = PD.assignments.find((a) => a.id === id);
    if (A && S.counts[id]) Object.assign(A, S.counts[id]);
    return A;
  };
  const setCounts = (A, patch) => { Object.assign(A, patch); S.counts[A.id] = { ...(S.counts[A.id] || {}), ...patch }; };
  const cur = () => asg(S.assignmentId);
  const course = (id = S.courseId) => PD.courses.find((c) => c.id === id);
  // שנים וסמסטרים: הקורסים הקיימים של האב-טיפוס הם של BASE_PERIOD. מטלה בלי period שייכת אליו
  const BASE_PERIOD = "2026-2027/A", SEMS = { A: "א׳", B: "ב׳", C: "קיץ" };
  const periodKey = (y = S.year, m = S.sem) => `${y}/${m}`;
  const periodName = (key) => { const [y, m] = key.split("/"); return `${y} · סמסטר ${SEMS[m]}`; };
  const nextYear = () => { const y = Number(S.years[S.years.length - 1].slice(0, 4)) + 1; return `${y}-${y + 1}`; };
  // מטלות ריקות לכל מספר שבתקופה ועוד אין לו מטלה (קורס חדש, או קורס שהגדילו)
  function ensureAsgs(c) {
    Object.entries(c.periods || {}).forEach(([key, p]) => {
      for (let n = p.start; n < p.start + p.count; n++) {
        if (PD.assignments.some((a) => a.courseId === c.id && (a.period || BASE_PERIOD) === key && a.n === n)) continue;
        PD.assignments.push({ id: `${c.id}_${key.replace("/", "_")}_${n}`, courseId: c.id, period: key, n, title: `הגשה ${n}`, submitted: 0, pulled: 0, rubric: "none", graded: 0, reviewed: 0, uploaded: 0, closed: false, due: "", moodleId: "" });
      }
    });
  }
  const courseAsgs = (cid = S.courseId) => {
    const c = course(cid); if (c) ensureAsgs(c);
    return PD.assignments.filter((a) => a.courseId === cid && (a.period || BASE_PERIOD) === periodKey()).sort((a, b) => a.n - b.n).map((a) => asg(a.id));
  };
  const periodCourses = () => myCourses().filter((c) => c.periods?.[periodKey()]);
  const settings = (cid = S.courseId) => S.settings[cid];
  // "המערכת מבינה" את המלל החופשי: באב-טיפוס כל שורה הופכת לכלל, ושורה עם ? או "לא בטוח" לדילמה
  function understand(text) {
    return String(text || "").split("\n").map((l) => l.replace(/^\s*([-•*]|\d+[.)])\s*/, "").trim()).filter(Boolean).map((l) => {
      const m = l.match(/בהגש(?:ה|ות)\s+([0-9][0-9 ,ו-]*)/);
      return { text: l, kind: /\?\s*$|לא בטוח/.test(l) ? "question" : "rule", scope: m ? (/^\d+$/.test(m[1].trim()) ? `רק הגשה ${m[1].trim()}` : `רק הגשות ${m[1].trim().replace(/ ו-?/g, " ו-")}`) : "כל ההגשות" };
    });
  }
  // "Claude, מה הבנת?": כל שורה היא כלל לבדיקה, הגדרה (שורה שמתאימה להגדרה ידועה, וחלה על כל ההגשות) או לא ברור.
  // באב-טיפוס זה לפי מילות מפתח; במערכת האמיתית זה ה-Claude של המחשב הזה, בלי כלים ובלי לראות עבודות.
  const KNOWN = {
    mode_none: { label: "מה הסטודנטים מקבלים", value: "רק הערות, בלי ציון", path: ["moodle", "mode"], to: "none" },
    level_strict: { label: "רמת הבדיקה", value: "מחמירה", path: ["level"], to: "strict" },
    level_lenient: { label: "רמת הבדיקה", value: "מקלה", path: ["level"], to: "lenient" },
    calc: { label: "להתעלם מטעויות חישוב", value: "כן", path: ["ignoreCalc"], to: true },
  };
  function settingOf(l) {
    if (/בלי ציון|רק הערות|בלי נקודות/.test(l)) return "mode_none";
    if (/מחמיר/.test(l)) return "level_strict";
    if (/מקל(?:ה|ים)?\b|סלחנ/.test(l)) return "level_lenient";
    if (/מחשבון|טעויות? חישוב/.test(l)) return "calc";
    return null;
  }
  function claudeReads(text) {
    return understand(text).map((r) => {
      if (r.kind === "question") return { text: r.text, kind: "unclear", why: /הדף|הגיש/.test(r.text) ? "לא ברור אם הכוונה לכל המטלות או רק להגשה הנוכחית, ומה לעשות: לבדוק, לא לבדוק או להחזיר לסטודנט" : "לא ברור מה בדיוק צריך להשתנות בבדיקה, ובאיזו הגשה" };
      const k = r.scope === "כל ההגשות" ? settingOf(r.text) : null;
      return k ? { text: r.text, kind: "setting", key: k, ...KNOWN[k] } : { text: r.text, kind: "rule" };
    });
  }
  const KIND_TAG = { rule: "כלל לבדיקה", setting: "הגדרה", unclear: "לא ברור" };
  Object.values(S.settings).forEach((s) => { s.free ||= { at: null, text: "" }; s.free.rules ||= understand(s.free.text); });
  const rubricOf = (A) => PD.rubrics[A.id] || PD.rubrics.la6;
  const pagesOf = (A) => PD.pages[A.id] || PD.pages.la6;
  const currentOf = (cid) => { const l = courseAsgs(cid); return l.find((a) => !a.closed) || l.find((a) => a.uploaded < a.graded || !a.graded) || l[l.length - 1]; };

  // שורה בכתב יד שמערבבת עברית ונוסחה: כל נוסחה בשורה עברית, וכל מילה עברית בשורה של נוסחה, מבודדת בכיוון שלה,
  // כדי שהמספרים לא יתהפכו (כמו בכתב יד אמיתי: עברית מימין לשמאל, נוסחה משמאל לימין)
  const HEB = /[\u0590-\u05FF]/;
  const isRtl = (t) => HEB.test(t.trimStart()[0] || "");
  function hwText(t) {
    if (!isRtl(t)) return esc(t.replace(/[\u0590-\u05FF][\u0590-\u05FF״׳\s-]*/g, (m) => { const k = m.trimEnd(); return `\u2067${k}\u2069${m.slice(k.length)}`; }));
    return esc(t.replace(/[^\u0590-\u05FF]+/g, (m) => {
      const i = m.search(/[0-9A-Za-zα-ωℝ{(\[−+∑∈∉]/);
      if (i < 0) return m;
      const rest = m.slice(i), k = rest.trimEnd();
      return `${m.slice(0, i)}\u2066${k}\u2069${rest.slice(k.length)}`;
    }));
  }

  // ---------- עבודות לדוגמה (נוצרות מאותו זרע, כך שכל פתיחה נראית אותו דבר) ----------
  const rng = (seed) => { let s = seed % 2147483647 || 1; return () => (s = (s * 16807) % 2147483647) / 2147483647; };
  const hash = (str) => [...str].reduce((a, c) => (a * 31 + c.charCodeAt(0)) % 2147483647, 7) || 1;
  const gcd = (a, b) => (b ? gcd(b, a % b) : a);
  const UNSURE = [
    ["4", "ההוכחה כתובה בקיצור, ולא ברור אם הוכחה סגירות לכפל בסקלר."],
    ["2", "חלק מהשורה האחרונה נחתך בסריקה."],
    ["3א", "לא ברור אם הסטודנט מחק את השורה השנייה או התכוון אליה."],
  ];
  function makeWorks(A, ids, seedTag = "", rate = 0.34) {
    const R = rubricOf(A), P = pagesOf(A), r = rng(hash(A.id + seedTag));
    const linesOf = (q) => P.flatMap((p, pi) => p.lines.map((l, li) => ({ pi, li, q: l[0] }))).filter((x) => x.q === q);
    const n = ids.length;
    let k = 37; while (n && gcd(k, n) !== 1) k++;
    return ids.map((id, idx) => {
      const marks = [];
      R.forEach((q) => {
        const lines = linesOf(q.q);
        let tries = r() < rate ? (r() < 0.25 ? 2 : 1) : 0;
        while (tries-- > 0 && lines.length) {
          const d = q.ded[Math.floor(r() * q.ded.length)];
          if (marks.some((m) => m.text === d[0])) continue;
          const L = lines[Math.floor(r() * lines.length)], a = r() * 0.35;
          marks.push({ id: `${id}-${marks.length}`, q: q.q, text: d[0], pts: d[1], page: L.pi, line: L.li, a, b: Math.min(1, a + 0.4 + r() * 0.5) });
        }
      });
      if (r() < 0.18) {
        const q = R[Math.floor(r() * R.length)], lines = linesOf(q.q);
        if (lines.length) { const L = lines[lines.length - 1]; marks.push({ id: `${id}-${marks.length}`, q: q.q, text: "כדאי לכתוב את הנימוק במשפט, לא רק בחץ.", pts: 0, page: L.pi, line: L.li, a: 0, b: 1 }); }
      }
      marks.sort((x, y) => x.page - y.page || x.line - y.line);
      const u = r() < 0.08 ? UNSURE[Math.floor(r() * UNSURE.length)] : null;
      return { id, marks, unsure: u, seen: ((idx * k) % (n || 1)) < (A.reviewed || 0), edited: false, uploaded: idx < (A.uploaded || 0), fb: "" };
    }).map((w, i, all) => { if (w.seen && all.filter((x) => x.seen).indexOf(w) % 4 === 1) w.edited = true; return w; });
  }
  const works = (A) => (S.works[A.id] ||= makeWorks(A, Array.from({ length: A.graded }, (_, i) => pad(i + 1))));
  const SAMPLE_IDS = ["0012", "0047", "0063", "0081", "0094"];
  const samples = (A) => (S.samples[A.id] ||= makeWorks({ ...A, reviewed: 0, uploaded: 0 }, SAMPLE_IDS, "s", 0.55));

  const qPts = (A, w) => rubricOf(A).map((q) => Math.max(0, q.pts - w.marks.filter((m) => !m.gone && m.q === q.q).reduce((a, m) => a + m.pts, 0)));
  const gradeOf = (A, w) => qPts(A, w).reduce((a, b) => a + b, 0);
  const mean = (arr) => (arr.length ? Math.round((10 * arr.reduce((a, b) => a + b, 0)) / arr.length) / 10 : null);
  const median = (arr) => { if (!arr.length) return null; const s = [...arr].sort((a, b) => a - b), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
  function moodleGrade(cid, g) {
    const m = settings(cid).moodle;
    if (m.mode === "none") return "—"; // רק הערות: שום ציון לא עולה למודל
    if (m.mode === "fixed") return g > 0 ? Number(m.fixed) : 0;
    if (m.mode === "share") return g > 0 ? 100 : 0;
    if (m.mode === "table") { const row = m.table.find(([lo, hi]) => g >= Number(lo) && g <= Number(hi)); return row ? Number(row[2]) : g; }
    return g;
  }
  const moodleRuleText = (cid) => {
    const m = settings(cid).moodle;
    return { grade: "הציון של הבדיקה", fixed: `${m.fixed} לכל הגשה שהציון שלה לא 0`, share: "לפי החלק שהוגש", table: "לפי טבלת ההמרה", none: "רק הערות, בלי ציון" }[m.mode];
  };
  const noGrade = (cid) => settings(cid).moodle.mode === "none";

  // ---------- יצירת המחוון: המצב של כל מטלה ----------
  // start = חומרים ובנייה; publishing = בונים את סקיל הבדיקה מהמחוון שאושר
  const PHASES = ["start", "building", "dilemmas", "samples", "approve", "publishing", "approved"];
  function rb(A) {
    if (S.rb[A.id]) return S.rb[A.id];
    const approved = A.rubric === "approved";
    const old = approved ? [
      { text: "תשובה סופית נכונה בלי נימוק בשאלת \"הוכיחו\": לכל היותר חצי מהניקוד.", src: "dilemma" },
      { text: "בשאלה 2 מקבלים גם הוכחה דרך מימד, בלי הכלה בשני הכיוונים.", src: "manual" },
      { text: "\"ת״מ\" במקום \"תת-מרחב\": בסדר.", src: "sample" },
    ] : [];
    const m = PD.materials[A.id] || { solution: "Official solution.pdf", key: "" };
    return (S.rb[A.id] = {
      phase: approved ? "approved" : "start", via: null, n: 30, file: "", buildStep: 0,
      mat: { solution: m.solution, key: m.key, pointsOk: approved },
      dilemmas: (PD.dilemmas[A.id] || []).map((d) => ({ ...d, pick: null, other: "", answer: approved ? d.options[0] : null })),
      decisions: [...PD.baseDecisions(A.courseId), ...old].map((d, i) => ({ id: `b${i}`, ...d })),
      seen: approved ? [...SAMPLE_IDS] : [], skipped: {}, calibrated: false, guesses: 2,
      ver: approved ? 7 : 0, syncing: false, addDec: false, addDil: false, editDec: null, pubStep: 0,
      approvedAt: approved ? "15/12 18:20" : null, approvedBy: approved ? "יואב שגיא" : null, changes: approved ? 4 : 0,
    });
  }
  const phaseIdx = (R) => PHASES.indexOf(R.phase);
  // שם סקיל הבדיקה של ההגשה, כמו tools/assignment_skill.py: grade-<קורס>-<מספר>
  const skillName = (A) => `grade-${course(A.courseId).short}-${A.n}`;
  function rbUpdate(A, msg) {
    const R = rb(A);
    R.syncing = true; render();
    setTimeout(() => { R.syncing = false; R.ver++; render(); if (msg) toast(msg); }, 650);
  }
  const syncPill = (R) => R.syncing
    ? `<span class="sync-pill busy">${ICON.spin}מעדכן את המחוון ואת הסקיל…</span>`
    : `<span class="sync-pill">${ICON.check}${R.phase === "approved" ? "מאושר" : "טיוטה"}${R.ver ? ` · גרסה 1.${R.ver}` : ""}</span>`;

  // ---------- תצוגה: עזרים משותפים ----------
  function toast(msg, icon = ICON.check) {
    const el = document.createElement("div");
    el.className = "toast";
    el.innerHTML = `${icon}<span>${msg}</span>`;
    $("#toasts").append(el);
    setTimeout(() => el.remove(), 3600);
  }
  const initials = (name) => name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join("");
  const stageDone = (A) => ({
    pull: A.pulled > 0 && A.pulled >= A.submitted && A.closed,
    rubric: rb(A).phase === "approved",
    grade: A.graded > 0 && A.graded >= A.pulled,
    review: A.graded > 0 && A.uploaded >= A.graded,
  });
  const STAGES = [
    ["pull", "משיכת הגשות", "pull"],
    ["rubric", "יצירת מחוון", "rubric"],
    ["grade", "בדיקה וציון", "grade"],
    ["review", "סקירה והעלאה למודל", "review"],
  ];
  function heroHTML(no, title, desc, kind, side, lgKey) {
    return `<section class="stage-hero" data-state="${kind}">
        <span class="stage-mark lg ${kind === "done" ? "done" : ""}">${kind === "done" ? ICON.check : no}</span>
        <div class="sh-text"><p class="sh-kicker">שלב ${no} מתוך 4 &nbsp;${lgBtn(lgKey)}</p><h1>${title}</h1><p>${desc}</p></div>
        <div class="sh-side">${side}</div>
      </section>${lgBox(lgKey, true)}`;
  }
  const submittedBox = (A) => `<div class="subm">
      <span class="tag ${A.closed ? "" : "ok"}">${A.closed ? `${ICON.clock}ההגשה נסגרה` : `${ICON.check}מתעדכן לבד`}</span>
      <b class="num">${A.submitted}<small> מתוך ${course(A.courseId).students} הגישו</small></b>
      <span class="subm-bar"><i style="width:${(100 * A.submitted) / course(A.courseId).students}%"></i></span>
      <small class="muted">מועד הגשה: ${esc(A.due || "—")}</small>
    </div>`;
  const panel = (title, body, { lg, meta = "", end = "", cls = "" } = {}) => `<section class="panel ${cls}">
      <div class="panel-head"><h3>${title}</h3>${meta ? `<span class="meta">${meta}</span>` : ""}<span class="end" style="display:flex;gap:8px;align-items:center">${end}${lg ? lgBtn(lg) : ""}</span></div>
      ${lg ? lgBox(lg) : ""}${body}</section>`;

  // ---------- כניסה (כמו website/auth.js: כפתור Google, ונכנס רק מי שברשימת ההרשאות) ----------
  const G_LOGO = '<svg viewBox="0 0 48 48" aria-hidden="true"><path fill="#EA4335" d="M24 9.5c3.5 0 6.6 1.2 9.1 3.6l6.8-6.8C35.8 2.4 30.3 0 24 0 14.6 0 6.6 5.4 2.7 13.3l7.9 6.1C12.5 13.7 17.8 9.5 24 9.5z"/><path fill="#4285F4" d="M46.5 24.5c0-1.6-.1-3.1-.4-4.5H24v9h12.7c-.6 3-2.3 5.5-4.8 7.2l7.7 6c4.5-4.2 6.9-10.3 6.9-17.7z"/><path fill="#FBBC05" d="M10.6 28.6c-.5-1.4-.8-3-.8-4.6s.3-3.2.8-4.6l-7.9-6.1C1 16.6 0 20.2 0 24s1 7.4 2.7 10.7l7.9-6.1z"/><path fill="#34A853" d="M24 48c6.5 0 11.9-2.1 15.9-5.8l-7.7-6c-2.2 1.5-5 2.3-8.2 2.3-6.2 0-11.5-4.2-13.4-9.9l-7.9 6.1C6.6 42.6 14.6 48 24 48z"/></svg>';
  // "כניסה לדוגמה": בשם מי נכנסים. הכפתור של Google נכנס בשם הראשון. "outsider" = מישהו שלא ברשימה
  const SAMPLE_LOGINS = ["dana.levi@example.com", "shira@example.com", "michal.barak@example.com", "outsider"];
  function loginHTML() {
    return `<div class="login-card" role="dialog" aria-labelledby="login-title">
        <div class="brand"><span class="brand-mark" aria-hidden="true"><svg viewBox="0 0 32 32"><path d="M8 17l5 5 11-13" /></svg></span>
          <span class="brand-text"><strong>בודק חכם</strong><small>בדיקה אוטומטית של תרגילי בית</small></span></div>
        <h1 id="login-title">כניסה</h1>
        <p>כדי להמשיך מתחברים עם חשבון Google שנוסף לרשימת ההרשאות.</p>
        <button type="button" class="gbtn" data-act="login" data-email="${SAMPLE_LOGINS[0]}"><span class="g">${G_LOGO}</span>כניסה באמצעות Google</button>
        ${S.loginErr ? `<p class="auth-note bad" role="alert">אין לך הרשאה למערכת. אפשר לפנות למנהל.</p>` : ""}
        <p class="auth-small">הסיסמה מוקלדת רק בדף של Google. המערכת מקבלת ממנו רק שם וכתובת מייל, ונכנס רק מי שנוסף לרשימת ההרשאות.</p>
        <div class="proto-aid login-aid"><span class="aid-tag">אב-טיפוס</span><span>כל לחיצה נכנסת. כניסה לדוגמה:</span>
          <div class="chips">${SAMPLE_LOGINS.map((e) => { const p = person(e); return `<button type="button" class="chip" data-act="login" data-email="${e}">${p ? `${esc(p.name)} <small>${ROLES[p.role]}</small>` : "מישהו שלא ברשימה"}</button>`; }).join("")}</div></div>
        <p class="login-note">${lgBtn("login")}</p>
        ${lgBox("login", true)}
      </div>`;
  }
  const hello = () => me()?.hi || "שלום";

  // ---------- הקורסים שלי ----------
  function coursesView() {
    const m = me(), cs = periodCourses(), fresh = isAdmin() ? S.newCourses : [], editing = isAdmin() && S.cedit;
    if (!isAdmin()) S.cedit = false;
    return `<div class="page-head"><div><p class="hello">${hello()}, ${esc(m.name)}</p><h1>הקורסים שלי</h1><p>${isAdmin() ? "אדמין רואה את כל הקורסים." : cs.length === 1 ? "זה הקורס שלך." : "אלה הקורסים שלך."} בוחרים קורס, ומשם הגשה.</p></div>
        <span style="margin-inline-start:auto;display:flex;flex-direction:column;align-items:flex-end;gap:6px"><span style="display:flex;gap:8px;align-items:center">
          <button type="button" class="btn secondary" data-act="cedit-toggle" ${isAdmin() ? "" : 'disabled title="רק אדמין פותח קורסים ומטלות."'}>${ICON.pen}${editing ? "סיום עריכה" : "עריכת קורסים"}</button>${lgBtn("courses")}</span>
          ${isAdmin() ? "" : `<small class="muted">רק אדמין פותח קורסים ומטלות.</small>`}</span></div>${lgBox("courses", true)}
      <div class="period-pick" style="display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:0 0 16px"><label>שנה <select id="period-year">${S.years.map((y) => `<option ${y === S.year ? "selected" : ""}>${y}</option>`).join("")}</select></label>
        <label>סמסטר <select id="period-sem">${Object.entries(SEMS).map(([k, v]) => `<option value="${k}" ${k === S.sem ? "selected" : ""}>${v}</option>`).join("")}</select></label></div>
      ${!myCourses().length ? `<section class="panel"><div class="empty"><strong>עוד אין לך קורס</strong>האדמין או מנהל הקורס מוסיפים אותך לקורס במסך "הרשאות".</div></section>`
        : cs.length || editing ? "" : `<section class="panel"><div class="empty"><strong>אין קורסים בתקופה הזאת</strong>${isAdmin() ? "אפשר להוסיף ב״עריכת קורסים״." : ""}</div></section>`}
      <div class="course-cards">${editing ? `<button type="button" class="ccard fresh" data-act="cw-open" data-cid="" style="cursor:pointer;justify-content:center;align-items:center;font:700 18px var(--font-display)">${ICON.plus}הוספת קורס</button>` : ""}${cs.map((c) => {
        const list = courseAsgs(c.id), A = currentOf(c.id), done = list.filter((a) => stageDone(a).review).length;
        const now = !A.pulled ? `הגישו <b>${A.submitted}</b> מתוך ${c.students}, עוד לא נמשכו`
          : rb(A).phase !== "approved" ? `הגישו <b>${A.submitted}</b> מתוך ${c.students} · מחכה למחוון`
          : A.graded < A.pulled ? `נבדקו <b>${A.graded}</b> מתוך ${A.pulled}`
          : `עברת על <b>${A.reviewed}</b> מתוך ${A.graded} · מחכה להעלאה`;
        if (editing) return `<div class="ccard">
            <div><h2>${esc(c.name)}</h2><span class="meta">${c.students} סטודנטים · ${list.length} הגשות</span></div>
            <div class="now">${ICON.clock}<span>${list.length} הגשות בתקופה הזאת</span></div>
            <footer><button type="button" class="btn secondary small" data-act="cw-open" data-cid="${c.id}">${ICON.pen}עריכה</button><a class="link" href="#course" data-course="${c.id}">לקורס ←</a></footer></div>`;
        return `<a class="ccard" href="#course" data-course="${c.id}">
            <div><h2>${esc(c.name)}</h2><span class="meta">${c.students} סטודנטים · ${list.length} הגשות</span></div>
            <div class="now">${ICON.clock}<span>עכשיו ב${esc(A.title.split(" - ")[0])}: ${now}</span></div>
            <div class="bar" title="${done} מתוך ${list.length} הגשות הועלו למודל"><i style="width:${(100 * done) / list.length}%"></i></div>
            <footer><span>${done} מתוך ${list.length} הגשות הסתיימו</span><span class="link">לקורס ←</span></footer>
          </a>`;
      }).join("")}${fresh.map((c) => `<div class="ccard fresh">
            <div><h2>${esc(c.name)}</h2><span class="meta">קורס חדש · ${esc(c.folder)}</span></div>
            <div class="now">${ICON.clock}<span>עוד אין הגשות. ההגשה הראשונה נוצרת במשיכה הראשונה.</span></div>
          </div>`).join("")}</div>`;
  }

  // ---------- ההגשות של קורס ----------
  function courseView() {
    const c = course(), list = courseAsgs();
    const rbTag = (A) => { const p = rb(A).phase; return p === "approved" ? `<span class="tag ok">מאושר</span>` : p === "start" ? `<span class="tag">אין</span>` : `<span class="tag warn">בבנייה</span>`; };
    return `<div class="page-head"><div><h1>${esc(c.name)}</h1><p>${c.students} סטודנטים. הגדרות הקורס חלות על כל ההגשות שבטבלה.</p></div>
        ${staff() ? `<a class="btn secondary" href="#course-settings" style="margin-inline-start:auto">${ICON.sliders}הגדרות הקורס</a>`
          : `<button class="btn secondary" style="margin-inline-start:auto" disabled title="${NO_RIGHT}">${ICON.sliders}הגדרות הקורס</button>`}</div>
      ${panel("ההגשות", `<div class="table-wrap"><table><thead><tr><th>הגשה</th><th>הגישו</th><th>מחוון</th><th>נבדקו</th><th>עברת עליהן</th><th>הועלו למודל</th><th></th></tr></thead><tbody>
        ${list.map((A) => `<tr class="clickable" data-asg="${A.id}">
          <td><b>${esc(A.title)}</b>${A.closed ? "" : ` <span class="tag ok">פתוחה</span>`}</td>
          <td class="num">${A.submitted} / ${c.students}</td><td>${rbTag(A)}</td>
          <td class="num">${A.graded}</td><td class="num">${A.reviewed}</td>
          <td class="num">${A.uploaded ? `${A.uploaded} ${A.uploaded >= A.graded ? "✓" : ""}` : "—"}</td>
          <td><span class="muted">${ICON.chev}</span></td></tr>`).join("")}
        </tbody></table></div>`, { lg: "course", meta: `${list.length} הגשות` })}`;
  }

  // ---------- לוח הבקרה של הגשה ----------
  function homeView() {
    const A = cur(), c = course(), R = rb(A), done = stageDone(A), W = A.graded ? works(A) : [];
    const g = W.map((w) => gradeOf(A, w));
    const seen = W.filter((w) => w.seen).length, unsure = W.filter((w) => w.unsure && !w.seen).length;
    const dots = (n, on, cap = 300) => Array.from({ length: Math.min(n, cap) }, (_, i) => `<i class="d ${i < on ? "on" : "off"}"></i>`).join("");
    const rbSteps = [["חומרים ובנייה", phaseIdx(R) >= 2], ["דילמות", phaseIdx(R) >= 3], ["5 עבודות לדוגמה", phaseIdx(R) >= 4], ["אישור", R.phase === "approved"]];
    const nowStep = rbSteps.findIndex(([, d]) => !d);
    const st = (k, kind, text) => ({ kind, text });
    const S4 = {
      pull: st("pull", done.pull ? "done" : "todo", A.closed ? (done.pull ? "כל ההגשות נמשכו" : "יש הגשות למשוך") : `פתוחה עד ${A.due}`),
      rubric: st("rubric", done.rubric ? "done" : "todo", done.rubric ? `אושר ${R.approvedAt}` : R.phase === "start" ? "עוד אין מחוון" : "בבנייה"),
      grade: st("grade", done.grade ? "done" : "todo", done.grade ? "הכל נבדק" : A.pulled ? `${A.pulled - A.graded} מחכות לבדיקה` : "מחכה להגשות"),
      review: st("review", done.review ? "done" : "todo", done.review ? "הכל עלה למודל" : A.graded ? `${A.graded - seen} שעוד לא עברת עליהן` : "מחכה לבדיקה"),
    };
    const body = {
      pull: `<div class="stage-count num">${A.pulled}<small>הגשות נמשכו</small></div>
        <div class="dots" title="כל ריבוע הוא סטודנט: מלא = הגיש">${dots(c.students, A.pulled)}</div>`,
      rubric: `<div class="stage-count num">${R.phase === "approved" ? "✓" : nowStep + 1}<small>${R.phase === "approved" ? `גרסה 1.${R.ver}` : "מתוך 4 שלבים"}</small></div>
        <ul class="mini-steps">${rbSteps.map(([t, d], i) => `<li class="${d ? "done" : i === nowStep ? "now" : ""}"><i>${d ? ICON.check : ""}</i>${t}${i === 1 || i === 2 ? ` <span class="opt-tag">רשות</span>` : ""}</li>`).join("")}</ul>`,
      grade: `<div class="stage-count num">${A.graded}<small>מתוך ${A.pulled} נבדקו</small></div>
        <div class="dots">${dots(A.pulled, A.graded)}</div>`,
      review: A.graded ? `<div class="stage-count num">${seen}<small>מתוך ${A.graded} עברת עליהן</small></div>
        <div class="dots">${dots(A.graded, seen)}</div>${unsure ? `<p class="stage-warn">${ICON.flag}${unsure} שהמערכת התלבטה בהן</p>` : ""}`
        : `<div class="stage-count num">—<small>עוד אין עבודות בדוקות</small></div>`,
    };
    // צופה רואה את ההתקדמות בלבד: הכפתורים כבויים, עם הסיבה
    const go = (cls, href, icon, text) => (can() ? `<a class="btn ${cls}" href="#${href}">${icon}${text}</a>` : `<button class="btn ${cls}" ${offAttr()}>${icon}${text}</button>`);
    const btn = {
      pull: `<button class="btn ${A.pulled < A.submitted ? "primary" : "secondary"}" data-act="pull" ${offAttr()}>${ICON.pull}משוך הגשות</button>`,
      rubric: go(done.rubric ? "secondary" : "primary", "rubric", ICON.rubric, done.rubric ? "צפייה במחוון" : R.phase === "start" ? "יצירת מחוון" : "המשך יצירת המחוון"),
      grade: go(A.graded < A.pulled && done.rubric ? "primary" : "secondary", "grade", ICON.grade, "בדוק עבודות"),
      review: go(A.graded && !done.review ? "primary" : "secondary", "review", ICON.eye, "סקירה והעלאה"),
    };
    // הצעד הבא, כדי שתמיד יהיה ברור מה עכשיו
    const next = !A.pulled ? ["pull", "משיכת הגשות"] : !done.rubric ? ["rubric", R.phase === "start" ? "יצירת מחוון" : "סיום המחוון"]
      : A.graded < A.pulled ? ["grade", "בדיקת העבודות"] : !done.review ? ["review", "סקירה והעלאה למודל"] : null;
    return `<div class="page-head"><div><h1>${esc(A.title)}</h1>
        <p>${esc(c.name)}. מועד הגשה ${esc(A.due || "—")}. ${rubricOf(A).length} סעיפים, 100 נקודות.</p></div>
        <span class="head-end">${next ? (can() ? `<a class="next-pill" href="#${next[0]}">הצעד הבא: <b>${next[1]}</b> ←</a>` : `<span class="next-pill">הצעד הבא: <b>${next[1]}</b></span>`)
          : `<span class="next-pill done">${ICON.check}ההגשה הסתיימה</span>`}${lgBtn("pipeline")}</span></div>${lgBox("pipeline", true)}
      ${can() ? "" : `<div class="banner" style="margin-bottom:16px">${ICON.eye}<div><b>צפייה בלבד.</b> לצופה יש רק את ההתקדמות, בלי להפעיל שלבים. האדמין או מנהל הקורס יכולים לשנות את התפקיד.</div></div>`}
      <section class="pipeline four" aria-label="מסלול הבדיקה">${STAGES.map(([k, name, href], i) => `
        <article class="stage" data-state="${S4[k].kind}">
          ${i ? `<span class="stage-arrow" aria-hidden="true">${ICON.chev}</span>` : ""}
          <header class="stage-top"><span class="stage-mark ${done[k] ? "done" : ""}">${done[k] ? ICON.check : i + 1}</span>
            <div><h2>${name}</h2><p class="stage-status ${S4[k].kind}">${esc(S4[k].text)}</p></div></header>
          ${body[k]}
          <footer class="stage-foot">${btn[k]}${can() ? `<a class="link" href="#${href}">פרטים</a>` : ""}</footer>
        </article>`).join("")}
      </section>
      ${A.graded && can() ? `<a class="stats-mini" href="#review" style="margin-top:18px">
        <span class="sm-icon" aria-hidden="true">${ICON.chart}</span>
        <span class="sm-item"><b class="num">${A.graded}<i>/${A.pulled}</i></b><small>נבדקו</small></span>
        <span class="sm-item"><b class="num">${mean(g) ?? "—"}</b><small>ממוצע</small></span>
        <span class="sm-item"><b class="num">${median(g) ?? "—"}</b><small>חציון</small></span>
        <span class="sm-item"><b class="num">${seen}<i>/${A.graded}</i></b><small>עברת עליהן</small></span>
        <span class="sm-more">לסקירה<span aria-hidden="true">${ICON.chev}</span></span></a>` : ""}`;
  }

  // ---------- שלב 1: משיכה ----------
  function pullView() {
    const A = cur(), run = S.pullRun[A.id], done = stageDone(A).pull;
    const steps = ["מתחבר למודל דרך התוסף (לבד)", "מוריד את ההגשות החדשות", "בודק שכל הקבצים שלמים", "ממספר ושומר בתיקיית הקורס"];
    const side = `${submittedBox(A)}
      <button class="btn ${A.pulled < A.submitted ? "primary" : "secondary"} lg" data-act="pull" ${run ? "disabled" : ""}>${run ? ICON.spin : ICON.pull}${run ? "מושך…" : "משוך הגשות"}</button>`;
    const rows = Array.from({ length: Math.min(10, A.pulled) }, (_, i) => A.pulled - i);
    return `${heroHTML(1, "משיכת הגשות", "המערכת נכנסת למודל לבד, דרך התוסף בכרום שלך, ומושכת את ההגשות לתיקיית הקורס, ממוספרות ובלי שמות. בכל משיכה רק מה שחדש או השתנה.", done ? "done" : "todo", side, "pull")}
      <ol class="run-steps" aria-label="שלבי המשיכה">${steps.map((t, i) => {
        const s = run ? (i < run.step ? "done" : i === run.step ? "running" : "pending") : A.pulled ? "done" : "pending";
        return `<li class="${s}"><span class="rs-icon">${s === "done" ? ICON.check : s === "running" ? ICON.spin : `<span>${i + 1}</span>`}</span>
          <span class="rs-text"><b>${t}</b><small>${s === "done" ? (i === 0 ? "מחובר, בלי שום פעולה שלך" : "הושלם") : s === "running" ? "רץ עכשיו…" : "ממתין"}</small></span></li>`;
      }).join("")}</ol>
      <div style="margin-top:24px">${panel("ההגשות האחרונות שנמשכו", rows.length ? `<div class="table-wrap"><table><thead><tr><th>עבודה</th><th>נמשכה</th><th>קבצים</th><th>עמודים</th><th>מצב</th></tr></thead><tbody>
        ${rows.map((n, i) => `<tr><td><b>${pad(n)}</b></td><td>${i < 3 && !A.closed ? `היום, 14:2${2 - i}` : "לפני יומיים"}</td><td class="num">${1 + (n % 3 === 0)}</td><td class="num">${3 + (n % 4)}</td><td><span class="status pulled">נמשכה</span></td></tr>`).join("")}
        </tbody></table></div>` : `<div class="empty"><strong>עוד לא נמשכו הגשות</strong>לחיצה על "משוך הגשות" מביאה את כל מה שהוגש עד עכשיו.</div>`, { meta: `${A.pulled} בתיקייה` })}</div>
      ${A.pulled && !run ? nextStep("rubric", stageDone(A).rubric ? "המחוון כבר אושר: לבדיקת העבודות" : "הצעד הבא: יצירת מחוון", stageDone(A).rubric ? "#grade" : "#rubric") : ""}`;
  }
  // קישור לצעד הבא בתחתית כל שלב, כדי שתמיד יהיה ברור לאן ממשיכים
  const nextStep = (_k, text, href) => `<div class="next-step"><a class="btn primary" href="${href}">${esc(text)} ←</a></div>`;

  // ---------- שלב 2: יצירת מחוון ----------
  // הסדר כמו בסקילים של המערכת (rubric-builder, rubric-to-grader-factory): חומרים וניקוד → בנייה → דילמות → עבודות לדוגמה → אישור ובניית הסקיל
  function rubricView() {
    if (S.work && S.work.from === "sample") return workView();
    const A = cur(), R = rb(A), c = course(), pi = phaseIdx(R);
    const side = `${submittedBox(A)}${R.phase === "approved" ? `<span class="tag ok">${ICON.check}מאושר · גרסה 1.${R.ver}</span>` : ""}`;
    const open = R.dilemmas.filter((d) => !d.answer).length;
    const ready = R.mat.solution && R.mat.pointsOk;
    const stepsDef = [
      ["start", "חומרים ובנייה", pi >= 2 ? (R.via === "upload" ? `מהקובץ ${R.file}` : `נבנה מ-${R.n} עבודות`) : R.phase === "building" ? "בונה עכשיו…" : ready ? "מוכן לבנייה" : "בודקים את החומרים", false],
      ["dilemmas", "דילמות", pi > 2 ? (R.skipped.dilemmas ? "דילגת" : R.dilemmas.length ? `${R.dilemmas.length - open} מתוך ${R.dilemmas.length} הוכרעו` : "לא היו דילמות") : pi === 2 ? `${open} מחכות לך` : "אחרי הבנייה", true],
      ["samples", "5 עבודות לדוגמה", pi > 3 ? (R.skipped.samples ? "דילגת" : `עברת על ${R.seen.length} מתוך 5`) : pi === 3 ? `עברת על ${R.seen.length} מתוך 5` : "אחרי הדילמות", true],
      ["approve", "אישור", R.phase === "approved" ? `אושר ${R.approvedAt}` : R.phase === "publishing" ? "בונה את סקיל הבדיקה…" : pi === 4 ? "מחכה לאישור שלך" : "בסוף", false],
    ];
    const stepIdx = { start: 0, building: 0, dilemmas: 1, samples: 2, approve: 3, publishing: 3, approved: 3 }[R.phase];
    const busy = R.phase === "building" || R.phase === "publishing";
    const steps = `<ol class="rb-steps" aria-label="שלבי יצירת המחוון">${stepsDef.map(([ph, t, small, opt], i) => {
      const doneStep = i < stepIdx || R.phase === "approved", now = i === stepIdx && R.phase !== "approved";
      const skip = doneStep && R.skipped[ph];
      const go = !busy && R.phase !== "approved" && (pi >= 2 ? i > 0 : i === 0);  // אחרי האישור: "פתיחה לעריכה"
      return `<li class="${skip ? "skipped" : doneStep ? "done" : now ? "now" : ""}"><button type="button" data-rb-go="${ph}" ${go ? "" : "disabled"} ${now ? 'aria-current="step"' : ""}>
          <span class="rs-icon">${skip ? "–" : doneStep ? ICON.check : `<span>${i + 1}</span>`}</span>
          <span class="rs-text"><b>${t}${opt ? `<span class="opt-tag">רשות</span>` : ""}</b><small>${esc(small)}</small></span></button></li>`;
    }).join("")}</ol>`;
    const body = { start: rbStartHTML, building: rbBuildingHTML, dilemmas: rbDilemmasHTML, samples: rbSamplesHTML, approve: rbApproveHTML, publishing: rbPublishingHTML, approved: rbApproveHTML }[R.phase](A, R, c);
    return `${heroHTML(2, "יצירת מחוון", `המחוון קובע לפי מה בודקים. בסוף יש מחוון מאושר, וממנו סקיל הבדיקה ${skillName(A)} שבודק כל עבודה.`, R.phase === "approved" ? "done" : "todo", side, "rbStart")}
      ${steps}${body}`;
  }
  // שורה אחת בראש כל שלב: למה הוא, ומה הוא נותן
  const why = (text) => `<p class="why">${text}</p>`;

  function rbStartHTML(A, R, c) {
    const small = c.students < 50, M = R.mat, Q = rubricOf(A);
    const enough = A.pulled >= (small ? 5 : 30);
    const sum = Q.reduce((a, q) => a + q.pts, 0);
    const item = (ok, opt, title, body) => `<li class="${ok ? "ok" : opt ? "opt" : "miss"}"><span class="mi">${ok ? ICON.check : opt ? "–" : ICON.warn}</span><div><b>${title}</b>${body}</div></li>`;
    const mats = `<ol class="mats">
        ${item(true, false, "דף התרגיל", `<small>מהמודל, עם ההגשות. ${Q.length} סעיפים.</small>`)}
        ${item(!!M.solution, false, "הפתרון הרשמי", M.solution ? `<small>${esc(M.solution)} · <label class="link file-link">החלפה<input type="file" data-mat="solution" accept=".pdf,.doc,.docx,.tex,.png,.jpg,.txt"></label></small>`
          : `<small>חסר. בלי פתרון רשמי אין בנייה: המערכת לא כותבת פתרון מהזיכרון.</small><label class="btn secondary small file-btn">${ICON.upload}העלאת הפתרון<input type="file" data-mat="solution" accept=".pdf,.doc,.docx,.tex,.png,.jpg,.txt"></label>`)}
        ${item(!!M.key, true, `המכוון של המרצה <span class="opt-tag">רשות</span>`, M.key ? `<small>${esc(M.key)}: הניקוד והפתרון נלקחים ממנו, והוא גובר בבדיקה.</small>`
          : `<small>אם יש, מעלים: הניקוד והפתרון נלקחים ממנו.</small><label class="btn ghost small file-btn">${ICON.upload}העלאת מכוון<input type="file" data-mat="key" accept=".pdf,.doc,.docx,.png,.jpg,.txt"></label>`)}
        ${item(M.pointsOk, false, "הניקוד לכל סעיף", `<small>${M.key ? "מהמכוון" : "מדף התרגיל"}. ניקוד שגוי מקלקל כל עבודה, לכן מאשרים לפני הבנייה.</small>
          <div class="pts-row">${Q.map((q) => `<span><b>${q.q}</b>${q.pts}</span>`).join("")}<span class="sum ${sum === 100 ? "" : "bad"}">סה״כ <b>${sum}</b></span></div>
          ${M.pointsOk ? `<small class="ok-line">${ICON.check}אישרת · <button type="button" class="link" data-act="pts-undo">שינוי</button></small>`
            : `<div class="pts-act"><button class="btn primary small" data-act="pts-ok">${ICON.check}הניקוד נכון</button><small>לא נכון? מעלים את המכוון, או מתקנים בדף התרגיל במודל.</small></div>`}`)}
      </ol>`;
    const block = !M.solution ? "קודם מעלים את הפתרון הרשמי" : !M.pointsOk ? "קודם מאשרים את הניקוד" : !enough ? `צריך לפחות ${small ? 5 : 30} הגשות שנמשכו (יש ${A.pulled})` : "";
    return `${why("המחוון טוב כמו החומרים שלו: בודקים אותם פעם אחת, ואז בונים.")}
      ${panel("1. מה המחוון צריך", `<div class="panel-body">${mats}</div>`, { meta: `${[true, !!M.solution, M.pointsOk].filter(Boolean).length} מתוך 3 חובה` })}
      <h3 class="sub-h">2. איך בונים</h3>
      <div class="ways">
        <section class="way">
          <span class="way-icon">${ICON.grade}</span>
          <h3>בניית מחוון מעבודות</h3>
          <p>המערכת קוראת ${small ? "" : "30 "}עבודות אקראיות, ובונה מהן ניקוד לכל שלב, את הטעויות שחוזרות וכמה מורידים על כל אחת.</p>
          ${small ? `<div class="how-many"><b>בקורס ${c.students} סטודנטים (פחות מ-50). על כמה עבודות לבנות?</b>
              <div class="chips">${[10, 20, 30].filter((n) => n < A.pulled).map((n) => `<button type="button" class="chip" data-rb-n="${n}" aria-pressed="${R.n === n}">${n}</button>`).join("")}
                <button type="button" class="chip" data-rb-n="${A.pulled}" aria-pressed="${R.n === A.pulled}">כולן (${A.pulled})</button>
                <label class="muted" style="font-size:13px">או <input type="number" id="rb-n" min="5" max="${A.pulled}" value="${Math.min(R.n, A.pulled)}" aria-label="מספר עבודות"></label></div></div>` : ""}
          <div class="act"><button class="btn primary lg" data-act="rb-build" ${block ? `disabled title="${esc(block)}"` : ""}>${ICON.grade}בנה מחוון מ-${small ? Math.min(R.n, A.pulled) : 30} עבודות</button></div>
          ${block ? `<p class="req warn">${ICON.warn}${esc(block)}</p>` : `<p class="req">${ICON.check}נמשכו ${A.pulled} הגשות. בדרך כלל כ-10 דקות.</p>`}
        </section>
        <section class="way">
          <span class="way-icon">${ICON.upload}</span>
          <h3>העלאת מחוון קיים</h3>
          <p>יש לכם כבר מחוון? המערכת מעתיקה אותו מילה במילה, ומשם ממשיכים באותו מסלול.</p>
          <label class="drop ${R.file ? "has" : ""}">${ICON.file}<b>${R.file ? esc(R.file) : "גוררים לכאן קובץ, או לוחצים לבחירה"}</b><small>PDF, Word, תמונה או טקסט</small>
            <input type="file" id="rb-file" accept=".pdf,.doc,.docx,.png,.jpg,.jpeg,.txt,.md"></label>
          <div class="act"><button class="btn secondary lg" data-act="rb-upload" ${R.file && M.pointsOk ? "" : "disabled"} ${!M.pointsOk ? 'title="קודם מאשרים את הניקוד"' : ""}>${ICON.upload}העלה והמשך</button></div>
        </section>
      </div>
      <p class="hint" style="margin-top:14px">אחר כך: דילמות (רשות) ← 5 עבודות לדוגמה (רשות) ← אישור. בסוף: מחוון מאושר וסקיל בדיקה.</p>`;
  }

  function rbBuildingHTML(A, R) {
    const steps = R.via === "upload"
      ? ["העתקת הקובץ מילה במילה", "התאמה לסעיפים ולניקוד שאישרת", "השוואה ל-30 עבודות אמיתיות", "בודק חדש מנסה אותו על 4 עבודות אחרות, ומה שלא ברור הופך לדילמה"]
      : [`בחירת ${R.n} עבודות אקראיות`, "פתרון מלא לכל סעיף, מדף התרגיל והפתרון הרשמי", "שורות ניקוד וטעויות מתוך העבודות", "בודק חדש מנסה אותו על 4 עבודות אחרות, ומה שלא ברור הופך לדילמה"];
    return panel("בונים את המחוון", `<div class="building">
        <div class="big-spin">${ICON.spin}<div><b>${R.via === "upload" ? "קוראים את הקובץ ומתאימים אותו" : `בונים מחוון מ-${R.n} עבודות`}</b>
          <small>בדרך כלל כ-10 דקות. אפשר לצאת מהעמוד: כשזה מוכן, יופיע כאן ובלוח הבקרה.</small></div></div>
        <ol class="run-steps">${steps.map((t, i) => {
          const s = i < R.buildStep ? "done" : i === R.buildStep ? "running" : "pending";
          return `<li class="${s}"><span class="rs-icon">${s === "done" ? ICON.check : s === "running" ? ICON.spin : `<span>${i + 1}</span>`}</span><span class="rs-text"><b>${t}</b><small>${s === "done" ? "הושלם" : s === "running" ? "רץ עכשיו…" : "ממתין"}</small></span></li>`;
        }).join("")}</ol></div>`, { lg: "rbBuild" });
  }
  const BUILD_STEPS = 4;

  // אחרי "אישור": בונים את סקיל הבדיקה מהמחוון שאושר (rubric-to-grader-factory: build)
  function rbPublishingHTML(A, R) {
    const steps = [`נעילת המחוון כגרסה 1.${R.ver}`, `בניית סקיל הבדיקה ${skillName(A)}`, "בדיקה שהסקיל נותן אותם ציונים כמו בעבודות לדוגמה", "פרסום לכל הצוות"];
    return panel("בונים את סקיל הבדיקה", `<div class="building">
        <div class="big-spin">${ICON.spin}<div><b>המחוון אושר. בונים ממנו את ${skillName(A)}</b><small>כדקה. אחר כך "בדוק עבודות" בודק לפיו.</small></div></div>
        <ol class="run-steps">${steps.map((t, i) => {
          const s = i < R.pubStep ? "done" : i === R.pubStep ? "running" : "pending";
          return `<li class="${s}"><span class="rs-icon">${s === "done" ? ICON.check : s === "running" ? ICON.spin : `<span>${i + 1}</span>`}</span><span class="rs-text"><b>${t}</b><small>${s === "done" ? "הושלם" : s === "running" ? "רץ עכשיו…" : "ממתין"}</small></span></li>`;
        }).join("")}</ol></div>`, { lg: "rbApprove" });
  }

  function rbDilemmasHTML(A, R) {
    const qs = rubricOf(A).map((q) => q.q);
    const open = R.dilemmas.filter((d) => !d.answer);
    const card = (d) => {
      if (d.answer) return `<article class="dl-card"><div class="dl-top">${d.q ? `<span class="dl-q">סעיף ${esc(d.q)}</span>` : `<span class="dl-q">כל ההגשה</span>`}<span>${d.mine ? "הדילמה שלך" : d.calib ? `מהכיול: חזר ב-${d.seen} עבודות שנבדקו` : `עלה ב-${d.seen} מתוך ${R.n} עבודות`}</span></div>
          <h3>${esc(d.text)}</h3>
          <div class="dl-done">${ICON.check}<span>הוכרע: <b>${esc(d.answer)}</b>${d.course ? ` · <span class="course-flag">${ICON.sliders}נשמר גם בהגדרות הקורס</span>` : ""}</span>
            <button type="button" class="link" data-act="dl-reopen" data-id="${d.id}">שינוי</button></div></article>`;
      return `<article class="dl-card open"><div class="dl-top">${d.q ? `<span class="dl-q">סעיף ${esc(d.q)}</span>` : `<span class="dl-q">כל ההגשה</span>`}
          <span>${d.mine ? "הדילמה שלך" : d.calib ? `מהכיול: חזר ב-${d.seen} עבודות שנבדקו` : `עלה ב-${d.seen} מתוך ${R.n} עבודות`}</span>${d.course ? `<span class="course-flag">${ICON.sliders}נוגע לכל הקורס</span>` : ""}</div>
        <h3>${esc(d.text)}</h3>
        <div class="dl-opts" role="radiogroup">
          ${d.options.map((o, i) => `<label class="dl-opt"><input type="radio" name="dl-${d.id}" data-dl-pick="${d.id}" value="${i}" ${d.pick === i ? "checked" : ""}>${esc(o)}</label>`).join("")}
          <label class="dl-opt"><input type="radio" name="dl-${d.id}" data-dl-pick="${d.id}" value="other" ${d.pick === "other" ? "checked" : ""}>תשובה אחרת:
            <input type="text" id="dl-other-${d.id}" data-dl-other="${d.id}" value="${esc(d.other)}" placeholder="כתבו את ההכרעה שלכם"></label>
        </div>
        <div class="dl-act"><button class="btn primary small" data-act="dl-save" data-id="${d.id}" ${d.pick == null ? "disabled" : ""}>${ICON.check}שמור הכרעה</button>
          <p class="hint">${d.course ? "ההכרעה תיכנס גם להגדרות הקורס ותחול על כל ההגשות." : "הטיוטה של המחוון והסקיל מתעדכנת מיד."}</p></div></article>`;
    };
    const decs = `<ul class="dec-list">${R.decisions.map((d) => R.editDec === d.id
      ? `<li><div class="add-form" style="flex:1;margin:0"><textarea id="dec-edit" rows="2">${esc(d.text)}</textarea>
          <div class="row"><button class="btn ghost small" data-act="dec-cancel">ביטול</button><button class="btn primary small" data-act="dec-save" data-id="${d.id}">שמור</button></div></div></li>`
      : `<li><span class="src ${d.src}">${{ dilemma: "מדילמה", manual: "ידני", course: "מהגדרות הקורס", sample: "מעבודה לדוגמה" }[d.src]}</span>
          <span class="dec-text">${esc(d.text)}${d.q ? `<small>סעיף ${esc(d.q)}</small>` : ""}</span>
          ${d.src === "course" ? `<a class="icon-act" href="#course-settings" title="עריכה בהגדרות הקורס">${ICON.sliders}</a>` : `<button class="icon-act" data-act="dec-edit" data-id="${d.id}" title="עריכה">${ICON.pen}</button><button class="icon-act del" data-act="dec-del" data-id="${d.id}" title="מחיקה">${ICON.trash}</button>`}</li>`).join("")}</ul>
      ${R.addDec ? `<div class="add-form"><label for="dec-new">ההכרעה</label><textarea id="dec-new" rows="2" placeholder="למשל: בשאלה 3 מקבלים גם פתרון דרך דטרמיננטה"></textarea>
          <label for="dec-q">על איזה סעיף</label><select id="dec-q"><option value="">כל ההגשה</option>${qs.map((q) => `<option>${q}</option>`).join("")}</select>
          <div class="row"><button class="btn ghost small" data-act="dec-add-cancel">ביטול</button><button class="btn primary small" data-act="dec-add">הוסף הכרעה</button></div></div>`
        : `<button class="btn secondary small" data-act="dec-add-open" style="margin-top:10px">${ICON.plus}הוספת הכרעה</button>`}`;
    const addDil = R.addDil ? `<article class="dl-card open"><div class="dl-top"><span class="dl-q">דילמה חדשה</span></div>
        <div class="add-form" style="margin:10px 18px 16px">
          <label for="dil-new">מה הדילמה?</label><textarea id="dil-new" rows="2" placeholder="למשל: סטודנט שפתר את 2 בדירוג במקום בפרמטריזציה, האם זה מלא?"></textarea>
          <label for="dil-q">על איזה סעיף</label><select id="dil-q"><option value="">כל ההגשה</option>${qs.map((q) => `<option>${q}</option>`).join("")}</select>
          <label for="dil-opts">תשובות אפשריות (לא חובה, אחת בכל שורה)</label><textarea id="dil-opts" rows="2" placeholder="אם תשאירו ריק, המערכת תציע תשובות"></textarea>
          <div class="row"><button class="btn ghost small" data-act="dil-cancel">ביטול</button><button class="btn primary small" data-act="dil-add">הוסף דילמה</button></div></div></article>` : "";
    return `${why(R.calibrated && open.some((d) => d.calib) ? "כיול: טעויות שחזרו בעבודות שנבדקו, ואין להן שורה במחוון. הניקוד לכל סעיף לא משתנה." : "מה שהעבודות הראו והמחוון לא מכריע לבד. כל הכרעה הופכת לכלל במחוון ובסקיל.")}
      <div class="rb-bar"><h2>${open.length ? `${open.length} דילמות מחכות לך` : "כל הדילמות הוכרעו"}</h2><span class="muted">${R.dilemmas.length - open.length} מתוך ${R.dilemmas.length} הוכרעו</span>
        <span class="end">${syncPill(R)}<button class="btn secondary small" data-act="dil-open">${ICON.plus}דילמה משלי</button>${lgBtn("rbDil")}</span></div>
      ${lgBox("rbDil", true)}
      <div class="dl-layout">
        <div class="dl-list">${addDil}${[...open, ...R.dilemmas.filter((d) => d.answer)].map(card).join("")}</div>
        ${panel("הכרעות", `<div class="panel-body">${decs}</div>`, { lg: "rbDec", meta: `${R.decisions.length}` })}
      </div>
      <div class="rb-foot"><span class="foot-note">${open.length ? `על ${plural(open.length, "דילמה אחת", "דילמות")} שלא תוכרענה המערכת תכריע לבד, לפי השורה הקרובה במחוון.` : ""}</span>
        <span class="foot-btns"><button class="btn ghost" data-act="rb-skip-approve">דלג לאישור</button>
        <button class="btn primary lg" data-act="rb-to-samples">המשך ל-5 עבודות לדוגמה ←</button></span></div>`;
  }

  function rbSamplesHTML(A, R) {
    const list = samples(A);
    return `${why("בדיקת ניסיון: 5 עבודות שלא שימשו לבנייה, בדוקות בטיוטה של הסקיל. מה שתתקנו כאן ייקבע איך כל השאר ייבדקו.")}
      <div class="rb-bar"><h2>5 עבודות לדוגמה</h2><span class="muted">עברת על ${R.seen.length} מתוך 5</span><span class="end">${syncPill(R)}${lgBtn("rbSamples")}</span></div>
      ${lgBox("rbSamples", true)}
      <div class="banner">${ICON.eye}<div><b>הן קובעות את האופי של המחוון: כמה הוא מחמיר ואיך מנוסחות ההערות.</b><br>כל הערה שתשנו, כל נקודה שתוסיפו או תורידו, וכל הערה משלכם, נכנסות למחוון ולסקיל.<br><span class="muted">${ICON.check}הן עברו בדיקת איכות אוטומטית לפני שהוצגו: דיו, מלבן על כל טעות, כתיב מתמטי.</span></div></div>
      <div class="samples">${list.map((w) => {
        const seen = R.seen.includes(w.id);
        return `<button type="button" class="sample ${seen ? "seen" : ""}" data-sample="${w.id}">
          <span class="paper-thumb" aria-hidden="true"></span>
          <span class="sn">עבודה ${w.id}</span><span class="sg num">${gradeOf(A, w)}<small> / 100</small></span>
          <span class="ss">${seen ? "✓ עברת עליה" : `${w.marks.filter((m) => !m.gone).length} הערות · לפתוח`}</span></button>`;
      }).join("")}</div>
      ${R.changes ? `<p class="hint" style="margin-top:12px">${plural(R.changes, "שינוי אחד שלך", "שינויים שלך")} מהעבודות לדוגמה כבר נכנסו למחוון.</p>` : ""}
      <div class="rb-foot"><button class="btn ghost" data-rb-go="dilemmas">← חזרה לדילמות</button>
        <span style="display:flex;gap:10px"><button class="btn ghost" data-act="rb-skip-approve">דלג לאישור</button>
        <button class="btn primary lg" data-act="rb-to-approve">${R.seen.length < 5 ? `המשך לאישור (עברת על ${R.seen.length} מתוך 5)` : "המשך לאישור"} ←</button></span></div>`;
  }

  function rbApproveHTML(A, R) {
    const Q = rubricOf(A), approved = R.phase === "approved";
    const added = R.decisions.filter((d) => d.src !== "course");
    const sum = Q.reduce((a, q) => a + q.pts, 0), open = R.dilemmas.filter((d) => !d.answer).length;
    const table = `<div class="table-wrap"><table class="rubric-table"><thead><tr><th>סעיף</th><th>ניקוד</th><th>מה בודקים</th><th>ההורדות העיקריות (רגיל)</th></tr></thead><tbody>
      ${Q.map((q) => {
        const extra = R.decisions.filter((d) => d.q === q.q && d.src !== "course");
        return `<tr><td class="rq-n">${q.q}</td><td class="rq-p num">${q.pts}</td><td>${esc(q.what)}</td>
          <td><ul class="ded-list">${q.ded.map(([t, p]) => `<li><em>−${p}</em>${esc(t)}</li>`).join("")}${extra.map((d) => `<li class="new"><em>✎</em>${esc(d.text)}</li>`).join("")}</ul></td></tr>`;
      }).join("")}
      <tr><td class="rq-n">סה״כ</td><td class="rq-p num">${sum}</td><td colspan="2" class="muted">ועוד ${plural(R.decisions.length, "הכרעה אחת", "הכרעות")} שחלות על כל ההגשה (בחלון ההכרעות)</td></tr>
      </tbody></table></div>`;
    const s = settings(A.courseId);
    // "לפני האישור": מה שהמערכת בודקת לפני שמשחררים מחוון וסקיל (release-checklist, gate-checks). פתוח = אזהרה, לא חסימה
    const chk = (ok, text) => `<li class="${ok ? "ok" : "warn"}"><span class="mi">${ok ? ICON.check : ICON.warn}</span><span>${text}</span></li>`;
    const gate = `<ul class="gate">
        ${chk(sum === 100 && R.mat.pointsOk, `הניקוד: סה״כ ${sum}, ואישרת אותו בהתחלה`)}
        ${chk(Q.every((q) => q.ded.length), "לכל סעיף יש שורות ניקוד וטעויות")}
        ${chk(true, `בודק חדש ניסה את המחוון על 4 עבודות אחרות. ${plural(R.guesses, "מקום אחד", "מקומות")} שבהם ניחש הפכו לדילמות`)}
        ${chk(!open, open ? `${plural(open, "דילמה אחת לא הוכרעה", "דילמות לא הוכרעו")}: המערכת תכריע לפי השורה הקרובה` : "כל הדילמות הוכרעו")}
        ${chk(R.seen.length === 5, R.seen.length === 5 ? "עברת על 5 העבודות לדוגמה" : `עברת על ${R.seen.length} מתוך 5 העבודות לדוגמה`)}
        ${chk(true, "העבודות לדוגמה עברו בדיקת איכות: דיו, מלבן על כל טעות, כתיב מתמטי")}
      </ul>`;
    const cal = PD.calibration[A.id] || [];
    const calib = approved && A.graded >= 50 && cal.length && !R.calibrated
      ? panel("כיול אחרי בדיקה", `<div class="panel-body calib"><p>נבדקו ${A.graded} עבודות. ${plural(cal.length, "טעות אחת חזרה", "טעויות חזרו")} בלי שורה במחוון, או עם שורה שלא הכריעה:</p>
          <ul>${cal.map((x) => `<li><span class="dl-q">סעיף ${esc(x.q)}</span>${esc(x.rule)} <span class="muted">(${x.seen} עבודות)</span></li>`).join("")}</ul>
          <button class="btn primary small" data-act="rb-calib">לכיול ←</button></div>`, { lg: "rbCalib", meta: "רשות" })
      : "";
    return `${approved ? `<div class="done-banner">${ICON.check}<div><b>המחוון אושר ב-${R.approvedAt}, על ידי ${esc(R.approvedBy)}. סקיל הבדיקה ${skillName(A)} מוכן.</b>"בדוק עבודות" בודק לפיו ולפי הגדרות הקורס. ${A.graded >= 50 ? "" : "אחרי 50 עבודות בדוקות תופיע כאן הצעה לכיול."}</div>
          <button class="btn secondary" data-act="rb-reopen">${ICON.pen}פתיחה לעריכה</button><a class="btn primary" href="#grade">לבדיקת העבודות ←</a></div>${calib}`
        : why("כאן רואים את המחוון עצמו, פעם אחת. האישור נועל אותו ובונה ממנו את סקיל הבדיקה.")}
      <div class="rb-bar"><h2>${approved ? "המחוון" : "המחוון, לפני אישור"}</h2>
        <div class="sum-chips"><span><b>${R.dilemmas.filter((d) => d.answer).length}</b> דילמות הוכרעו</span><span><b>${added.length}</b> הכרעות</span><span><b>${R.changes}</b> שינויים מהעבודות לדוגמה</span><span>רמת בדיקה: <b>${{ lenient: "מקלה", normal: "רגילה", strict: "מחמירה" }[s.level]}</b></span></div>
        <span class="end">${lgBtn("rbApprove")}</span></div>
      ${lgBox("rbApprove", true)}
      ${approved ? "" : panel("לפני האישור", `<div class="panel-body">${gate}</div>`, { meta: open || R.seen.length < 5 ? "יש דברים פתוחים: לא חוסמים" : "הכול מוכן" })}
      <div class="dl-layout" style="margin-top:16px">
        <section class="panel">${table}</section>
        ${panel("כל ההכרעות", `<div class="panel-body"><ul class="dec-list">${R.decisions.map((d) => `<li><span class="src ${d.src}">${{ dilemma: "מדילמה", manual: "ידני", course: "מהגדרות הקורס", sample: "מעבודה לדוגמה" }[d.src]}</span><span class="dec-text">${esc(d.text)}${d.q ? `<small>סעיף ${esc(d.q)}</small>` : ""}</span></li>`).join("")}</ul></div>`)}
      </div>
      ${approved ? "" : `<div class="rb-foot"><button class="btn ghost" data-rb-go="samples">← חזרה לעבודות לדוגמה</button>
        <button class="btn primary lg" data-act="rb-approve">${ICON.check}אישור המחוון ובניית סקיל הבדיקה</button></div>`}`;
  }

  // ---------- שלב 3: בדיקה ----------
  function gradeView() {
    const A = cur(), R = rb(A), run = S.gradeRun[A.id], left = A.pulled - A.graded, s = settings(A.courseId);
    const noRubric = ["start", "building"].includes(R.phase);
    const side = `<span class="stage-status ${left ? "todo" : "done"}">${left ? `${left} עבודות מחכות` : `${ICON.check}הכל נבדק`}</span>
      <button class="btn ${left && !noRubric ? "primary" : "secondary"} lg" data-act="grade" ${run || !left || noRubric ? "disabled" : ""} ${noRubric ? 'title="קודם יוצרים מחוון"' : ""}>${run ? ICON.spin : ICON.grade}${run ? `בודק… ${run.done} מתוך ${run.total}` : left ? `בדוק ${left} עבודות` : "הכל נבדק"}</button>`;
    const steps = ["קריאת המחוון, ההכרעות וההגדרות", "בדיקת העבודות", "סימון ההערות על ה-PDF", "שמירת הציונים"];
    const runStep = run ? (run.done < run.total * 0.1 ? 0 : run.done < run.total ? 1 : 3) : null;
    const lvl = { lenient: "מקלה", normal: "רגילה", strict: "מחמירה" }[s.level];
    return `${heroHTML(3, "בדיקה וציון", `כל הגשה נבדקת בסקיל הבדיקה ${skillName(A)}: המחוון שאושר, ההכרעות והגדרות הקורס. כל עבודה מקבלת ציון, הערה במקום של כל טעות ומשוב.`, stageDone(A).grade ? "done" : "todo", side, "grade")}
      ${noRubric ? `<div class="banner warn" style="margin-top:16px">${ICON.warn}<div><b>עוד אין מחוון להגשה.</b> בלי מחוון אין לפי מה לבדוק.</div><a class="btn primary small" href="#rubric">ליצירת המחוון</a></div>`
        : R.phase !== "approved" ? `<div class="banner warn" style="margin-top:16px">${ICON.warn}<div><b>המחוון עוד לא אושר.</b> אפשר לבדוק לפי הטיוטה, אבל עדיף לאשר קודם: האישור בונה את סקיל הבדיקה.</div><a class="btn secondary small" href="#rubric">לאישור המחוון</a></div>` : ""}
      <ol class="run-steps">${steps.map((t, i) => {
        const st = run ? (i < runStep ? "done" : i === runStep ? "running" : "pending") : A.graded && !left ? "done" : "pending";
        return `<li class="${st}"><span class="rs-icon">${st === "done" ? ICON.check : st === "running" ? ICON.spin : `<span>${i + 1}</span>`}</span><span class="rs-text"><b>${t}</b><small>${st === "done" ? "הושלם" : st === "running" ? (i === 1 ? `${run.done} מתוך ${run.total}` : "רץ עכשיו…") : "ממתין"}</small></span></li>`;
      }).join("")}</ol>
      <div style="margin-top:24px">${panel("לפי מה הבדיקה הולכת", `<div class="panel-body"><dl class="kv">
          <div><dt>המחוון</dt><dd>${R.phase === "approved" ? `גרסה 1.${R.ver}, אושר ${R.approvedAt} · סקיל ${skillName(A)}` : noRubric ? "עוד אין" : "טיוטה, עוד לא אושרה"} · <a class="link" href="#rubric">${noRubric ? "ליצירה" : "צפייה"}</a></dd></div>
          <div><dt>הכרעות</dt><dd>${R.decisions.length}</dd></div>
          <div><dt>רמת הבדיקה</dt><dd>${lvl} · <a class="link" href="#course-settings">הגדרות הקורס</a></dd></div>
          <div><dt>מתעלמים מ</dt><dd>${[s.ignoreCalc && "טעויות חישוב", s.ignoreCopy && "טעויות בהעתקת השאלה"].filter(Boolean).join(", ") || "שום דבר"}</dd></div>
          <div><dt>כללים שנלמדו בקורס</dt><dd>${s.learned.filter((l) => l.on).length}</dd></div>
          <div><dt>הגדרות במילים שלך</dt><dd>${s.free.rules.filter((r) => r.kind === "rule").length} · <a class="link" href="#course-free">עריכה</a></dd></div>
        </dl></div>`, { lg: "gradeBasis" })}</div>
      ${A.graded ? `<div class="row-end" style="margin-top:16px"><a class="btn primary" href="#review">${ICON.eye}לסקירה של ${A.graded} העבודות ←</a></div>` : ""}`;
  }

  // ---------- שלב 4: סקירה והעלאה ----------
  const rvState = (A) => (S.rv[A.id] ||= { filter: "all", q: "", show: 30, sel: {}, finished: false });
  const FILTERS = [["all", "הכל"], ["todo", "עוד לא עברתי"], ["seen", "עברתי"], ["unsure", "המערכת התלבטה"], ["edited", "שיניתי"], ["sel", "סימנתי"]];
  const filterFn = (V) => ({ all: () => true, todo: (w) => !w.seen, seen: (w) => w.seen, unsure: (w) => !!w.unsure, edited: (w) => w.edited, sel: (w) => !!V.sel[w.id] }[V.filter]);
  const visible = (A) => { const V = rvState(A); return works(A).filter(filterFn(V)).filter((w) => !V.q.trim() || w.id.includes(V.q.trim())); };

  function reviewView() {
    if (S.work) return workView();
    const A = cur(), V = rvState(A);
    if (!A.graded) return `<div class="page-head"><div><h1>סקירה והעלאה למודל</h1><p>${esc(A.title)}</p></div></div>
      <section class="panel"><div class="empty"><strong>עוד אין עבודות בדוקות בהגשה הזו</strong>אחרי הבדיקה, כל העבודות יופיעו כאן עם ממוצע וחציון, ותוכלו לעבור עליהן ולהעלות למודל.
        <div class="empty-act" style="margin-top:14px;display:flex;gap:10px;justify-content:center"><a class="btn secondary" href="#grade">לבדיקה</a>
        <button class="btn primary" data-act="see-la6">לראות דוגמה: הגשה 6 שכבר נבדקה</button></div></div></section>`;
    const W = works(A), g = W.map((w) => gradeOf(A, w)), seen = W.filter((w) => w.seen).length;
    const list = visible(A), shown = list.slice(0, V.show), selN = Object.keys(V.sel).filter((k) => V.sel[k]).length;
    const counts = Object.fromEntries(FILTERS.map(([k]) => [k, W.filter(filterFn({ ...V, filter: k })).length]));
    const upDone = A.uploaded >= A.graded;
    const allSel = shown.length && shown.every((w) => V.sel[w.id]);
    return `<header class="rv-top"><div><h1>סקירה והעלאה למודל</h1><p>${esc(A.title)}: כל ${A.graded} העבודות הבדוקות. עוברים, מתקנים ומוסיפים הערות, ובסוף מעלים למודל.</p></div><span style="margin-inline-start:auto">${lgBtn("rvStats")}</span></header>
      ${upDone ? `<div class="done-banner">${ICON.check}<div><b>כל העבודות עלו למודל.</b>שינוי בעבודה מכאן יעלה שוב בלחיצה הבאה על "העלאה למודל".</div></div>` : ""}
      <div class="rv-stats">
        <div class="stat"><span class="stat-l">ממוצע</span><span class="stat-v num">${mean(g)}</span><span class="stat-s">מתוך 100</span></div>
        <div class="stat"><span class="stat-l">חציון</span><span class="stat-v num">${median(g)}</span><span class="stat-s">מתוך 100</span></div>
        <div class="rv-progress"><div class="rv-progress-top"><b>עברת על ${seen} מתוך ${A.graded}</b><small>${counts.unsure} שהמערכת התלבטה בהן · ${counts.edited} ששינית</small></div>
          <div class="rv-meter"><i style="width:${(100 * seen) / A.graded}%"></i></div></div>
      </div>
      ${lgBox("rvStats", true)}
      <section class="panel">
        <div class="rv-tools">
          <label class="search">${ICON.search}<input id="rv-q" type="search" placeholder="מספר עבודה" value="${esc(V.q)}" inputmode="numeric" aria-label="חיפוש לפי מספר עבודה"></label>
          <div class="chips">${FILTERS.map(([k, t]) => `<button type="button" class="chip" data-filter="${k}" aria-pressed="${V.filter === k}">${k === "unsure" ? "⚑ " : ""}${t}<span class="c">${counts[k]}</span></button>`).join("")}</div>
          <span class="end">${lgBtn("rvTable")}
            ${V.finished ? `<span class="tag ok">סיימת · <button type="button" class="link" data-act="unfinish" style="background:none;border:0;padding:0">ביטול</button></span>`
              : `<button class="btn secondary" data-act="finish">${ICON.check}סיימתי</button>`}
            <button class="btn primary" data-act="upload-open" ${V.finished ? "" : "disabled title=\"קודם לוחצים 'סיימתי'\""}>${ICON.upload}העלאה למודל</button>
            ${lgBtn("rvUpload")}</span>
        </div>
        ${lgBox("rvTable")}${lgBox("rvUpload")}
        ${selN ? `<div class="sel-bar">נבחרו <b>${selN}</b> עבודות להעלאה חלקית · <button type="button" class="link" data-act="sel-clear">ניקוי הבחירה</button></div>` : ""}
        <div class="table-wrap"><table class="rv-table"><thead><tr>
          <th class="cb"><input type="checkbox" data-sel-all ${allSel ? "checked" : ""} aria-label="סמן את כל העבודות שמוצגות"></th>
          <th>עבודה</th><th>ציון</th><th>במודל</th><th>סעיפים שירדו בהם נקודות</th><th>הערות</th><th></th><th>מצב</th></tr></thead><tbody>
          ${shown.map((w) => {
            const gr = gradeOf(A, w), q = qPts(A, w), R = rubricOf(A);
            const lost = R.filter((x, i) => q[i] < x.pts).map((x, i) => x.q);
            return `<tr class="clickable ${V.sel[w.id] ? "sel" : ""}" data-open="${w.id}">
              <td class="cb"><input type="checkbox" data-sel="${w.id}" ${V.sel[w.id] ? "checked" : ""} aria-label="סמן את עבודה ${w.id}"></td>
              <td class="wn">${w.id}</td><td class="gr ${gr < 60 ? "low" : ""} num">${gr}<small>/100</small></td>
              <td class="gm num">${moodleGrade(A.courseId, gr)}</td>
              <td><div class="lost-qs">${lost.map((x) => `<span>${x}</span>`).join("") || `<span class="muted" style="background:none;color:var(--ink-3)">—</span>`}</div></td>
              <td class="num">${w.marks.filter((m) => !m.gone).length}</td>
              <td>${w.unsure ? `<span class="flag-i" title="${esc(`סעיף ${w.unsure[0]}: ${w.unsure[1]}`)}">${ICON.flag}התלבטות</span>` : ""}</td>
              <td>${w.uploaded ? `<span class="st up">${ICON.upload}עלתה</span>` : w.seen ? `<span class="st seen">${ICON.check}עברתי</span>` : `<span class="st todo">עוד לא</span>`}${w.edited ? ` <span class="edited">· שיניתי</span>` : ""}</td></tr>`;
          }).join("") || `<tr><td colspan="8"><div class="empty slim">אין עבודות שמתאימות לסינון.</div></td></tr>`}
        </tbody></table></div>
        ${list.length > shown.length ? `<div class="more-rows"><button class="btn secondary small" data-act="more">הצג עוד ${Math.min(30, list.length - shown.length)} (מוצגות ${shown.length} מתוך ${list.length})</button></div>` : ""}
      </section>`;
  }

  // ---------- עבודה אחת (מהסקירה, או אחת מחמש העבודות לדוגמה) ----------
  function workView() {
    const A = asg(S.work.aid), sample = S.work.from === "sample", R = rb(A);
    const list = sample ? samples(A) : works(A), w = list.find((x) => x.id === S.work.id);
    const ids = S.work.ids, at = ids.indexOf(w.id), prev = ids[at - 1], next = ids[at + 1];
    const Q = rubricOf(A), q = qPts(A, w), gr = gradeOf(A, w), P = pagesOf(A);
    const live = w.marks.filter((m) => !m.gone), num = (m) => live.indexOf(m) + 1;
    const seen = sample ? R.seen.includes(w.id) : w.seen;
    const noteCard = (m) => {
      const n = num(m), editing = S.edit === m.id;
      return `<div class="note ${m.mine ? "mine" : ""} ${S.selMark === m.id ? "sel" : ""}" data-note="${m.id}">
        <div class="note-top"><span class="note-n">${n}</span><span class="note-q">סעיף ${esc(m.q)}</span>${m.mine ? `<span class="note-who">שלך</span>` : ""}
          <span class="note-ded ${m.pts ? "" : "zero"}">${m.pts ? `−${m.pts}` : "בלי הורדה"}</span>
          ${editing ? "" : `<button type="button" class="plus" data-act="note-edit" data-id="${m.id}" title="שינוי ההערה: טקסט ונקודות" aria-label="שינוי הערה ${n}">${ICON.plus}</button>`}</div>
        ${editing ? noteEditHTML(A, m) : `<p>${esc(m.text) || `<span class="muted">(בלי טקסט)</span>`}</p>`}</div>`;
    };
    const pages = P.map((p, pi) => {
      const ms = live.filter((m) => m.page === pi);
      return `<div class="wk-page">
        <div class="paper ${S.placing ? "placing" : ""}" data-paper="${pi}">
          <div class="ph">${esc(p.head)}</div>
          ${p.lines.map(([qq, y, t], li) => `<div class="hl ${isRtl(t) ? "rtl" : ""}" dir="${isRtl(t) ? "rtl" : "ltr"}" data-li="${li}" style="top:${y + 4}%">${hwText(t)}</div>${li === 0 || p.lines[li - 1][0] !== qq ? `<span class="qn" style="top:${y + 4.6}%">${qq}</span>` : ""}`).join("")}
          ${ms.map((m) => `<div class="mk ${m.mine ? "mine" : ""} ${S.selMark === m.id ? "sel" : ""}" data-mark="${m.id}" ${m.mine ? `style="left:${m.x}%;top:${m.y}%;width:${m.w}%;height:${m.h}%"` : `data-line="${m.line}" data-a="${m.a}" data-b="${m.b}"`} title="${esc(m.text)}"><b>${num(m)}</b></div>`).join("")}
        </div>
        <div class="notes">${ms.map(noteCard).join("") || `<div class="notes-empty">אין הערות בעמוד ${pi + 1}</div>`}</div>
      </div>`;
    }).join("");
    const fb = w.fb || (gr >= 95 ? "עבודה מצוינת." : `עבודה ${gr >= 80 ? "טובה" : "סבירה"}. כדאי לעבור על ההערות ב${Q.filter((x, i) => q[i] < x.pts).map((x) => `סעיף ${x.q}`).slice(0, 2).join(" וב")}.`);
    return `<div class="wk-head">
        <button type="button" class="wk-back" data-act="wk-back">${ICON.back}${sample ? "חזרה ליצירת המחוון" : "לכל העבודות"}</button>
        <h1>עבודה ${w.id}</h1>
        ${seen ? `<span class="st seen">${ICON.check}עברת עליה</span>` : `<span class="st todo">עוד לא עברת</span>`}
        ${w.edited ? `<span class="edited">שינית</span>` : ""}
        <div class="rv-steps">${prev ? `<button type="button" class="rv-arrow" data-goto="${prev}" aria-label="העבודה הקודמת">${ICON.chev}</button>` : `<span class="rv-arrow"></span>`}
          <span class="muted" style="font-size:13px">${at + 1} מתוך ${ids.length}</span>
          ${next ? `<button type="button" class="rv-arrow next" data-goto="${next}" aria-label="העבודה הבאה">${ICON.chev}</button>` : `<span class="rv-arrow"></span>`}</div>
      </div>
      ${sample ? `<div class="banner sample-banner">${ICON.eye}<div><b>עבודה ${at + 1} מתוך 5 לדוגמה.</b> כל שינוי כאן (טקסט, נקודות, הערה משלך) נכנס למחוון ולסקיל, וקובע איך ייבדקו כל שאר העבודות.</div>${syncPill(R)}</div>` : ""}
      ${w.unsure ? `<div class="rv-issue" style="margin-bottom:10px"><span class="rv-kind">⚑ המערכת התלבטה · סעיף ${esc(w.unsure[0])}</span><p>${esc(w.unsure[1])}</p></div>` : ""}
      <div class="rv-map" style="margin-bottom:10px"><span class="rv-map-t">סעיפים</span>${Q.map((x, i) => `<span class="qm ${q[i] < x.pts ? "lost" : "full"}"><b>${x.q}</b><span class="num">${q[i]}/${x.pts}</span>${live.filter((m) => m.q === x.q).length ? `<em>${live.filter((m) => m.q === x.q).length}</em>` : ""}</span>`).join("")}</div>
      <div class="wk-cols">
        <section class="rv-col wk-main">
          <div class="rv-col-head"><div class="rv-col-t"><small>העבודה</small><h2>${P.length} עמודים · ${plural(live.length, "הערה אחת", "הערות")}</h2></div>
            <span style="margin-inline-start:auto;display:flex;gap:8px;align-items:center;flex-wrap:wrap">${lgBtn("wkNotes")}
            <button type="button" class="btn secondary small add-mine" data-act="place" aria-pressed="${S.placing}">${ICON.plus}${S.placing ? "לחצו על המקום בדף…" : "הערה משלי"}</button></span></div>
          ${lgBox("wkNotes")}
          <div class="wk-pages">${pages}</div>
        </section>
        <aside class="rv-col wk-side">
          <div class="rv-col-head"><div class="rv-col-t"><small>ציון</small><h2>הציון של העבודה</h2></div><span style="margin-inline-start:auto">${lgBtn("wkGrade")}</span></div>
          ${lgBox("wkGrade")}
          <div class="rv-pane">
            <div class="wk-grade"><span class="big num">${gr}</span><span class="of">/ 100</span>
              ${noGrade(A.courseId) ? `<span class="moodle">${esc(moodleRuleText(A.courseId))}</span>` : `<span class="moodle">במודל<b class="num">${moodleGrade(A.courseId, gr)}</b>${esc(moodleRuleText(A.courseId))}</span>`}</div>
            ${noGrade(A.courseId) ? `<p class="hint" style="margin:0 0 10px">הצוות רואה את הציון כאן. בדף הסיכום שהסטודנט מקבל (העמוד הראשון ב-PDF): ההערות והמשוב, בלי ציון ובלי נקודות לכל שאלה.</p>` : ""}
            <ul class="q-rows">${Q.map((x, i) => `<li class="${q[i] < x.pts ? "lost" : ""}"><b>${x.q}</b><span class="track"><i style="width:${(100 * q[i]) / x.pts}%"></i></span><span class="num">${q[i]} / ${x.pts}</span></li>`).join("")}</ul>
            <div class="wk-fb"><label for="wk-fb">משוב כללי לסטודנט (בעמוד הראשון של ה-PDF)</label><textarea id="wk-fb" rows="3">${esc(fb)}</textarea></div>
            <div class="wk-done">
              <button class="btn primary" data-act="wk-done">${ICON.check}${seen ? "עברתי" : "סיימתי עם העבודה"}${next ? " · לבאה" : ""}</button>
              <p class="hint" style="margin:0">${sample ? "השינויים כבר נכנסו למחוון. אין צורך לשמור." : "כל שינוי נשמר מיד. אין כפתור שמירה."}</p>
            </div>
          </div>
        </aside>
      </div>`;
  }

  function noteEditHTML(A, m) {
    const Q = rubricOf(A), q = Q.find((x) => x.q === m.q);
    return `<div class="note-edit">
      <label for="ne-text">טקסט ההערה (כך יופיע על העבודה)</label>
      <textarea id="ne-text" rows="3" placeholder="מה הסטודנט צריך לדעת">${esc(m.text)}</textarea>
      ${m.mine ? `<label for="ne-q">סעיף</label><select id="ne-q">${Q.map((x) => `<option ${x.q === m.q ? "selected" : ""}>${x.q}</option>`).join("")}</select>` : ""}
      <label>נקודות שירדו בגלל ההערה</label>
      <div class="pts-row"><span class="stepper"><button type="button" data-act="pts" data-d="-0.5" aria-label="פחות">−</button><span id="ne-pts" class="num">${S.editPts}</span><button type="button" data-act="pts" data-d="0.5" aria-label="יותר">+</button></span>
        <small>מתוך ${q?.pts ?? "—"} בסעיף. 0 = הערה בלי הורדה</small></div>
      <div class="row"><button class="btn primary small" data-act="note-save" data-id="${m.id}">${ICON.check}שמור</button>
        <button class="btn ghost small" data-act="note-cancel" data-id="${m.id}">ביטול</button>
        <button class="btn ghost small del" data-act="note-del" data-id="${m.id}">${ICON.trash}מחק הערה</button></div>
    </div>`;
  }

  function uploadModalHTML() {
    const M = S.modal, A = asg(M.aid), V = rvState(A), W = works(A);
    const sets = { all: W, seen: W.filter((w) => w.seen), sel: W.filter((w) => V.sel[w.id]) };
    const pick = sets[M.pick], notSeen = pick.filter((w) => !w.seen).length, already = pick.filter((w) => w.uploaded).length;
    const ex = pick[0], exG = ex ? gradeOf(A, ex) : 0;
    const none = noGrade(A.courseId);
    const steps = ["מתחבר למודל דרך התוסף (לבד)", "מעלה את ה-PDF המסומנים", none ? "הציונים לא עולים: הקורס מוגדר \"רק הערות\"" : "מעלה את הציונים", "בודק מול מודל שהכול נקלט"];
    const head = `<div class="modal-head"><div><h2>העלאה למודל</h2><p>${esc(A.title)} · ${esc(course(A.courseId).name)}</p></div>
      ${M.phase === "run" ? "" : `<button class="icon-act" data-act="modal-close" aria-label="סגירה">${ICON.close}</button>`}</div>`;
    if (M.phase !== "ask") {
      return `<div class="modal" role="dialog" aria-modal="true" aria-label="העלאה למודל">${head}
        <div class="modal-body"><ul class="up-steps">${steps.map((t, i) => {
          const st = M.phase === "done" || i < M.step ? "done" : i === M.step ? "running" : "pending";
          return `<li class="${st}"><span class="rs-icon">${st === "done" ? ICON.check : st === "running" ? ICON.spin : `<span>${i + 1}</span>`}</span>${t}<small>${st === "done" ? (i === 1 ? `${M.n} קבצים` : i === 2 ? (none ? "דולג, לא שגיאה" : `${M.n} ציונים`) : "הושלם") : st === "running" ? "רץ עכשיו…" : ""}</small></li>`;
        }).join("")}</ul>
        ${M.phase === "done" ? `<div class="notice ok">${ICON.check}<div><b>${M.n} עבודות עלו למודל.</b> ${none ? `מודל קלט ${M.n} קבצים. הקורס מוגדר "רק הערות, בלי ציון": לא עלו ציונים.` : `מודל קלט ${M.n} קבצים ו-${M.n} ציונים, בדיוק מה שנשלח.`}</div></div>` : ""}</div>
        <div class="modal-foot">${M.phase === "done" ? `<button class="btn primary" data-act="modal-close">סגירה</button>` : `<span class="hint">אפשר להמשיך לעבוד: ההעלאה רצה ברקע.</span>`}</div></div>`;
    }
    const opt = (k, label, small) => `<label class="rcard" ${sets[k].length ? "" : 'aria-disabled="true"'}><input type="radio" name="up-pick" data-up-pick="${k}" ${M.pick === k ? "checked" : ""} ${sets[k].length ? "" : "disabled"}>
      <div><b>${label}</b><small>${small}</small></div><span class="n num">${sets[k].length}</span></label>`;
    return `<div class="modal" role="dialog" aria-modal="true" aria-label="העלאה למודל">${head}
      <div class="modal-body">
        <div class="up-pick">
          ${opt("all", "כל העבודות הבדוקות", "כולל עבודות שלא עברת עליהן")}
          ${opt("seen", "רק העבודות שעברת עליהן", "מה שסימנת \"עברתי\"")}
          ${opt("sel", "רק מה שסימנת בטבלה", "תיבות הסימון בעמוד הסקירה")}
        </div>
        <div class="up-what"><dl class="kv">
          <div><dt>עולות למודל</dt><dd>${pick.length} עבודות</dd></div>
          <div><dt>מתוכן לא עברת עליהן</dt><dd class="${notSeen ? "warn" : ""}">${notSeen ? `${notSeen} (הן יעלו כמו שהמערכת בדקה)` : "אין: עברת על כולן"}</dd></div>
          ${already ? `<div><dt>כבר עלו בעבר</dt><dd>${already}: יעלו שוב רק אם שינית אותן</dd></div>` : ""}
          <div><dt>מה מקבל כל סטודנט</dt><dd>${none ? "ה-PDF שלו עם ההערות, בלי ציון ובלי נקודות" : "ה-PDF שלו עם ההערות, והציון"}</dd></div>
          <div><dt>${none ? "מה עולה למודל" : "הציון שיופיע במודל"}</dt><dd>${none ? "רק הערות, בלי ציון: הציונים לא עולים" : esc(moodleRuleText(A.courseId))} <a class="link" href="#course-settings" data-act="modal-close">(הגדרות הקורס)</a></dd></div>
          ${ex && !none ?`<div><dt>לדוגמה</dt><dd>עבודה ${ex.id}: ${exG} אצלנו ← ${moodleGrade(A.courseId, exG)} במודל</dd></div>` : ""}
          <div><dt>לאן</dt><dd>מודל · ${esc(A.title)}</dd></div>
        </dl></div>
      </div>
      <div class="modal-foot"><span class="hint">שום דבר לא עולה לפני "כן, להעלות".</span>
        <button class="btn secondary" data-act="modal-close">ביטול</button>
        <button class="btn primary" data-act="upload-go" ${pick.length ? "" : "disabled"}>${ICON.upload}כן, להעלות ${pick.length} עבודות</button></div></div>`;
  }

  // ---------- הגדרות הקורס ----------
  function courseSettingsView() {
    const c = course(), s = settings(), n = courseAsgs().length, free = route() === "course-free";
    const lvl = (k, t, d, isNew) => `<label class="rcard"><input type="radio" name="cs-level" data-cs="level" value="${k}" ${s.level === k ? "checked" : ""}><b>${t}${isNew ? `<span class="new-badge">חדש</span>` : ""}</b><small>${d}</small></label>`;
    const md = (k, t, d, extra = "") => `<label class="rcard"><input type="radio" name="cs-md" data-cs="moodle.mode" value="${k}" ${s.moodle.mode === k ? "checked" : ""}><div><b>${t}</b><small>${d}</small></div>${s.moodle.mode === k ? extra : ""}</label>`;
    const saved = Date.now() - S.csSaved < 4000;
    let skillNow = null;
    return `<div class="page-head"><div><h1>הגדרות הקורס</h1><p>${esc(c.name)}. ההגדרות חלות על כל ${n} ההגשות של הקורס, והבדיקה הולכת לפי המחוון, הסקיל וההגדרות האלה ביחד.</p></div>
        <span style="margin-inline-start:auto;display:flex;gap:10px;align-items:center">${saved ? `<span class="saved-note">${ICON.check}נשמר · המחוון והסקיל של ${n} ההגשות מתעדכנים</span>` : `<span class="muted" style="font-size:13px">נשמר לבד</span>`}${lgBtn("csScope")}</span></div>
      ${lgBox("csScope", true)}
      ${saved && (skillNow = courseAsgs().filter((a) => a.rubric === "approved").pop()) ? `<div class="notice ok" style="margin-bottom:12px">${ICON.check}<div>ההגדרות יחולו מהבדיקה הבאה. הסקיל של ${esc(skillNow.title)} ייבנה מחדש עם ההגדרות החדשות בפרסום הבא.</div></div>` : ""}
      <div class="tabs cs-tabs" role="tablist">
        <a class="tab" role="tab" href="#course-settings" aria-selected="${!free}">${ICON.sliders}ההגדרות</a>
        <a class="tab" role="tab" href="#course-free" aria-selected="${free}">${ICON.pen}במילים שלי (מלל חופשי)${s.free.rules.length ? `<span class="c">${s.free.rules.length}</span>` : ""}</a>
      </div>
      ${free ? freeTextHTML(c, s, n) : `<div class="cs-grid">
        ${panel("רמת הבדיקה", `<div class="panel-body"><div class="levels">
            ${lvl("lenient", "מקלה", "מורידים פחות מ\"רגיל\" על כל טעות.", true)}
            ${lvl("normal", "רגילה", "כמו עמודת \"רגיל\" במחוון.")}
            ${lvl("strict", "מחמירה", "כמו עמודת \"מחמיר\": רגיל + 1.")}</div></div>`, { lg: "csLevel" })}
        ${panel("ממה להתעלם", `<div class="panel-body tight">
            <div class="switch-row"><div><b>טעות חישוב</b><small>טעות חשבון באמצע דרך נכונה לא מורידה נקודות</small></div><label class="switch"><input type="checkbox" data-cs="ignoreCalc" ${s.ignoreCalc ? "checked" : ""} aria-label="להתעלם מטעות חישוב"><i></i></label></div>
            <div class="switch-row"><div><b>טעות בהעתקת השאלה</b><small>נתון שהועתק לא נכון מהשאלה: בודקים לפי מה שהסטודנט העתיק</small></div><label class="switch"><input type="checkbox" data-cs="ignoreCopy" ${s.ignoreCopy ? "checked" : ""} aria-label="להתעלם מטעות בהעתקת השאלה"><i></i></label></div>
          </div>`, { lg: "csIgnore" })}
        ${panel("הציון שמתפרסם במודל", `<div class="panel-body"><div class="md-opts">
            ${md("grade", "הציון של הבדיקה", "מה שהעבודה קיבלה לפי המחוון.")}
            ${md("fixed", "ציון קבוע לכל הגשה שהציון שלה לא 0", "כמו היום באלגברה לינארית: כל מי שהגיש עבודה שאינה 0 מקבל את אותו ציון.",
              `<div class="md-extra">ציון במודל: <input type="number" id="cs-fixed" data-cs="moodle.fixed" value="${esc(s.moodle.fixed)}" min="0" max="100" aria-label="הציון הקבוע"> <span class="muted">(למשל 100, או 1)</span></div>`)}
            ${md("share", "לפי החלק שהוגש", "לכל שאלה חלק שווה מהציון, כשהוגש ממנה סעיף אחד לפחות (כמו בהגשה 0).")}
            ${md("table", "טבלת המרה (כלל כללי)", "כל טווח של ציונים בבדיקה מקבל ציון במודל, כמו שתגדירו.",
              `<div class="map-rows">${s.moodle.table.map(([lo, hi, to], i) => `<div class="map-row">מ- <input type="number" id="map-${i}-0" data-map="${i}|0" value="${lo}" aria-label="מציון"> עד <input type="number" id="map-${i}-1" data-map="${i}|1" value="${hi}" aria-label="עד ציון"> <span class="arrow">←</span> במודל <input type="number" id="map-${i}-2" data-map="${i}|2" value="${to}" aria-label="ציון במודל">
                ${s.moodle.table.length > 1 ? `<button type="button" class="icon-act del" data-act="map-del" data-i="${i}" title="הסר שורה">${ICON.trash}</button>` : ""}</div>`).join("")}
                <div><button type="button" class="btn ghost small" data-act="map-add">${ICON.plus}שורה</button></div></div>`)}
            ${md("none", "רק הערות, בלי ציון", "הסטודנטים מקבלים את העבודה המסומנת עם ההערות, בלי ציון ובלי נקודות. שום ציון לא עולה למודל. הצוות עדיין רואה את הציונים באתר ובסטטיסטיקה.")}
          </div>
          <div class="example" style="margin-top:12px">נסו ציון: <input type="number" id="cs-try" value="${S.csTry}" min="0" max="100" aria-label="ציון לדוגמה"> בבדיקה ← <b>${moodleGrade(c.id, Number(S.csTry) || 0)}</b> במודל</div></div>`, { lg: "csMoodle", cls: "full" })}
        ${panel("נלמד מהבדיקה", `<div class="panel-body tight"><ul class="learned">
            ${s.learned.map((l) => S.csEditLearn === l.id
              ? `<li><div class="add-form" style="flex:1;margin:0"><textarea id="learn-edit" rows="2">${esc(l.text)}</textarea><div class="row"><button class="btn ghost small" data-act="learn-cancel">ביטול</button><button class="btn primary small" data-act="learn-save" data-id="${l.id}">שמור</button></div></div></li>`
              : `<li class="${l.on ? "" : "off"} ${S.csFresh === l.id ? "fresh" : ""}"><div class="lt">${esc(l.text)}<small><span class="src ${l.from.includes("ידנית") || l.from === "הוספה ידנית" ? "manual" : "dilemma"}">${esc(l.from)}</span>${esc(l.at)} · ${l.on ? "בתוקף" : "כבוי"}</small></div>
                <button class="icon-act" data-act="learn-edit" data-id="${l.id}" title="עריכה">${ICON.pen}</button><button class="icon-act del" data-act="learn-del" data-id="${l.id}" title="מחיקה">${ICON.trash}</button>
                <label class="switch"><input type="checkbox" data-learn-on="${l.id}" ${l.on ? "checked" : ""} aria-label="בתוקף"><i></i></label></li>`).join("") || `<li><span class="muted">עוד לא נלמד שום כלל בקורס הזה.</span></li>`}
          </ul>
          ${S.csAdd ? `<div class="add-form" style="margin-bottom:14px"><label for="learn-new">הגדרה חדשה לכל הקורס</label><textarea id="learn-new" rows="2" placeholder="למשל: מקבלים גם סימון [v]B לווקטור קואורדינטות"></textarea>
              <div class="row"><button class="btn ghost small" data-act="learn-add-cancel">ביטול</button><button class="btn primary small" data-act="learn-add">הוסף</button></div></div>`
            : `<div style="padding:4px 0 14px"><button class="btn secondary small" data-act="learn-add-open">${ICON.plus}הוספת הגדרה</button></div>`}</div>`,
          { lg: "csLearned", cls: "full", meta: `${s.learned.filter((l) => l.on).length} בתוקף` })}
      </div>`}`;
  }

  function freeTextHTML(c, s, n) {
    const f = s.free, draft = f.draft ?? f.text, dirty = draft !== f.text, qs = f.rules.filter((r) => r.kind === "question").length;
    const status = S.freeBusy ? "קורא את הטקסט ומתרגם לכללים…" : dirty ? "יש שינויים שעוד לא נשמרו" : f.at ? `נשמר ${f.at} · המחוון והסקיל של ${n} ההגשות עודכנו` : "עוד לא נכתב כלום";
    return `<div class="cs-grid">
      ${panel("מה אני מגדיר, במילים שלי", `<div class="panel-body">
          <p class="lead" style="margin:0 0 12px">כתבו כאן בחופשיות מה חשוב לכם בבדיקה של ${esc(c.name)}, כמו שהייתם מסבירים לבודק חדש. כל שורה היא הגדרה. אין צורך בניסוח מיוחד.</p>
          <textarea id="cs-free" class="free-text" rows="9" placeholder="למשל:&#10;מי שכתב את ההסבר במילים במקום בסימונים לא מאבד נקודות.&#10;בהגשה 3 לא להוריד על סדר השורות במטריצה.&#10;מה עושים עם מי שהגיש את הדף הלא נכון?">${esc(draft)}</textarea>
          <div class="free-foot"><span class="${dirty ? "warn-text" : "muted"}" id="free-status">${status}</span>
            ${dirty ? `<button class="btn ghost" data-act="free-undo">ביטול השינויים</button>` : ""}
            <button class="btn primary" data-act="free-save" ${S.freeBusy ? "disabled" : ""}>${S.freeBusy ? ICON.spin : ICON.check}${S.freeBusy ? "קורא ומבין…" : "שמור"}</button></div>
          <div class="ask-row"><button class="btn secondary" data-act="ask-claude" ${S.ask?.busy ? "disabled" : ""}>${S.ask?.busy ? ICON.spin : ICON.q}${S.ask?.busy ? "חושב…" : "Claude, מה הבנת?"}</button>
            <span class="muted" style="font-size:13px">Claude רואה רק את הטקסט והרשימה של ההגדרות הידועות, לא עבודות ולא שמות, ולא משנה שום דבר בעצמו. שום דבר לא נשמר כששואלים.</span>${lgBtn("csAsk")}</div>
          ${S.ask?.items ? `<ul class="free-rules ask-list">${S.ask.items.map((it, i) => `<li class="${it.kind}">
            <span class="fr-n">${i + 1}</span>
            <div class="fr-t">${esc(it.text)}<small><span class="tag ${it.kind === "unclear" ? "warn" : "ok"}">${KIND_TAG[it.kind]}</span>${it.kind === "setting"
              ? `${esc(it.label)} → <b>${esc(it.value)}</b> ${it.applied ? `<span class="tag ok">${ICON.check}הוחל בהגדרות</span>` : `<button type="button" class="btn secondary small" data-act="ask-apply" data-i="${i}">להחיל</button>`}`
              : it.kind === "unclear" ? esc(it.why) : "נשאר בטקסט, הבודק קורא אותו כמו שהוא"}</small></div></li>`).join("")}</ul>` : ""}
          ${lgBox("csAsk")}
        </div>`, { lg: "csFree", cls: "full" })}      ${panel("כך המערכת הבינה", `<div class="panel-body tight">${f.rules.length ? `<ul class="free-rules">${f.rules.map((r, i) => `<li class="${r.kind}">
            <span class="fr-n">${i + 1}</span>
            <div class="fr-t">${esc(r.text)}<small>${r.kind === "question"
              ? `<span class="tag warn">${ICON.q}לא ברור למערכת</span>תעלה כדילמה ביצירת המחוון של ההגשה הפתוחה`
              : `<span class="tag ok">${ICON.check}כלל בתוקף</span>חל על: ${esc(r.scope)}`}</small></div></li>`).join("")}</ul>`
          : `<div class="empty slim">כשתשמרו, כאן יופיע מה המערכת הבינה מכל שורה, כדי שתוכלו לוודא שהבינה נכון.</div>`}</div>`,
        { cls: "full", meta: f.rules.length ? `${f.rules.length - qs} כללים${qs ? ` · ${plural(qs, "שאלה אחת", "שאלות")} לדילמה` : ""}` : "" })}
    </div>`;
  }

  function sameView(title, desc) {
    return `<div class="page-head"><div><h1>${title}</h1><p>${desc}</p></div></div>
      ${panel(title, `<div class="panel-body"><div class="same-note">${ICON.q}<div><b>המסך הזה נשאר כמו היום.</b><br><span class="muted">באב-טיפוס הוא לא משתנה. השינוי היחיד במערכת כולה: החיבור למודל נעשה לבד, דרך התוסף Claude in Chrome, בלי רשימת מוכנות ובלי שלבים ידניים. כל משיכה והעלאה מתחילות בלחיצה אחת.</span></div></div></div>`, { lg: "same" })}`;
  }

  // ---------- הרשאות (כמו website/access.js: רק אדמין ומנהל קורס) ----------
  const ACTIONS = { init: "הקמה", add: "נוסף", change: "שונה", remove: "הוסר", transfer: "האדמין הועבר", forget_account: "חשבון אופס", first_sign_in: "כניסה ראשונה" };
  const OFFERED = ["editor", "manager", "admin"];
  const courseName = (id) => allCourses().find((c) => c.id === id)?.name || id;
  const admins = () => S.people.filter((p) => p.role === "admin");
  function accLog(action, email, extra = {}) {
    S.accLog.unshift({ at: "21/12 " + new Date().toTimeString().slice(0, 5), by: S.me, action, email, ...extra });
  }
  // מי מופיע במסך: לאדמין כולם; למנהל קורס רק בודקי התרגילים של הקורסים שלו (ומי שבודק בכל הקורסים)
  function accPeople() {
    if (isAdmin()) return S.people;
    const mine = me().courses;
    return S.people.filter((p) => ["editor", "viewer"].includes(p.role) && (!p.courses.length || p.courses.some((c) => mine.includes(c))));
  }
  function accCard(p) {
    const admin = isAdmin(), self = p.email === S.me, mine = admin ? null : me().courses;
    const rn = S.acc.rename === p.email;
    const roleLine = admin
      ? `<div class="acc-seg" role="radiogroup" aria-label="תפקיד">${[...OFFERED, ...(p.role === "viewer" ? ["viewer"] : [])].map((r) => `<button type="button" role="radio" aria-checked="${p.role === r}" class="${p.role === r ? "on" : ""}" data-act="acc-role" data-email="${p.email}" data-role="${r}">${ROLES[r]}</button>`).join("")}</div>`
      : `<b>${ROLES[p.role]}</b>${p.role === "viewer" ? ` <button type="button" class="acc-link" data-act="acc-role" data-email="${p.email}" data-role="editor">להפוך לבודק</button>` : ""}`;
    const chips = (admin ? allCourses() : allCourses().filter((c) => mine.includes(c.id)))
      .map((c) => `<button type="button" class="acc-chip ${p.courses.includes(c.id) ? "on" : ""}" aria-pressed="${p.courses.includes(c.id)}" data-act="acc-course" data-email="${p.email}" data-course-id="${c.id}">${esc(c.name)}</button>`).join("");
    const coursesLine = p.role === "admin" ? `<span class="acc-hint">אדמין עובד בכל הקורסים.</span>`
      : !admin && !p.courses.length ? `<span class="acc-hint">בודק בכל הקורסים. רק האדמין משנה אותו.</span>`
      : `<div class="acc-chips">${chips}${admin ? `<button type="button" class="acc-chip ${p.courses.length ? "" : "on"}" aria-pressed="${!p.courses.length}" data-act="acc-all" data-email="${p.email}">כל הקורסים</button>` : ""}</div>
        ${!admin && p.courses.some((c) => !mine.includes(c)) ? `<span class="acc-hint">בודק גם בקורס אחר, שלא אתה מנהל.</span>` : ""}`;
    return `<article class="acc-person ${self ? "me" : ""}">
        <header>${rn ? `<span class="acc-rename"><input id="acc-name" value="${esc(p.name)}" aria-label="שם חדש"><button class="btn primary small" data-act="acc-rename-save" data-email="${p.email}">שמור</button><button class="btn ghost small" data-act="acc-rename-cancel">ביטול</button></span>`
          : `<b>${esc(p.name)}</b>${self ? ` <span class="muted">(אני)</span>` : ""}<button type="button" class="acc-link" data-act="acc-rename" data-email="${p.email}">שינוי שם</button>`}
          <span class="acc-email" dir="ltr">${esc(p.email)}</span></header>
        <div class="acc-line"><span class="acc-label">תפקיד</span><div>${roleLine}<p class="acc-hint">${ROLE_TEXT[p.role]}</p></div></div>
        <div class="acc-line"><span class="acc-label">${p.role === "manager" ? "אילו קורסים מנהל" : "באילו קורסים"}</span><div>${coursesLine}</div></div>
        <footer><span class="acc-state ${p.signedIn ? "in" : ""}">${p.signedIn ? "כבר נכנס למערכת" : "עוד לא נכנס"}</span>
          ${admin && !self && p.role !== "admin" ? `<button type="button" class="acc-link" data-act="acc-transfer" data-email="${p.email}" title="האדם הזה יהיה האדמין, ואתה תהיה בודק תרגילים">העבר אליו את האדמין</button>` : ""}
          ${admin && p.signedIn && !self ? `<button type="button" class="acc-link" data-act="acc-forget" data-email="${p.email}" title="רק כשהכתובת עברה לחשבון Google אחר">אפס חשבון</button>` : ""}
          ${self ? "" : `<button type="button" class="btn danger small" data-act="acc-remove" data-email="${p.email}">${admin ? "הסר מהמערכת" : "הורד מהקורסים שלי"}</button>`}</footer>
      </article>`;
  }
  function accessView() {
    const admin = isAdmin(), m = me(), D = S.acc.draft, list = accPeople();
    const myC = admin ? allCourses() : allCourses().filter((c) => m.courses.includes(c.id));
    const add = `<div class="acc-add">
        <div class="acc-fields">
          <div class="field"><label for="acc-email">המייל האוניברסיטאי שלו</label><input id="acc-email" dir="ltr" placeholder="name@example.com" value="${esc(D.email)}" autocomplete="off"></div>
          <div class="field"><label for="acc-dname">שם שיוצג</label><input id="acc-dname" placeholder="למשל: נועם כהן" value="${esc(D.name)}" autocomplete="off"></div>
        </div>
        ${admin ? `<div class="acc-line"><span class="acc-label">תפקיד</span><div class="acc-seg" role="radiogroup" aria-label="תפקיד">${OFFERED.map((r) => `<button type="button" role="radio" aria-checked="${D.role === r}" class="${D.role === r ? "on" : ""}" data-act="acc-draft-role" data-role="${r}">${ROLES[r]}</button>`).join("")}</div></div>` : ""}
        ${D.role === "admin" ? "" : `<div class="acc-line"><span class="acc-label">באילו קורסים</span><div><div class="acc-chips">${myC.map((c) => `<button type="button" class="acc-chip ${D.courses.includes(c.id) ? "on" : ""}" aria-pressed="${D.courses.includes(c.id)}" data-act="acc-draft-course" data-course-id="${c.id}">${esc(c.name)}</button>`).join("")}</div>
          <p class="acc-hint">${admin ? "בלי בחירה: כל הקורסים." : myC.length > 1 ? "בלי בחירה: כל הקורסים שלך." : ""}</p></div></div>`}
        ${S.acc.err ? `<p class="auth-note bad" role="alert">${esc(S.acc.err)}</p>` : ""}
        <div class="acc-go"><button class="btn primary" data-act="acc-add">${ICON.plus}הוסף</button><span class="acc-hint">הכול ניתן לשינוי בכל רגע, בכרטיס שלו למטה.</span></div>
        ${admin ? `<p class="acc-hint">${ICON.warn} צעד שני: מוסיפים את המייל גם ב-Google Cloud (Test users). בלי זה Google חוסם את הכניסה.</p>` : ""}
      </div>`;
    const C = S.acc.course;
    const newCourse = admin ? `<details class="acc-panel"><summary>קורס חדש</summary><div class="acc-add">
        <div class="acc-fields">
          <div class="field"><label for="nc-name">שם הקורס בעברית</label><input id="nc-name" value="${esc(C.name)}" placeholder="למשל: מבוא להסתברות"></div>
          <div class="field"><label for="nc-folder">שם התיקייה באנגלית</label><input id="nc-folder" dir="ltr" value="${esc(C.folder || "")}" placeholder="Probability"></div>
          <div class="field"><label for="nc-manager">המייל של מנהל הקורס (אפשר גם אחר כך)</label><input id="nc-manager" dir="ltr" value="${esc(C.manager)}" placeholder="name@example.com"></div>
        </div>
        <div class="acc-go"><button class="btn primary" data-act="acc-new-course">צור קורס</button><span class="acc-hint">נוצרת תיקייה ריקה לקורס בתיקייה המשותפת. המטלות שלו נוצרות במשיכה הראשונה.</span></div>
      </div></details>` : "";
    const log = admin ? `<details class="acc-panel"><summary>יומן השינויים (${S.accLog.length})</summary><div class="table-wrap"><table class="acc-table">
        <thead><tr><th>מתי</th><th>מי שינה</th><th>מה</th><th>את מי</th><th>תפקיד</th></tr></thead><tbody>
        ${S.accLog.map((l) => `<tr><td class="num">${esc(l.at)}</td><td>${l.by === "setup" ? "הקמה" : esc(person(l.by)?.name || l.by)}</td><td>${ACTIONS[l.action] || l.action}</td>
          <td>${esc(person(l.email)?.name || l.email)}</td><td>${l.to ? `${l.from ? `${ROLES[l.from]} ← ` : ""}${ROLES[l.to] || ""}` : "—"}</td></tr>`).join("")}
        </tbody></table></div></details>` : "";
    return `<div class="page-head"><div><h1>הרשאות</h1>
        <p>${admin ? "נכנס למערכת רק מי שמופיע כאן, עם חשבון Google של הכתובת הזאת. לוחצים על תפקיד או קורס כדי לשנות, והשינוי נשמר מיד."
          : `הבודקים של ${myC.map((c) => esc(c.name)).join(" ושל ")}. רק מי שמופיע כאן נכנס לקורס, עם חשבון Google של הכתובת הזאת.`}</p></div>
        <span style="margin-inline-start:auto">${lgBtn("access")}</span></div>${lgBox("access", true)}
      ${panel(admin ? "הוספת אדם" : "הוספת בודק תרגילים", add)}
      ${newCourse}
      <h2 class="acc-title">${admin ? "מי במערכת" : "הבודקים שלי"} (${list.length})</h2>
      <div class="acc-list">${list.map(accCard).join("") || `<div class="empty">עוד אין בודקים בקורסים שלך.</div>`}</div>
      ${log}`;
  }
  // אישור לפני פעולה רגישה, בחלון של האב-טיפוס עצמו (במערכת: confirm של הדפדפן)
  function confirmHTML() {
    const C = S.confirm;
    return `<div class="modal" role="dialog" aria-modal="true" aria-labelledby="cf-title">
        <div class="modal-head"><div><h2 id="cf-title">${esc(C.title)}</h2></div></div>
        <div class="modal-body"><p style="margin:0">${esc(C.text)}</p></div>
        <div class="modal-foot"><button class="btn secondary" data-act="cf-no">ביטול</button><button class="btn ${C.danger ? "danger" : "primary"}" data-act="cf-yes">${esc(C.yes)}</button></div></div>`;
  }
  // ---------- חלון עריכת הקורסים (עריכת קורסים בהקורסים שלי) ----------
  const cwCourse = () => (S.cw.cid && S.cw.cid !== "new" ? course(S.cw.cid) : null);
  const cwRows = () => [...S.years, nextYear()];
  const cwNum = (v) => (v === "" || v == null ? null : Number(v));
  const asgRange = (a, b) => (a === b ? `Assignment ${a}` : `Assignment ${a}–${b}`);
  function cwCheck() {
    const W = S.cw, c = cwCourse(), out = { lines: [], errs: [], ok: false };
    const keys = Object.keys(W.cells).filter((k) => W.cells[k]).sort();
    if (!W.cid) out.errs.push("בחרו קורס, או קורס חדש.");
    if (W.cid === "new") {
      const heb = W.heb.trim(), eng = W.eng.trim();
      if (!heb) out.errs.push("כתבו שם בעברית.");
      if (!eng) out.errs.push("כתבו שם באנגלית (שם התיקייה).");
      else if (!/^[A-Za-z0-9 -]+$/.test(eng)) out.errs.push("השם באנגלית: אותיות, ספרות, רווחים ומקף בלבד.");
      const dup = allCourses().find((x) => (heb && x.name === heb) || (eng && x.folder.toLowerCase() === eng.toLowerCase()));
      if (dup) out.errs.push(`כבר יש קורס כזה (${dup.name} · ${dup.folder}): אפשר לבחור אותו מהרשימה.`);
    }
    if (!keys.length) out.errs.push("סמנו לפחות שנה וסמסטר אחד.");
    const total = cwNum(W.count);
    keys.forEach((k) => {
      const n = cwNum(W.over[k]) ?? total, ex = c?.periods?.[k], isNewYear = !S.years.includes(k.split("/")[0]);
      const label = periodName(k);
      if (n == null || !Number.isInteger(n) || n < 1 || n > 15) { out.errs.push(`${label}: כמה מטלות? מספר בין 1 ל-15.`); return; }
      if (ex) {
        if (n <= ex.count) { out.errs.push(`${label}: אפשר רק להגדיל: שום דבר לא נמחק (יש ${ex.count}).`); return; }
        out.lines.push({ k, n, text: `${label} — יתווספו ${asgRange(ex.start + ex.count, ex.start + n - 1)}` });
      } else out.lines.push({ k, n, text: `${label} — קורס חדש, ${asgRange(W.start, W.start + n - 1)}${isNewYear ? " · שנה חדשה: נפתחת עם שלושת הסמסטרים" : ""}` });
    });
    out.ok = !out.errs.length && out.lines.length > 0;
    return out;
  }
  function cwHTML() {
    const W = S.cw, c = cwCourse(), chk = cwCheck(), anyNew = Object.keys(W.cells).some((k) => W.cells[k] && !c?.periods?.[k]);
    const cell = (y, m) => {
      const k = periodKey(y, m), ex = c?.periods?.[k], on = !!W.cells[k];
      return `<td><label class="cw-cell ${on ? "on" : ""}"><input type="checkbox" data-cw-cell="${k}" ${on ? "checked" : ""}> ${ex ? `קיים · ${ex.count} מטלות` : "לפתוח"}</label>
        ${on ? `<input type="number" class="cw-over" min="1" max="15" data-cw-over="${k}" id="cw-over-${y}-${m}" value="${esc(W.over[k] ?? "")}" placeholder="${esc(W.count || "כמה")}" aria-label="כמה מטלות ב-${periodName(k)}">` : ""}</td>`;
    };
    return `<div class="modal" role="dialog" aria-modal="true" aria-label="עריכת קורסים" style="width:min(720px,100%)">
      <div class="modal-head"><div><h2>עריכת קורסים</h2><p>פותחים קורס בשנה וסמסטר, או מגדילים את מספר המטלות. שום דבר לא נמחק.</p></div>
        <span style="margin-inline-start:auto;display:flex;gap:8px;align-items:center">${lgBtn("courses-edit")}<button class="icon-act" data-act="cw-close" aria-label="סגירה">${ICON.close}</button></span></div>
      <div class="modal-body">${lgBox("courses-edit", true)}
        <div><b>הקורס</b><div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:6px">
          <select id="cw-course"><option value="">בחרו קורס…</option>${allCourses().map((x) => `<option value="${x.id}" ${W.cid === x.id ? "selected" : ""}>${esc(x.name)} · ${esc(x.folder)}</option>`).join("")}<option value="new" ${W.cid === "new" ? "selected" : ""}>קורס חדש</option></select>
          ${W.cid === "new" ? `<input id="cw-heb" placeholder="שם בעברית (מה שמוצג באתר)" value="${esc(W.heb)}"><input id="cw-eng" dir="ltr" placeholder="Calculus 1" value="${esc(W.eng)}" aria-label="שם באנגלית (שם התיקייה)">`
            : c ? `<span class="muted">עברית: <b>${esc(c.name)}</b> · תיקייה: <b dir="ltr">${esc(c.folder)}</b> (נעולים: לקורס אותו שם בכל שנה)</span>` : ""}</div></div>
        <div><b>באילו שנים וסמסטרים</b>
          <table class="cw-grid"><thead><tr><th></th>${Object.values(SEMS).map((v) => `<th>${v}</th>`).join("")}</tr></thead><tbody>
            ${cwRows().map((y) => `<tr><th>${y}${S.years.includes(y) ? "" : " (שנה חדשה)"}</th>${Object.keys(SEMS).map((m) => cell(y, m)).join("")}</tr>`).join("")}</tbody></table></div>
        <div style="display:flex;gap:18px;flex-wrap:wrap;align-items:center"><label><b>כמה מטלות</b> (1–15, סך הכול) <input type="number" id="cw-count" min="1" max="15" value="${esc(W.count)}" style="width:80px"></label>
          ${anyNew ? `<span>המספור מתחיל ב-<label><input type="radio" name="cw-start" data-cw-start="0" ${W.start === 0 ? "checked" : ""}> 0</label> <label><input type="radio" name="cw-start" data-cw-start="1" ${W.start === 1 ? "checked" : ""}> 1</label></span>` : ""}</div>
        <div class="cw-prev"><b>מה ייפתח</b>${chk.lines.length ? `<ul>${chk.lines.map((l) => `<li>${esc(l.text)}</li>`).join("")}</ul>` : `<p class="muted" style="margin:4px 0">עוד אין מה לפתוח.</p>`}
          ${chk.errs.length ? `<ul class="cw-err">${chk.errs.map((e) => `<li>${esc(e)}</li>`).join("")}</ul>` : ""}</div>
      </div>
      <div class="modal-foot"><button class="btn secondary" data-act="cw-close">ביטול</button><button class="btn primary" data-act="cw-save" ${chk.ok ? "" : "disabled"}>שמירה</button></div></div>`;
  }
  function cwSave() {
    const W = S.cw, chk = cwCheck();
    if (!chk.ok) return;
    let c = cwCourse();
    if (!c) {
      const id = `x${PD.courses.length + 1}`, f = W.eng.trim();
      c = { id, name: W.heb.trim(), students: 0, folder: f, short: f.toLowerCase().split(" ")[0], periods: {} };
      PD.courses.push(c);
      S.settings[id] = { ...clone(S.settings.calc), learned: [], free: { at: null, text: "", rules: [] } };
    }
    const msgs = chk.lines.map((l) => {
      const [y] = l.k.split("/"), ex = c.periods[l.k];
      if (!S.years.includes(y)) S.years.push(y);
      if (ex) { const add = l.n - ex.count; ex.count = l.n; return `${add === 1 ? "נפתחה מטלה אחת" : `נפתחו ${add} מטלות`} ב-${periodName(l.k)}`; }
      c.periods[l.k] = { count: l.n, start: W.start };
      return `נפתח הקורס ${c.name} ב-${periodName(l.k)} עם ${l.n} מטלות`;
    });
    ensureAsgs(c);
    S.cw = null; render();
    msgs.forEach((m, i) => setTimeout(() => toast(m), i * 250));
  }
  const ask = (title, text, yes, run, danger = false) => { S.confirm = { title, text, yes, run, danger }; render(); };
  // שגיאה בכרטיס: הודעה קצרה, כמו המערכת
  const accErr = (msg) => toast(msg, ICON.warn);

  function accAction(act, el) {
    const p = el.dataset.email ? person(el.dataset.email) : null, D = S.acc.draft;
    switch (act) {
      case "acc-role": {
        const to = el.dataset.role;
        if (!p || p.role === to) return;
        if (p.role === "admin" && admins().length <= 1) return accErr("זה האדמין האחרון. קודם ממנים אדמין אחר, ואז אפשר לשנות אותו.");
        const go = () => { accLog("change", p.email, { from: p.role, to }); p.role = to; if (to === "admin") p.courses = []; else if (!p.courses.length && to === "manager") p.courses = []; render(); toast("נשמר"); };
        if (to === "admin") return ask("אדמין חדש", `להפוך את ${p.name} לאדמין? אדמין רואה ועושה הכול בכל הקורסים, ויכול לשנות הרשאות, גם את שלך.`, "כן, להפוך לאדמין", go);
        if (p.email === S.me) return ask("התפקיד שלך", `לשנות את התפקיד שלך ל${ROLES[to]}? אחרי השינוי לא תוכל/י להחזיר אותו בעצמך.`, "כן, לשנות", go);
        return go();
      }
      case "acc-course": {
        const id = el.dataset.courseId, has = p.courses.includes(id);
        if (has && p.courses.length === 1) return accErr(isAdmin() ? 'זה הקורס האחרון שלו. כדי להוציא אותו לוחצים על "הסר מהמערכת".' : 'זה הקורס האחרון שלו. כדי להוציא אותו לוחצים על "הורד מהקורסים שלי".');
        p.courses = has ? p.courses.filter((c) => c !== id) : [...p.courses, id];  // מ"כל הקורסים" לחיצה על קורס = רק הקורס הזה
        accLog("change", p.email); render(); toast("נשמר"); return;
      }
      case "acc-all": if (!p.courses.length) return; p.courses = []; accLog("change", p.email); render(); toast("נשמר"); return;
      case "acc-rename": S.acc.rename = p.email; render(); $("#acc-name")?.focus(); return;
      case "acc-rename-cancel": S.acc.rename = null; render(); return;
      case "acc-rename-save": { const v = $("#acc-name").value.trim(); if (!v) return; p.name = v; S.acc.rename = null; accLog("change", p.email); render(); toast("השם שונה"); return; }
      case "acc-remove": {
        if (p.role === "admin" && admins().length <= 1) return accErr("זה המנהל האחרון. קודם ממנים מנהל אחר, ואז אפשר להסיר אותו.");
        if (!isAdmin()) {
          const mine = me().courses, rest = p.courses.filter((c) => !mine.includes(c));
          return ask("הורדה מהקורסים שלך", `להוריד את ${p.name} מהקורסים שלך?${rest.length ? " בשאר הקורסים שלו הוא נשאר." : " זה כל מה שיש לו: הכניסה שלו תיחסם מיד."}`, "כן, להוריד", () => {
            if (rest.length) { p.courses = rest; accLog("change", p.email); } else { S.people = S.people.filter((x) => x !== p); accLog("remove", p.email); }
            render(); toast(rest.length ? "נשמר" : "הוסר מהמערכת");
          }, true);
        }
        return ask("הסרה מהמערכת", `להסיר את ${p.name} מהמערכת? הכניסה שלו תיחסם מיד. אפשר להוסיף אותו שוב בכל רגע.`, "כן, להסיר", () => { S.people = S.people.filter((x) => x !== p); accLog("remove", p.email); render(); toast("הוסר מהמערכת"); }, true);
      }
      case "acc-forget": return ask("איפוס חשבון", `לאפס את החשבון של ${p.name}? רק כשהכתובת עברה לחשבון Google אחר. בכניסה הבאה שלו החשבון החדש יירשם.`, "כן, לאפס", () => { p.signedIn = false; accLog("forget_account", p.email); render(); toast("החשבון אופס"); });
      case "acc-transfer": return ask("העברת האדמין", `אחרי ההעברה ${p.name} יהיה האדמין, ואתה תהיה בודק תרגילים. אפשר לבקש ממנו להחזיר.`, "כן, להעביר", () => {
        const m = person(S.me); accLog("transfer", p.email, { to: "admin" }); p.role = "admin"; p.courses = []; m.role = "editor"; m.courses = m.courses.length ? m.courses : ["la"]; S.roleAs = null; render(); toast("האדמין הועבר");
      });
      case "acc-draft-role": D.role = el.dataset.role; render(); return;
      case "acc-draft-course": { const id = el.dataset.courseId; D.courses = D.courses.includes(id) ? D.courses.filter((c) => c !== id) : [...D.courses, id]; render(); return; }
      case "acc-add": {
        D.email = $("#acc-email").value.trim().toLowerCase(); D.name = $("#acc-dname").value.trim();
        if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(D.email)) { S.acc.err = "צריך מייל מלא, למשל name@example.com."; render(); return; }
        if (person(D.email)) { S.acc.err = "המייל הזה כבר ברשימה. משנים אותו בכרטיס שלו למטה."; render(); return; }
        const role = isAdmin() ? D.role : "editor";
        const courses = role === "admin" ? [] : D.courses.length ? D.courses : isAdmin() ? [] : [...me().courses];
        S.people.push({ email: D.email, name: D.name || D.email.split("@")[0], hi: "שלום", role, courses, signedIn: false });
        accLog("add", D.email, { to: role });
        S.acc.draft = { email: "", name: "", role: "editor", courses: [] }; S.acc.err = ""; render(); toast("נוסף למערכת"); return;
      }
      case "acc-new-course": {
        const C = { name: $("#nc-name").value.trim(), folder: $("#nc-folder").value.trim(), manager: $("#nc-manager").value.trim().toLowerCase() };
        S.acc.course = C;
        if (!C.name || !/^[A-Za-z0-9 ]+$/.test(C.folder)) { toast("צריך שם בעברית ושם תיקייה באותיות אנגליות.", ICON.warn); return; }
        const id = `n${S.newCourses.length + 1}`;
        S.newCourses.push({ id, name: C.name, folder: C.folder, students: 0, short: C.folder.toLowerCase().split(" ")[0] });
        if (C.manager) {
          const m = person(C.manager);
          if (m) { if (m.role !== "admin") { m.courses = m.courses.length ? [...m.courses, id] : [id]; if (m.role === "editor") m.role = "manager"; } }
          else S.people.push({ email: C.manager, name: C.manager.split("@")[0], hi: "שלום", role: "manager", courses: [id], signedIn: false });
          accLog(m ? "change" : "add", C.manager, { to: "manager" });
        }
        S.acc.course = { name: "", folder: "", manager: "" }; render(); toast(`הקורס "${C.name}" נוצר`); return;
      }
    }
  }

  // ---------- ניווט ----------
  const VIEWS = {
    courses: coursesView, course: courseView, home: homeView, pull: pullView, rubric: rubricView, grade: gradeView, review: reviewView,
    "course-settings": courseSettingsView, "course-free": courseSettingsView,
    stats: () => sameView("סטטיסטיקה", "הנתונים המלאים של כל המטלות."),
    runs: () => sameView("יומן פעילות", "מי עשה מה ומתי."),
    connections: () => sameView("חיבורים והגדרות", "איך המערכת בנויה ומה מחובר עכשיו."),
    access: accessView,
  };
  const route = () => { const r = location.hash.replace(/^#/, ""); return VIEWS[r] ? r : "courses"; };
  // מסך שאין עליו הרשאה: אותו עמוד כמו במערכת (website/auth.js)
  const deniedView = () => `<div class="page-head"><div><h1>אין הרשאה למסך הזה</h1><p>ההרשאות שלך לא כוללות את המסך הזה. האדמין או מנהל הקורס יכולים להוסיף אותן.</p></div></div>
      <a class="btn secondary" href="#courses">← לקורסים שלי</a>`;
  const ACC_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="9" cy="8" r="3.2"/><path d="M3 19c.6-3.4 3-5 6-5s5.4 1.6 6 5M16 11l2 2 3.5-4"/></svg>';

  function renderNav() {
    const A = cur(), done = stageDone(A), r = route();
    const item = (href, icon, text, extra = "") => `<a href="#${href}" ${r === href ? 'aria-current="page"' : ""} ${extra}>${icon}${text}</a>`;
    $("#nav").innerHTML = `${item("courses", ICON.grid, "הקורסים שלי")}
      ${item("home", ICON.dash, "לוח בקרה")}
      <p class="nav-group">מסלול הבדיקה · ${esc(A.title.split(" - ")[0])}</p>
      ${STAGES.map(([k, name, href], i) => `<a href="#${href}" class="nav-stage ${done[k] ? "done" : ""}" ${r === href ? 'aria-current="page"' : ""}>
        <span class="nav-step">${done[k] ? ICON.check : `<span>${i + 1}</span>`}</span>${name.replace(" למודל", "")}
        ${k === "review" && A.graded ? `<span class="nav-badge warn">${works(A).filter((w) => !w.seen).length || ""}</span>` : k === "rubric" && rb(A).phase === "dilemmas" ? `<span class="nav-badge warn">${rb(A).dilemmas.filter((d) => !d.answer).length || ""}</span>` : ""}</a>`).join("")}
      <p class="nav-group">הקורס</p>
      ${item("course", ICON.book, "ההגשות של הקורס")}
      ${staff() ? item("course-settings", ICON.sliders, "הגדרות הקורס", r === "course-free" ? 'aria-current="page"' : "") : ""}
      <p class="nav-group">מערכת</p>
      ${item("stats", ICON.chart, "סטטיסטיקה")}${staff() ? item("runs", ICON.clock, "יומן פעילות") + item("connections", ICON.sliders, "חיבורים והגדרות") : ""}
      ${manages() ? item("access", ACC_ICON, "הרשאות") : ""}`;
    // צופה: שלבי המסלול נראים, אבל רק לקריאה (הכפתורים בלוח הבקרה כבויים, והמסכים עצמם חסומים)
    if (!can()) $("#nav").querySelectorAll(".nav-stage").forEach((a) => { a.removeAttribute("href"); a.classList.add("off"); a.title = NO_RIGHT; });
    const m = me(), real = person(S.me).role;
    $("#me").innerHTML = `<div class="me-row"><span class="avatar">${esc(initials(m.name))}</span><span class="me-text"><b>${esc(m.name)}</b><small>${ROLES[m.role]} · <span dir="ltr">${esc(m.email)}</span></small></span>
        <button type="button" class="link" data-act="logout">התנתקות</button></div>
      <div class="proto-aid role-as"><span class="aid-tag">אב-טיפוס</span><span>לראות כמו:</span>
        <div class="seg-mini" role="radiogroup" aria-label="לראות כמו">${["admin", "manager", "editor", "viewer"].map((r) => `<button type="button" role="radio" aria-checked="${m.role === r}" data-act="role-as" data-role="${r}">${ROLES[r]}</button>`).join("")}</div>
        <small>${m.role === "admin" ? "כל הקורסים" : `הקורסים: ${myCourses().map((c) => esc(c.name)).join(", ") || "אין"}`}${S.roleAs && S.roleAs !== real ? ` · <button type="button" class="link" data-act="role-as" data-role="${real}">חזרה ל${ROLES[real]}</button>` : ""}</small></div>`;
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
    cs.innerHTML = myCourses().map((c) => `<option value="${c.id}" ${c.id === S.courseId ? "selected" : ""}>${esc(c.name)}</option>`).join("");
    as.innerHTML = courseAsgs().map((a) => `<option value="${a.id}" ${a.id === S.assignmentId ? "selected" : ""}>${esc(a.title)}</option>`).join("");
  }

  function renderModal() {
    const md = $("#modal"), ae = document.activeElement, keepM = ae && ae.id && md.contains(ae) ? { id: ae.id, s: ae.selectionStart, e: ae.selectionEnd } : null;
    md.hidden = !S.modal && !S.confirm && !S.cw;
    md.innerHTML = S.confirm ? confirmHTML() : S.cw ? cwHTML() : S.modal ? uploadModalHTML() : "";
    if (keepM) { const el = document.getElementById(keepM.id); if (el) { el.focus({ preventScroll: true }); try { el.setSelectionRange(keepM.s, keepM.e); } catch {} } }
  }
  let lastView = "";
  function render() {
    const signed = !!me();
    $("#login").hidden = signed;
    $("#shell").hidden = !signed;
    $("#logic-all").setAttribute("aria-pressed", S.logicAll);
    if (!signed) { $("#login").innerHTML = loginHTML(); return; }
    // קורס שאינו שלך לא נפתח: עוברים לקורס הראשון שלך
    if (!myCourseIds().includes(S.courseId) && myCourses().length) { S.courseId = myCourses()[0].id; S.assignmentId = currentOf(S.courseId).id; S.work = null; }
    const main = $("#main"), ae = document.activeElement;
    const keep = ae && ae.id && main.contains(ae) ? { id: ae.id, s: ae.selectionStart, e: ae.selectionEnd } : null;
    const view = `${route()}|${S.assignmentId}|${S.work ? S.work.id : ""}`, y = window.scrollY;
    const r = route(), m = me();
    main.innerHTML = !myCourses().length && !["courses", "access"].includes(r) ? coursesView() : routeOk(r) ? VIEWS[r]() : deniedView();
    $("#who").innerHTML = `<b>${esc(m.name)}</b> · ${ROLES[m.role]}`;
    if (view === lastView) window.scrollTo({ top: y, behavior: "instant" });
    else window.scrollTo({ top: 0, behavior: "instant" });
    lastView = view;
    renderNav();
    renderPickers();
    renderModal();
    if (keep) { const el = document.getElementById(keep.id); if (el) { el.focus({ preventScroll: true }); try { el.setSelectionRange(keep.s, keep.e); } catch {} } }
    requestAnimationFrame(layoutMarks);
  }

  // הסימונים האדומים על שורה בכתב יד: מודדים את השורה בדף, כדי שהמסגרת תשב עליה בכל רוחב מסך
  function layoutMarks() {
    $$(".paper").forEach((paper) => {
      const pr = paper.getBoundingClientRect();
      if (!pr.width) return;
      $$(".mk[data-line]", paper).forEach((mk) => {
        const hl = $(`.hl[data-li="${mk.dataset.line}"]`, paper);
        if (!hl) return;
        const r = hl.getBoundingClientRect(), a = Number(mk.dataset.a), b = Number(mk.dataset.b);
        const x0 = r.left - pr.left + a * r.width - 5, x1 = r.left - pr.left + b * r.width + 5;
        Object.assign(mk.style, { left: `${(100 * x0) / pr.width}%`, width: `${(100 * (x1 - x0)) / pr.width}%`, top: `${(100 * (r.top - pr.top - 4)) / pr.height}%`, height: `${(100 * (r.height + 8)) / pr.height}%` });
      });
    });
  }
  const ro = new ResizeObserver(() => layoutMarks());
  ro.observe(document.body);

  // ---------- פעולות מדומות ----------
  function doPull(A) {
    if (S.pullRun[A.id]) return;
    S.pullRun[A.id] = { step: 0 };
    render();
    const tick = () => {
      const run = S.pullRun[A.id];
      if (run.step < 3) { run.step++; render(); setTimeout(tick, 800); return; }
      const before = A.pulled, extra = A.closed ? 0 : 4;
      setCounts(A, { submitted: Math.min(course(A.courseId).students, A.submitted + extra), pulled: Math.min(course(A.courseId).students, A.submitted + extra) });
      delete S.pullRun[A.id];
      render();
      toast(A.pulled > before ? `נמשכו ${A.pulled - before} הגשות חדשות. המערכת התחברה למודל לבד, דרך התוסף.` : "אין הגשות חדשות. הכל כבר בתיקייה.");
    };
    setTimeout(tick, 900);
  }
  function doBuild(A) {
    const R = rb(A);
    R.phase = "building"; R.buildStep = 0;
    render();
    const tick = () => {
      if (R.phase !== "building") return;
      if (R.buildStep < BUILD_STEPS - 1) { R.buildStep++; render(); setTimeout(tick, 800); return; }
      R.phase = "dilemmas"; R.ver = 1;
      if (!R.dilemmas.length) R.dilemmas = PD.dilemmas.la7.map((d) => ({ ...d, pick: null, other: "", answer: null }));
      render();
      toast(`המחוון נבנה. ${R.dilemmas.length} דילמות מחכות להכרעה שלך.`);
    };
    setTimeout(tick, 800);
  }
  // "אישור": נועלים את המחוון ובונים ממנו את סקיל הבדיקה, ואז הוא מאושר
  function doPublish(A) {
    const R = rb(A);
    R.phase = "publishing"; R.pubStep = 0; render();
    const tick = () => {
      if (R.phase !== "publishing") return;
      if (R.pubStep < 3) { R.pubStep++; render(); setTimeout(tick, 700); return; }
      R.phase = "approved"; R.approvedAt = "21/12 10:40"; R.approvedBy = me().name;
      setCounts(A, { rubric: "approved" }); render();
      toast(`המחוון אושר, וסקיל הבדיקה ${skillName(A)} מוכן.`);
    };
    setTimeout(tick, 700);
  }
  function doGrade(A) {
    const total = A.pulled - A.graded;
    if (!total || S.gradeRun[A.id]) return;
    S.gradeRun[A.id] = { done: 0, total };
    render();
    const step = Math.max(1, Math.ceil(total / 14));
    const tick = () => {
      const run = S.gradeRun[A.id];
      run.done = Math.min(total, run.done + step);
      if (run.done < total) { render(); setTimeout(tick, 220); return; }
      delete S.gradeRun[A.id];
      setCounts(A, { graded: A.pulled });
      delete S.works[A.id];
      render();
      toast(`הבדיקה הסתיימה: ${A.graded} עבודות. אפשר לעבור לסקירה.`);
    };
    setTimeout(tick, 400);
  }
  function doUpload() {
    const M = S.modal, A = asg(M.aid), V = rvState(A), W = works(A);
    const pick = { all: W, seen: W.filter((w) => w.seen), sel: W.filter((w) => V.sel[w.id]) }[M.pick];
    M.phase = "run"; M.step = 0; M.n = pick.length;
    render();
    const tick = () => {
      if (!S.modal) return;
      if (M.step < 3) { M.step++; render(); setTimeout(tick, 900); return; }
      pick.forEach((w) => (w.uploaded = true));
      setCounts(A, { uploaded: W.filter((w) => w.uploaded).length });
      M.phase = "done";
      render();
    };
    setTimeout(tick, 900);
  }

  function openWork(A, id, from) {
    const ids = from === "sample" ? samples(A).map((w) => w.id) : (() => { const v = visible(A).map((w) => w.id); return v.includes(id) ? v : works(A).map((w) => w.id); })();
    S.work = { aid: A.id, id, from, ids };
    S.edit = null; S.placing = false; S.selMark = null;
    if (from === "sample") location.hash = "#rubric";
    render();
  }
  const curWork = () => { const A = asg(S.work.aid); return (S.work.from === "sample" ? samples(A) : works(A)).find((w) => w.id === S.work.id); };
  // שינוי בעבודה: בעבודה לדוגמה הוא נכנס למחוון כהכרעה, ובסקירה הוא מעדכן את המחוון ואת הסקיל ברקע
  function afterWorkChange(msg, dec) {
    const A = asg(S.work.aid), w = curWork();
    w.edited = true;
    if (S.work.from === "sample") {
      const R = rb(A);
      R.changes++;
      if (dec) R.decisions.push({ id: `s${Date.now()}`, src: "sample", q: dec.q, text: `${dec.text} (עבודה ${w.id})` });
      rbUpdate(A, `${msg} נכנס למחוון ולסקיל.`);
    } else {
      render();
      toast(`${msg} הציון וה-PDF עודכנו, והמחוון והסקיל למדו מהשינוי.`);
    }
  }

  // ---------- לחיצות ----------
  document.addEventListener("click", (e) => {
    const t = e.target;
    const lg = t.closest("[data-logic]");
    if (lg) { e.preventDefault(); const k = lg.dataset.logic; S.logicOpen[k] = !lgOpen(k); if (S.logicAll && !S.logicOpen[k]) { S.logicAll = false; Object.keys(LG).forEach((x) => (S.logicOpen[x] = x !== k)); } render(); return; }
    if (t.closest("#logic-all")) { S.logicAll = !S.logicAll; if (!S.logicAll) S.logicOpen = {}; render(); return; }
    if (t.closest("#theme-btn")) { const r = document.documentElement, dark = r.dataset.theme === "dark" || (!r.dataset.theme && matchMedia("(prefers-color-scheme: dark)").matches); r.dataset.theme = dark ? "light" : "dark"; return; }
    if (t.closest("#menu-btn")) { menu(!$("#sidebar").classList.contains("open")); return; }
    if (t.closest("#scrim")) { menu(false); return; }

    const cc = t.closest("[data-course]");
    if (cc) { S.courseId = cc.dataset.course; S.assignmentId = currentOf(S.courseId).id; S.work = null; }
    const ar = t.closest("[data-asg]");
    if (ar) { S.assignmentId = ar.dataset.asg; S.work = null; location.hash = "#home"; return; }
    if (t.closest(".nav a")) { S.work = null; S.placing = false; }
    if (t.closest("#sidebar a, #sidebar [data-act]")) menu(false);

    // הסקירה: בחירה, סינון, פתיחת עבודה
    const sel = t.closest("[data-sel]");
    if (sel) { const V = rvState(cur()); V.sel[sel.dataset.sel] = sel.checked; render(); return; }
    if (t.closest("[data-sel-all]")) { const A = cur(), V = rvState(A), on = t.checked; visible(A).slice(0, V.show).forEach((w) => (V.sel[w.id] = on)); render(); return; }
    const fl = t.closest("[data-filter]");
    if (fl) { const V = rvState(cur()); V.filter = fl.dataset.filter; V.show = 30; render(); return; }
    const row = t.closest("[data-open]");
    if (row) { openWork(cur(), row.dataset.open, "review"); return; }
    const smp = t.closest("[data-sample]");
    if (smp) { openWork(cur(), smp.dataset.sample, "sample"); return; }
    const go = t.closest("[data-goto]");
    if (go) { S.work.id = go.dataset.goto; S.edit = null; S.placing = false; S.selMark = null; render(); return; }
    const rbGo = t.closest("[data-rb-go]");
    if (rbGo) { const R = rb(cur()); S.work = null; R.phase = rbGo.dataset.rbGo === "start" ? (phaseIdx(R) < 2 ? R.phase : R.phase) : rbGo.dataset.rbGo; render(); return; }
    const rn = t.closest("[data-rb-n]");
    if (rn) { rb(cur()).n = Number(rn.dataset.rbN); render(); return; }

    // סימון על הדף
    const mk = t.closest("[data-mark]");
    if (mk && !S.placing) { S.selMark = mk.dataset.mark; render(); $(`[data-note="${mk.dataset.mark}"]`)?.scrollIntoView({ block: "nearest", behavior: "smooth" }); return; }
    const paper = t.closest("[data-paper]");
    if (paper && S.placing) {
      const r = paper.getBoundingClientRect(), x = (100 * (e.clientX - r.left)) / r.width, y = (100 * (e.clientY - r.top)) / r.height;
      const A = asg(S.work.aid), w = curWork(), P = pagesOf(A)[Number(paper.dataset.paper)];
      const near = P.lines.reduce((best, l) => (Math.abs(l[1] + 4 - y) < Math.abs(best[1] + 4 - y) ? l : best), P.lines[0]);
      const m = { id: `${w.id}-mine-${Date.now()}`, mine: true, fresh: true, q: near[0], text: "", pts: 0, page: Number(paper.dataset.paper), x: Math.max(1, x - 11), y: Math.max(1, y - 2.4), w: 22, h: 4.8 };
      w.marks.push(m);
      w.marks.sort((a, b) => a.page - b.page || (a.mine ? a.y : (P.lines[a.line]?.[1] ?? 0) + 4) - (b.mine ? b.y : (P.lines[b.line]?.[1] ?? 0) + 4));
      S.placing = false; S.edit = m.id; S.editPts = 0; S.selMark = m.id;
      render(); $("#ne-text")?.focus();
      return;
    }

    const btn = t.closest("[data-act]");
    if (!btn) return;
    const act = btn.dataset.act, A = cur();
    if (act.startsWith("acc-")) { accAction(act, btn); return; }
    if (act === "cedit-toggle") { if (isAdmin()) { S.cedit = !S.cedit; render(); } return; }
    if (act === "cw-open") {
      const cid = btn.dataset.cid;
      S.cw = { cid, heb: "", eng: "", cells: cid ? { [periodKey()]: true } : {}, count: "", over: {}, start: 0 };
      render(); return;
    }
    if (act === "cw-close") { S.cw = null; render(); return; }
    if (act === "cw-save") { cwSave(); return; }
    switch (act) {
      case "logout": S.me = null; S.roleAs = null; S.loginErr = false; try { sessionStorage.removeItem("proto:me"); } catch {} location.hash = ""; render(); break;
      case "login": {
        const email = btn.dataset.email;
        if (!person(email)) { S.loginErr = true; render(); break; }  // לא ברשימה: נשארים בדף הכניסה, בלי שום נתון
        S.me = email; S.roleAs = null; S.loginErr = false;
        try { sessionStorage.setItem("proto:me", email); } catch {}
        location.hash = "#courses"; render(); break;
      }
      case "role-as": { const r = btn.dataset.role; S.roleAs = r === person(S.me).role ? null : r; render(); toast(`רואים עכשיו כמו ${ROLES[r]}`); break; }
      case "cf-yes": { const run = S.confirm?.run; S.confirm = null; run ? run() : render(); break; }
      case "cf-no": S.confirm = null; render(); break;
      case "pull": doPull(A); break;
      case "grade": doGrade(A); break;
      case "see-la6": S.courseId = "la"; S.assignmentId = "la6"; render(); break;
      // יצירת המחוון
      case "rb-build": rb(A).via = "build"; doBuild(A); break;
      case "rb-upload": rb(A).via = "upload"; doBuild(A); break;
      case "dl-save": {
        const R = rb(A), d = R.dilemmas.find((x) => x.id === btn.dataset.id);
        const ans = d.pick === "other" ? ($(`#dl-other-${d.id}`)?.value || "").trim() : d.options[d.pick];
        if (!ans) { toast("כתבו את ההכרעה בשדה \"תשובה אחרת\".", ICON.warn); return; }
        d.answer = ans;
        R.decisions = R.decisions.filter((x) => x.from !== d.id);
        R.decisions.push({ id: `d-${d.id}`, from: d.id, text: `${d.rule || d.text.replace(/\?$/, "")}: ${ans}.`, q: d.q, src: "dilemma" });
        if (d.course) {
          const s = settings(A.courseId), id = `l-${A.id}-${d.id}`;
          s.learned = s.learned.filter((l) => l.id !== id);
          s.learned.unshift({ id, on: true, text: `${d.rule}: ${ans}.`, from: `דילמה ב${A.title.split(" - ")[0]}`, at: "20/12" });
          S.csFresh = id;
          rbUpdate(A, "ההכרעה נשמרה, ונכנסה גם להגדרות הקורס. המחוון והסקיל עודכנו.");
        } else rbUpdate(A, "ההכרעה נשמרה. המחוון והסקיל עודכנו.");
        break;
      }
      case "dl-reopen": { const d = rb(A).dilemmas.find((x) => x.id === btn.dataset.id); d.answer = null; render(); break; }
      case "dil-open": rb(A).addDil = true; render(); $("#dil-new")?.focus(); break;
      case "dil-cancel": rb(A).addDil = false; render(); break;
      case "dil-add": {
        const R = rb(A), text = $("#dil-new").value.trim();
        if (!text) { $("#dil-new").focus(); return; }
        const opts = $("#dil-opts").value.split("\n").map((x) => x.trim()).filter(Boolean);
        R.dilemmas.unshift({ id: `m${Date.now()}`, mine: true, q: $("#dil-q").value, text, options: opts.length ? opts : ["לקבל, ניקוד מלא", "להוריד נקודה", "להוריד חצי מהסעיף"], pick: null, other: "", answer: null });
        R.addDil = false; render(); toast(opts.length ? "הדילמה נוספה." : "הדילמה נוספה, עם תשובות שהמערכת הציעה.");
        break;
      }
      case "dec-add-open": rb(A).addDec = true; render(); $("#dec-new")?.focus(); break;
      case "dec-add-cancel": rb(A).addDec = false; render(); break;
      case "dec-add": {
        const R = rb(A), text = $("#dec-new").value.trim();
        if (!text) { $("#dec-new").focus(); return; }
        R.decisions.push({ id: `m${Date.now()}`, text, q: $("#dec-q").value, src: "manual" });
        R.addDec = false; rbUpdate(A, "ההכרעה נוספה. המחוון והסקיל עודכנו.");
        break;
      }
      case "dec-edit": rb(A).editDec = btn.dataset.id; render(); $("#dec-edit")?.focus(); break;
      case "dec-cancel": rb(A).editDec = null; render(); break;
      case "dec-save": { const R = rb(A), d = R.decisions.find((x) => x.id === btn.dataset.id); d.text = $("#dec-edit").value.trim() || d.text; R.editDec = null; rbUpdate(A, "ההכרעה עודכנה. המחוון והסקיל עודכנו."); break; }
      case "dec-del": { const R = rb(A); R.decisions = R.decisions.filter((x) => x.id !== btn.dataset.id); rbUpdate(A, "ההכרעה נמחקה מהמחוון ומהסקיל."); break; }
      case "rb-to-samples": { const R = rb(A); R.skipped.dilemmas = R.dilemmas.every((d) => !d.answer); R.phase = "samples"; render(); break; }
      case "rb-skip-approve": { const R = rb(A); if (R.phase === "dilemmas") R.skipped.dilemmas = R.dilemmas.every((d) => !d.answer); R.skipped.samples = R.seen.length === 0; R.phase = "approve"; render(); break; }
      case "rb-to-approve": { const R = rb(A); R.skipped.samples = R.seen.length === 0; R.phase = "approve"; render(); break; }
      case "rb-approve": doPublish(A); break;
      case "pts-ok": rb(A).mat.pointsOk = true; render(); toast("הניקוד אושר"); break;
      case "pts-undo": rb(A).mat.pointsOk = false; render(); break;
      case "rb-calib": {
        const R = rb(A);
        R.dilemmas.push(...(PD.calibration[A.id] || []).map((x) => ({ ...x, calib: true, pick: null, other: "", answer: null })));
        R.calibrated = true; R.phase = "dilemmas"; setCounts(A, { rubric: "building" }); render();
        toast("הטעויות מהכיול עלו כדילמות. אחרי ההכרעה מאשרים גרסה חדשה."); break;
      }
      case "rb-reopen": { const R = rb(A); R.phase = "dilemmas"; R.approvedAt = null; setCounts(A, { rubric: "building" }); render(); toast("המחוון פתוח לעריכה. אחרי השינויים מאשרים שוב."); break; }
      // הסקירה
      case "more": rvState(A).show += 30; render(); break;
      case "sel-clear": rvState(A).sel = {}; render(); break;
      case "finish": rvState(A).finished = true; render(); toast("סיימת. עכשיו אפשר להעלות למודל."); break;
      case "unfinish": rvState(A).finished = false; render(); break;
      case "upload-open": { const V = rvState(A), selN = Object.values(V.sel).filter(Boolean).length; S.modal = { kind: "upload", aid: A.id, pick: selN ? "sel" : "all", phase: "ask" }; render(); break; }
      case "upload-go": doUpload(); break;
      case "modal-close": if (S.modal?.phase !== "run") { S.modal = null; render(); } break;
      // עבודה
      case "wk-back": { const from = S.work.from; S.work = null; S.edit = null; S.placing = false; if (from === "sample") location.hash = "#rubric"; render(); break; }
      case "wk-done": {
        const Aw = asg(S.work.aid), w = curWork(), fbEl = $("#wk-fb");
        if (fbEl) w.fb = fbEl.value;
        if (S.work.from === "sample") { const R = rb(Aw); if (!R.seen.includes(w.id)) R.seen.push(w.id); } else w.seen = true;
        const ids = S.work.ids, next = ids[ids.indexOf(w.id) + 1];
        if (next) { S.work.id = next; S.edit = null; S.selMark = null; render(); toast(`עבודה ${w.id} סומנה "עברתי".`); }
        else { const from = S.work.from; S.work = null; render(); toast(from === "sample" ? "עברת על העבודות לדוגמה. אפשר להמשיך לאישור." : "זו הייתה העבודה האחרונה ברשימה."); }
        break;
      }
      case "place": S.placing = !S.placing; S.edit = null; render(); break;
      case "note-edit": { const m = curWork().marks.find((x) => x.id === btn.dataset.id); S.edit = m.id; S.editPts = m.pts; S.selMark = m.id; render(); $("#ne-text")?.focus(); break; }
      case "pts": { const Aw = asg(S.work.aid), m = curWork().marks.find((x) => x.id === S.edit), q = rubricOf(Aw).find((x) => x.q === ($("#ne-q")?.value || m.q)); S.editPts = Math.min(q.pts, Math.max(0, S.editPts + Number(btn.dataset.d))); $("#ne-pts").textContent = S.editPts; break; }
      case "note-save": {
        const w = curWork(), m = w.marks.find((x) => x.id === btn.dataset.id), text = $("#ne-text").value.trim();
        if (m.mine && !text) { $("#ne-text").focus(); toast("כתבו מה ההערה אומרת.", ICON.warn); return; }
        const was = { text: m.text, pts: m.pts };
        m.text = text; m.pts = S.editPts; if ($("#ne-q")) m.q = $("#ne-q").value;
        const isNew = m.fresh; delete m.fresh;
        S.edit = null;
        const ptsTxt = (p) => (p ? `מורידים ${p}` : "בלי הורדה");
        afterWorkChange(isNew ? "ההערה שלך נוספה לעבודה." : was.pts !== m.pts ? `ההורדה שונתה מ-${was.pts} ל-${m.pts}.` : "ההערה עודכנה.",
          { q: m.q, text: isNew ? `הערה חדשה: "${m.text}", ${ptsTxt(m.pts)}` : was.pts !== m.pts ? `"${m.text}": ${ptsTxt(m.pts)} במקום ${was.pts}` : `נוסח חדש להערה: "${m.text}"` });
        break;
      }
      case "note-cancel": { const w = curWork(), m = w.marks.find((x) => x.id === btn.dataset.id); if (m.fresh) w.marks = w.marks.filter((x) => x !== m); S.edit = null; render(); break; }
      case "note-del": { const w = curWork(), m = w.marks.find((x) => x.id === btn.dataset.id); if (m.fresh) { w.marks = w.marks.filter((x) => x !== m); S.edit = null; render(); break; } m.gone = true; S.edit = null; afterWorkChange(`ההערה נמחקה${m.pts ? ` ו-${m.pts} הנקודות חזרו` : ""}.`, { q: m.q, text: `לא מורידים על "${m.text}"` }); break; }
      // הגדרות הקורס
      case "free-save": {
        const s = settings(), f = s.free, text = ($("#cs-free")?.value ?? f.draft ?? f.text).trim(), n = courseAsgs().length;
        f.text = text; delete f.draft; S.freeBusy = true; render();
        setTimeout(() => {
          f.rules = understand(text); f.at = "20/12 " + new Date().toTimeString().slice(0, 5); S.freeBusy = false;
          const qs = f.rules.filter((r) => r.kind === "question").length;
          csSaved();
          toast(`נשמר. המערכת הבינה ${f.rules.length - qs} כללים${qs ? ` ו${plural(qs, "שאלה אחת שתעלה", `שאלות שיעלו`)} כדילמה` : ""}. המחוון והסקיל של ${n} ההגשות עודכנו.`);
        }, 1300);
        break;
      }
      case "ask-claude": {
        const f = settings().free, text = $("#cs-free")?.value ?? f.draft ?? f.text, cid = S.courseId;
        S.ask = { cid, busy: true, items: null }; render();
        setTimeout(() => { if (S.ask && S.ask.cid === cid) { S.ask = { cid, busy: false, items: claudeReads(text) }; render(); } }, 1000);
        break;
      }
      case "ask-apply": {
        const it = S.ask?.items?.[Number(btn.dataset.i)], s = settings(); if (!it || it.kind !== "setting") break;
        if (it.path.length === 2) s[it.path[0]][it.path[1]] = it.to; else s[it.path[0]] = it.to;
        it.applied = true; csSaved(); break;
      }
      case "free-undo": delete settings().free.draft; render(); break;
      case "map-add": { const s = settings(); s.moodle.table.push([0, 0, 0]); csSaved(); break; }
      case "map-del": { const s = settings(); s.moodle.table.splice(Number(btn.dataset.i), 1); csSaved(); break; }
      case "learn-edit": S.csEditLearn = btn.dataset.id; render(); $("#learn-edit")?.focus(); break;
      case "learn-cancel": S.csEditLearn = null; render(); break;
      case "learn-save": { const l = settings().learned.find((x) => x.id === btn.dataset.id); l.text = $("#learn-edit").value.trim() || l.text; S.csEditLearn = null; csSaved(); break; }
      case "learn-del": { const s = settings(); s.learned = s.learned.filter((x) => x.id !== btn.dataset.id); csSaved(); break; }
      case "learn-add-open": S.csAdd = true; render(); $("#learn-new")?.focus(); break;
      case "learn-add-cancel": S.csAdd = false; render(); break;
      case "learn-add": { const text = $("#learn-new").value.trim(); if (!text) return; const id = `l${Date.now()}`; settings().learned.unshift({ id, on: true, text, from: "הוספה ידנית", at: "20/12" }); S.csAdd = false; S.csFresh = id; csSaved(); break; }
    }
  });
  function csSaved() { S.csSaved = Date.now(); render(); setTimeout(render, 4100); }

  document.addEventListener("change", (e) => {
    const t = e.target;
    if (t.id === "course-select") { S.courseId = t.value; S.assignmentId = currentOf(t.value).id; S.work = null; render(); return; }
    if (t.id === "period-year") { S.year = t.value; render(); return; }
    if (t.id === "period-sem") { S.sem = t.value; render(); return; }
    if (t.id === "cw-course") { S.cw.cid = t.value; renderModal(); return; }
    if (t.dataset.cwCell) { S.cw.cells[t.dataset.cwCell] = t.checked; if (!t.checked) delete S.cw.over[t.dataset.cwCell]; renderModal(); return; }
    if (t.dataset.cwStart) { S.cw.start = Number(t.dataset.cwStart); renderModal(); return; }
    if (t.id === "assignment-select") { S.assignmentId = t.value; S.work = null; render(); return; }
    if (t.dataset.dlPick) { const d = rb(cur()).dilemmas.find((x) => x.id === t.dataset.dlPick); d.pick = t.value === "other" ? "other" : Number(t.value); render(); if (d.pick === "other") $(`#dl-other-${d.id}`)?.focus(); return; }
    if (t.dataset.upPick) { S.modal.pick = t.dataset.upPick; render(); return; }
    if (t.id === "rb-file") { rb(cur()).file = t.files?.[0]?.name || ""; render(); return; }
    if (t.dataset.mat) {
      const f = t.files?.[0]?.name, M = rb(cur()).mat;
      if (!f) return;
      M[t.dataset.mat] = f;
      if (t.dataset.mat === "key") M.pointsOk = false;  // הניקוד בא עכשיו מהמכוון: מאשרים שוב
      render(); toast(t.dataset.mat === "key" ? "המכוון נשמר. הניקוד נלקח ממנו: בדקו ואשרו." : "הפתרון הרשמי נשמר"); return;
    }
    if (t.id === "rb-n") { rb(cur()).n = Math.max(3, Math.min(cur().pulled, Number(t.value) || 30)); render(); return; }
    if (t.dataset.cs) {
      const s = settings(), path = t.dataset.cs.split("."), val = t.type === "checkbox" ? t.checked : t.value;
      if (path.length === 2) s[path[0]][path[1]] = val; else s[path[0]] = val;
      csSaved(); return;
    }
    if (t.dataset.map) { const [i, j] = t.dataset.map.split("|").map(Number); settings().moodle.table[i][j] = Number(t.value); csSaved(); return; }
    if (t.dataset.learnOn) { const l = settings().learned.find((x) => x.id === t.dataset.learnOn); l.on = t.checked; csSaved(); return; }
  });
  document.addEventListener("input", (e) => {
    const t = e.target;
    if (S.cw && t.id === "cw-count") { S.cw.count = t.value; renderModal(); return; }
    if (S.cw && t.dataset.cwOver) { S.cw.over[t.dataset.cwOver] = t.value; renderModal(); return; }
    if (S.cw && (t.id === "cw-heb" || t.id === "cw-eng")) { S.cw[t.id === "cw-heb" ? "heb" : "eng"] = t.value; renderModal(); return; }
    if (t.id === "rv-q") { const V = rvState(cur()); V.q = t.value; V.show = 30; render(); return; }
    if (t.id === "cs-try") { S.csTry = t.value; render(); return; }
    if (t.id === "cs-free") {
      const f = settings().free, was = (f.draft ?? f.text) !== f.text;
      f.draft = t.value;
      if ((f.draft !== f.text) !== was) render(); // מופיע או נעלם "ביטול השינויים"
      return;
    }
    if (t.dataset.dlOther) { const d = rb(cur()).dilemmas.find((x) => x.id === t.dataset.dlOther); d.other = t.value; if (d.pick !== "other") { d.pick = "other"; render(); } return; }
    if (t.id === "wk-fb" && S.work) curWork().fb = t.value;
    // טופס ההוספה בהרשאות: נשמר תוך כדי הקלדה, כדי שלחיצה על תפקיד או קורס לא תמחק אותו
    const accF = { "acc-email": ["draft", "email"], "acc-dname": ["draft", "name"], "nc-name": ["course", "name"], "nc-folder": ["course", "folder"], "nc-manager": ["course", "manager"] }[t.id];
    if (accF) S.acc[accF[0]][accF[1]] = t.value;
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && $("#sidebar").classList.contains("open")) { menu(false); return; }
    if (e.key === "Escape") { if (S.cw) { S.cw = null; render(); } else if (S.confirm) { S.confirm = null; render(); } else if (S.modal && S.modal.phase !== "run") { S.modal = null; render(); } else if (S.placing) { S.placing = false; render(); } }
  });
  window.addEventListener("hashchange", () => { if (route() !== "review" && route() !== "rubric") S.work = null; render(); });

  // "הגישו X מתוך Y" מתעדכן לבד בהגשה פתוחה: כאן מדמים הגשה חדשה כל 20 שניות
  setInterval(() => {
    if (!me()) return;
    const A = cur();
    if (A.closed || A.submitted >= course(A.courseId).students) return;
    setCounts(A, { submitted: A.submitted + 1 });
    const busy = document.activeElement && /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName);
    if (!busy && ["home", "pull", "rubric", "courses"].includes(route()) && !S.work) render();
  }, 20000);

  // ---------- טעינה, ושמירת המצב כשהדף נטען מחדש ----------
  const snapshot = () => ({ S: { ...S, modal: S.modal?.phase === "run" ? null : S.modal, confirm: null, pullRun: {}, gradeRun: {} } });
  function start(data) {
    if (data?.S) Object.assign(S, data.S);
    try { if (!S.me) S.me = sessionStorage.getItem("proto:me") || null; } catch {}
    if (S.me && !person(S.me)) S.me = null;
    Object.values(S.rb).forEach((R) => { if (R.phase === "building") R.phase = "start"; if (R.phase === "publishing") R.phase = "approve"; R.syncing = false; });
    window.claude?.hot?.snapshot?.(snapshot);
    render();
  }
  if (window.claude?.hot?.ready) window.claude.hot.ready(start); else start(window.claude?.hot?.data ?? {});
})();
