"""מחוון בלי rubric.json (הגשה 3 והלאה): שורות הטעות מ-Rubric.md, הגיליון של המרצה מ-expected_sheet, ואיחוד לפי מזהה שורה."""
from report import model, sources

RUBRIC = """# מחוון

## חלוקת הנקודות

| שאלה | נושא | נק' | סעיפים |
|---|---|---|---|
| 9 | שקילות שורה | 15 | א 7 · ב 3 |
| 16 | מספר הפתרונות | 15 | א 5 · ב 5 · ג 5 |
| 6 | לא הפיכה | 27 | א–ג, 3 כל אחד |

### שאלה 9

| מזהה | טעות | ניכוי | נוסח |
|---|---|---|---|
| 9א.1 | רק דירוג ל-`I`, בלי סדרה (21/30) (ד2) | 2 | חסר: סדרה |
| 9ב.1 | "שקולות" במקום "לא" (0953, 0387) | 3 | שגוי |

### שאלה 16

| 16.1 | מקרה שלא טופל כלל (6/50) | 1 | חסר: המקרה |
"""


def _assignment(tmp_path, text=RUBRIC):
    a = tmp_path / "Course" / "Assignment 3"
    (a / "פדגוגי").mkdir(parents=True)
    (a / "פדגוגי" / "Rubric.md").write_text(text, encoding="utf-8")
    return a


def test_blocks_come_from_rubric_md_when_there_is_no_rubric_json(tmp_path):
    bl = {b["labels"][0]: b for b in sources.blocks(_assignment(tmp_path))}
    assert sorted(bl) == ["16א", "16ב", "16ג", "6א", "6ב", "6ג", "9א", "9ב"]   # 9: סעיפים מהטבלה; 6: טווח א–ג
    assert [e["desc"] for e in bl["9א"]["errors"]] == ["רק דירוג ל-I, בלי סדרה"]   # בלי מספרי הגשות והפניות פנימיות
    assert [e["desc"] for e in bl["16ב"]["errors"]] == ["מקרה שלא טופל כלל"]   # שורה בלי אות סעיף חלה על כולם
    assert bl["6א"]["errors"] == []


def test_no_rubric_md_means_no_blocks(tmp_path):
    assert sources.blocks(tmp_path) == []


def test_the_sheet_and_its_questions_come_from_expected_sheet():
    info = {"expected_sheet": "דף 4: מערכות משוואות לינאריות, שאלות 9, 10, 13"}
    assert sources._expected(info) == (4, [9, 10, 13])
    assert sources._expected({"expected_sheet": "דף 7: מטריצות הפיכות"}) == (7, [])   # בלי שאלות: כל הגיליון
    assert sources._expected({}) is None


def test_the_same_rule_id_is_one_mistake():
    def q(*rows):
        return [{"graded": 100, "mistakes": [{"text": t, "count": c, "in_rubric": False} for t, c in rows]}]
    out = model.unit_mistakes(q(("H.13: כתיב פעולות שורה", 20), ("H.13", 5), ("2.4: חישוב שגוי", 8), ("2.4", 4), ("2.4א: וריאנט", 6)), None)
    got = {r["key"][:5]: r["count"] for r in out["shown"]}   # key: הניסוח לפני התצוגה (בתצוגה אין מספר שורה, ראו model._display)
    assert got == {"H.13:": 25, "2.4: ": 12, "2.4א:": 6}


def test_a_bare_rule_id_joins_its_full_row_also_with_a_hebrew_letter_in_the_id():
    rows = [{"graded": 300, "mistakes": [{"text": t, "count": c, "in_rubric": False} for t, c in
                                         (("4א.2", 36), ("4א.2: סדר נכון בלי נימוק", 264), ("ה.13", 5), ("ה.13: טעות רישום", 20))]}]
    out = model.unit_mistakes(rows, None)
    assert {r["text"]: r["count"] for r in out["shown"]} == {"4א.2: סדר נכון בלי נימוק": 300, "ה.13: טעות רישום": 25}   # בלי שורה שכתוב בה רק המזהה


def test_a_bare_rule_id_with_no_full_row_in_its_section_gets_the_text_from_elsewhere_in_the_assignment():
    other = [{"graded": 100, "mistakes": [{"text": "6.5: דוגמה שלא מראה את הצד שלה", "count": 9, "in_rubric": False}]}]
    here = [{"graded": 100, "mistakes": [{"text": "6.5", "count": 12, "in_rubric": False}]}]
    by_id = model.id_texts(other + here)
    assert by_id == {"6.5": "6.5: דוגמה שלא מראה את הצד שלה"}
    assert [r["text"] for r in model.unit_mistakes(here, None, texts_by_id=by_id)["shown"]] == ["6.5: דוגמה שלא מראה את הצד שלה"]
    assert [r["text"] for r in model.unit_mistakes(here, None)["shown"]] == ["6.5"]   # בלי מקור אחר: נשאר כמו שהיה
