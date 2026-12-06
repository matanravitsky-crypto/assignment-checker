"""איחוד הערות ב-Claude בטבלת הטעויות הנפוצות: רק מה ש-Claude בטוח בו, והקוד שובר איחוד של הפכים."""
from __future__ import annotations

import json

from moodle import paths
from report import merge, model


def q(label, mistakes, graded=100):
    return {"label": label, "points": 3, "mean": 2, "graded": graded, "success_pct": 66,
            "mistakes": [{"text": t, "count": c, "pct": c, "in_rubric": False, "deduction": d} for t, c, d in mistakes]}


def stats(mistakes):
    return {"per_question": [q("קבוצות 1א", mistakes)]}


A = "כתב את הקבוצה בסוגריים עגולים במקום מסולסלים"
B = "השתמש בסוגריים עגולים לקבוצה"
C = "טעות חשבון בחילוק"
WORDS = [(A, 2, 1), (B, 2, 1), (C, 6, 1), ("טעות סימן", 5, 1), ("טעות העתקה", 4, 1)]


def ids(prompt, *texts):
    """המזהים שהקוד נתן לשורות, לפי הטקסט שלהן בבקשה ל-Claude."""
    rows = {r["text"]: r["id"] for sec in json.loads(prompt.split("הסעיפים:\n", 1)[1]) for r in sec["rows"]}
    return [rows[t] for t in texts]


def claude_says(*groups):
    """Claude מלאכותי שמאחד את הקבוצות (טקסטים) שקיבל."""
    return lambda prompt: {"groups": [{"ids": ids(prompt, *g)} for g in groups]}


def test_below_the_threshold_alone_but_merged_they_show():
    one = model.unit_mistakes(stats(WORDS)["per_question"], None)
    assert [r["text"] for r in one["shown"]] == [C, "טעות סימן", "טעות העתקה"]   # 2% ו-2% לא מגיעים ל-3%
    top = next(r for r in model.unit_mistakes(stats(WORDS)["per_question"], None, groups=[[A, B]])["shown"] if r["merged"])
    assert top["count"] == 4 and top["pct"] == 4 and top["merged"]   # יחד 4%: עוברים את הסף


def test_a_section_is_never_left_empty_if_something_is_at_least_2_percent():
    few = stats([("רק פעם בשני אחוזים", 2, 1), ("עוד אחת", 2, 1), ("ושלישית", 2, 1), ("רביעית", 2, 1), ("זניחה", 1, 1)])["per_question"]
    shown = model.unit_mistakes(few, None)["shown"]
    assert len(shown) == model.MISTAKE_MIN_SHOWN and all(r["pct"] >= model.MISTAKE_FLOOR_PCT for r in shown)   # שלוש, ולא זו של עבודה אחת
    assert model.unit_mistakes(stats([("זניחה", 1, 1)])["per_question"], None)["shown"] == []   # מתחת ל-2%: אין


def test_claude_groups_are_saved_applied_and_not_asked_twice(tmp_path):
    st = stats(WORDS)
    first = merge.ensure(tmp_path, st, [], claude_says((A, B)))
    assert [set(g) for gs in first.values() for g in gs] == [{A, B}]
    assert (tmp_path / paths.REPORTS / paths.REPORT_MERGES).is_file()
    again = merge.ensure(tmp_path, st, [], lambda t: (_ for _ in ()).throw(AssertionError("asked again")))
    assert again == first and merge.read(tmp_path) == first
    uid = next(iter(first))
    shown = model.unit_mistakes(st["per_question"], None, groups=first[uid])["shown"]
    assert sorted(r["count"] for r in shown) == [4, 4, 5, 6]


def test_opposites_are_split_even_if_claude_merges_them(tmp_path):
    st = stats([("כתב סוגריים מסולסלים", 5, 1), ("לא כתב סוגריים מסולסלים", 5, 1), ("טעות אחרת", 6, 1)])
    got = merge.ensure(tmp_path, st, [], claude_says(("כתב סוגריים מסולסלים", "לא כתב סוגריים מסולסלים")))
    assert [g for gs in got.values() for g in gs] == []


def test_different_deduction_and_reversed_relation_are_not_merged(tmp_path):
    st = stats([("הוכיח A⊆B במקום", 5, 1), ("הוכיח A⊆B בדרך אחרת", 5, 2), ("הוכיח $A\subseteq B$ הפוך", 5, 1), ("הוכיח B⊆A", 5, 1)])
    got = merge.ensure(tmp_path, st, [], claude_says(("הוכיח A⊆B במקום", "הוכיח A⊆B בדרך אחרת"),
                                                      ("הוכיח $A\subseteq B$ הפוך", "הוכיח B⊆A")))
    assert [g for gs in got.values() for g in gs] == []


def test_a_group_across_sections_or_with_unknown_ids_is_dropped(tmp_path):
    st = {"per_question": [q("קבוצות 1א", WORDS), q("קבוצות 2א", WORDS)]}
    got = merge.ensure(tmp_path, st, [], lambda t: {"groups": [{"ids": ["1.1", "2.1"]}, {"ids": ["9.9", "1.2"]}]})
    assert [g for gs in got.values() for g in gs] == []


def test_claude_down_means_the_regular_merge_and_nothing_saved(tmp_path):
    def down(text):
        raise RuntimeError("אין Claude")
    assert merge.ensure(tmp_path, stats(WORDS), [], down) == {}
    assert not (tmp_path / paths.REPORTS / paths.REPORT_MERGES).exists()


def test_changed_rows_are_asked_again(tmp_path):
    merge.ensure(tmp_path, stats(WORDS), [], lambda t: {"groups": []})
    asked = []
    merge.ensure(tmp_path, stats(WORDS + [("טעות חדשה לגמרי", 4, 1)]), [], lambda t: asked.append(t) or {"groups": []})
    assert len(asked) == 1
