"""הטקסט של המרצה בדוח: בלי קוד LaTeX ובלי מילים באנגלית שדלפו מהמקור (minipage, [nosep], [4pt] ...).
המחרוזות כאן מומצאות לבדיקה בלבד."""
from report import tex


def test_layout_environments_leave_no_english_word():
    html = tex.to_html("פתיחה.\n" + r"\begin{minipage}{\linewidth}" + "\n" + r"\textbf{כותרת:} תוכן הבלוק." + "\n" + r"\end{minipage}" + "\nסיום")
    assert "minipage" not in html and "linewidth" not in html and "{" not in html and "כותרת:" in html and "סיום" in html
    once = tex.to_html(r"\begin{minipage}[t]{0.5\textwidth}אבג\end{minipage}")
    assert "minipage" not in once and "textwidth" not in once and "אבג" in once
    assert "center" not in tex.to_html(r"\begin{center}דגה\end{center}") and "דגה" in tex.to_html(r"\begin{center}דגה\end{center}")


def test_list_options_are_not_text():
    html = tex.to_html(r"\begin{itemize}[nosep] \item א \item ב \end{itemize}" + r"\begin{enumerate}[leftmargin=*] \item ג \end{enumerate}")
    assert "nosep" not in html and "leftmargin" not in html and html.count("<li>") == 3 and "<ul>" in html and "<ol>" in html


def test_a_line_break_with_spacing_is_not_the_start_of_a_formula():
    src = ("שורה ראשונה $P=Q$. " + "\\" + "\\" + "[4pt]\nהמשך $R=1$ וגם $S=T$:\n" + r"\[" + "\n" + r"\boxed{P=2}." + "\n" + r"\]" + "\n")
    html = tex.to_html(src)
    assert "[4pt]" not in html and "<br>" in html
    assert html.count("$$") == 2                          # רק התצוגה האמיתית \[ ... \] נשארה נוסחה מרכזית
    assert "המשך" in html.split("$$")[0]                   # והטקסט שאחרי השבירה נשאר טקסט, לא בתוך נוסחה
    star = tex.to_html("שורה " + "\\" + "\\" + "*[4pt] הבאה")
    assert "[4pt]" not in star and "<br>" in star
