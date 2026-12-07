"""Tests of rubric_lint.py on a small rubric in the pedagogical team's format (ids in the first column)."""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rubric_lint  # noqa: E402

RUBRIC = """# מחוון הגשה 4

| שאלה | נק' |
|---|---|
| 2א | 10 |
| 2ב | 8 |
| 4 | 6 |

**[G.6] נקודה בלי סוגריים: הערה בלבד.**
**[H.11] חסר t∈ℝ: −1 בפעם הראשונה במטלה.**

## 2א
| מזהה | טעות | הורדה |
|---|---|---|
| 2א.1 | טעות חישוב בדירוג R2-R1→R2 | −2 |
| 2א.2 | לא נומק שהמטריצה הפיכה | 0 |
| 2א.3 | «יש לבדוק את הדטרמיננטה» | −1 |

## 2ב
| מזהה | טעות | הורדה |
|---|---|---|
| 2ב.1 | det שגוי, למעט טעות העתקה | −3 |
"""


class LintTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="lint-"))
        (self.tmp / "פדגוגי").mkdir()
        (self.tmp / "פדגוגי" / "Rubric.md").write_text(RUBRIC, encoding="utf-8")
        (self.tmp / "Assignment details.json").write_text(json.dumps({"rubric": {"questions": [
            {"label": "2א", "points": 10}, {"label": "2ב", "points": 8}, {"label": "4", "points": 6}]}},
            ensure_ascii=False), encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_rows_and_points(self):
        rows = {r["id"]: r for r in rubric_lint.parse_rows(RUBRIC)}
        self.assertEqual(set(rows), {"G.6", "H.11", "2א.1", "2א.2", "2א.3", "2ב.1"})
        self.assertEqual(rows["2א.1"]["points"], 2)
        self.assertEqual(rows["2א.1"]["section"], "2א")
        self.assertTrue(rows["G.6"]["general"])

    def test_easy_to_miss(self):
        miss = {r["id"]: r["easy_to_miss"] for r in rubric_lint.lint(self.tmp)["easy_to_miss"]}
        self.assertIn("0 נקודות", miss["2א.2"])
        self.assertIn("0 נקודות", miss["G.6"])
        self.assertIn("הערה קבועה", miss["2א.3"])
        self.assertIn("רק בפעם הראשונה", miss["H.11"])
        self.assertIn("חריג", miss["2ב.1"])
        self.assertNotIn("2א.1", miss)

    def test_gaps(self):
        rep = rubric_lint.lint(self.tmp)
        self.assertEqual(rep["sections_without_rows"], ["4"])
        states = {q["id"]: q["state"] for q in rep["questions"]}
        self.assertEqual(states["row_op_notation"], "team")   # the rubric does not say; the team decided
        self.assertEqual(states["det_direct"], "team")
        self.assertEqual(states["typed"], "team")              # decided 7.12: typed by the student is graded

    def test_checklist_lists_only_what_is_easy_to_miss(self):
        md = rubric_lint.checklist(rubric_lint.lint(self.tmp), "LA4")
        self.assertIn("2א.2 (0 נקודות)", md)
        self.assertNotIn("2א.1", md)
        self.assertNotIn("—", md)

    def test_coverage_of_a_round(self):
        out = self.tmp / "round" / "runs" / "0001" / "out"
        out.mkdir(parents=True)
        (out / "0001 - graded.json").write_text(json.dumps({
            "questions": [{"label": "2א", "mistakes": ["2א.1: טעות חישוב"]}],
            "marks": [{"row": "H.11"}]}, ensure_ascii=False), encoding="utf-8")
        rep = rubric_lint.coverage(self.tmp, self.tmp / "round")
        self.assertEqual(rep["used"], {"2א.1": 1, "H.11": 1})
        self.assertIn("2א.2", [r["id"] for r in rep["easy_to_miss_never_used"]])
        self.assertNotIn("H.11", rep["never_used"])


if __name__ == "__main__":
    unittest.main()


class ContradictionTests(unittest.TestCase):
    """hw5 (7.12): the mechanical half of the scan that found 20 contradictions in a calibrated rubric."""

    def test_each_kind(self):
        text = "\n".join([
            "| 6א.1 | הכרעה שגויה (0002, 0024) | −3 |",
            "| 6א.2 | נימוק חסר (0002) «נכון: A=O (היחידה)» | −1 |",
            "| 6א.3 | ראה 15.25 | −1 |",
            "| 6א.4 | −4 דירוג −1 זיהוי −2 תשובה, לפי מה שחסר | לפי מה שחסר −4 / −1 |",
            "| 6א.5 | כל מקרה, עד 4 | −2 |",
            "| 6א.6 | כל מקרה, עד 5 | −1 |",
        ])
        rows = rubric_lint.parse_rows(text)
        found = {f["kind"] for f in rubric_lint.contradictions(text, rows, [{"label": "6א", "points": 8}],
                                                               "6א.1 בדגשים: −2")}
        self.assertEqual(found, {"missing_ref", "same_work_two_rows", "ambiguous_note", "menu_row",
                                 "caps_over_section", "notes_points_differ"})

    def test_a_clean_rubric_has_none(self):
        text = "| 7.1 | הכרעה שגויה (0002) | −3 |\n| 7.2 | נימוק חסר (0040), כמו 7.1 | −1 |"
        rows = rubric_lint.parse_rows(text)
        self.assertEqual(rubric_lint.contradictions(text, rows, [{"label": "7", "points": 10}], "7.1: −3"), [])
