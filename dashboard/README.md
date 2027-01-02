# dashboard/: השרת המקומי של האתר

מחבר את האתר ([`website/`](../website/)) לתיקייה המשותפת ולקוד של [`moodle/`](../moodle/). מפעילים אותו במחשב שמסנכרן את התיקייה:

```bash
python -m dashboard serve
```

או בלחיצה כפולה על `start.bat`. האתר נפתח בכתובת `http://localhost:8765`.

| קובץ | מה הוא עושה |
|---|---|
| `shared_folder.py` | מוצא במחשב את `YallaLinearit/Exercise Checking System` |
| `folder_view.py` | קורא את המבנה לתצוגה: קורסים, מטלות ומספרי הגשות. בלי שמות |
| `actions.py` | הפעולות: משיכה (`moodle ingest`) עם נעילה ובדיקת עותקים כפולים, בדיקה ברקע (`grading/`), בדיקת העתקות ברקע (`copying/`), הכנת החזרה (`moodle upload`), העלאה למודל ברקע (`moodle send`), והמצב לאתר |
| `web_server.py` | השרת: מגיש את האתר ואת `/api/...` |
| `updater.py` | עדכון עצמי: פעם בשעה שואל את GitHub אם `main` התקדם. כשכן, והתיקייה על `main` בלי שינויים ושום דבר לא רץ, הוא מכין הכול כשהשרת עוד עובד (עדכון של Claude Code, וחזרה של הגרסה החדשה מתיקייה זמנית: `python -m dashboard rehearse`), ורק אז עובר אליה. גרסה שלא עולה לא נלקחת. `version` ב-`/api/health` וב-`/api/changes`, והאתר נטען מחדש כשהיא משתנה. `AUTO_UPDATE=off` ב-`.env` מכבה |
| `keeper.py` | מחזיק את השרת: `python -m dashboard serve` הוא התהליך הזה, והשרת הוא הילד שלו. שרת שיצא כדי להתעדכן עולה שוב מיד (כ-4 שניות), ומי שהיה מחובר נשאר מחובר. כל יציאה אחרת עוברת הלאה, ו-`autostart.vbs` מעלה את `start.bat` כמו תמיד |
| `skills.py` | הסקילים של הצוות בכל מחשב: בכל הפעלה של השרת (וכך אחרי כל עדכון מ-`main`) בונה את `exercise-grader` מהקוד של המחשב הזה ב-`~/.claude/skills` (`tools/extract_skill.install`), רק אם הוא חסר או נשאר מאחור. עותק ידני (ה-ZIP) מועתק קודם ל-`~/.claude/skill-backups/`. סקיל שהשרת התקין וירד מ-`TEAM_SKILLS` נמחק (`extract_skill.retire`); סקיל שהותקן ביד לא נמחק לעולם. ברקע; כישלון לא עוצר את השרת. `INSTALL_SKILLS=off` ב-`.env` מכבה |
| `new_api.py`, `new_requests.py` | הכתובות של הממשק החדש (`/api/new/*`); בראש `new_api.py` טבלה: איזו כתובת נמצאת באיזה קובץ. `new_requests.py` הוא המקום האחד שבודק איזה קורס ואיזו מטלה הבקשה מבקשת (`assignment_dir`, `course_dir_of`), ואיך עונים על שגיאה. מי רשאי: `permissions.py` |
| `new_moodle_count.py` | `POST /api/new/moodle-count`: הסקריפט שסופר במודל כמה הגישו ומחכה שיבחרו באתר כמה למשוך, והמספרים שהוא החזיר (`moodle/moodle_count.py`) |
| `new_details.py`, `new_material.py`, `new_understand.py` | פרטי המטלה והניקוד; דף התרגיל והפתרון הרשמי; ו"Claude, מה הבנת?" על הטקסט החופשי של הקורס |
| `new_marked.py` | העבודה כמו שהסטודנט יקבל אותה: העמודים של הקובץ המסומן כתמונות (מאותו מטמון של `actions.py`), ואיפה כל הערה עומדת עליהם |
| `new_rubric.py` | טבלת הכתובות של מנוע המחוון (`GET`, `POST`): לכל כתובת הפונקציה שעונה לה. מסביבו: `new_rubric_state.py` (מה שהמסך קורא), `new_rubric_draft.py` (מה שנענה מיד: הטבלה, הדילמות, ההערות), `new_rubric_jobs.py` (מה שרץ ברקע: בנייה, סבב, ייבוא, עבודות לדוגמה, כיול, אישור), `new_rubric_skill.py` (סקיל הבדיקה) ו-`new_rubric_errors.py` (השגיאות) |
| `new_rubric_state.py`, `new_jobs.py` | `GET /api/new/rubric?course=&assignment=` נותן את המצב שהמסך קורא, ורק קורא: `moodleId`, `materials` (מה יש למטלה, `rubric/materials.py`; שום דבר מזה לא חובה), `file` (המחוון שנמסר; `approved` = יש "מאושר" אחרי שורת "נמסר" האחרונה), `draft` (או `{error}` כש-State.json לא נקרא; `rendered`, ו-`syncing` כשה-Rubric.md / Rubric.pdf שבמחשב הזה אינם אלה ש-State.json רשם), `lock` (ריצה של מחשב אחר), `job` (העבודה כאן) ו-`work`. שגיאות כמו ב-`new_api`, ובנוסף `draft.Busy` / `Conflict` / `new_jobs.Running` / `NotDelivered` ב-409 (`new_rubric_errors.error_of`). `new_jobs` הוא רישום עבודות הרקע, עבודה אחת לכל מטלה (`Job` חדש בכל `start`), ואת מה שרץ בו `web_server._busy_jobs` נותן לעדכון העצמי, כך שהוא מחכה. פונקציית עבודה כותבת לטיוטה מהחוט של עצמה. השרת מפעיל גם את הניקוי של תיקיית העבודה (`start_sweep`) |
| `public_status.py` | לוח המספרים הציבורי: במחשב שיש ב-`.env` שלו `PUBLIC_STATUS_GIST`, מפרסם ל-gist (דרך `gh`) סיכום של מספרים בלבד: לכל מטלה כמה נמשכו, נבדקו, מחכות לבדיקה ידנית, אושרו והוחזרו, מתי, ומי מושך. בלי מספרי הגשות, ציונים, הערות או קבצים. רק כשמשהו השתנה, ופעם בשעה גם בלי. האתר מציג אותו למי שאין במחשב שלו מערכת |
| `settings.py` | קורא את `.env` (מפתח Claude) |

## ממשק

| | |
|---|---|
| **נכנס** | בקשות מהאתר ומהסנכרון ב-HTTP (`http://127.0.0.1:8765/api/...`, הטבלה למטה), והתיקייה המשותפת. למחוון: גם `פדגוגי/Working notes/` (`Draft/`, `Dilemmas.json`, `Rubric remarks/`, `Rubric run in progress.txt`), `Grading notes/NNNN.json` (`rubric_fp`) ו-`<קורס>/Learned rule proposals/`, דרך `rubric/` |
| **יוצא** | JSON לאתר (מספרים, בלי שמות), והפעולות עצמן דרך החלקים האחרים. מחוון: מסירה ל-`פדגוגי/`, חבילת סקיל בתיקיית הקורס והתקנתה ב-`~/.claude/skills` (`new_rubric_skill.publish`), ועבודות רקע של Claude שמריצות את `rubric/` (בנייה, סבב, עבודות לדוגמה, כיול, ייבוא); אף עמוד של סטודנט לא נכתב בתיקייה המשותפת |
| **מפייתון** | אף חלק לא מייבא את הדשבורד (`INTERFACE` ריק). הממשק שלו הוא ה-API |
| **תלוי ב** | בכל החלקים: הוא מה שמרכיב את המערכת. בהפעלה (`web_server.connect_stores`) הוא מחבר ל-grading את יומן האירועים ואת הסטטיסטיקה |

הדשבורד הוא לא מועמד לסקיל: הוא השרת שמחבר את כל השאר. `shared_folder.py` ו-`settings.py` עברו לליבה ב-`moodle/`, והקבצים
שכאן הם כינויים כדי שייבוא ישן ימשיך לעבוד.

## ה-API של השרת

| כתובת | מה עושה |
|---|---|
| `GET /api/health` | האם התיקייה נמצאה |
| `GET /api/state` | כל הקורסים, המטלות וההגשות, לפי מספר בלבד, ויומן הפעילות של כל מטלה (משיכות, קובצי הציונים, העלאות שאומתו). לכל הגשה גם מה שב-Grading notes: הערות וטעויות לכל שאלה, שאלות לא ודאיות, הסימונים וסוג הבעיה, ומי לקח אותה (`claim`). `me`: השם שלי בצוות |
| `GET /api/new/rubric/stale` | עבודות לא מאושרות שנבדקו במחוון קודם (`rubric/stale.py`, קריאה בלבד, `can:grade`): `older`, `unknown` (בלי `rubric_fp`), `mine`/`free` (מה שכפתור "לבדוק שוב" רשאי לשלוח), `others` לפי שם מי שלקח, ו-`perWorkUsd` (`usage.average(root, "grade")`, `null` כשעוד לא נמדד: במסך $0.6). בדיקה חוזרת מתחילה רק ב-`POST /api/new/regrade` אחרי "כן" |
| `GET /api/new/rubric?course=&assignment=` | מצב המחוון של מטלה (`SIGNED`, קריאה בלבד; ראו `new_rubric.py` למעלה). `GET /api/new/rubric/table` (`can:rubric`) נותן את הטבלה של הטיוטה, `GET /api/new/rubric/dilemmas` את הדילמות ו-`GET /api/new/rubric/samples` את תוצאות עבודות הדוגמה |
| `POST /api/new/rubric/build` · `stop` · `import` · `import-text` | `can:rubric`. בנייה ממה שיש (ריצה של Claude במחשב הזה, מהמנוי של מי שלוחץ; 202 עם `job`): שום חומר לא חובה, `y` רשות (ברירת המחדל `rubric.works_for`: 5), ומסרבת רק כשאין ממה לבנות. בסופה אותה עבודה ממשיכה לסבב הראשון של 5 עבודות (`kind` הופך ל-`samples`). עצירתה, ייבוא מחוון קיים (קובץ, ואז הטקסט המתומלל) לטיוטה. אותו מחשב וחשבון: עבודת רקע אחת למטלה (`new_jobs`), וכשמחשב אחר מחזיק את הנעילה, 409 עם מי ומאז מתי |
| `POST /api/new/rubric/table` · `render` · `open` · `step` · `approve` · `discard` | `can:rubric`. שמירת הטבלה עם בניית PDF, בנייה מחדש של ה-PDF, פתיחת מחוון מאושר לעריכה, מעבר בין שלבי המסך (`dilemmas`/`samples`/`approve`), מסירה ואישור (`approve` היא הכתובת היחידה שמחליפה את המחוון שהבדיקה קוראת; מפרסמת גם את סקיל הבדיקה; 409 לפני הכול כשעבודה רצה כאן או מחשב אחר מחזיק את המטלה, וכשהטיוטה עוד מסתנכרנת), וזריקת הטיוטה (`{"yes": true}`; מחזירה לפתוחות את ההערות שהסבבים שלה טיפלו בהן, `rubric.rounds.discard`, ועונה `{draft, reopened}`) |
| `POST /api/new/rubric/dilemmas` · `questions` · `remark` · `round` · `patches` · `samples` · `next` · `calibrate` · `publish` | הכרעה, הוספה ומחיקה של שאלה על המחוון, ועוד 10 שאלות של Claude (`can:rubric`, ריצה ברקע); הערה על המחוון (`can:review`, כמו עריכת ציון); סבב הערות, החלת תיקונים שסומנו, 5 עבודות לפי הטיוטה, `next` (`{ids?, confirm: true}`: סבב הערות, כל התיקונים שלו לטיוטה, ועוד 5 עבודות, בריצה אחת), כיול מעבודות שנבדקו ובנייה מחדש של סקיל הבדיקה (`can:rubric`, ריצות Claude ברקע שהמסך מראה את מחירן לפני ה"כן"). `new_rubric.publish` עצמה מסרבת כשבדיקה של המטלה רצה (`grading_runs`: `Grading part * in progress.txt`, או בדיקה במחשב הזה), לכל קורא: `publish` עונה 409 לפני עבודה, והאישור נשאר עם `skill.error` |
| `POST /api/new/rubric/note-why` | למה הערה של המערכת לא טובה (`new_teach.py`, `rubric/taught.py`; `can:review`): ההסבר נשמר מיד כהצעה לכלל של הקורס, ו-Claude של המחשב הזה מנסח אותו ברקע ככלל כללי (בלי כלים, `new_teach.md`). בלי Claude הנוסח הוא ההסבר עצמו |
| `POST /api/new/rubric/guidance` | "במילים שלך" של המטלה והגמישות בניקוד (`new_guidance.py`, `grading/guidance.py`; `can:rubric`): `{text, level, at}`. 409 כשבדיקה רצה, ו-409 עם מה שנשמר כשמישהו אחר שמר בינתיים. מטלה שיש לה סקיל: הוא נבנה מחדש לבד |
| `GET /api/new/rubric/learned` · `POST` | הצעות לכללי הקורס (`rubric/learned.py`): הרשימה לכל מי שבונה מחוון (`can:rubric`); קבלה או "לא עכשיו" רק למנהל הקורס הזה (`manage:course`: אדמין, או מנהל של הקורס; כל אחד אחר נדחה) |
| `GET /api/new/tex` · `POST /api/new/tex/check` · `/install` | MiKTeX במחשב הזה (`can:rubric`): מצב, בדיקה אמיתית של בניית מחוון קטן, והתקנה רק אחרי `{"yes": true}` |
| `GET /api/state` (שדה `usage`) | עלות הבדיקה עד עכשיו, מתוך `Grading usage*.jsonl` בתיקייה המשותפת (`usage.py`; קובץ לכל מחשב, ונקרא רק קובץ שהשתנה): מספר ריצות, עלות כוללת וממוצעת (שווה ערך ל-API, לא חיוב), חלק הקלט שנקרא מהמטמון, ולפי מודל. `null` כשעוד לא נכתבה ריצה. האתר מציג אותו בלוח הבקרה, בחלונית "עלות הבדיקה" |
| `GET /api/changes` | חתימה של תיקיית OneDrive (שמות, זמנים וגדלים של הקבצים שהמצב נבנה מהם). האתר שואל כל 5 שניות וטוען מחדש רק כשהיא משתנה, כך שמה שאחרים בצוות עשו מופיע לבד |
| `POST /api/refresh` | הכפתור "סנכרון" בשורה העליונה של האתר: קורא מחדש את כל התיקייה (בלי זיכרון מהקריאה הקודמת) ומחזיר `{state, sig, onedrive, at}`. `onedrive` (`onedrive_check.py`): האם התיקייה בתוך OneDrive (`synced`), האם OneDrive.exe רץ (`running`, ו-`started` אם הופעל עכשיו), האם הוא מחובר עכשיו לתיקייה הזאת (`connected`: מצב הספק ש-Windows שומר; `false` = שום דבר לא עולה ולא יורד, גם כש-OneDrive.exe רץ. גם ב-`/api/changes`, `oneDriveConnected`, והאתר מציג אזהרה בכל עמוד בלי לחיצה), האם האוניברסיטה דורשת התחברות מחדש (`signin`: AADSTS50076 ביומן AAD ב-20 הדקות האחרונות), וכמה קבצים מהמחשב הזה עוד לא עלו לענן (`pending`, `pendingFiles`). האתר מראה מה השתנה בכל מטלה (נמשכו, נבדקו, הוחזרו) ומה מצב OneDrive. 503 כשהתיקייה לא נקראת, עם הסבר איך להתחבר מחדש |
| `GET /api/claims?course=&assignment=` | מי לקח איזו עבודה ואילו כבר נבדקו |
| `POST /api/claims` | לוקח עבודות (`take`: מספרים, או `next`: כמה מהפנויות) או מחזיר עבודות שלי (`release`) |
| `POST /api/tasks` | לוקח (`take: true`) או משחרר את המשיכה (`stage: "pull"`) או את ההחזרה (`"return"`) של מטלה, גם של מטלה שעוד לא נמשכה. ב-`/api/state` כל מטלה מקבלת `owners` |
| `POST /api/me` | השם שלי בצוות (`name`), נשמר ב-`.env` של המחשב. מה שכבר לקחתי עובר לשם החדש |
| `GET /api/file?path=` | קובץ PDF של הגשה, רק מתיקיות 1-2-3 (ב-1 גם תמונות). עם `&download=1` הוא יורד בשם `0023 - submission.pdf` או `0023 - graded.pdf`. טבלת המפתח לא נשלחת לעולם |
| `POST /api/pull` | משיכה: אם אין ZIP של המטלה בתיקיית ההורדות, Claude בכרום מוריד אותו ממודל (המערכת מחכה עד שההורדה מסתיימת), ואז `moodle ingest`. 422 עם הסבר אם ההורדה לא התחילה. בהגשה שעוד לא נמשכה (מקום ריק מעשר ההגשות של הקורס) שולחים גם `moodleId`, והתיקייה `Assignment N` נוצרת עם המזהה. `limit` (מספר שלם חיובי): לא יותר מכמה הגשות, הראשונות בטבלת ההגשות במודל שיש להן הגשה (למשל 30 לניסוי). מתעלמים ממנו עם `full`. משיכה מוגבלת נרשמת ב-`Pull log.csv` (עמודה `partial`), והמשיכה הבאה בלי הגבלה מבקשת את כולם ולא רק את מה שהשתנה, כדי שמי שנשאר בחוץ יגיע. המספרים של מי שכבר נמשך נשמרים |
| `POST /api/grade` | מתחיל בדיקה עם Claude ברקע: `{course, assignment, ids?, model?, parallel?, instructions?, sendSolution?}`. דרך מפתח ה-API אם יש, אחרת דרך Claude Code שמחובר במחשב. בלי שניהם: 400 עם הסבר |
| `GET /api/grade` | מצב הבדיקה שרצה: כמה נבדקו, מה נכשל, וסיכום בסוף |
| `POST /api/copying` | מתחיל בדיקת העתקות ברקע (`copying/check.py`, בלי Claude): `{course, assignment}`. 202 עם המצב, 409 אם כבר רצה אחת. התוצאה ב-`copying` של המטלה ב-`/api/state`: הזוגות החשודים (מספרים בלבד), העמודים שחוזרים אצל הרבה הגשות, ו-`stale` אם הגיעו קבצים מאז |
| `GET /api/copying` | מצב בדיקת ההעתקות שרצה: `done` מתוך `total` קבצים, וסיכום בסוף |
| `GET /api/pages?course=&assignment=&number=` | כמה עמודים יש בהגשה (כל הקבצים שלה יחד, כמו ש-Claude ראה אותם), ו-`sizes`: [רוחב, גובה] של כל עמוד |
| `GET /api/reference?course=&assignment=` | לבדיקה הידנית: לכל שאלה במחוון נוסח השאלה, התשובה הסופית ופתרון המרצה (`report.reference`). בלי גיליון ובלי `rubric.json` השדות ריקים. `edits`: הנוסח שהצוות כתב במקום |
| `POST /api/reference` | נוסח של הצוות לשאלה, לתשובה או לפתרון של סעיף: `{course, assignment, label, field: question/final/solution, text}`. `text` ריק מחזיר את נוסח המרצה. נשמר ב-`Reports/Reference edits.json`; מחזיר את כל השאלות מחדש. 422 לסעיף שלא במחוון או לשדה אחר |
| `GET /api/page?course=&assignment=&number=&page=` | עמוד אחד של הגשה כתמונה (JPEG), לבדיקה הידנית |
| `POST /api/review` | בדיקה ידנית: `{course, assignment, number, points[], comments[], feedback, mistakes[][], marks[], submitted[]}` (`marks`: סימונים שאדם שינה, `{i, x0, y0, x1, y1}` באלפיות של העמוד, עם `text` להערה שנכתבה מחדש או `remove: true` לסימון שנמחק; התשובה אומרת `marks_moved`. `submitted`: מה הוגש לכל סעיף במחוון, במטלה שהציון שלה במודל נקבע לפי ההגשה; התשובה אומרת `course_grade`). שומר ב-Grades.csv כמאושר (מי ומתי) ומעדכן את עמוד הציון בעבודה המסומנת. 422 אם הניקוד לא לכל השאלות |
| `POST /api/return` | הכנת החזרה: `moodle upload` |
| `POST /api/upload/prepare` | הכנת העלאה למודל: `{course, assignment}`. בונה אצווה של העבודות המסומנות שחדשות או השתנו ומחזירה סיכום וגם `id`. 422 עם הסבר אם אי אפשר (או אם מישהו מעלה עכשיו) |
| `POST /api/upload/prepare/start` | אותה הכנה ברקע, לחלון ההעלאה (`website/upload-window.js`). הכנה של אותה מטלה שכבר רצה לא מתחילה שוב |
| `GET /api/upload/preparing` | מצב ההכנה: `running`, `percent`, `eta_s`, `error`, וכשהיא מוכנה `batch`, עם `zeros`: מי עומד לקבל 0 בלי שאדם אישר |
| `POST /api/upload/start` | מתחיל להעלות ברקע את האצווה: `{course, assignment, batchId}`. 202 עם המצב. 409 אם כבר רצה העלאה או אם האצווה כבר לא העדכנית |
| `GET /api/upload` | מצב ההעלאה שרצה: `running`, `done` מתוך `total`, `current`, `stopped`, `message` |
| `POST /api/upload/stop` | מבקש לעצור אחרי ה-ZIP שמועלה עכשיו |
| `GET /api/moodle` | האם Claude Code מותקן ומחובר במחשב (נשמר דקה) |
| `POST /api/moodle/check` | האם Chrome ומודל מוכנים: `{course, assignment}` (ריצה קצרה של Claude) |
| `GET /api/ready?course=&assignment=` | רשימת המוכנות להעלאה, מהירה: Claude Code מותקן, מחובר, ותוצאת הבדיקה האחרונה של Chrome ומודל (נשמרת 30 דקות) |
| `POST /api/ready/check` | מריץ את בדיקת Chrome ומודל מחדש: `{course, assignment}` |
| `POST /api/claude/login` | מתחיל את ההתחברות של Claude Code (`claude auth login`). ההתחברות מסתיימת בכניסה בדפדפן. גם מחדש התחברות שנגמרת בתוך 10 ימים (`claudeEnds` ב-`GET /api/health`) |
| `POST /api/claude/install` | מתקין את Claude Code במחשב |
| `POST /api/open` | פותח תיקייה בסייר הקבצים |

**אבטחה:** השרת מאזין רק למחשב עצמו. כל בקשה שמשנה משהו חייבת את הכותרת `X-Assignment-Checker`, Host של המחשב, ו-Origin של המחשב או של האתר הציבורי (`https://bodek-hacham.vercel.app` בדיוק, `SITE_ORIGINS` ב-`web_server.py`), כדי שאתרים אחרים לא יוכלו להפעיל אותו. רק האתר הציבורי מקבל הרשאת CORS לקרוא תשובות (כולל ה-preflight של Private Network Access בכרום). כתובות תצוגה מקדימה של Vercel לא מקבלות אותה.

## רק מודל אמיתי

אין מצב הדגמה ואין נתונים בדויים. לפני כל משיכה ולפני כל העלאה (`actions.require_moodle`) המערכת בודקת שהתוסף של Claude בכרום מחובר ושכרום מחובר למודל: בדיקה מוצלחת מ-30 הדקות האחרונות מספיקה, ואחרת רצה בדיקה קצרה עכשיו. אם משהו לא מחובר, לא מושכים ולא מעלים כלום. משיכה תמיד מורידה ממודל מחדש: ZIP שמחכה בתיקיית ההורדות לא נקלט.

## העלאה למודל מהאתר

בשלב 3, כשהאתר רץ דרך השרת, לחיצה על "העלה N למודל" מציגה קודם רשימת מוכנות: האם Claude Code מותקן (עם כפתור התקנה), האם הוא מחובר (ההתחברות מתחילה לבד והכניסה בדפדפן משלימה אותה), והאם Chrome ומודל מחוברים. אחר כך חלון אישור, התקדמות, עצירה והמשך.

## פקודות נוספות

```bash
python -m dashboard where
```
מראה איפה נמצאת התיקייה המשותפת במחשב.

```bash
python -m dashboard list
```
מציג את הקורסים, המטלות ומספר ההגשות.

הבדיקות נמצאות ב-[`tests/dashboard/`](../tests/dashboard/).
