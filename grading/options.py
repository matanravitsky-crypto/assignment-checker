"""אפשרויות בדיקה של מטלה אחת: הכרעות של הצוות הפדגוגי שסותרות את ברירת המחדל של השלד.

המחוון קובע מה נכון וכמה מורידים. אבל כמה דברים השלד מחליט בעצמו, בהוראות (grade.SYSTEM) ובקוד, בלי לשאול את
המחוון: הערה שחוזרת הופכת ל"ראו הערה בסעיף X", רק סעיף לא קריא נשלח לאדם, דף אחד ארוך נחתך ונבדק. כשמטלה מכריעה
אחרת, היא כותבת את זה ב-`grading_options` שב-Assignment details.json, והשלד מתנהג לפי זה: גם מה ש-Claude קורא
(`fill`, המשפטים המתאימים ב-SYSTEM מוחלפים) וגם מה שהקוד עושה אחרי התשובה (grade.parse_answer, grade_one, עמוד הציון).

מטלה בלי `grading_options` נבדקת בדיוק כמו קודם: אותו SYSTEM בייט בבייט, אותה סכמה, אותו קוד.

    "grading_options": {
      "repeat_notes": "full",        ברירת מחדל "pointer": הערה שחוזרת בסעיף אחר = "ראו הערה בסעיף X"
      "manual_review": "doubt",      ברירת מחדל "unreadable": רק סעיף לא קריא נשלח לאדם
      "doubt_points": 3,             ב-"doubt": סכום טווחי הספק שמעליו העבודה נשלחת לאדם
      "technical_note": true,        ההערה הטכנית על הגשה לא תקינה: בעמוד הציון, מודגשת, ולא כהערה על העבודה
      "long_page": "not_graded",     ברירת מחדל "split": דף אחד ארוך נחתך לעמודים ונבדק
      "long_page_ratio": 4,          גובה חלקי רוחב שמעליו קובץ של עמוד אחד הוא "דף אחד ארוך"
      "exam_word": false,            ברירת מחדל true: בעמוד הציון "כדי שתראו איך הייתם נבדקים במבחן"
      "invert_dark": true,           כתב בהיר על רקע כהה (מצב כהה בטאבלט) נשלח ל-Claude בצבעים הפוכים
      "sync_marks": true,            סעיף שירדו בו נקודות שהסימונים לא מסבירים: Claude מתקן פעם אחת, ואם לא הסתדר, לאדם
      "sound_notes": true,           כללי ההערות של המרצה: שקילות בשני הכיוונים, בלי הערה על תשובה נכונה, סימון הקורס, הערה במילים
      "row_ids": true,               טעות נרשמת לפי מזהה השורה שלה במחוון ("9א.1"), ולכל סימון row; הקוד משלים את נוסח השורה
      "note_every_mistake": true,    כל טעות מסומנת במקומה עם הערה, גם כשלא יורדות עליה נקודות
      "first_by_order": true,        "הפעם הראשונה" של טעות שחוזרת: לפי סדר השאלות, ובתוך סעיף מלמעלה למטה
      "anchors": true,               לכל סימון anchor (מה כתוב במקום, ואיזה מבין ביטויים דומים), ומעבר הזום בוחר לפיו
      "typed_rule": "not_written",   ברירת מחדל "typed_answer": תשובה מוקלדת = 0 במודל ונבדקת. "not_written": צילום ודאי של
                                     פתרון שהסטודנט לא כתב: מתעלמים ממנו ובודקים את כתב היד (המרצה, 14.12);
                                     כל העבודה או רובה צילומים: לא נבדקת (0 גם לפי המחוון)
      "ink_guard": true,             כל עמוד עם הדיו שלו בתוך העמוד לפני הבדיקה (grading/factory/ink_guard); עבודה שהדיו שלה
                                     לא נשמר לא נבדקת ועוברת לאדם (הגשה 2, 7.12: 0585, 0718, 0808 נבדקו על דף ריק)
      "release_check": true,         הצ'קליסט לפני שחרור על כל עבודה מסומנת (grading/factory/checklist): עבודה שלא עוברת
                                     נשלחת לאדם עם הסיבה, ולא יוצאת כמו שהיא (הצוות, 7.12)
      "one_page": true,              כל העבודה בעמוד אחד, ויותר מסעיף אחד הוגש: לא נבדקת, גם כשהעמוד לא ארוך (הצוות, 7.12)
      "note_style": true             ההערות והמשוב בלי קו ארוך, בלי ביטויים קבועים ובלי סימני קריאה (הצוות, 7.12)
    }
"""
from __future__ import annotations

from ._system_text import DEFAULT

KEY = "grading_options"

DEFAULTS: dict = {
    "repeat_notes": "pointer",
    "manual_review": "unreadable",
    "doubt_points": 3.0,
    "technical_note": False,
    "long_page": "split",
    "long_page_ratio": 4.0,
    "exam_word": True,
    "invert_dark": False,
    "sync_marks": False,
    "sound_notes": False,
    "row_ids": False,
    "note_every_mistake": False,
    "first_by_order": False,
    "anchors": False,
    "typed_rule": "typed_answer",
    "ink_guard": False,
    "release_check": False,
    "one_page": False,
    "note_style": False,
}
# מה שכל סקיל בדיקה חדש מקבל (הצוות הפדגוגי, הכרעות 29.11-1.12.2026; אורי, 2026-12-01: "מובנים ותמיד"). הסקיל שבונה
# סקילי בדיקה כותב את אלה ל-Assignment details.json של כל מחוון חדש שהוא מלביש על השלד (tools/assignment_skill.build).
# מטלות שנבנו לפני כן (הגשות 0, 1, 3) נשארות על DEFAULTS עד שמישהו כותב להן grading_options
STANDARD: dict = {
    "repeat_notes": "full",
    "manual_review": "doubt",
    "doubt_points": 3,  # הצוות הפדגוגי, 7.12.2026, סופי (במקום 5 של 3.12), עם פחות בדיקות ידניות דרך הכרעה במחוון
    "technical_note": True,
    "long_page": "not_graded",
    "long_page_ratio": 4,
    "exam_word": False,
    "invert_dark": True,
    "sync_marks": True,
    "sound_notes": True,
    # הצוות הפדגוגי, 2.12.2026 (חמישה פערים בשלד): טעות נרשמת לפי מזהה השורה שלה במחוון; כל טעות מסומנת עם הערה, גם
    # בלי ניכוי; "הפעם הראשונה" נקבעת בסדר קבוע; ולכל סימון עוגן, כדי שהמלבן לא ייצמד לביטוי דומה לידו
    "row_ids": True,
    "note_every_mistake": True,
    "first_by_order": True,
    "anchors": True,
    # הצוות הפדגוגי, 3.12.2026 (grade-linear-4 v47, G.12): פתרון שהסטודנט הקליד בעצמו נבדק כרגיל; רק צילום ודאי של פתרון
    # שהוא לא כתב (אתר, מחולל פתרונות, קובץ פתרונות, מחשבון מטריצות) הופך את העבודה ללא נבדקת, 0 בשני הציונים
    "typed_rule": "not_written",
    # הצוות הפדגוגי, 7.12.2026 (rubric-to-grader-factory): הגנת הדיו, הצ'קליסט לפני שחרור, עבודה בעמוד אחד לא נבדקת,
    # והערות שלא נשמעות כמו AI
    "ink_guard": True,
    "release_check": True,
    "one_page": True,
    "note_style": True,
}
CHOICES = {"repeat_notes": ("pointer", "full"), "manual_review": ("unreadable", "doubt"),
           "long_page": ("split", "not_graded"), "typed_rule": ("typed_answer", "not_written")}


class BadOptions(ValueError):
    """`grading_options` holds a name or a value this code does not know. Grading stops: a typo must not silently
    grade a whole assignment by the default rules."""


def read(details: dict | None) -> dict:
    """The assignment's options, each one set (DEFAULTS for what the assignment does not say)."""
    raw = (details or {}).get(KEY) if isinstance(details, dict) else None
    if raw is None:
        return dict(DEFAULTS)
    if not isinstance(raw, dict):
        raise BadOptions(f"{KEY} צריך להיות אובייקט (שם: ערך)")
    out = dict(DEFAULTS)
    for name, value in raw.items():
        if name not in DEFAULTS:
            raise BadOptions(f"{KEY}: אין אפשרות בשם \"{name}\". האפשרויות: {', '.join(DEFAULTS)}")
        default = DEFAULTS[name]
        if name in CHOICES:
            if value not in CHOICES[name]:
                raise BadOptions(f"{KEY}.{name}: \"{value}\" אינו אחד מ-{', '.join(CHOICES[name])}")
        elif isinstance(default, bool):
            if not isinstance(value, bool):
                raise BadOptions(f"{KEY}.{name}: true או false")
        elif isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
            raise BadOptions(f"{KEY}.{name}: מספר חיובי")
        out[name] = float(value) if isinstance(default, float) else value
    return out


def with_standard(details: dict) -> dict:
    """The details of a rubric dressed on the skeleton for the first time: STANDARD, and over it whatever the
    assignment already says for itself (one value changed, or `{}`... which stays `{}`: an explicit "the skeleton's
    defaults"). Checked like any options (BadOptions)."""
    own = details.get(KEY)
    if own == {}:
        return details
    merged = {**STANDARD, **(own if isinstance(own, dict) else {})}
    read({KEY: merged if own is None or isinstance(own, dict) else own})
    return {**details, KEY: merged}


# "כללים לכל מחוון" (rubric-builder/assets/universal-rules.json) נשלחים עם כל מחוון, ואומרים את ברירת המחדל
_COURSE_POINTER = "ההערה המלאה בפעם הראשונה, ובכל סעיף אחר \"ראו הערה בסעיף X\"."
_COURSE_FULL = "בכל סעיף ההערה המלאה במקומה, בלי הפניה לסעיף אחר."


def course_rules(text: str, opts: dict | None) -> str:
    """The rubric text Claude reads, with the course rules' own sentence on repeated notes brought in line with the
    assignment's option: under "full" the pointer sentence must not be read at all."""
    if (opts or {}).get("repeat_notes") == "full":
        return text.replace(_COURSE_POINTER, _COURSE_FULL)
    return text


def is_default(opts: dict | None) -> bool:
    return not opts or all(opts.get(k, v) == v for k, v in DEFAULTS.items())


# ---------- מה ש-Claude קורא: המשפטים שמחליפים את ברירת המחדל ----------
_MATERIAL_WINS = (" כשחומר הבדיקה של המטלה (המחוון והדגשים) קובע משהו אחרת מההוראות האלה או מ\"כללים לכל מחוון\" "
                  "(מה נחשב typed או submitted, נוסח ההערות, ניכוי, מה עושים בספק), חומר המטלה קובע.")

# המרצה (נדב מאיר), 1.12.2026, על חמש עבודות שסקיל הבדיקה של הגשה 4 בדק: ירדה נקודה על "כיוון גרירה" במשפט שהוא שקילות,
# נכתבו הערות על תשובות נכונות ("ההסבר המלא", "מומלץ לפתור בדירוג"), הוצע סימון שאינו של הקורס, והערה לא הובנה
_SOUND_NOTES = (" הערות נכונות ומובנות (המרצה, 1.12.2026): (א) משפט של הקורס שהוא שקילות (אם ורק אם; למשל A הפיכה ⇔ ל-Ax=0 "
                "רק הפתרון הטריוויאלי ⇔ A שקולת שורה ל-I ⇔ בצורה הקנונית שלה אין שורת אפסים): נימוק שמשתמש בכל אחד "
                "מהכיוונים נכון. לא מורידים ולא מעירים על \"כיוון הגרירה\". (ב) תשובה נכונה ומנומקת לא מקבלת הערה: לא "
                "\"ההסבר המלא\", ולא המלצה על דרך אחרת כשהדרך שנבחרה נכונה (הופכית לפי נוסחה ולא בדירוג). (ג) הערה על "
                "סימון משתמשת בסימון של הקורס כמו שהוא כתוב במחוון. פעולת שורה נכתבת עם חץ אל השורה שמשתנה "
                "(R2-R1→R2), לא עם \"=\", גם כשההערה היא על סוגריים, על סדר או על פעולה שלא נרשמה (R3/(2+i)→R3, "
                "לא \"R3/(2+i)\" לבד). כשהמחוון לא נותן את הסימון הנכון, כותבים רק מה לא מקובל, בלי להציע סימון. "
                "(ד) הערה היא משפט במילים שסטודנט מבין בלי הקשר: מה שגוי ולמה. לא שרשרת חיצים (\"הפיכה ⇒ קנונית I3\"). "
                "(ה) לפני ניכוי על טענה של הסטודנט בודקים שהיא באמת שגויה מתמטית, ולא רק מנוסחת אחרת מהפתרון.")

_FULL_NOTES = {
    "repeat": "בכל סעיף ההערה המלאה במקומה, עם ה-deduct של אותו סעיף, גם כשאותה טעות כבר הוערה בסעיף קודם. לא כותבים "
              "\"ראו הערה בסעיף X\", \"כמו בסעיף הקודם\" או כל הפניה אחרת לסעיף אחר או לעמוד הציון.",
    "repeat_only": "",
    "repeat_fixed": " טעות שכבר הוערה בסעיף קודם: גם כאן ההערה הקבועה של השורה, מלאה, בלי הפניה לסעיף הקודם.",
}

_DOUBT = {
    "one_number": "אחרי ההכרעה points הוא הניקוד הסביר ביותר. כשנשאר ספק אמיתי בניקוד שהמחוון וחומר הבדיקה לא מכריעים "
                  "(שתי קריאות סבירות של אותה שורה, דילמה שאין לה שורה), points_low ו-points_high הם הניקוד הנמוך והגבוה "
                  "ביותר שמתרגל סביר היה נותן; בלי ספק כזה שלושתם שווים. לא מנפחים: טווח רק לספק שאפשר לנמק במשפט אחד.",
    "unreadable": "0 בסעיף, submitted=true, unsure=false, ובהערה לסטודנט \"חסר: פתרון קריא\" ומה בדיוק לא ברור ואיפה "
                  "(למשל \"חסר: פתרון קריא, הספרה בשורה השנייה לא ברורה, 3 או 8\"). אי-קריאות אינה ספק בניקוד ואינה נשלחת "
                  "לבדיקה ידנית: points_low = points_high = 0.",
    "range_fields": "- points_low, points_high: שווים ל-points, חוץ מסעיף שיש בו ספק אמיתי בניקוד (ראו סדר ההכרעה), ואז "
                    "הנמוך והגבוה האפשריים, ו-points ביניהם.\n"
                    "- unsure: true רק בסעיף שיש בו טווח (points_low קטן מ-points_high). בכל סעיף אחר false.",
    "manual_review": "בדיקה ידנית (הכרעת הצוות הפדגוגי של המטלה). הקוד מחבר את הטווחים (points_high פחות points_low) של כל "
                     "הסעיפים, ושולח את העבודה לאדם כשהסכום גדול מ-{doubt} נקודות. לכן needs_review=true רק באחד משני "
                     "המקרים: review_kind \"uncertain\" כשסכום הטווחים שלכם גדול מ-{doubt}, ו-review_kind \"format\" כשלא "
                     "ברור אם איכות ההגשה מאפשרת בדיקה (מקרה גבולי בין \"בודקים כרגיל\" לבין \"לא נבדקת\"). בכל מקרה אחר "
                     "needs_review=false: סעיף לא קריא (0 לסעיף, עם הערה), סעיף או שאלה שלא נמצאו אחרי מעבר על כל העמודים, "
                     "הגשה לא לפי הכללים, קובץ של מטלה אחרת, וחשד להעתקה (העתקה ודאית מזהה הקוד, לא אתם).\n"
                     "- review_reason: לכל סעיף שבספק: הסעיף, העמוד, הטווח והשאלה שאדם צריך להכריע בה. למשל: "
                     "\"4ב, עמוד 3, 5 עד 9: לא ברור אם החישוב השני הוא בדיקה או התשובה\".\n"
                     "- review_kind: \"uncertain\" או \"format\" כשמבקשים, ומחרוזת ריקה כשלא.",
}

_TECHNICAL = {
    "scan_note": "- הגשה שאינה תקינה מבחינה טכנית (סריקה עקומה, מסובבת, הפוכה או שוכבת; חשוכה או עם צללים כבדים; "
                 "מטושטשת; דפים חתוכים; רקע מלוכלך; כתב שנראה מהצד השני של הדף) שאפשר לקרוא: "
                 "בודקים כרגיל, ולא כותבים על זה שום סימון ושום הערה על העבודה עצמה. את ההערה הטכנית כותבים פעם אחת, "
                 "בשדה technical_note, בנוסח שחומר הבדיקה של המטלה קובע לה, מילה במילה. הקוד מדפיס אותה בעמוד הציון. "
                 "technical_note רק לליקוי סריקה אמיתי מהרשימה: קובץ דיגיטלי נקי (ייצוא מטאבלט או מאפליקציה) אינו "
                 "ליקוי סריקה, גם כשהכתב צפוף, קטן או בעמוד אחד, ולא כותבים עליו technical_note (הגשה 2, 15.12).",
    "extra_fields": "technical_note: ההערה הטכנית על הגשה לא תקינה (ראו למעלה), פעם אחת לכל ההגשה ובלי ניכוי. מחרוזת ריקה "
                    "כשההגשה תקינה. כתב יד על טאבלט, גם כתב בהיר על רקע כהה, הוא הגשה תקינה.\n"
                    "not_graded: true רק כשהליקוי הטכני שיטתי, ברוב העמודים, עד שהעבודה לא ניתנת לבדיקה הוגנת (לפי מה "
                    "שחומר הבדיקה של המטלה קובע). אז עדיין עוברים על כל העמודים וקובעים submitted לכל סעיף ו-typed, אבל "
                    "לא מנקדים ולא מסמנים: points 0 בכל הסעיפים ו-annotations ריק. עמוד אחד גרוע בעבודה שהושקעה: "
                    "not_graded=false, בודקים כרגיל, עם technical_note. מקרה גבולי: not_graded=false, בודקים כרגיל, "
                    "ו-needs_review=true עם review_kind \"format\".\n"
                    "not_graded_why: למה העבודה לא נבדקה, כש-not_graded=true; מחרוזת ריקה כשלא. \"illegible\": כתב היד "
                    "אינו קריא ברוב העבודה, גם בהגדלה. \"too_small\": העבודה מסודרת, אבל הכתוב זעיר ביחס לעמוד ותופס "
                    "חלק קטן ממנו, כך שאי אפשר לקרוא אותו בביטחון. \"scan\": ליקוי סריקה שיטתי (חשוכה, מטושטשת, עקומה, "
                    "חתוכה). ב-illegible וב-too_small אין ליקוי סריקה: technical_note ריק.\n\n",
}
# without the manual-review option nobody reads "format": a borderline case is graded as usual, with the note
_TECHNICAL_NO_REVIEW = ("ו-needs_review=true עם review_kind \"format\".", "עם technical_note.")


# הצוות הפדגוגי, 2.12.2026: חמישה פערים בשלד. (2) אותה טעות נרשמה בניסוחים שונים: נרשמת לפי מזהה השורה במחוון
_ROW_IDS = {
    "mistake_rows": " כשלשורות הטעות במחוון יש מזהה (עמודת \"מזהה\", למשל 9א.1; וכללים עם מזהה בסוגריים מרובעים, למשל "
                    "H.11, G.6): כל טעות נרשמת לפי מזהה השורה שלה. ב-mistakes כותבים את המזהה בלבד (\"9א.1\"), לא את "
                    "נוסח השורה ולא ניסוח משלכם; הקוד משלים את הנוסח. טעות שנוקדה לפי שורה של סעיף אחר או לפי כלל: "
                    "המזהה של אותה שורה או של אותו כלל (\"H.11\"). גם הערה בלי ניכוי נרשמת תחת הכלל שמורה להעיר עליה "
                    "(הערת סימון: המזהה של כלל הסימון, למשל \"G.6\"). רק טעות שאין לה שום שורה ושום כלל נרשמת בלי "
                    "מזהה, בשתי מילים; הקוד סופר את כולן יחד כ\"טעות בלי שורה במחוון\". בכל מקום שההוראות האלה אומרות שהתגית "
                    "היא \"נוסח השורה\", במחוון עם מזהים התגית היא המזהה.",
    "row_field": "\n- row: מזהה השורה במחוון שהסימון נשען עליה (\"9א.1\", \"H.11\"), אותו מזהה שב-mistakes של הסעיף. "
                 "מחרוזת ריקה רק כשלטעות אין שורה ואין כלל, או כשלשורות המחוון אין מזהים. סימון עם deduct גדול מ-0 "
                 "תמיד נושא row: בלי שורה או כלל אין ניכוי. לפני שמחזירים: לכל סימון שמוריד, איזו שורה, והאם הניכוי "
                 "הוא מה שכתוב בה.",
}

# (4) כל טעות מסומנת עם הערה, גם כשלא מורידים עליה נקודות
_EVERY_MISTAKE = {
    "no_row": "אם אין בכלל שורה כזו: לא מורידים, והטעות מסומנת במקומה עם הערה שמתחילה ב-\"הערה: \" ו-deduct 0 (כל טעות "
              "מסומנת, ראו annotations).",
    "free_note": "כל טעות מקבלת סימון עם הערה, גם כשלא יורדות עליה נקודות (ראו annotations): טעות שיש לה שורה, לפי "
                 "השורה; טעות שהמחוון לא מכסה: לפי סדר ההכרעה (סעיף 3), ואם אין עליה ניכוי, הערה עם deduct 0. הערה "
                 "היא רק על טעות: לא על סגנון, לא על דרך אחרת שנכונה, ולא על תשובה נכונה.",
    "own_note": "ניכוי שבא מדעתכם ולא מהמחוון: מוחקים. הערה נשארת רק כשהיא על טעות של ממש (דבר שגוי מתמטית, סימון "
                "שגוי, צעד שהשאלה ביקשה וחסר); העדפה, סגנון או המלצה: מוחקים.",
    "rule": "\n- כל טעות מסומנת (כלל קבוע, הצוות הפדגוגי, 2.12.2026): כל דבר שגוי שהסטודנט כתב (חישוב, סימון, טענה, "
            "מסקנה, צעד שהשאלה ביקשה וחסר) מקבל סימון במקומו עם הערה, גם כשלא יורדות עליו נקודות: אז deduct 0 וההערה "
            "מתחילה ב-\"הערה: \". זה כולל טעות שהמחוון מוריד עליה רק בפעם הראשונה, טעות חשבון שלא שינתה את התשובה, "
            "וטעות שאין לה שורה. לפני שמחזירים עוברים על כל סעיף, שורה אחרי שורה: טעות שנראתה ולא סומנה היא חוסר "
            "בבדיקה. לא מסמנים דבר נכון, ולא מעירים על סגנון.",
}

# (5) "הפעם הראשונה" של טעות שחוזרת: סדר קבוע
_FIRST_BY_ORDER = ("\n- הפעם הראשונה (כלל קבוע): כשהמחוון או הכללים מבדילים בין הפעם הראשונה שטעות מופיעה לבין הפעמים "
                   "הבאות (ניכוי רק בפעם הראשונה, אחר כך הערה בלבד), \"הראשונה\" נקבעת תמיד באותו סדר: הסעיף הראשון "
                   "ברשימת השאלות שבו הטעות מופיעה, ובתוך סעיף מלמעלה למטה. כך גם כשהסטודנט פתר בסדר אחר או "
                   "כשהעמודים מעורבבים. כשהמחוון קובע סדר אחר, המחוון קובע. בפעם הראשונה: הניכוי וההערה. בכל פעם "
                   "אחרת: סימון במקום עם הערה ו-deduct 0. לפני שמחזירים: לכל טעות כזו עוברים על הסעיפים לפי הסדר "
                   "ובודקים שהניכוי נמצא בסעיף הראשון שבו היא מופיעה, ורק בו.")

# (1) המלבן נצמד לביטוי דומה (מטריצה אחרת של אותו דירוג): לכל סימון עוגן, ומעבר הזום בוחר לפיו
_ANCHORS = ("\n- anchor: מה שכתוב בכתב היד בתוך המלבן, כמו שהוא כתוב (הביטוי, השורה במטריצה או המשוואה שההערה מדברת "
            "עליה), כדי שהקוד ימצא אותו שוב בתמונה מוגדלת. כשבעמוד יש כמה ביטויים דומים (מטריצות של אותו דירוג, אותה "
            "משוואה בכמה שורות, שתי תשובות): קודם קובעים באיזה מהם הטעות, לפי מה שכתוב בו ולא לפי המקום בערך, סופרים "
            "אותו מתחילת הסעיף, וכותבים זאת ב-anchor לפני הציטוט: \"המטריצה השלישית בסעיף, שורה 2: 0 1 -3 | 5\". "
            "טעות חישוב מסומנת במקום הראשון שבו הערך השגוי מופיע, לא במטריצות שאחריו (שם הוא נגרר). אחרי שכותבים את "
            "הקואורדינטות בודקים שוב מול הרשת שהמלבן על הביטוי הזה עצמו ולא על שכן דומה. צעד או מסקנה שחסרים: "
            "ב-anchor השורה שלידה הם היו צריכים להופיע. ההערה מדברת על מה שבתוך המלבן שלה: איבר, שורה או "
            "מטריצה שמחוץ לו נקראים לפי מה שכתוב בהם ובאיזו מטריצה (\"ה-1 בשורה 3 של המטריצה אחרי R₃-R₂\"), לא רק "
            "לפי מקום (\"האיבר (3,2)\"), ו-\"שגוי:\" מצטט את מה שכתוב בדף, לא משהו שלא נכתב. סימן שחסר מסומן "
            "במקום שבו הוא היה צריך להיות.")


def fill(template: str, opts: dict | None = None) -> str:
    """The grading rules Claude reads for an assignment with these options: `template` (grade._SYSTEM_TEMPLATE) with
    every marker filled, by default with the sentence that was always there."""
    o = {**DEFAULTS, **(opts or {})}
    text = dict(DEFAULT)
    if not is_default(o):
        text["material_wins"] = _MATERIAL_WINS
    if o["sound_notes"]:
        text["material_wins"] += _SOUND_NOTES
    if o["repeat_notes"] == "full":
        text.update(_FULL_NOTES)
    if o["manual_review"] == "doubt":
        text.update({k: v.replace("{doubt}", f"{o['doubt_points']:g}") for k, v in _DOUBT.items()})
    if o["technical_note"]:
        text.update(_TECHNICAL)
        if o["manual_review"] != "doubt":
            text["extra_fields"] = text["extra_fields"].replace(*_TECHNICAL_NO_REVIEW)
    if o["note_every_mistake"]:
        text.update({k: _EVERY_MISTAKE[k] for k in ("no_row", "free_note", "own_note")})
        text["mark_rules"] += _EVERY_MISTAKE["rule"]
    if o["first_by_order"]:
        text["mark_rules"] += _FIRST_BY_ORDER
    if o["row_ids"]:
        text["mistake_rows"] = _ROW_IDS["mistake_rows"]
        text["mark_rules"] += _ROW_IDS["row_field"]
    if o["anchors"]:
        text["mark_rules"] += _ANCHORS
    if o["typed_rule"] == "not_written":
        text["typed"] = _NOT_WRITTEN
    out = template
    for name, value in text.items():
        if f"<<{name}>>" not in out:
            raise ValueError(f"the grading rules have no place for <<{name}>>")
        out = out.replace(f"<<{name}>>", value)
    return out


def schema(base: dict, opts: dict | None = None) -> dict:
    """The answer's JSON schema for these options: with technical_note, two more fields."""
    o = {**DEFAULTS, **(opts or {})}
    out = base
    if o["technical_note"]:
        out = {**out,
               "properties": {**out["properties"], "technical_note": {"type": "string"}, "not_graded": {"type": "boolean"},
                              "not_graded_why": {"type": "string", "enum": list(NOT_GRADED_WHY)}},
               "required": [*out["required"], "technical_note", "not_graded", "not_graded_why"]}
    if o["typed_rule"] == "not_written":  # צילום של פתרון: ההערה בעמוד הציון (המרצה, 14.12)
        out = {**out, "properties": {**out["properties"], "pasted": {"type": "boolean"}},
               "required": [*out["required"], "pasted"]}
    more = [name for name, on in (("row", o["row_ids"]), ("anchor", o["anchors"])) if on]
    if more:  # what each mark carries besides its box and its note
        marks = out["properties"]["annotations"]
        item = marks["items"]
        item = {**item, "properties": {**item["properties"], **{n: {"type": "string"} for n in more}},
                "required": [*item["required"], *more]}
        out = {**out, "properties": {**out["properties"], "annotations": {**marks, "items": item}}}
    return out


# (G.12, 3.12.2026; המרצה, 14.12) צילום של פתרון שהסטודנט לא כתב: בודקים רק את מה שהוא כתב בעצמו, וממה שבצילום
# מתעלמים. כל העבודה או רובה צילומים: typed, והקוד לא בודק את העבודה
_NOT_WRITTEN = ("צילום של פתרון = צילום ודאי של פתרון שהסטודנט לא כתב בעצמו: עמוד מאתר, ממחולל פתרונות, מקובץ "
                "פתרונות או צילום מסך של מחשבון מטריצות. פתרון שהסטודנט הקליד בעצמו (Word, LaTeX, טקסט מוקלד) אינו "
                "צילום ונבדק כרגיל; גם נוסח השאלה מוקלד או מצולם, שער מוקלד, כותרות, שמות, תאריכים וסמלי אפליקציות, "
                "וכתב יד על טאבלט, אינם צילום של פתרון (המרצה, 9.12). בספק: לא צילום, ובודקים כרגיל. "
                "בעבודה שיש בה צילום של פתרון (המרצה, 14.12) בודקים רק את מה שהסטודנט כתב בעצמו, ומהצילום מתעלמים "
                "כאילו אינו בעמוד: לא מנקדים עליו ולא מסמנים בו. בכל סעיף שיש בו צילום כזה: (1) פתרון מלא בכתב יד "
                "לצד הצילום: נבדק כרגיל, בלי הורדה על הצילום. (2) התחלה אמיתית בכתב יד (חישוב, דירוג, תחילת הוכחה) "
                "ואז צילום: ניקוד חלקי לפי השלבים שהסטודנט השלים בכתב יד, והערה \"חסר: ...\" על מה שלא כתב. "
                "(3) רק פתיחה ריקה מתוכן (\"נוכיח ש...\", העתקת הטענה או הנתונים) ואז צילום, או רק צילום בלי כתב "
                "יד: 0 לסעיף, וזה לא ניסיון אמיתי (submitted=false לסעיף). (4) תשובה סופית בכתב יד והדרך בצילום: "
                "כשהסעיף מבקש רק לקבוע (נכון/לא נכון, כן/לא), התשובה מספיקה ונבדקת כרגיל; כשנדרש למצוא, לחשב או "
                "להוכיח: 0 לסעיף. שאר הסעיפים נבדקים כרגיל. הערה על הצילום, בלי הורדה, פעם אחת בכל העבודה: "
                "צילום בסעיף אחד או בכמה סעיפים: pasted=false, וליד הצילום הראשון סמנו הערה \"פעם הבאה כדאי "
                "לנסות לבד כדי לקבל תשובה אמיתית\". הסטודנט הדביק את הפתרונות כולם או עמודים שלמים מקובץ "
                "הפתרונות: pasted=true, הקוד כותב את ההערה בעמוד הציון, ואתם לא מסמנים אותה על העבודה. "
                "typed: true רק כשכל העבודה או רובה צילומים: ברוב הסעיפים שהוגשו אין ניסיון אמיתי בכתב יד, רק "
                "צילום. צילום בסעיף אחד או בכמה סעיפים, בעבודה שרובה כתובה ביד: typed=false. עבודה עם typed=true "
                "לא נבדקת: הקוד נותן לה 0 וכותב את הסיבה בעמוד הציון, ואתם לא מנקדים ולא מסמנים בה.")


# ---------- זום על מה שלא היה קריא (הצ'קליסט הסופי, 9.12) ----------
ZOOM_ASK = ("זום. בתשובה הקודמת שלך (למטה) הסעיפים {parts} סומנו כלא קריאים או לא ברורים. למעלה, אחרי עמודי ההגשה, "
            "יש תקריבים שלהם מתוך ההגשה עצמה, בהגדלה ובלי הרשת: כל רצועה של העמוד בכמה חלקים חופפים (ימין, אמצע, שמאל), כך שגם סופי השורות בכתב קטן נראים. קרא אותם מקרוב, יחד עם השורות שלפני ואחרי "
            "ועם ההקשר המתמטי, ותן לסעיפים האלה ניקוד, הערה וסימונים מחדש לפי מה שכתוב בהם. סעיף שגם בתקריב אי אפשר "
            "לקרוא נשאר כמו שקבעת. סעיף אחר שמופיע בתקריבים, שהורדת בו על משהו כחסר, לא נראה או חתוך, והתקריב מראה "
            "שהוא כתוב: בודקים אותו מחדש לפי מה שכתוב (hw5 0383, 12.12: ההופכית והתשובות נראו בתקריב ונשארו בלי ניקוד). "
            "שאר הסעיפים נשארים בדיוק כמו שהם. החזר את התשובה המלאה באותו מבנה; הקואורדינטות "
            "תמיד לפי תמונות העמודים עם הרשת, לא לפי התקריבים.\n\nהתשובה הקודמת:\n{answer}")


# ---------- נקודות שירדו בלי סימון (sync_marks): הבקשה לתיקון ----------
SYNC_ASK = ("בדיקה חוזרת של אותה עבודה. בתשובה הקודמת שלך (למטה) יש סעיפים שבהם סכום ה-deduct של הסימונים שונה ממה "
            "שירד בסעיף (הניקוד המלא פחות points), כך שהסטודנט לא רואה על העבודה איפה ירדו הנקודות:\n{parts}\n"
            "החזר את התשובה המלאה מחדש, באותו מבנה. בכל סעיף ברשימה: אם יש בו טעות שלא סומנה, מוסיפים לה סימון במקום "
            "שלה, עם ה-deduct שלה לפי המחוון; אם אין טעות נוספת, מיישרים את points של הסעיף לסימונים. בסוף, בכל סעיף, "
            "סכום ה-deduct שווה בדיוק למה שירד. סעיפים שלא ברשימה נשארים בדיוק כמו שהם.\n\nהתשובה הקודמת:\n{answer}")
WHOLE_ASK = ("בדיקה חוזרת של אותה עבודה. התשובה הקודמת שלך חזרה חלקית: {why}. קוראים את העבודה מחדש ומחזירים את התשובה "
             "המלאה, באותו מבנה: ניקוד, הערות, טעויות, סימון עם הערה במקום של כל טעות, ומשוב אמיתי לסטודנט.")
SYNC_REVIEW = "נקודות שירדו בלי סימון על העבודה, גם אחרי בדיקה חוזרת: {parts}."


# ---------- מה שהקוד כותב לסטודנט כשעבודה לא נבדקת ----------
NOT_GRADED_LONG_PAGE = "העבודה הוגשה כדף אחד ארוך בניגוד להנחיות ההגשה, ולכן הציון הוא 0."  # the user, 9.12, word for word
# long_page = "split" with technical_note: the work was one long page, cut into pages and graded (Nadav, 18.12, hw6:
# OneNote exports). Said once, on the grade page
LONG_PAGE_SPLIT_NOTE = ("העבודה הוגשה כעמוד אחד ארוך (למשל ייצוא מ-OneNote). חילקנו אותה לעמודים ובדקנו אותה. "
                        "בפעם הבאה יש להגיש בעמודים בגודל A4, שבהם הכתב קריא.")
NOT_GRADED_ONE_PAGE = "העבודה לא נבדקה כי הוגשה כולה בעמוד אחד, ולא לפי כללי ההגשה (כל שאלה בעמוד נפרד)."
NOT_GRADED_TYPED = ("רוב הפתרון הוגש כצילום של פתרון שהסטודנט לא כתב בעצמו, ולא בכתב ידו כנדרש בכללי "
                    "ההגשה, ולכן העבודה אינה נבדקת (ציון 0).")
# בעבודה שיש בה צילום של פתרון ונבדקה (המרצה, 14.12): פעם אחת, בעמוד הציון ולא על סעיף
PASTED_NOTE = "פעם הבאה כדאי לנסות לבד כדי לקבל תשובה אמיתית: בעבודה הודבקו צילומים של פתרון, ונבדק רק מה שנכתב בכתב יד."
NOT_GRADED_QUALITY = "העבודה לא נבדקה כי איכות הסריקה וצורת ההגשה אינן מאפשרות בדיקה."
# the reason on the grade page says what is wrong, not always "the scan" (הגשה 2, 0899 and 0345; the team, 15.12)
NOT_GRADED_ILLEGIBLE = "העבודה לא נבדקה כי כתב היד אינו קריא, גם בהגדלה."
NOT_GRADED_TOO_SMALL = ("העבודה לא נבדקה כי כתב היד קטן מדי לבדיקה. העבודה מסודרת, אבל הכתוב תופס חלק קטן מאוד "
                        "מהעמוד. יש לכתוב בגודל רגיל, כך שיהיה קריא בלי הגדלה.")
NOT_GRADED_WHY = {"": NOT_GRADED_QUALITY, "scan": NOT_GRADED_QUALITY, "illegible": NOT_GRADED_ILLEGIBLE,
                  "too_small": NOT_GRADED_TOO_SMALL}
