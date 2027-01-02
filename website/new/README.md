# website/new/: הממשק החדש לכל הבודקים

הממשק החדש של "בודק חכם", שנבנה מהאב-טיפוס ש-Matan אישר, לכל מי שבודק בצוות. מגיעים אליו מהכפתור "לממשק החדש"
בראש האתר הנוכחי, או בכתובת `/new/` של המערכת במחשב (`http://localhost:8765/new/`). האתר הנוכחי ממשיך לעבוד לידו:
אותה תיקייה, אותם ציונים ואותה כניסה, ו"האתר הנוכחי" בתפריט מחזיר אליו.

הדף הזה הוא המפה: מה נמצא איפה, מי מדבר עם מי, ואיפה מוסיפים דבר חדש. מה כל מסך עושה ומה הכללים שלו: [SCREENS.md](SCREENS.md).

## המפה

העמוד הוא מודולים של JavaScript (ES modules), בלי בנייה ובלי ספריות: `index.html` טוען את `main.js`, והוא את כל השאר.
כל שכבה משתמשת רק בעצמה ובמה שמתחתיה:

```
main.js        רושם את כל המסכים ומתחיל. הקובץ היחיד שקורה בו משהו כשטוענים אותו
  screens/     תיקייה או קובץ לכל עמוד. מסך לא מכיר מסך אחר
    parts/     מה שיותר ממסך אחד מראה או עושה
      core/    מה שכל עמוד צריך: המצב, הציור, המאזינים, הרישום, הטעינה מהשרת
        api.js   כל קריאה לשרת (NA). אין fetch בשום מקום אחר
          model/ הלוגיקה (NM): חישובים, מילים ובדיקות, בלי דפדפן ובלי שרת
```

| שלב בעבודה | מסך | קוד | לוגיקה (`model/`) | שרת |
|---|---|---|---|---|
| כניסה, שם, "אין חיבור" | לפני הכול | `screens/gate.js` | `people` | `/api/health`, `/api/me` |
| הקורסים שלי, ההגשות של קורס, עריכת קורסים | `#courses`, `#course` | `screens/courses/`, `parts/choose.js` | `courses`, `course-edit` | `/api/state`, `/api/course` |
| לוח הבקרה של הגשה | `#home` | `screens/home/`, `parts/integrity.js` | `assignments`, `activity`, `copying`, `integrity` | `/api/copying`, `/api/open`, `/api/integrity` |
| פרטי המטלה, הדף והפתרון | `#details` | `screens/details.js` | `details` | `/api/new/details` (`new_details.py`), `/api/new/material` (`new_material.py`) |
| **1** משיכה | `#pull` | `screens/pull/`, `parts/by-script.js` | `pull` | `/api/pull`, `/api/new/moodle-count`, `/api/tasks` |
| **2** מחוון | `#rubric` | `screens/rubric/` (קובץ לכל שלב; "במילים שלך" ב-`guidance`; מה שהבדיקה קוראת ב-`files`) | `rubric/` (אותם שמות), `official-key` | `/api/new/rubric*`, `/api/new/tex*` (`new_rubric*.py` ← החלק `rubric/`), `/api/official-key` (רק הוצאה) |
| **3** בדיקה | `#grade` | `screens/grade/` (`pick`: מה לבדוק, `instructions`: ההנחיות הכלליות), `parts/runs.js`, `parts/ready.js`, `parts/regrade.js` | `grading`, `grade-pick`, `runs`, `ready`, `rubric/stale` | `/api/grade`, `/api/claims`, `/api/ready`, `/api/new/regrade` |
| **4** סקירה והעלאה | `#review` | `screens/review/` (עבודה: `work`, `student`, `sections`, `notes`, `note`, `move`, `feedback`, `first`, `draft`, `save`; העלאה: `upload-*`) | `review`, `note-draft`, `marked`, `sections`, `first-grade`, `levels`, `questions`, `upload` | `/api/review`, `/api/new/reviewed`, `/api/new/reviewed-sections`, `/api/new/rubric/note-why` (`new_teach.py`), `/api/pages`, `/api/new/marked`, `/api/upload*`, `/api/grades*` |
| הגדרות הקורס, "במילים שלי" | `#course-settings`, `#course-free` | `screens/course-settings/`, `parts/course-policy.js` | `course-settings`, `moodle-grade`, `understand`, `rubric/learned` | `/api/new/course-settings*` (`new_api.py`, `new_understand.py`), `/api/new/rubric/learned` |
| סטטיסטיקה והדוח לסגל | `#stats` | `screens/stats.js`, `parts/report.js` | `statistics` | `/api/stats`, `/api/report` |
| הרשאות | `#access` | `screens/access.js` | `access`, `permissions` | `/api/access` |
| סנכרון | הסרגל העליון | `screens/sync.js` | `sync` | `/api/refresh` |

הקבצים שב-`dashboard/` רשומים ב-[`dashboard/README.md`](../../dashboard/README.md), וההרשאה של כל כתובת ב-`dashboard/permissions.py`.
שלושה קבצים של האתר הנוכחי נטענים לפני המודולים ונשארים שלו: `/auth.js` (הכניסה, `window.BodekAuth`), `/plain-math.js` ו-`/report.js`.

### `core/`: מה שכל עמוד צריך

| קובץ | מה הוא עושה |
|---|---|
| `state.js` | `S`, אובייקט המצב האחד של העמוד. **כל** מה שהעמוד זוכר רשום שם, לפי מסך, וגם מה פתוח עכשיו (`cur()`, `course()`) |
| `place.js` | איזה קורס פתוח. בכניסה לדף וב״הקורסים שלי״ אין קורס פתוח, ולכן בתפריט אין עמודים של קורס עד שבוחרים אחד. רענון ו״אחורה״ מחזירים לאותו קורס ולאותה מטלה |
| `registry.js` | איך הליבה מגיעה למסכים בלי להכיר אותם: כל קובץ עם כפתורים נותן `hooks`, והליבה שואלת אותם. **רשימת ה-hooks וההסבר לכל אחד בראש הקובץ** |
| `router.js` | `render()`: מצייר את הכול מחדש מתוך `S`, ושומר על הסמן ועל מקום הגלילה. קוראים לו אחרי כל שינוי ב-`S` |
| `events.js` | מאזין אחד לכל סוג אירוע, על כל הדף. לחיצה על `data-act="x"` מגיעה ל-`acts.x` של מי שרשם אותו |
| `loading.js`, `health.js` | המצב מהשרת, הכניסה שלפניו, והשאלה "משהו השתנה?" כל 5 שניות. מערכת שלא עונה: מחכים לה דקה (`NM.stillWaiting`) לפני "אין חיבור", והדף הפתוח נשאר |
| `session.js` | מי מחובר ומה מותר לו (`mayNot`, `gate`) |
| `nav.js`, `topbar.js` | המסגרת: תפריט, בוררי השנה, הסמסטר, הקורס והמטלה |
| `steps.js` | "בדיקת עבודות": פריט אחד בתפריט, וסרגל ארבעת השלבים (משיכה, מכוון, בדיקה, סקירה והעלאה) שה-`router` מצייר מעל העמוד של כל שלב. הפריט בתפריט פותח את השלב שבו המטלה עומדת (`NM.stepToOpen`) |
| `ui.js`, `html.js`, `icons.js`, `toast.js`, `help.js`, `help-texts.js` | אבני הבניין של המסכים; `esc` לכל טקסט מבחוץ; והטקסטים של "מה קורה כאן" (עד 4 שורות קצרות). הסבר נכתב רק שם: בעמוד עצמו נשארים נתונים, כפתורים, אזהרות ושגיאות |
| `store.js`, `wait.js` | מה שנשמר בדפדפן הזה (אותם מפתחות של האתר הנוכחי), והמתנה בלולאות |

### מה קורה בלחיצה

`<button data-act="grade-go">` ← `core/events.js` ← `acts["grade-go"]` של `screens/grade/pick.js` ← `gradeGo` ב-`run.js`: `NM.gradeBody(...)` מכין את הבקשה ← `NA.grade(...)` שולח ← `S` משתנה ← `render()`.

## איך מוסיפים

- **כפתור**: `data-act="שם"` ב-HTML ו-`acts: { "שם"() {...} }` ב-`hooks` של אותו קובץ. אם הוא משנה משהו בשרת, גם שורה ב-`ACT_THING` (`model/permissions.js`), כדי שיהיה כבוי עם הסבר למי שאין לו הרשאה.
- **שטח הלחיצה**: תיבת סימון או מתג עומדים בתוך `<label>` של כל השורה (`screens_test.mjs` בודק), וכפתור קטן מגיב גם סביבו (`new.css`, "לוחצים על כל השטח").
- **עמוד**: קובץ או תיקייה ב-`screens/`, `hooks.views`, ושורה ב-`main.js` (וב-`core/nav.js`, אם הוא בתפריט).
- **קריאה לשרת**: פונקציה ב-`api.js`, ובשרת שורה ב-`dashboard/new_api.py` או `new_rubric.py` ובשתי הטבלאות של `permissions.py`.
- **חישוב, מילים, בדיקת טופס**: פונקציה ב-`model/`, שמה ב-`model/index.js`, ובדיקה בקובץ עם אותו שם ב-`tests/new_ui/model/`.
- **משהו ששני מסכים צריכים**: `parts/`. מסך לא מייבא ממסך אחר.
- **דבר שהעמוד זוכר**: שורה ב-`core/state.js`, אצל המסך שלו.

`tests/new_ui/modules_test.mjs` נכשל כשאחד הכללים נשבר: ייבוא כלפי מעלה, בין מסכים או במעגל; כפתור בלי מי שעונה לו או עם שניים;
`NM.x`, `NA.x` או `S.x` שלא קיימים; `fetch` מחוץ ל-`api.js`; דפדפן בתוך `model/`; קובץ שאיש לא משתמש בו; או קובץ של יותר מ-330 שורות.

## בדיקות

| | |
|---|---|
| `tests/new_ui/model/x_test.mjs` | הלוגיקה של `model/x.js`. להריץ אחת: `node tests/new_ui/model/review_test.mjs` |
| `tests/new_ui/api_test.mjs` | מה בדיוק נשלח לשרת ומה חוזר |
| `tests/new_ui/screens_test.mjs`, `modules_test.mjs` | מה חייב להיות כתוב במסכים, ומבנה הקבצים |
| `tests/new_ui/test_model.py` | מריץ את כולן ב-pytest |
| `tests/new_ui/serve.py`, `fake_folder.py`, `fake_moodle.py` | שרת ותיקייה מומצאים, לראות את העמוד בלי נתונים אמיתיים (למטה) |
| `tests/dashboard/new_rubric/`, `test_new_*.py` | צד השרת |

## ממשק

| | |
|---|---|
| **נכנס** | נקודות הקצה הקיימות של השרת המקומי, ובנוסף `/api/new/reviewed`, `/api/new/reviewed-sections`, `/api/new/course-settings`, `/api/new/course-settings/understand`, `/api/new/regrade`, `/api/new/details`, `/api/new/material`, `/api/new/marked` (`dashboard/new_api.py`) ו-`/api/new/rubric*`, `/api/new/tex*` (`dashboard/new_rubric*.py`; המסלולים והתפקיד של כל אחד: `dashboard/README.md`, "ה-API של השרת") |
| **יוצא** | הכול דרך השרת: עריכת ציונים ב-`/api/review`; מי עבר על מה (`Who reviewed what/<name>.json` בתיקיית המטלה, והסעיפים ב-`Sections/<name>.json` שבתוכה); הגדרות הקורס (`<year>/<semester>/<course>/Course settings/<name>.json`, של הסמסטר); תפיסת עבודות (claims); הרצות בדיקה; מחוון: טיוטה (`פדגוגי/Working notes/Draft/`), `Dilemmas.json`, הערות על המחוון (`Rubric remarks/<name>.json`), מסירה ל-`פדגוגי/`, חבילת סקיל בתיקיית הקורס, הצעות לכללי הקורס (`<קורס>/Learned rule proposals/<name>.json`), וכלל חדש בהגדרות הקורס; עמודי הסטודנטים של בנייה ועבודות לדוגמה נשארים במחשב הזה (`~/.rubric-work/`), לא בתיקייה המשותפת; משיכה והחזרה למודל בסקריפט שהאדם מדביק במודל אחרי ה"כן" שלו |
| **תלוי ב** | `NA` → השרת על המחשב הזה. `BASE` מגיע מ-`baseFor`: `http://127.0.0.1:8765/` רק מהאתר הציבורי (`bodek-hacham.vercel.app`, המקור היחיד שהשרת מכניס), ו-`/` בכל מקום אחר (localhost, שרת הבדיקות, כתובת ברשת, תצוגה מקדימה של Vercel) |

## לנסות בלי נתונים אמיתיים

```
python -m tests.new_ui.serve --port 8766
```

זה בונה תיקיית נתונים מומצאת (`2026-2027/A/` עם אלגברה לינארית ובדידה, ו-`2025-2026/B/` עם מטלה אחת והגדרות משלה) ופותח שרת שלא מגיע למודל, לכרום או ל-Claude. אחר כך פותחים
`http://localhost:8766/new/`. לעולם לא לבדוק על פורט 8765: שם רצה המערכת האמיתית.
עם `--moodle 8767` עולה גם **מודל מומצא** (`tests/new_ui/fake_moodle.py`) בכתובת אחרת, ואז אפשר לעבור על "העלאה למודל" עד הסוף: בדיקה יבשה, העלאה, ציונים ו"בדיקה מול מודל". לוחצים "העתק את הסקריפט ופתח את מודל", מדביקים ב-Console של העמוד שנפתח, ומה שמודל המומצא קיבל רואים ב-`http://127.0.0.1:8767/made-up/imports`. צריך דפדפן שפותח לשונית חדשה (Chrome או Playwright): הדפדפן שבתוך האפליקציה פותח את מודל במקום האתר, והסקריפט נשאר בלי הלשונית שהוא שואל דרכה. משיכה לא עובדת גם אז.
המסכים החדשים של המחוון בתיקייה המומצאת: **הגשה 0** (מחוון מאושר: הערות פתוחות עם "לכנס את הוועדה", סקיל "מאחור" עם "לבנות שוב", כיול שאומר "עוד 24 עבודות", 19 עבודות שנבדקו במחוון קודם בלוח הבדיקה, והצעה לכלל בהגדרות הקורס); **הגשה 1** (טיוטה שנבנתה, בשלב דילמות עם שלוש פתוחות, שתי הכרעות והצעה לכל הקורס, וסבב של 5 עבודות; אחרי זריקת הטיוטה היא ב-`start`); **הגשה 3** (מחוון שאושר לפני הבדיקה: הכיול פתוח). `--claude in` מאפשר לבנות מחוון (תפקידים מדומים, כמה שניות), לכנס ועדה ולכייל; בלי זה הכפתורים מסבירים ש-Claude Code לא מוכן. שלב `interrupted` רואים כש-`State.json` של טיוטה אומר `building` בלי עבודה רצה, ו-`elsewhere` כשיש `Rubric run in progress.txt` טרי של מישהו אחר.
עם `--access admin|manager|editor|viewer` (ו-`--can grade,review`, `--course`) השרת עובד עם רשימת הרשאות מומצאת
(`@example.com`) ונכנסים בלי Google דרך הכתובת `/test-sign-in` שהוא מדפיס.
עם `--claude none|out|in` (ברירת מחדל `none`) ה-Claude Code של המחשב המומצא לא מותקן, מותקן אבל לא מחובר, או מחובר: בלוח "המחשב הזה מוכן לבדיקה" ב-`#grade` ההתקנה וההתחברות מדומות (לא מריצות כלום) ומתעדכנות אחרי שתי שאלות של הלוח.

## המעבר

המעבר הוא שני צעדים, ולכל אחד החלטה משלו:

1. **"להעביר"**: באתר הנוכחי יש כפתור אל `/new/` (`#new-site`, על קו ההפרדה בתפריט הצד, `position: absolute`: שום רכיב באתר לא זז בגללו), והוא נשאר הדף הראשי. הכפתור מופיע רק כשהשרת במחשב
   כבר מכיר את `/api/new/` (`newSite` ב-`/api/health`): האתר הציבורי מתעדכן מיד, והשרת בעדכון העצמי השעתי.
2. **`/new/` כדף הראשי**: החלטה של Matan. שורה אחת: `NEW_IS_MAIN = true` ב-`website/app.js`. מי שפותח את האתר בלי עמוד
   עובר לממשק החדש. כתובת עם עמוד (`#/return`, שהסקריפט של ההעלאה פותח, או `#/` של "האתר הנוכחי") נשארת באתר הנוכחי.

בניית מחוון (חלק 6 בתכנון) נבנתה כאן בתוכנית B: האתר מריץ את הוועדה של הסקיל `rubric-builder` (באותם תפקידים ובאותו נוסח, נקרא מקבצי הסקיל), והסקיל בשיחה ממשיך לעבוד. הטיוטה והמסירה: `rubric/README.md`. אישור המחוון מפרסם גם את סקיל הבדיקה של המטלה.

- **מה לא משתנה:** נקודות הקצה של השרת משותפות לשני האתרים, וההנחיות לבדיקה נשמרות באותו מקום בדפדפן
  (`ac:instr.grade`), אז שני האתרים קוראים אותן. המודל קבוע כאן: Claude Opus 5.5, 5 עבודות במקביל. הקוד מגיע לשרת של כל חבר בצוות בעדכון העצמי השעתי
  מ-`main` (`dashboard/updater.py`).

### מה נעשה במעבר

- `dashboard/actions.py`: התיקייה `Course settings/` של הקורס נמצאת בחתימה של כל מטלה (`_view_sig`) וב-`_watched_dirs`.
  שמירה של הגדרות הקורס מעדכנת את `coursePolicy` ב-`/api/state` מיד, ולא אחרי עד 300 שניות (`VIEW_TTL_S`).
- האתר הנוכחי: הכפתור "לממשק החדש", והמתג `NEW_IS_MAIN`.
- **המערכת הקיימת לא משתנה** (Matan, 26.12.2026: "רק תעשה כפתור... אתה לא משנה שום דבר מהמערכת הקיימת"). לכן:
  - בקשה חוזרת כשתשובה של Claude חזרה חלקית (`grade.whole_answer`) פועלת רק בריצות מהממשק החדש (`wholeAnswer` בבקשה);
  - בניית מחוון באתר עובדת ב-`~/.rubric-work-site`, ולא נוגעת ב-`~/.rubric-work` של הסקיל;
  - שלושה תיקונים שנבנו ב-`new-ui` לא נכנסו, ומחכים להחלטה שלו: ניסוח עם `$A$` ובלי נספר כאותה טעות (`stats/compute.py`),
    שם הקורס בעברית ותשובה לשאלה עם סעיף אחד בדוח (`report/`), ומסירה בפקודה אחת בסקיל `rubric-builder` (Step 5). הם
    ב-`git show 6adfbaa 958b293`.