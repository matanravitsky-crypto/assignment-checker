"""עמודת "לדוח" במחוון: הטקסט הקצר של כל שורת טעות (הצוות, 2026-12-18), וכללי הקריאות של נוסחאות בתוך עברית (אריאל, 2026-12-21)."""
from __future__ import annotations

from datetime import date

import report
from moodle import paths
from report import model, render, sources

RUBRIC = """# מחוון

| מזהה | המקרה | ניכוי | נוסח | איפה | (≈n), דוגמאות | לדוח |
|---|---|---|---|---|---|---|
| 7.3 | "קיימת" בלי מטריצה (`|A|=i`, "det=±1") | 2 | נוסח | 7 | 10 | נכתב "קיימת" בלי מטריצה מפורשת |
| 7.4 | דרך תקינה | 0 | נוסח | 7 | 5 | התקבל במלואו: דוגמה עם det |
| 7.5 | טעות בלי טקסט לדוח | 1 | נוסח | 7 | 3 |  |

| מזהה | המקרה | ניכוי |
|---|---|---|
| 8.1 | טבלה ישנה בלי עמודת לדוח | 1 |
"""


def _assignment(tmp_path, text=RUBRIC):
    a = tmp_path / "Assignment 5"
    (a / paths.PEDAGOGY[1]).mkdir(parents=True)
    (a / paths.PEDAGOGY[1] / "Rubric.md").write_text(text, encoding="utf-8")
    return a


def test_report_texts_come_from_the_column_named_for_report(tmp_path):
    got = sources.report_texts(_assignment(tmp_path))
    assert got == {"7.3": 'נכתב "קיימת" בלי מטריצה מפורשת', "7.4": "התקבל במלואו: דוגמה עם det"}   # `|` בתא אחר לא משבש; תא ריק וטבלה בלי העמודה: אין ערך


def test_no_file_or_no_column_means_no_texts(tmp_path):
    assert sources.report_texts(tmp_path / "missing") == {}
    assert sources.report_texts(_assignment(tmp_path, "| מזהה | המקרה |\n|---|---|\n| 1.1 | משהו |\n")) == {}


def _stats():
    mk = lambda t, c: {"text": t, "count": c, "pct": c, "in_rubric": False, "deduction": 1}
    return {"title": "הגשה 5", "course": "Linear Algebra", "max_grade": 100,
            "counts": {"submitted": 100, "graded": 100, "pending": 0, "approved": 0, "needs_review": 0, "failed": 0},
            "grade": {}, "sources": {},
            "per_question": [{"label": "7א", "points": 5, "mean": 3, "graded": 100, "success_pct": 60,
                              "mistakes": [mk('7.3: "קיימת" בלי מטריצה (רק det A=i, "det=±1 ולכן קיימת") — בלי שום מטריצה מפורשת בסעיף', 30),
                                           mk("7.4: דוגמה עם det שהתקבלה", 20), mk("7.5: ניסוח ארוך של הבודק על טעות", 10)]}]}


def test_short_text_replaces_the_checkers_wording_and_accepted_ways_are_not_mistakes():
    texts = {"7.3": 'נכתב "קיימת" בלי מטריצה מפורשת', "7.4": "התקבל במלואו: דוגמה עם det"}
    m = model.build(_stats(), [], None, today=date(2026, 12, 21), report_texts=texts)
    shown = [r["text"] for r in m["questions"][0]["units"][0]["mistakes"]["shown"]]
    assert 'נכתב "קיימת" בלי מטריצה מפורשת' in shown
    assert not any("התקבל במלואו" in t or "דוגמה עם det" in t for t in shown)   # לא נספרת כטעות
    assert "ניסוח ארוך של הבודק על טעות" in shown                                # בלי טקסט קצר: הניסוח של היום


def test_without_report_texts_the_report_is_as_before():
    m = model.build(_stats(), [], None, today=date(2026, 12, 21))
    shown = [r["text"] for r in m["questions"][0]["units"][0]["mistakes"]["shown"]]
    assert any("דוגמה עם det שהתקבלה" in t for t in shown)


def test_a_sign_not_on_any_list_still_stays_inside_the_formula():
    html = render._rich('"det=±1 ולכן קיימת"')
    assert '<span class="m">det=±1</span>' in html


def test_hyphen_before_a_hebrew_suffix_stays_in_the_hebrew_text():
    html = render._rich("det-ים שונים")
    assert '<span class="m">det</span></span>-ים' in html


def test_arrow_after_a_hebrew_word_leaves_the_formula_and_turns():
    html = render._rich("הדוגמאות שונים ⇒ A=O")
    assert "⇐" in html and '<span class="m">A=O</span>' in html and "⇒" not in html
    assert "⇒" in render._rich("(det A=0 ⇒ A=O)")   # חץ בין שני צדדים לטיניים: נשאר בתוך הנוסחה


def test_a_reference_to_another_section_leaves_no_orphan_word():
    assert model.condense(model._display("10ג.1: כמו 10ב; הגורם 1/10 חסר, או טעות סימן/איבר בהופכית")) == "הגורם 1/10 חסר, או טעות סימן/איבר בהופכית"


def test_the_site_gets_the_short_text_and_the_saved_statistics_stay_as_they_were(tmp_path):
    a = _assignment(tmp_path, RUBRIC.replace('בלי מטריצה מפורשת', 'בלי `A=O`'))
    st = _stats()
    got = report.with_short_texts(st, a)
    texts = [m["text"] for m in got["per_question"][0]["mistakes"]]
    assert texts[0] == 'נכתב "קיימת" בלי `A=O`'                                  # באתר הגרשיים נשארים, לתצוגה משמאל לימין
    assert texts[2].startswith("7.5:") and got["short_texts"]["7.3"] == texts[0]
    assert st == _stats()                                                        # העותק השמור לא השתנה


def test_statistics_without_the_column_are_unchanged(tmp_path):
    st = _stats()
    assert report.with_short_texts(st, tmp_path / "missing") is st
