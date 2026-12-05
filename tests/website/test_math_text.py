"""website/math-text.js: a grader's note ("שגוי: t=-3/2 מחיבור המשוואות") as Hebrew with real formulas in their place.

The component is pure (text in, parts or HTML out), so these tests load it in Node and call it directly. The examples are
real notes from the grading notes: plain signs inside Hebrew (A^t, α≠1, t∈R), and LaTeX in $...$ from the rubric."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(not NODE, reason="needs Node.js")

SCRIPT = Path(__file__).resolve().parents[2] / "website" / "math-text.js"

# every part of the note: text as it is, <plain:...> a formula in plain signs (shown as its LaTeX), <tex:...> LaTeX from
# $...$, <ltr:...> a number or a foreign word that only keeps its direction
SHOW = ("(t) => M.parts(t).parts.map((p) => p.t === 'text' ? p.s : "
        "`<${p.t}:${p.t === 'plain' ? M.toLatex(p.s) : p.s}>`).join('')")


def run(expr: str, texts: list[str]):
    code = ("const M = require(process.argv[1]); const texts = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
            f"process.stdout.write(JSON.stringify(texts.map({expr})));")
    out = subprocess.run([NODE, "-e", code, str(SCRIPT)], input=json.dumps(texts), capture_output=True, text=True,
                         encoding="utf-8", check=True).stdout
    return json.loads(out)


def show(*texts):
    return run(SHOW, list(texts))


def test_a_formula_inside_hebrew_is_one_part_and_the_hebrew_around_it_stays_text():
    assert show("שגוי: t=-3/2 מחיבור המשוואות", "הערה: פעולת שורה כותבים עם חץ: R2-R1→R2") == [
        "שגוי: <plain:t=-3/2> מחיבור המשוואות", "הערה: פעולת שורה כותבים עם חץ: <plain:R2-R1→R2>"]


def test_punctuation_and_brackets_of_the_hebrew_sentence_stay_outside_the_formula():
    assert show("חסר: אלו כל המטריצות (X יחידה, כי A^t דורגה ל-I2)", "מ-A ל-B (השאלה ביקשה)") == [
        "חסר: אלו כל המטריצות (<plain:X> יחידה, כי <plain:A^{t}> דורגה ל-<plain:I2>)",
        "מ-<plain:A> ל-<plain:B> (השאלה ביקשה)"]
    assert show('חסר: סדרת פש"אים מפורשת') == ['חסר: סדרת פש"אים מפורשת']          # a quote mark is not math


def test_numbers_foreign_words_and_rubric_row_ids_only_keep_their_direction():
    assert show("שגוי: 3 בשורה השלישית של B, צריך 1.", "H.13: כתיב פעולות שורה (הערת המרצה, 1.12)", "נבדק ב-Claude Code") == [
        "שגוי: <ltr:3> בשורה השלישית של <plain:B>, צריך <ltr:1>.",
        "<ltr:H.13>: כתיב פעולות שורה (הערת המרצה, <ltr:1.12>)", "נבדק ב-<ltr:Claude Code>"]


def test_plain_signs_become_latex():
    assert show("יש לכתוב L={(-6,5,0)+t(-5,3,1) | t∈R}", "המקרה α=2, שבו 1-(a-1)^{2} מתאפס",
                "A⁻¹ = (1/2)·B וגם x₁+x₂=0", "rank(A)=2 ולכן det A≠0") == [
        "יש לכתוב <plain:L=\\{(-6,5,0)+t(-5,3,1) \\mid t∈R\\}>", "המקרה <plain:α=2>, שבו <plain:1-(a-1)^{2}> מתאפס",
        "<plain:A^{-1} = (1/2)·B> וגם <plain:x_{1}+x_{2}=0>",
        "<plain:\\operatorname{rank}(A)=2> ולכן <plain:\\operatorname{det}\\ A≠0>"]


def test_latex_in_dollars_is_taken_as_it_is_and_a_note_cut_inside_a_formula_shows_no_code():
    assert show(r"כמו $\{1,2\}\neq\varnothing$ וגם $x^2") == [r"כמו <tex:\{1,2\}\neq\varnothing> וגם "]
    assert run("(t) => M.html(t, null, null)", [r"וגם $x^2"]) == ["וגם…"]


def test_without_katex_a_formula_is_plain_text_left_to_right():
    assert run("(t) => M.html(t, null, null)", ["צריך x=1 כאן"]) == ['צריך <bdi class="mt-ltr" dir="ltr">x=1</bdi> כאן']


def test_a_marks_note_is_split_into_tagged_lines():
    assert run("(t) => M.lines(t)", ["שגוי: a=1\nנכון: a=2\nסתם"]) == [[
        {"tag": "שגוי", "kind": "bad", "text": "a=1"}, {"tag": "נכון", "kind": "good", "text": "a=2"},
        {"tag": "", "kind": "", "text": "סתם"}]]


def test_a_sheet_formula_is_unescaped_and_a_row_operation_arrow_becomes_one_katex_knows():
    assert run("(t) => M.sheetHTML(t, null, null)", [r"לפני $a&amp;b \grstep[R_2 \leftarrow R_1]{} c$ אחרי"]) == [
        r'לפני <bdi class="mt-ltr" dir="ltr">a&b \xrightarrow{R_2 \leftarrow R_1} c</bdi> אחרי']


def test_a_dollar_sign_that_opens_no_formula_is_a_dollar_and_the_note_stays_whole():
    assert run("(t) => M.html(t, null, null)", ["מחיר 100$ ואז טקסט חשוב", "5$ ועוד 3$ בסוף", r"עולה \$5 היום"]) == [
        'מחיר <bdi class="mt-ltr" dir="ltr">100$</bdi> ואז טקסט חשוב',
        '<bdi class="mt-ltr" dir="ltr">5$</bdi> ועוד <bdi class="mt-ltr" dir="ltr">3$</bdi> בסוף',
        'עולה <bdi class="mt-ltr" dir="ltr">$5</bdi> היום']


def test_english_file_names_and_addresses_are_not_typeset_as_formulas():
    assert show("כתוב this is a test כאן", "השדה max_grade", "הקובץ file_name.pdf", "ראו https://example.com/a_b?x=1") == [
        "כתוב <ltr:this is a test> כאן", "השדה <ltr:max_grade>", "הקובץ <ltr:file_name.pdf>",
        "ראו <ltr:https://example.com/a_b?x=1>"]
    assert show("ולכן det A שונה מאפס") == ["ולכן <plain:\\operatorname{det}\\ A> שונה מאפס"]   # still math


def test_a_prime_stays_with_its_letter_and_keyboard_arrows_become_arrows():
    assert show("הנגזרת f' שווה", "הפעולה R2->R2-R1 ואז R1<->R2", "כאשר x>=0 וגם a!=b", "החזקה x^{a_{1}}") == [
        "הנגזרת <plain:f'> שווה", "הפעולה <plain:R2\\to R2-R1> ואז <plain:R1\\leftrightarrow R2>",
        "כאשר <plain:x\\geq 0> וגם <plain:a\\neq b>", "החזקה <plain:x^{a_{1}}>"]


def test_the_sheets_pair_of_row_operation_arrows_becomes_one_katex_knows():
    assert run("(t) => M.sheetHTML(t, null, null)", [r"$A \grstepi{R_{1}\leftrightarrow R_2}{R_1\leftrightarrow R_2} B$"]) == [
        r'<bdi class="mt-ltr" dir="ltr">A \xrightleftharpoons[R_1\leftrightarrow R_2]{R_{1}\leftrightarrow R_2} B</bdi>']
