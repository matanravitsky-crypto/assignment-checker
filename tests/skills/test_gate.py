"""The factory's gate: what a rule can check in a graded work is found with no Claude (scripts/gate.py)."""
import importlib.util
from dataclasses import replace
from pathlib import Path

from grading import grade, options
from tests.grading.test_marking_rules import RUBRIC

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("gate", ROOT / ".claude/skills/rubric-to-grader-factory/scripts/gate.py")
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)

CTX = replace(grade.Context("t", "c", [grade.Question(l, 5) for l in ("4א", "4ב", "4ג")], options=options.read({options.KEY: options.STANDARD})),
              rubric_text=RUBRIC)
IDS = grade.rubric_ids(RUBRIC)
COUNTERS = gate.counters(RUBRIC, IDS)


def work(points, marks, mistakes=None, **more) -> dict:
    return {"questions": [{"label": l, "points": p, "of": 5, "mistakes": (mistakes or {}).get(l, [])}
                          for l, p in zip(("4א", "4ב", "4ג"), points)], "marks": marks, **more}


def mark(part, deduct, text="שגוי: 5", row="4א.1", anchor="שורה 2: 0 1 5", y=100) -> dict:
    return {"page": 1, "x0": 0, "y0": y, "x1": 10, "y1": y + 10, "text": text, "part": part, "deduct": deduct,
            **({"row": row} if row else {}), **({"anchor": anchor} if anchor else {})}


def kinds(w: dict) -> list[str]:
    return sorted(f["kind"] for f in gate.check(w, CTX, IDS, COUNTERS))


def test_the_counter_rows_are_read_from_the_rubric():
    assert COUNTERS == {"G.6": "G.6", "H.11": "H.11"}
    more = RUBRIC + ("- **[G.8] שגיאה חוזרת:** מורידים בכל סעיף. חריג: G.6 ו-H.11 (מינוס 1 בפעם הראשונה במטלה).\n"
                     "- **[ב.7] שגיאה חוזרת** ההערה המלאה, כמו בפעם הראשונה.\n"
                     "| מזהה | טעות | ניכוי | נוסח |\n|---|---|---|---|\n| 9ג.3 | טעות חשבון שלא השפיעה | H.11 | שגוי / נכון |\n")
    assert gate.counters(more, grade.rubric_ids(more)) == {"G.6": "G.6", "H.11": "H.11", "9ג.3": "H.11"}
    # G.6 counts each kind of notation apart, so a row that points to it is a counter of its own
    kinds = more.replace("מינוס 1 בפעם הראשונה במטלה, אחר כך הערה בלבד.", "מינוס 1 בפעם הראשונה במטלה, לכל אחד מהסוגים.") \
        + "| 21.8 | ישר בלי קבוצה | G.6: 1 בפעם הראשונה במטלה | חסר |\n"
    found = gate.counters(kinds, grade.rubric_ids(kinds))
    assert found["21.8"] == "21.8" and "G.6" not in found and found["H.11"] == "H.11"
    mixed = "- **[G.6] סימון:** נקודה בלי סוגריים: הערה בלבד. בלי t∈ℝ: מינוס 1 בפעם הראשונה במטלה, אחר כך הערה בלבד.\n"
    assert gate.counters(mixed, grade.rubric_ids(mixed)) == {}


def test_rows_that_share_a_counter_deduct_once_between_them():
    shared = {**COUNTERS, "4א.1": "H.11", "4ב.1": "H.11"}
    w = work([4, 4, 5], [mark("4א", 1, row="4א.1"), mark("4ב", 1, row="4ב.1")])
    assert sorted(f["kind"] for f in gate.check(w, CTX, IDS, shared)) == ["counter_twice"]


def test_a_clean_work_passes():
    w = work([4, 5, 5], [mark("4א", 1), mark("4ב", 0, text="הערה: סימון", row="H.11")],
             {"4א": ["4א.1: רק דירוג של שתיהן ל-I, בלי ניסיון לכתוב סדרה (21/30)"]})
    assert gate.check(w, CTX, IDS, COUNTERS) == []


def test_points_lost_with_no_mark_are_the_worst_finding():
    found = gate.check(work([3, 5, 5], [mark("4א", 1)]), CTX, IDS, COUNTERS)
    assert [(f["severity"], f["kind"], f["section"]) for f in found] == [(3, "points_without_mark", "4א")]
    assert kinds(work([0, 5, 5], [], not_submitted=["4א"])) == []  # a part that was not handed in has nowhere to carry a mark


def test_a_deduction_needs_a_row_and_a_mistake_its_id():
    assert kinds(work([4, 5, 5], [mark("4א", 1, row="")])) == ["deduction_without_row"]
    assert kinds(work([5, 5, 5], [], {"4ב": ["לא נימק"]})) == ["free_wording"]
    no_row = gate.check(work([5, 5, 5], [mark("4ב", 0, text="הערה: פסיק חסר", row="")], {"4ב": [grade.NO_ROW]}), CTX, IDS, COUNTERS)
    assert [(f["severity"], f["kind"], f["what"]) for f in no_row] == [(1, "no_row_in_rubric", "הערה: פסיק חסר")]
    assert kinds(work([5, 5, 5], [], {"4ב": ["7ג.9: שורה שאין במחוון"]})) == ["free_wording"]


def test_a_mark_needs_an_anchor_a_label_and_its_own_words():
    assert kinds(work([5, 5, 5], [mark("4א", 0, anchor="")])) == ["no_anchor"]
    assert kinds(work([5, 5, 5], [mark("4א", 0, text="ראו הערה בסעיף 4ב")])) == ["no_label", "pointer_note"]
    assert kinds(work([5, 5, 5], [], notes_moved_to_summary=["עמוד 2: שגוי: 5"])) == ["note_off_the_page"]


def test_a_counter_row_deducts_once_and_in_the_first_part_by_order():
    twice = work([4, 4, 5], [mark("4א", 1, row="H.11"), mark("4ב", 1, row="H.11")])
    assert kinds(twice) == ["counter_twice"]
    late = work([5, 4, 5], [mark("4ב", 1, row="H.11", y=100), mark("4א", 0, row="H.11", y=500)])
    assert kinds(late) == ["counter_not_first"]
    right = work([4, 5, 5], [mark("4ב", 0, row="H.11", y=100), mark("4א", 1, row="H.11", y=500)])
    assert kinds(right) == []


def test_a_written_file_is_told_from_an_empty_one(tmp_path):
    import pymupdf
    doc = pymupdf.open()
    doc.new_page()
    page = doc.new_page()
    for k in range(12):
        page.draw_line((60, 100 + 30 * k), (500, 110 + 30 * k), color=(0, 0, 0), width=3)
    doc.save(tmp_path / "0001.pdf")
    assert gate.written_pages(tmp_path) == 1 and gate.written_pages(tmp_path / "none") == 0


def test_a_work_that_was_not_graded_is_not_judged():
    assert gate.check(work([0, 0, 0], [], not_graded="דף אחד ארוך"), CTX, IDS, COUNTERS) == []
