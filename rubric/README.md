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

## ממשק

| | |
|---|---|
| **נכנס** | `references/roles.md`, `SKILL.md` ו-`scripts/` של הסקיל; תיקיית המטלה (`פדגוגי/`, `Working notes/`); מזהה מודל לתיקיית העבודה |
| **יוצא** | `~/.rubric-work/<id>/` (עמודים, דוחות סוכנים), `פדגוגי/Working notes/Draft/` (`rubric.json`, `state.json`, עותקים של המאושר), `Rubric run in progress.txt` בזמן ריצה. הטיוטה לא נשלחת לבדיקה: בדיקה קוראת רק את ראש `פדגוגי/` |
| **פייתון** | רק מה שב-`INTERFACE` ב-`rubric/__init__.py`: `skill`, `work`, `draft` |
| **תלוי ב** | הליבה (`moodle.lock`, `atomic`, `paths`) ו-`grading.claude_cli.run_bounded`. את כלל עותקי ה-OneDrive יש לו בעותק משלו (`datastore` מעליו); `tests/integration/test_rubric_conflicts.py` שומר שהוא זהה לשל `datastore/doctor.py` |
