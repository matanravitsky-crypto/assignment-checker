r"""גיליונות התרגילים של המרצה (`For bot/NN-*-sheet.tex`): קריאת שאלות, סעיפים ופתרונות, התאמה למטלה, והפיכה ל-HTML."""
from __future__ import annotations

import json
from datetime import date

from report import model, render, sources, tex
from tests.layout import LINEAR_ID

SHEET = r"""% ==============================================================================
% אלגברה לינארית להנדסה (9321)
% גיליון תרגילים 03: וקטורים וגיאומטריה ב-$\mathbb{R}^2$ וב-$\mathbb{R}^3$, עם פתרונות מלאים (3 שאלות).
% ==============================================================================
\begin{enumerate}
\subsection*{ישרים}
\item[1.] שאלה שלא להגשה.
\begin{solution}
פתרון 1.
\end{solution}
\item[8.]
נתונים $A=\Set{(t,2t) | t\in\mathbb{R}}$.
\begin{enumerate}
\item[(א)] הוכיחו $A\subseteq B$ עבור $B=\Set{(x,y) | y=2x}$. % הערה בקובץ
\begin{solution}
\begin{itemize}
\item[]
\boxed{\text{$A\subseteq B$}}: יהי $x\in A$. \\
לכן $x\in B$.
\end{itemize}
\end{solution}
\item[(ב)] חשבו.
\begin{solution}
\begin{align*}
a&=1,\\
b&=2.
\end{align*}
\end{solution}
\end{enumerate}
\item[9.] שאלה בלי סעיפים.
\begin{solution}
כן.
\end{solution}
\end{enumerate}
"""


def test_a_sheet_is_read_into_questions_parts_and_full_solutions():
    q = tex.parse_sheet(SHEET)
    assert sorted(q) == [1, 8, 9]
    assert "נתונים" in q[8]["text"] and "subsection" not in q[1]["text"] and q[8]["solutions"] == []
    assert sorted(q[8]["parts"]) == ["א", "ב"]
    assert "הערה בקובץ" not in q[8]["parts"]["א"]["text"]                           # הערות tex לא נכנסות
    assert r"\boxed" in q[8]["parts"]["א"]["solutions"][0] and "a&=1" in q[8]["parts"]["ב"]["solutions"][0]
    assert q[9]["parts"] == {} and q[9]["solutions"] == ["כן."]                    # שאלה בלי סעיפים: פתרון לשאלה עצמה


def test_sheet_title_is_the_number_and_the_name():
    assert tex.sheet_title(SHEET) == (3, r"וקטורים וגיאומטריה ב-$\mathbb{R}^2$ וב-$\mathbb{R}^3$")


def test_set_notation_becomes_a_set_with_mid():
    assert tex.expand_set(r"A=\Set{(t,2t) | t\in\mathbb{R}}") == r"A=\left\{ (t,2t) \mid t\in\mathbb{R} \right\}"
    assert "\\mid" in tex.expand_set(r"\Set{x | x\in\Set{a | b}}") and "|" not in tex.expand_set(r"\Set{x | y}")


def test_text_commands_become_html_and_math_is_left_for_katex():
    html = tex.to_html(r"יהי $x\in A$. \\ לכן \textbf{כן}:" + "\n" + r"\begin{itemize}\item[] \boxed{\text{$A\subseteq B$}} \end{itemize}")
    assert "<br>" in html and "<b>כן</b>" in html and "<ul>" in html and "<li>" in html
    assert '<span class="boxed">$A\\subseteq B$</span>' in html and "$x\\in A$" in html
    assert "\\" not in html.replace("\\in", "").replace("\\subseteq", "")           # אין קוד LaTeX גולמי בטקסט


def test_align_environment_is_displayed_and_html_in_text_is_escaped():
    html = tex.to_html("<script>x</script> " + r"\begin{align*}a&=1\\b&=2\end{align*}")
    assert "&lt;script&gt;" in html and "<script>" not in html
    assert r"$$\begin{aligned}a&amp;=1\\b&amp;=2\end{aligned}$$" in html


def test_latex_display_brackets_and_cases_outside_dollars_are_math():
    html = tex.to_html(r"מצאו \[ H_1=\Set{(x,y) | x>0} \] וגם \(a+b\) ו-" + r"\begin{cases}x=1\\y=2\end{cases}")
    assert r"$$ H_1=\left\{ (x,y) \mid x&gt;0 \right\} $$" in html and "$a+b$" in html and r"$$\begin{cases}x=1" in html
    assert "\\[" not in html and "\\]" not in html


def test_a_drawing_is_dropped_not_printed_as_code():
    assert "tikz" not in tex.to_html(r"לפני \begin{tikzpicture}\draw (0,0);\end{tikzpicture} אחרי")


def top_of(a):
    """YallaLinearit: next to the data folder, which is four levels above an assignment (year, semester, course)."""
    return a.parents[4]


def make_course(tmp_path, sheet_name="דף וקטורים וגאומטריה ב-ℝ² וב-ℝ³"):
    """YallaLinearit/{For bot/new/03-...-sheet.tex, Exercise Checking System/<course>/<assignment>}"""
    top = tmp_path / "YallaLinearit"
    (top / "For bot" / "new").mkdir(parents=True)
    (top / "For bot" / "new" / "03-vectors-geometry-sheet.tex").write_text(SHEET, encoding="utf-8")
    (top / "For bot" / "01-sets-sheet.tex").write_text(SHEET.replace("03:", "01:").replace("וקטורים וגיאומטריה", "קבוצות"), encoding="utf-8")
    a = top / "Exercise Checking System" / LINEAR_ID / "Assignment 1 - Vectors"
    a.mkdir(parents=True)
    (a / "Assignment details.json").write_text(json.dumps({"id": "7", "title": "הגשה 1", "questions": [{"sheet": sheet_name, "numbers": [8, 9]}]}), encoding="utf-8")
    return a


def test_the_sheet_of_an_assignment_is_found_by_its_name_even_with_a_different_spelling(tmp_path):
    a = make_course(tmp_path)                                # "וגאומטריה" בפרטי המטלה, "וגיאומטריה" בקובץ
    lookup = sources.sheet_lookup(a)
    assert sorted(lookup("שאלה 8")["parts"]) == ["א", "ב"] and lookup("וקטורים 9")["solutions"] == ["כן."]
    assert lookup("שאלה 3") is None                          # שאלה שלא הייתה להגשה


def test_without_the_for_bot_folder_or_a_matching_sheet_there_is_no_lookup_result(tmp_path):
    a = make_course(tmp_path, sheet_name="דף משהו אחר לגמרי")
    assert sources.sheet_lookup(a)("שאלה 8") is None
    (top_of(a) / "For bot" / "new" / "03-vectors-geometry-sheet.tex").unlink()
    (top_of(a) / "For bot" / "01-sets-sheet.tex").unlink()
    assert sources.sheet_lookup(a)("שאלה 8") is None


def q(label, points, mean, graded=100):
    return {"label": label, "points": points, "mean": mean, "graded": graded, "success_pct": round(100 * mean / points), "mistakes": []}


def stats_for_sheet():
    return {"title": "הגשה 1", "course": "Linear Algebra", "max_grade": 100, "sources": {},
            "counts": {"submitted": 100, "graded": 100, "pending": 0, "approved": 0, "needs_review": 0, "failed": 0},
            "grade": {"mean": 80, "median": 85, "pass_pct": 90, "full_marks": 5,
                      "histogram": {"bins": [{"from": i * 10, "to": (i + 1) * 10} for i in range(10)], "counts": [0] * 9 + [100]}},
            "per_question": [q("8א", 3, 2.5), q("8ב", 3, 2.0), q("9", 5, 4.0)]}


def test_report_shows_each_part_with_its_text_and_the_lecturers_solution(tmp_path):
    a = make_course(tmp_path)
    m = model.build(stats_for_sheet(), [], None, today=date(2026, 11, 29), lookup=sources.sheet_lookup(a))
    assert [x["name"] for x in m["questions"]] == ["שאלה 8", "שאלה 9"]               # שם שהוא מספר בלבד נקרא "שאלה 8"
    first = m["questions"][0]
    assert "נתונים" in first["stem"] and [p["letter"] for u in first["units"] for p in u["parts"]] == ["א", "ב"]
    html = render.render(m, katex=False)
    assert "נתונים" in html and "הוכיחו" in html and "פתרון המרצה" in html and "a&amp;=1" in html and "כן." in html
    assert "@@Q1@@" in html and "הערה בקובץ" not in html


def test_without_a_sheet_the_report_falls_back_to_the_rubric_title_and_answer():
    blocks = [{"question": "קבוצות 11", "letters": ["א"], "labels": ["קבוצות 11א"], "title": "כותרת מהמחוון", "answer": "תשובה מהמחוון",
               "solution": "", "errors": []}]
    st = stats_for_sheet()
    st["per_question"] = [q("קבוצות 11א", 3, 2.5)]
    m = model.build(st, blocks, None, today=date(2026, 11, 29), texts=lambda b: b["title"], solutions=lambda b: (b["answer"], b["solution"]),
                    lookup=lambda name: None)
    html = render.render(m, katex=False)
    assert "כותרת מהמחוון" in html and "תשובה מהמחוון" in html


# ---------- the manual review screen: what was asked and how the lecturer solved it (report.reference) ----------
def test_reference_gives_each_rubric_label_its_question_and_solution_from_the_sheet(tmp_path):
    import report
    a = make_course(tmp_path)
    ref = report.reference(a, ["8א", "8ב", "9", "77"])
    assert [r["label"] for r in ref] == ["8א", "8ב", "9", "77"]                  # the order of the rubric
    first, second, whole, none = ref
    assert first["source"] == "sheet" and "נתונים" in first["stem"] and "הוכיחו" in first["question"]
    assert first["solutions"] and "יהי" in first["solutions"][0] and "\\Set" not in first["question"]
    assert second["source"] == "sheet" and second["question"] != first["question"]
    assert whole["source"] == "sheet" and whole["stem"] == "" and whole["solutions"] == ["כן."]
    assert none == {"label": "77", "stem": "", "question": "", "solutions": [], "final": [], "answer": "", "outline": "",
                    "source": "", "edits": {}}                                                # not in the sheet: empty, not an error


def test_reference_finds_the_sheet_by_the_assignment_title_when_the_details_name_no_questions(tmp_path):
    import report
    a = make_course(tmp_path)
    details = a / "Assignment details.json"
    details.write_text(json.dumps({"id": "7", "title": "הגשה 1 - וקטורים וגיאומטריה ב-ℝ² וב-ℝ³ חלק ב"}), encoding="utf-8")
    assert report.reference(a, ["8א"])[0]["source"] == "sheet"
    assert sources.sheet_lookup(a)("שאלה 8") is None                            # the lecturers' report is not affected
    details.write_text(json.dumps({"id": "7", "title": "הגשה 1 - משהו אחר לגמרי"}), encoding="utf-8")
    assert report.reference(a, ["8א"])[0]["source"] == ""


def test_reference_without_a_sheet_falls_back_to_the_rubric(tmp_path):
    import report
    a = make_course(tmp_path, sheet_name="דף משהו אחר לגמרי")
    notes = a / "פדגוגי" / "Working notes"
    notes.mkdir(parents=True)
    (notes / "rubric.json").write_text(json.dumps({"questions": [{"n": "8", "sections": [
        {"letter": "א", "title": "הכלה של קבוצות", "answer": "מתקיים $A\\subseteq B$.", "solution": "y=2x"}]}]}), encoding="utf-8")
    (r,) = report.reference(a, ["8א"])
    assert r["source"] == "rubric" and r["question"] == "הכלה של קבוצות" and "subseteq" in r["answer"] and "y=2x" in r["outline"]


def test_layout_commands_of_the_sheets_do_not_break_the_math_or_show_as_words():
    # "\\[4pt]" is a line break with a gap, not the opening of "\[...\]"; "\framebox{$1$}" is a pivot inside a formula
    html = tex.to_html("שורה ראשונה\\\\[4pt] שורה שנייה \\[ \\boxed{x=1} \\]")
    assert html == "שורה ראשונה<br> שורה שנייה $$ \\boxed{x=1} $$"
    assert tex.to_html("\\[ \\begin{pmatrix} \\framebox{$1$} & 2 \\\\[2pt] 0 & \\fbox{$3$} \\end{pmatrix} \\]") == (
        "$$ \\begin{pmatrix} \\boxed{1} &amp; 2 \\\\ 0 &amp; \\boxed{3} \\end{pmatrix} $$")   # & escaped: the site unescapes
    assert tex.to_html("א\\\\*[4pt]ב") == "א<br>ב"
    out = tex.to_html("\\begin{minipage}{\\linewidth}\\setlength{\\arraycolsep}{3.5pt}\\begin{multicols}{2}תוכן\\end{multicols}\\end{minipage}")
    assert out == "תוכן"


def test_a_sheet_is_found_by_title_only_when_it_is_the_same_name(tmp_path):
    sheets = [(1, "קבוצות", tmp_path / "1"), (6, "מטריצות מיוחדות", tmp_path / "6"), (7, "מטריצות הפיכות", tmp_path / "7")]
    assert sources._by_title("הגשה 4 - מטריצות הפיכות", sheets) == tmp_path / "7"
    assert sources._by_title("הגשה 4 - מטריצות הפיכות חלק ב", sheets) == tmp_path / "7"
    assert sources._by_title("הגשה 2: קבוצות ויחסים", sheets) is None        # another course's sheet that only shares a word
    assert sources._by_title("הגשה 6 - מטריצות", sheets) is None
    assert sources._by_title("הגשה 5 - מטריצות הפיכות", sheets[:2]) is None   # its sheet is missing: not the similar one


def test_a_sheet_in_another_encoding_or_a_rubric_of_the_wrong_shape_does_not_stop_the_reference(tmp_path):
    import report
    a = make_course(tmp_path)
    (sources.sheets_dir(a) / "99-broken-sheet.tex").write_bytes("גיליון".encode("cp1255"))
    assert report.reference(a, ["8א"])[0]["source"] == "sheet"
    rubric = sources.rubric_path(a)
    rubric.parent.mkdir(parents=True, exist_ok=True)
    rubric.write_text(json.dumps({"questions": 5}), encoding="utf-8")
    assert report.reference(a, ["8א"])[0]["source"] == "sheet"
    rubric.write_text(json.dumps({"questions": [{"n": "8", "sections": "x"}]}), encoding="utf-8")
    assert [r["label"] for r in report.reference(a, ["8א", "77"])] == ["8א", "77"]
