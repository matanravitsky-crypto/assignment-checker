"""הדוח המקצועי: המודל (מה נכנס ובאיזה סדר), ה-HTML, השמירה ושמירה אוטומטית כשכל העבודות נבדקו, וה-PDF עצמו (כשיש Chrome)."""
from __future__ import annotations

import json
from datetime import date

import pytest

import report
from report import model, pdf, render, sources, store


def q(label, points, mean, graded=100, mistakes=()):
    return {"label": label, "points": points, "mean": mean, "graded": graded, "success_pct": round(100 * mean / points),
            "mistakes": [{"text": t, "count": c, "pct": c, "in_rubric": rub, "deduction": d} for t, c, rub, d in mistakes]}


def stats_fixture(**counts):
    base = {"submitted": 100, "graded": 100, "pending": 0, "approved": 0, "needs_review": 0, "failed": 0}
    return {"title": "הגשה 1", "course": "Linear Algebra", "max_grade": 100,
            "counts": {**base, **counts}, "grade": {"mean": 80, "median": 85, "pass_pct": 90, "full_marks": 5,
                                                    "histogram": {"bins": [{"from": i * 10, "to": (i + 1) * 10} for i in range(10)],
                                                                  "counts": [0, 0, 0, 1, 2, 3, 5, 20, 30, 39]}},
            "sources": {"v": 1},
            "per_question": [
                q("קבוצות 11א", 3, 2.7, mistakes=[("סימן שגוי", 30, True, 1), ("נדיר", 1, False, 1), ("הערה בלבד", 50, True, 0)]),
                q("קבוצות 11ב", 3, 2.4, mistakes=[("סימן שגוי", 10, True, 1)]),
                q("קבוצות 11ג", 8, 5.0, mistakes=[("חסר נימוק", 40, True, 2), ("חסר הנימוק", 5, False, None)]),
                q("מרוכבים 6א", 6, 5.5)]}


def blocks_fixture():
    return [{"question": "קבוצות 11", "letters": ["א", "ב"], "labels": ["קבוצות 11א", "קבוצות 11ב"], "title": "האם $A=B$?",
             "answer": "כן", "solution": "", "errors": [{"desc": "סימן שגוי", "type": "חישוב"}]},
            {"question": "קבוצות 11", "letters": ["ג"], "labels": ["קבוצות 11ג"], "title": "שלוש", "answer": "לא", "solution": "x=1",
             "errors": [{"desc": "חסר נימוק", "type": "נימוק חסר"}]}]


def build(options=None, st=None):
    return model.build(st or stats_fixture(), blocks_fixture(), options, details={"title": "הגשה 1 - קבוצות", "due": "2026-10-26T23:59:00+02:00"},
                       today=date(2026, 11, 27), texts=lambda b: b["title"], solutions=lambda b: (b["answer"], b["solution"]))


def test_identical_sections_are_one_unit_and_unblocked_sections_stand_alone():
    qs = {x["name"]: x for x in model.group_units(stats_fixture()["per_question"], blocks_fixture())}
    assert [u["title"] for u in qs["קבוצות 11"]["units"]] == ["סעיפים א, ב", "סעיף ג"]
    assert [u["title"] for u in qs["מרוכבים 6"]["units"]] == ["סעיף א"]  # בלי בלוק במחוון: עומד לבדו


def test_mistake_threshold_and_similar_wordings_are_merged():
    m = build()
    unit_a = m["questions"][0]["units"][0]
    texts = [r["text"] for r in unit_a["mistakes"]["shown"]]
    assert "נדיר" not in texts and unit_a["mistakes"]["has_other"]            # עבודה אחת: מתחת לסף
    assert next(r for r in unit_a["mistakes"]["shown"] if r["text"] == "סימן שגוי")["count"] == 40   # שני הסעיפים יחד
    unit_c = m["questions"][0]["units"][1]
    merged = next(r for r in unit_c["mistakes"]["shown"] if r["text"] == "חסר נימוק")
    assert merged["count"] == 45 and merged["type"] == "נימוק חסר"           # "חסר הנימוק" אוחד לשם שבמחוון


def test_a_mistake_of_several_sections_says_in_which_sections_it_happened():
    m = build()
    unit_a = m["questions"][0]["units"][0]
    row = next(r for r in unit_a["mistakes"]["shown"] if r["text"] == "סימן שגוי")
    assert row["in_sections"] == [{"letter": "א", "pct": 30}, {"letter": "ב", "pct": 10}]   # אחוז מעבודות אותו סעיף
    assert next(r for r in unit_a["mistakes"]["shown"] if r["text"] == "הערה בלבד")["in_sections"] == [{"letter": "א", "pct": 50}]
    unit_c = m["questions"][0]["units"][1]
    assert all(r["in_sections"] == [] for r in unit_c["mistakes"]["shown"])   # סעיף בודד: אין מה לפרט
    html = render.render(m, katex=False)
    assert "טעויות נפוצות בסעיפים א, ב" in html and "באילו סעיפים" in html and "א 30%" in html and "ב 10%" in html
    assert "טעויות נפוצות בסעיף ג" not in html and "<h4>טעויות נפוצות</h4>" in html   # סעיף בודד: בלי פירוט ובלי עמודה


def test_a_unit_without_common_mistakes_says_so():
    st = stats_fixture()
    st["per_question"][2]["mistakes"] = []                                    # ג: אין בכלל טעויות
    st["per_question"][0]["mistakes"] = [{"text": "נדיר", "count": 1, "pct": 1, "in_rubric": False, "deduction": 1}]
    st["per_question"][1]["mistakes"] = []                                    # א, ב: רק טעות נדירה
    html = render.render(build(st=st), katex=False)
    assert "לא נמצאו טעויות בסעיף הזה." in html
    assert "אין טעות נפוצה: אף טעות לא חוזרת ביותר מ-2% מהעבודות." in html
    assert html.count("טעויות נפוצות") >= 3                                     # גם בלי טעויות הכותרת נשארת, כדי שיהיה ברור שנבדק


def test_the_question_header_has_one_line_of_success_percentages_not_a_table():
    html = render.render(build(), katex=False)
    assert "אחוזי הצלחה לפי סעיף:" in html and "א 90% · ב 80%" in html
    assert "<th>סעיף</th>" not in html


def test_the_points_deducted_are_one_column_with_the_total_below():
    html = render.render(build(), katex=False)
    assert "נקודות שנוכו" in html and "2 לעבודה" in html and "בסך הכול" in html and "נקודות שאבדו" not in html


def test_final_answers_are_what_the_lecturer_boxed_in_math_and_otherwise_nothing():
    from report import tex
    assert tex.final_answers([r"נחשב. $\boxed{\Set{(1,1)}}$." ]) == [r"\Set{(1,1)}"]
    assert tex.final_answers([r"$x=1$, $\boxed{A\cap B=\Set{(0,0)}}$ ו-$\boxed{y=2}$"]) == [r"A\cap B=\Set{(0,0)}", "y=2"]
    assert tex.final_answers(["פתרון בלי מסגרת"]) == []
    assert tex.final_answers([r"\boxed{\text{$A\subseteq B$}}: הוכחה"]) == []     # סימון שלב בהוכחה: הפתרון המלא


def test_final_mode_shows_the_boxed_answer_and_the_default_keeps_the_full_solution(monkeypatch):
    sheet = {"text": "", "solutions": [], "parts": {
        "א": {"text": "שאלה א", "solutions": [r"דרך ארוכה $x=3$ ולכן $\boxed{x=3}$"]},
        "ב": {"text": "שאלה ב", "solutions": ["פתרון בלי תשובה מסומנת"]}}}
    st = {**stats_fixture(), "per_question": [q("קבוצות 11א", 3, 2.7), q("קבוצות 11ב", 3, 2.4)]}

    def make(options=None):
        return model.build(st, [], options, details={}, today=date(2026, 11, 27), lookup=lambda name: sheet)

    assert model.DEFAULT_OPTIONS["solution_mode"] == "full"
    full = render.render(make(), katex=False)
    assert "דרך ארוכה" in full and "תשובת המרצה" not in full
    short = render.render(make({"solution_mode": "final"}), katex=False)
    assert "דרך ארוכה" not in short and "תשובת המרצה" in short and "boxed" in short
    assert "פתרון בלי תשובה מסומנת" in short and "פתרון המרצה" in short       # אין תשובה מסומנת: הפתרון המלא
    assert not report._is_full({"solution_mode": "final"})                  # דוח כזה לא נשמר כדוח האחרון


def test_recommendations_only_for_mistakes_that_cost_points_and_are_common():
    m = build()
    recs = [r["text"] for r in m["recommendations"]]
    assert "חסר נימוק" in recs and "הערה בלבד" not in recs                    # הערה בלבד לא מורידה נקודות
    assert all(r["pct"] >= model.RECOMMEND_PCT for r in m["recommendations"])


def test_the_recommendations_page_merges_a_wording_that_contains_the_other():
    st = stats_fixture()
    st["per_question"][3]["mistakes"] = [
        {"text": "לא הראה שהנקודות לא על ישר אחד", "count": 15, "pct": 15, "in_rubric": True, "deduction": 1},
        {"text": "לא הראה שהנקודות לא על ישר אחד (הן באמת לא)", "count": 18, "pct": 18, "in_rubric": True, "deduction": 1}]
    recs = [r for r in build(st=st)["recommendations"] if "ישר אחד" in r["text"]]
    assert len(recs) == 1 and recs[0]["pct"] == 18


def test_notation_notes_that_cost_nothing_are_listed_apart_when_common():
    m = build()
    assert [r["text"] for r in m["notation"]] == ["הערה בלבד"] and m["notation"][0]["pct"] == 25   # 20% ומעלה, בלי ניכוי
    assert "הערה בלבד" not in [r["text"] for r in m["recommendations"]]
    html = render.render(m, katex=False)
    assert "הערות סימון חוזרות" in html and "לא מורידות נקודות" in html


def test_a_mistake_at_the_new_threshold_of_ten_percent_gets_a_recommendation():
    st = stats_fixture()
    st["per_question"][3]["mistakes"] = [{"text": "טעות בתוך", "count": 10, "pct": 10, "in_rubric": True, "deduction": 2}]
    recs = [r["text"] for r in build(st=st)["recommendations"]]
    assert "טעות בתוך" in recs and model.RECOMMEND_PCT == 10


def test_nothing_to_report_without_graded_works_or_without_chosen_units():
    with pytest.raises(model.NothingToReport):
        build(st=stats_fixture(graded=0))
    with pytest.raises(model.NothingToReport):
        build({"units": []})


def test_choosing_units_and_sections_leaves_the_rest_out():
    m = build({"units": ["קבוצות 11|קבוצות 11ג"], "mistakes": False})
    assert [u["title"] for q_ in m["questions"] for u in q_["units"]] == ["סעיף ג"]
    assert m["questions"][0]["units"][0]["mistakes"]["shown"] == []


def test_html_has_toc_page_numbers_and_the_counts_only_on_the_first_page():
    html = render.render(build(), pages={"Q1": 3, "U1_1": 3, "U1_2": 4, "Q2": 5, "U2_1": 5, "R": 6}, katex=False)
    assert "תוכן עניינים" in html and "@@Q1@@" in html and "@@U1_2@@" in html
    assert 'class="n">4</td>' in html                                          # מספר העמוד של סעיף ג בתוכן העניינים
    assert "counter(page)" in html and "מתוך counter(pages)" not in html                  # מספר עמוד בלבד, בלי "מתוך"
    assert html.count("מתוך <b>100</b> שהוגשו") == 1                          # הכמויות רק בעמוד הראשון


def test_html_escapes_text_and_keeps_math_markers():
    st = stats_fixture()
    st["per_question"][0]["mistakes"][0]["text"] = "<b>x</b> & $a<b$"
    html = render.render(build(st=st), katex=False)
    assert "&lt;b&gt;x&lt;/b&gt;" in html and "$a&lt;b$" in html


def test_report_never_contains_student_identifiers():
    html = render.render(build(), katex=False)
    assert "participant" not in html.lower()


def test_is_complete_needs_everything_checked_and_nothing_waiting():
    assert report.is_complete(stats_fixture())
    assert not report.is_complete(stats_fixture(graded=99))
    assert not report.is_complete(stats_fixture(needs_review=1))
    assert not report.is_complete(stats_fixture(failed=1))
    assert not report.is_complete(stats_fixture(submitted=0, graded=0))


@pytest.fixture
def assignment(tmp_path, monkeypatch):
    a = tmp_path / "Linear Algebra" / "Assignment 1 - Vectors"
    a.mkdir(parents=True)
    (a / "Assignment details.json").write_text(json.dumps({"id": "7", "title": "הגשה 1"}), encoding="utf-8")
    monkeypatch.setattr(report, "_inputs", lambda d, st=None: (st or stats_fixture(), blocks_fixture(), {"title": "הגשה 1"}))
    monkeypatch.setattr(pdf, "build_pdf", lambda m, to_pdf=None: b"%PDF-fake" + b"x" * 20)
    return a


def test_full_report_is_saved_for_everyone_but_a_partial_one_is_not(assignment):
    out = report.generate(assignment, {"units": ["קבוצות 11|קבוצות 11ג"]}, by="נועה")
    assert not out["saved"] and report.saved(assignment) is None
    out = report.generate(assignment, None, by="נועה")
    info = report.saved(assignment)
    assert out["saved"] and info["graded"] == 100 and info["submitted"] == 100 and info["by"] == "נועה" and info["complete"]
    assert report.saved_pdf(assignment).startswith(b"%PDF")
    assert (assignment / "Reports" / "Lecturers report.pdf").is_file()                       # בתיקיית המטלה עצמה
    assert not (assignment.parent.parent / "Reports").exists()                             # ולא בתיקייה משותפת לקורס


def test_report_is_saved_by_itself_when_all_works_are_checked_and_refreshed_only_when_something_changed(assignment):
    assert not report.save_if_complete(assignment, stats_fixture(graded=90))      # עוד לא נבדקו הכול
    assert report.save_if_complete(assignment, stats_fixture())                   # נבדקו הכול: נשמר
    assert not report.save_if_complete(assignment, stats_fixture())               # אותם קבצים: לא מפיקים שוב
    changed = stats_fixture()
    changed["sources"] = {"v": 2}                                                  # ציון נערך אחרי שהכול נבדק
    assert report.save_if_complete(assignment, changed)


def test_failure_to_print_does_not_break_the_grading_flow(assignment, monkeypatch):
    def boom(*a, **k):
        raise pdf.PdfFailed("x")
    monkeypatch.setattr(pdf, "build_pdf", boom)
    assert report.save_if_complete(assignment, stats_fixture()) is False


def test_blocks_read_from_rubric_json(tmp_path):
    a = tmp_path / "Linear Algebra" / "Assignment 0"
    notes = a / "פדגוגי" / "Working notes"
    notes.mkdir(parents=True)
    (notes / "rubric.json").write_text(json.dumps({"questions": [{"n": "קבוצות 11", "points": 6, "sections": [
        {"letter": "א, ב", "points": 3, "count": 2, "title": "t", "answer": "כן", "errors": [{"desc": "e", "type": "הבנה"}]}]}]}), encoding="utf-8")
    b = sources.blocks(a)
    assert b[0]["labels"] == ["קבוצות 11א", "קבוצות 11ב"] and b[0]["errors"][0]["type"] == "הבנה"
    assert sources.blocks(tmp_path / "missing") == []                               # בלי מחוון: הדוח נבנה בלי תשובות


def test_store_ignores_a_saved_report_whose_pdf_was_deleted(tmp_path):
    store.save(tmp_path, b"%PDF" + b"0" * 10, {"graded": 1})
    assert store.latest(tmp_path) == {"graded": 1} and store.read_pdf(tmp_path).startswith(b"%PDF")
    pdf_file, _ = store.files_for(tmp_path)
    assert pdf_file == tmp_path / "Reports" / "Lecturers report.pdf"
    pdf_file.unlink()
    assert store.latest(tmp_path) is None and store.read_pdf(tmp_path) is None


def have_browser() -> bool:
    try:
        pdf.find_browser()
        return True
    except pdf.NoBrowser:
        return False


@pytest.mark.skipif(not have_browser(), reason="אין Chrome או Edge במחשב הזה")
def test_real_pdf_with_math_and_toc_page_numbers():
    data = pdf.build_pdf(build())
    assert data.startswith(b"%PDF")
    pages = pdf.find_pages(data)
    if pages:  # pypdf מותקן: כל כותרת נמצאה, והעמודים עולים
        assert pages["Q1"] <= pages["U1_1"] <= pages["U1_2"] <= pages["Q2"] <= pages["R"]


def test_labels_without_a_section_letter_are_titled_by_the_label_itself():
    """מטלה בלי מחוון של rubric-builder (למשל מתמטיקה בדידה): התווית היא "דף תרגילים 0 (נושא) 4", בלי אות סעיף."""
    st = stats_fixture()
    st["per_question"] = [q("דף תרגילים 0 (תחשיב) 4", 5, 4.0), q("דף תרגילים 0 (תחשיב) 6", 5, 3.0)]
    m = model.build(st, [], None, today=date(2026, 11, 27))
    assert [u["title"] for qn in m["questions"] for u in qn["units"]] == ["דף תרגילים 0 (תחשיב) 4", "דף תרגילים 0 (תחשיב) 6"]
    assert [s["name"] for s in m["questions"][0]["sections"]] == ["דף תרגילים 0 (תחשיב) 4"]
    html = render.render(m, katex=False)
    assert "סעיף </" not in html and html.count("דף תרגילים 0 (תחשיב) 4 · דף תרגילים 0 (תחשיב) 4") == 0
