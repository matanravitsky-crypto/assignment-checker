"""הדוח המקצועי: המודל (מה נכנס ובאיזה סדר), ה-HTML, השמירה ושמירה אוטומטית כשכל העבודות נבדקו, וה-PDF עצמו (כשיש Chrome)."""
from __future__ import annotations

import json
from datetime import date

import pytest

import report
from moodle import paths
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


def build(options=None, st=None, edits=None):
    return model.build(st or stats_fixture(), blocks_fixture(), options, edits=edits, details={"title": "הגשה 1 - קבוצות", "due": "2026-10-26T23:59:00+02:00"},
                       today=date(2026, 11, 27), texts=lambda b: b["title"], solutions=lambda b: (b["answer"], b["solution"]))


def test_identical_sections_are_one_unit_and_unblocked_sections_stand_alone():
    qs = {x["name"]: x for x in model.group_units(stats_fixture()["per_question"], blocks_fixture())}
    assert [u["title"] for u in qs["קבוצות 11"]["units"]] == ["סעיפים א, ב", "סעיף ג"]
    assert [u["title"] for u in qs["מרוכבים 6"]["units"]] == ["סעיף א"]  # בלי בלוק במחוון: עומד לבדו


def test_a_question_of_one_section_gets_its_question_and_answer():
    """במחוון לשאלה 16 יש סעיף אחד, "א", ובציונים התווית היא השאלה עצמה: עד 2026-12-25 היא הופיעה בדוח בלי שאלה ובלי פתרון."""
    one = {"question": "וקטורים 16", "letters": ["א"], "labels": ["וקטורים 16א"], "title": "חיתוך מישורים", "answer": "ישר", "solution": "", "errors": []}
    units = model.group_units([q("וקטורים 16", 8, 7.0), q("קבוצות 11", 3, 2.0)], [*blocks_fixture(), one])
    assert [(u["name"], u["units"][0]["labels"], u["units"][0]["block"]) for u in units] == [
        ("וקטורים 16", ["וקטורים 16"], one), ("קבוצות 11", ["קבוצות 11"], None)]      # שאלה עם כמה סעיפים: אין תשובה אחת


def test_the_report_names_the_course_in_hebrew_also_for_an_assignment_opened_on_the_site(tmp_path, monkeypatch):
    a = tmp_path / "2026-2027" / "A" / "Linear Algebra" / "Assignment 1"
    a.mkdir(parents=True)
    (a / paths.INFO).write_text(json.dumps({"id": "1", "title": "הגשה 1"}), encoding="utf-8")
    assert report._inputs(a, {"v": 1})[2]["course_title"] == "Linear Algebra"
    (a.parent / paths.COURSE_INFO).write_text(json.dumps({"title": "אלגברה לינארית"}, ensure_ascii=False), encoding="utf-8")
    assert report._inputs(a, {"v": 1})[2]["course_title"] == "אלגברה לינארית"
    (a / paths.INFO).write_text(json.dumps({"id": "1", "course_title": "שם מפרטי המטלה"}, ensure_ascii=False), encoding="utf-8")
    assert report._inputs(a, {"v": 1})[2]["course_title"] == "שם מפרטי המטלה"


def test_mistake_threshold_and_similar_wordings_are_merged():
    m = build()
    unit_a = m["questions"][0]["units"][0]
    texts = [r["text"] for r in unit_a["mistakes"]["shown"]]
    assert "נדיר" not in texts and unit_a["mistakes"]["has_other"]            # עבודה אחת: מתחת לסף
    assert next(r for r in unit_a["mistakes"]["shown"] if r["text"] == "סימן שגוי")["count"] == 40   # שני הסעיפים יחד
    unit_c = m["questions"][0]["units"][1]
    merged = next(r for r in unit_c["mistakes"]["shown"] if r["text"] == "חסר נימוק")
    assert merged["count"] == 45 and merged["type"] == "נימוק חסר"           # "חסר הנימוק" אוחד לשם שבמחוון


def test_a_missing_section_is_not_a_common_mistake():
    st = stats_fixture()
    st["per_question"][0]["mistakes"] += [{"text": "סעיף חסר לגמרי (אין עבודה גלויה, אחרי מעבר על כל העמודים)", "count": 30, "pct": 30,
                                           "in_rubric": True, "deduction": 3}]
    unit_a = build(st=st)["questions"][0]["units"][0]
    assert not any("חסר לגמרי" in r["text"] for r in unit_a["mistakes"]["shown"])
    assert "סימן שגוי" in [r["text"] for r in unit_a["mistakes"]["shown"]]   # שאר הטעויות נשארות


RUBRIC_ROWS = ['כתב $(0,0)$ או "הראשית" בלי סוגרי קבוצה: הערה בלבד',
               'השתמש באותה אות לשתי הקבוצות וקיבל $t=0$ נכון במקרה: הערה בלבד',
               'הגיע לסתירה אך כתב "הקבוצה לא מוגדרת" או השלים תבנית פרמטרית',
               'כתב במילים במקום הקבוצה, כמו "קבוצה אינסופית", עם עבודה נכונה: הערה לכתוב את הקבוצה',
               'ההכלה $B\\subseteq A$ חסרה, או התחילה ונעצרה']


def match(text, ded=None):
    words = {r: model._words(r) for r in RUBRIC_ROWS}
    return model.rubric_row(text, words, {}, ded)


def test_a_free_wording_joins_the_rubric_row_it_describes():
    assert match("נקודה בלי סוגרי קבוצה") == RUBRIC_ROWS[0]
    assert match("אותה אות לשתי הקבוצות") == RUBRIC_ROWS[1]


def test_a_free_wording_never_joins_a_row_with_the_opposite_or_another_meaning():
    assert match("לא הגיע לסתירה") is None                      # שלילה שאין בשורה
    assert match("כתב משוואה במקום קבוצה") is None              # משוואה אינה "במילים"
    assert match("A⊆B התחילה ונעצרה") is None                   # הכיוון הפוך מ-B⊆A
    assert match("B⊆A התחילה ונעצרה") == RUBRIC_ROWS[4]
    assert match("טעות") is None                                # מילה אחת: לא מספיק כדי לשייך


def test_rubric_rows_are_joined_across_a_units_mistakes_and_the_percent_is_the_sum():
    st = stats_fixture()
    st["per_question"][0]["mistakes"] = [
        {"text": 'כתב $(0,0)$ או "הראשית" בלי סוגרי קבוצה: הערה בלבד', "count": 20, "pct": 20, "in_rubric": True, "deduction": 0},
        {"text": "נקודה בלי סוגרי קבוצה", "count": 10, "pct": 10, "in_rubric": False, "deduction": 0}]
    st["per_question"][1]["mistakes"] = []
    row = build(st=st)["questions"][0]["units"][0]["mistakes"]["shown"][0]
    assert row["count"] == 30 and row["merged"] and row["text"].startswith("כתב")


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
    assert "אין טעות נפוצה: אף טעות לא חוזרת ביותר מ-3% מהעבודות." in html
    assert html.count("טעויות נפוצות") >= 3                                     # גם בלי טעויות הכותרת נשארת, כדי שיהיה ברור שנבדק


def test_the_question_header_has_one_line_of_success_percentages_not_a_table():
    html = render.render(build(), katex=False)
    assert "אחוזי הצלחה לפי סעיף:" in html and "א 90% · ב 80%" in html
    assert "<th>סעיף</th>" not in html


def test_the_points_deducted_are_one_column_without_a_total():
    html = render.render(build(), katex=False)
    assert "נקודות שנוכו" in html and "לעבודה" not in html and "בסך הכול" not in html and "נקודות שאבדו" not in html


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


def test_the_report_has_no_recommendations_for_the_staff():
    """ההמלצות לסגל עברו לדוח אחר (אריאל, 2026-12-02): לא בעמוד נפרד, לא אחרי סעיף ולא כאפשרות בחלון."""
    m = build()
    assert "recommendations" not in m and "recommendations" not in model.DEFAULT_OPTIONS
    html = render.render(m, katex=False)
    assert "המלצ" not in html and "הערות סימון חוזרות" not in html


def test_similar_wordings_of_one_mistake_in_a_section_become_one_row_with_the_shared_percent():
    st = stats_fixture()
    st["per_question"][2] = q("קבוצות 11ג", 8, 5.0, mistakes=[
        ("כתב במילים במקום הקבוצה, כמו \"קבוצה אינסופית\": הערה לכתוב את הקבוצה", 20, False, 0),
        ("כתב במילים במקום הקבוצה", 6, False, 0),
        ("כתב $A\subseteq B$ ולא כתב מהו החיתוך", 8, False, 0),
        ("כתב A⊆B ולא כתב מהו החיתוך", 2, False, 0),
        ("שגיאת צורה: השמיט את t", 5, False, 0), ("שגיאת צורה, כמו פסיק", 5, False, 0)])
    rows = {r["text"]: r["pct"] for r in build(st=st)["questions"][0]["units"][1]["mistakes"]["shown"]}
    assert rows["כתב במילים במקום הקבוצה, כמו \"קבוצה אינסופית\": הערה לכתוב את הקבוצה"] == 26      # 20 + 6 מתוך 100
    assert [pct for t, pct in rows.items() if "החיתוך" in t] == [10]                              # הסימון בלטך והסמל אותו דבר
    assert len([t for t in rows if t.startswith("שגיאת צורה")]) == 2                              # פתיחה קצרה מדי לאחד
    html = render.render(build(st=st), katex=False)
    assert "אוחדו" not in html and "טעויות נוספות, כל אחת" not in html          # בלי הערות מתחת לטבלה


def test_the_first_page_has_no_course_name_due_date_or_pass_rate_and_has_no_waiting_tiles():
    html = render.render(build(), katex=False)
    cover = html[html.index('<header class="cover">'):html.index("</header>")]
    for gone in ("תאריך סיום ההגשה", "<dt>קורס</dt>", "<dt>מטלה</dt>", "עוברים", "קיבלו", "לא נבדקו עדיין", "ממתינות לבדיקה ידנית"):
        assert gone not in cover
    assert "תאריך הפקת הדוח" in cover and "27/11/2026" in cover
    assert "הדוח מבוסס על <b>" not in cover and cover.count('class="tiles"') == 1       # אין משפט "הדוח מבוסס על", ושורה אחת של ארבע תיבות
    assert all(f"<span>{label}</span>" in cover for label in ("הוגשו", "נבדקו", "ממוצע", "חציון"))
    assert 'class="basis"' not in cover                                                  # דוח מלא: בלי משפט
    waiting = render.render(build(st=stats_fixture(graded=90, pending=6, needs_review=4)), katex=False)
    cover = waiting[waiting.index('<header class="cover">'):waiting.index("</header>")]
    assert "לא נבדקו עדיין" not in cover and '<span>ממתינות לבדיקה ידנית</span>' not in cover   # אין תיבות, גם כשיש ממתינות
    assert "עוד 6 לא נבדקו ו-4 ממתינות לבדיקה ידנית" in cover                                    # רק משפט אזהרה שהדוח חלקי


def test_the_table_of_contents_links_to_the_questions_and_sections():
    html = render.render(build(), pages={"Q1": 3, "U1_1": 3, "U1_2": 4}, katex=False)
    toc = html[html.index('<section class="toc">'):html.index("</section>", html.index('<section class="toc">'))]
    assert '<a href="#q1">שאלה' in toc or '<a href="#q1">' in toc
    assert '<a href="#u1_2">4</a>' in toc and toc.count('href="#u1_2"') == 4     # כל ארבעת התאים: כל השורה לחיצה
    for anchor in ('id="q1"', 'id="u1_1"', 'id="u1_2"', 'id="q2"'):
        assert anchor in html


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
    html = render.render(build(), pages={"Q1": 3, "U1_1": 3, "U1_2": 4, "Q2": 5, "U2_1": 5}, katex=False)
    assert "תוכן עניינים" in html and "@@Q1@@" in html and "@@U1_2@@" in html
    assert '<a href="#u1_2">4</a>' in html                                    # מספר העמוד של סעיף ג בתוכן העניינים
    assert "counter(page)" in html and "מתוך counter(pages)" not in html                  # מספר עמוד בלבד, בלי "מתוך"
    assert html.count("<span>הוגשו</span><b>100</b>") == 1 and html.count("<span>נבדקו</span><b>100</b>") == 1   # הכמויות רק בעמוד הראשון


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


def test_the_report_is_never_built_by_itself(assignment):
    """אריאל, 3-12-2026: מפיקים רק בלחיצה, אחרי שאדם עבר על הטיוטה."""
    assert not hasattr(report, "save_if_complete") and report.saved(assignment) is None


def test_failure_to_print_is_reported_to_the_caller(assignment, monkeypatch):
    def boom(*a, **k):
        raise pdf.PdfFailed("x")
    monkeypatch.setattr(pdf, "build_pdf", boom)
    with pytest.raises(pdf.PdfFailed):
        report.generate(assignment, None)
    assert report.saved(assignment) is None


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
        assert pages["Q1"] <= pages["U1_1"] <= pages["U1_2"] <= pages["Q2"]


def test_labels_without_a_section_letter_are_titled_by_the_label_itself():
    """מטלה בלי מחוון של rubric-builder (למשל מתמטיקה בדידה): התווית היא "דף תרגילים 0 (נושא) 4", בלי אות סעיף."""
    st = stats_fixture()
    st["per_question"] = [q("דף תרגילים 0 (תחשיב) 4", 5, 4.0), q("דף תרגילים 0 (תחשיב) 6", 5, 3.0)]
    m = model.build(st, [], None, today=date(2026, 11, 27))
    assert [u["title"] for qn in m["questions"] for u in qn["units"]] == ["דף תרגילים 0 (תחשיב) 4", "דף תרגילים 0 (תחשיב) 6"]
    assert [s["name"] for s in m["questions"][0]["sections"]] == ["דף תרגילים 0 (תחשיב) 4"]
    html = render.render(m, katex=False)
    assert "סעיף </" not in html and html.count("דף תרגילים 0 (תחשיב) 4 · דף תרגילים 0 (תחשיב) 4") == 0


def test_a_formula_in_a_mistake_is_one_unit_with_its_quotes_and_punctuation():
    nb = lambda before, f, after: f'<span class="nb">{before}<span class="m">{f}</span>{after}</span>'   # noqa: E731
    assert render._rich('כמו "$B=3A$": כותבים, או ל-$a\in A$, במקום') == (
        "כמו " + nb('"', "$B=3A$", '":') + " כותבים, או " + nb("ל-", "$a\in A$", ",") + " במקום")
    assert "&lt;b&gt;" in render._rich("בלי נוסחה <b>") and "<b>" not in render._rich("בלי נוסחה <b>")   # כל תו HTML בורח
    assert ".katex {" in render.CSS and "white-space: nowrap" in render.CSS


def test_the_toc_hint_is_above_the_table():
    toc = render._toc(build(), None)
    assert toc.index("אפשר ללחוץ") < toc.index("<table>") and toc.index("<h2>") < toc.index("אפשר ללחוץ")


def test_notes_only_wording_is_left_out_of_the_mistake_text():
    assert model._display('נימוק לא פורמלי, כמו "$B=3A$": כותבים הערה ולא מורידים') == 'נימוק לא פורמלי, כמו "$B=3A$"'
    assert model._display("רישול סימון בהוכחה נכונה: הערה בלבד") == "רישול סימון בהוכחה נכונה"
    assert model._display("כתב $\{0,0\}$ (בפעם הראשונה במטלה; אחר כך הערה בלבד)") == "כתב $\{0,0\}$ (בפעם הראשונה במטלה)"
    assert model._display("טעות רגילה") == "טעות רגילה"


# ---------- עריכת הדוח לפני ההפקה (report/edits.py) ----------
from report import edits as report_edits   # noqa: E402


def _first_row(m):
    u = m["questions"][0]["units"][0]
    return u["id"], u["mistakes"]["shown"][0]["text"]


def test_an_edit_rewords_a_mistake_and_a_hidden_one_is_left_out_of_the_report():
    uid, text = _first_row(build())
    edited = build(edits={"mistakes": {uid: {text: {"text": "ניסוח חדש של הצוות"}}}})
    assert edited["questions"][0]["units"][0]["mistakes"]["shown"][0]["text"] == "ניסוח חדש של הצוות"
    hidden = build(edits={"mistakes": {uid: {text: {"hidden": True}}}})
    assert text not in [r["text"] for r in hidden["questions"][0]["units"][0]["mistakes"]["shown"]]


def test_hiding_every_mistake_of_a_section_leaves_no_mistakes_title_for_it():
    uid, _ = _first_row(build())
    rows = build()["questions"][0]["units"][0]["mistakes"]["shown"]
    m = build(edits={"mistakes": {uid: {r["text"]: {"hidden": True} for r in rows}}})
    assert m["questions"][0]["units"][0]["mistakes"]["omit"] is True
    assert render._mistakes(m["questions"][0]["units"][0]["mistakes"], m["questions"][0]["units"][0]) == ""


def test_the_window_view_lists_each_mistake_with_its_saved_edit():
    uid, text = _first_row(build())
    plain = model.view(stats_fixture(), blocks_fixture())
    rows = plain[0]["units"][0]["mistakes"]
    assert rows[0]["key"] == text and rows[0]["text"] == text and rows[0]["hidden"] is False and rows[0]["pct"]
    edited = model.view(stats_fixture(), blocks_fixture(), {"mistakes": {uid: {text: {"text": "חדש", "hidden": True}}}})
    row = edited[0]["units"][0]["mistakes"][0]
    assert row["key"] == text and row["text"] == "חדש" and row["hidden"] is True     # המפתח נשאר המקורי: העריכה לא מאבדת את הטעות


def test_edits_are_cleaned_and_saved_next_to_the_report_and_deleted_when_empty(tmp_path):
    raw = {"mistakes": {"u": {"טעות": {"text": "  ניסוח  ", "hidden": False}, "עוד": {"text": "עוד"}, "ריק": {"text": "   "},
                              "מוסתרת": {"hidden": True}}, 7: {"x": {"hidden": True}}}, "junk": 1}
    saved = report_edits.save(tmp_path, raw, "אריאל")
    assert saved == {"mistakes": {"u": {"טעות": {"text": "ניסוח"}, "מוסתרת": {"hidden": True}}}}   # רק מה שמשנה משהו
    assert (tmp_path / paths.REPORTS / paths.REPORT_EDITS).is_file()
    assert report_edits.read(tmp_path) == saved and report_edits.info(tmp_path)["saved_by"] == "אריאל"
    assert report_edits.save(tmp_path, {"mistakes": {}}) == {"mistakes": {}}
    assert not (tmp_path / paths.REPORTS / paths.REPORT_EDITS).exists() and report_edits.read(tmp_path) == {"mistakes": {}}


def test_display_drops_the_rubric_row_number_but_keeps_the_rest():
    assert model._display("H.13: כתיב פעולות שורה (הערת המרצה, 1.12)") == "כתיב פעולות שורה"   # והערה פנימית בסוגריים נמחקת גם היא
    assert model._display("2.30א: חלוקה לפני פיצול") == "חלוקה לפני פיצול"
    assert model._display("1א.1: עמודה אבדה") == "עמודה אבדה"
    assert model._display("23.5: הכרעה בלבד") == "הכרעה בלבד"
    assert model._display("ה.13: טעות רישום") == "טעות רישום"   # האות יכולה להיות עברית
    assert model._display("חילק ב-2.5: טעות") == "חילק ב-2.5: טעות"   # מספר באמצע ניסוח לא נמחק
    assert model._display("H.13:") == "H.13:"                          # מזהה לבד: לא משאירים שורה ריקה


def test_formula_written_without_dollars_is_one_left_to_right_unit():
    """נוסחה שנכתבה בלי $ בתוך משפט עברי לא מתהפכת ולא מתפזרת (הגשה 5): כל רצף כזה הוא `.m`. הדוגמאות מומצאות."""
    out = render._rich('ערך (det A)²>0 במקום ≥0, כולל "+·+ ו-−·− חיוביים", ו-det M, det N')
    assert '<span class="m">(det A)²&gt;0</span>' in out and '<span class="m">≥0</span>' in out
    assert '<span class="m">+·+</span>' in out and 'ו-<span class="m">−·−</span>' in out
    assert '<span class="m">det M, det N</span>' in out


def test_plain_numbers_and_hebrew_are_left_alone():
    assert render._rich("הכרעה 8 במקום 12, וגם 3.5") == "הכרעה 8 במקום 12, וגם 3.5"
    assert render._rich("ניסוח $x+1$ רגיל") == 'ניסוח <span class="nb"><span class="m">$x+1$</span></span> רגיל'


def test_reference_to_another_rubric_row_is_not_shown():
    assert model._display("חוליה פגומה בהסבר [מ-10ה]") == "חוליה פגומה בהסבר"


def test_long_dashes_become_short_in_the_whole_report():
    out = render._short_dashes("טעות — דוגמה, 0–10, ו-−1 ו—")
    assert "—" not in out and "–" not in out and "0-10" in out and "−1" in out
