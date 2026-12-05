r"""פקודות הגיליונות ש-KaTeX לא מכיר (`\grstep`, `\grstepi`, `\framebox`) הופכות לפקודות שהוא מכיר, ועברית בתווית עטופה ב-`\text`."""
from report import tex


def test_a_row_operation_arrow_becomes_a_katex_arrow():
    out = tex.expand_gauss(r"A \grstep[R_2 \leftarrow R_2 - 2R_1]{} B \grstep{x} C")
    assert out == r"A \xrightarrow[R_2 \leftarrow R_2 - 2R_1]{} B \xrightarrow{x} C"


def test_a_pair_of_arrows_and_a_frame():
    out = tex.expand_gauss(r"\grstepi{R_1 \leftarrow R_1 - R_2}{R_1 \leftarrow R_1 + R_2} \framebox{7}")
    assert out == r"\xrightleftharpoons[R_1 \leftarrow R_1 + R_2]{R_1 \leftarrow R_1 - R_2} \fbox{7}"


def test_hebrew_in_an_arrow_label_is_text():
    assert tex.expand_gauss("\\grstep[דירוג לקנונית]{}") == "\\xrightarrow[\\text{דירוג לקנונית}]{}"


def test_no_gauss_macro_is_left_in_the_html():
    assert "grstep" not in tex.to_html(r"$$A \grstep[x]{y} B$$")
