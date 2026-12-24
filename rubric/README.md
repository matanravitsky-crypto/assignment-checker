# rubric/: בניית מחוון באתר החדש

הקבצים של הסקיל `rubric-builder` (`.claude/skills/rubric-builder/`), תיקיית העבודה המקומית והטיוטה. היום TA מבקש
מ-Claude בשיחה "מחוון לדף X" והסקיל מריץ ועדה של סוכנים; החלק הזה נותן לאתר להריץ את אותם תפקידים בלי שיחה, והוא
**קורא את הסקיל בזמן ריצה**: ההוראות, הפסקאות והסקריפטים נשארים בקבצים של הסקיל, ושינוי שם מגיע לריצה בלי קוד חדש.
לא כותבים שום דבר בתיקיית הסקיל.

| קובץ | מה |
|---|---|
| `skill.py` | `roles()` (`references/roles.md` לפי הכותרות), `role_prompt` (שורות "כתוב קובץ" מוחלפות בשורות החזרה של טקסט; כל החלפה היא עוגן, אין נוסח = `SkillChanged`), `section` (פסקה מ-`SKILL.md`), `script`/`load`/`run_script` (הסקריפטים של הסקיל) |
| `work.py` | `~/.rubric-work/<מזהה מודל>/`: עמודי הסטודנטים כתמונות (לא ב-OneDrive ולא בריפו), נמחקים אחרי 14 ימים בלי נגיעה (`sweep`). `RUBRIC_WORK` מחליף את התיקייה (בדיקות) |
| `draft.py` | הטיוטה `פדגוגי/Working notes/Draft/`, הנעילה `Rubric run in progress.txt` (24 שעות), `writing` (כל כתיבה: `Busy`, `Conflict` על עותק מתנגש של OneDrive) |
| `materials.py` | `materials(a_dir)`: הכלל האחד של "החומרים מוכנים" (דף תרגיל, פתרון רשמי, מכוון, ניקוד לכל סעיף, אישור הניקוד, כמה עבודות נמשכו). מסך ההתחלה באתר מציג אותו ומנוע הבנייה מסרב לפיו; אין עותק שני |
| `tex.py` | MiKTeX במחשב הזה: `find()` (PATH, אחר כך `DIRS`), `env()` (ה-bin שלו ראשון ב-PATH), `ready()` (קריאה בלבד: נמצא / נבדק / תקין), `check()` (build אמיתי של מחוון קטן דרך `make_pdf.py` של הסקיל בתיקייה זמנית מחוץ ל-OneDrive, התוצאה נשמרת לפי גרסת xelatex ב-`<תיקיית העבודה>/tex-check.json`; לא `setup/check.ps1`, שבודק את ה-`python` של המערכת ולא של השרת), `install_command()` / `install(job)` (ההתקנה של הסקיל בלי Perl ובלי עדכון; עשויה להתקין גם Python 3.12 ו-pymupdf ו-pillow, כ-1 GB, 5–15 דקות; האתר שואל לפני) |
| `pdf.py` | `render(r, out)`: כותב `Rubric.md` ו-`Rubric.pdf` מ-`rubric.json` (`make_pdf.py` בתיקייה זמנית מחוץ ל-OneDrive, נמחקת אחר כך) ולא כותב כלום כשנכשל. `RenderFailed.kind`: `validate` (המאמת של הסקיל, `problems`/`warnings`, לפני הכול), `missing` (אין xelatex, שום דבר לא רץ), `tex` (הבנייה נכשלה; `.text` הוא סוף הפלט) |
| `deliver.py`, `__main__.py` | פונקציה אחת למסירת מחוון לסקיל ולאתר: `deliver(a_dir, files, by=, confirm_points=, line=, grading_now=)`, `precheck`, `from_work` / `from_draft`, `rubric_points`, `question_labels` (המיפוי היחיד של שאלת rubric.json לתוויות הבדיקה: ברמת הסעיף "9"+"א"="9א", או ברמת השאלה לפי סוף התווית; ובשאלה ששתי אלה לא מצאו לה כלום, תווית שהיא סוף "`n` + אות" או סוף `n` אחרי רווח, "8א" ו-"8" של "וקטורים 8", כמו התוויות של LA1-6 בלי שם הדף, Ruling L1b; תווית ששתי שאלות מתאימות לה הולכת לראשונה שמצאה אותה בשמה המלא, אחרת לראשונה), `label_matches` (אותו מיפוי עם הסעיף של כל תווית: `[{label, points, section, letter}]`). `python -m rubric deliver <id> --work <תיקייה> [--confirm-points N] [--line ..]`: יציאה 0 נמסר, 2 הניקוד משתנה והמספר מודפס, 1 לא נמסר. שום דבר לא נכתב לפני שכל הבדיקות עברו; ראו את ראש `deliver.py`. כל מסירה כותבת ליומן השינויים `- נמסר (<מי>, <תאריך>)` (לפני השורה של הקורא), והאישור יכתוב `- מאושר (<מי>, <תאריך>)`: `draft.approved_after_delivery` אומרת אם יש "מאושר" אחרי ה"נמסר" האחרון (None ביומן בלי שורות "נמסר", של הסקיל בצ'אט) |
| `edit.py` | עורך הטבלה, פתיחה מחדש ואישור: `save_table(a_dir, r, by)` שומרת את `rubric.json` של הטיוטה ובונה ממנו `Rubric.md` ו-`Rubric.pdf` (בנייה שנכשלה לא מבטלת את השמירה; `State.json` זוכר ב-`rendered_from` ממה נבנה). `check_table` מחזירה `(חוסם, מזהיר)`: שגיאות המאמת, שאלה שאין לה שאלה במטלה, תווית ששתי שאלות מתאימות לה ("8א מתאים ליותר משאלה אחת במחוון") וסך שונה מהמכוון חוסמים; סך שונה מהניקוד בפרטי המטלה או במחוון רק מזהיר, והניקוד משתנה באישור, אחרי `PointsChange`; גם `coverage` (Ruling L1c) רק מזהירה: סעיף שאין לו תווית בפרטי המטלה ותווית שאין לה סעיף בטבלה, והמסך מציג אותן עם שאר האזהרות. `approve(a_dir, by, confirm_points=, publish=)` (נקראת מהחוט של עבודת הרקע, תחת `draft.holding`) מסרבת לטיוטה שלא נבנתה מהטבלה האחרונה, מוסרת דרך `deliver.deliver`, כותבת `- מאושר (<מי>, <תאריך>)` אחרי שורת "נמסר", מוחקת את עמודי ההגשות וזורקת את הטיוטה; בלי טיוטה (מחוון שנמסר בצ'אט) רק השורה. עוד: `render_again`, `precheck`, `rendered`, `question_points`, `question_matches` (לכל שאלה התוויות שהיא קובעת ואות הסעיף של כל אחת, מהמיפוי, למסך) |

## ממשק

| | |
|---|---|
| **נכנס** | `references/roles.md`, `SKILL.md` ו-`scripts/` של הסקיל; תיקיית המטלה (`פדגוגי/`, `Working notes/`); מזהה מודל לתיקיית העבודה |
| **יוצא** | `~/.rubric-work/<id>/` (עמודים, דוחות סוכנים), `פדגוגי/Working notes/Draft/` (`rubric.json`, `State.json`, עותקים של המאושר), `Rubric run in progress.txt` בזמן ריצה. הטיוטה לא נשלחת לבדיקה: בדיקה קוראת רק את ראש `פדגוגי/` |
| **פייתון** | רק מה שב-`INTERFACE` ב-`rubric/__init__.py`: `skill`, `work`, `draft`, `materials`, `deliver`, `edit`, `tex`, `pdf` |
| **תלוי ב** | הליבה (`moodle.lock`, `atomic`, `paths`) ו-`grading.claude_cli.run_bounded`. את כלל עותקי ה-OneDrive יש לו בעותק משלו (`datastore` מעליו); `tests/integration/test_rubric_conflicts.py` שומר שהוא זהה לשל `datastore/doctor.py` |
