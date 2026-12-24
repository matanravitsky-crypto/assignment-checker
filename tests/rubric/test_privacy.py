"""rubric/privacy.py: names, ID numbers and emails out of what a role wrote, and nothing else touched (Ruling C5, T8-scrub).
Every name, ID number and email here is made up."""
from rubric import dilemmas, privacy

NAMES = ["Dana Levi", "Levi Dana"]
ID_NUMBER = "123456782"
EMAIL = "dana.levi@example.com"


def test_the_scrub_takes_names_id_numbers_and_emails(assignment):
    text = f"0001: Dana  Levi כתבה ת\"ז {ID_NUMBER} ומייל {EMAIL}; LEVI DANA שוב"
    out = privacy.scrub(text, NAMES)
    assert "Dana" not in out and "DANA" not in out and ID_NUMBER not in out and EMAIL not in out
    assert out == "0001:  כתבה ת\"ז  ומייל ;  שוב"                     # only the matches went
    assert privacy.scrub("סכום 1234567 ב-12345678", []) == "סכום 1234567 ב-"      # 7 digits stay, 8 go
    plain = "- $-1$ היא התשובה  | 2 | 3 |\n  - שורה פנימית"
    assert privacy.scrub(plain, NAMES) == plain                          # nothing personal: byte for byte
    # what the scrub leaves is what Dilemmas.json takes (one rule: an email, or 8 digits or more)
    assert dilemmas.add(assignment, [{"source": "new-grader", "text": out}])


def test_an_indented_markdown_list_keeps_its_shape():
    text = ("# grader-1\n"
            "- קבוצות 11 א\n"
            "  - 0001: Dana Levi, ת\"ז 123456782: מחסיר איבר משותף\n"
            "    - $A \\cap B$  |  3/5\n"
            "  - 0002: כמו 0001\n"
            "- שאלה: dana.levi@example.com\n")
    want = ("# grader-1\n"
            "- קבוצות 11 א\n"
            "  - 0001: , ת\"ז : מחסיר איבר משותף\n"
            "    - $A \\cap B$  |  3/5\n"
            "  - 0002: כמו 0001\n"
            "- שאלה: \n")
    assert privacy.scrub(text, NAMES) == want


def test_scrub_all_goes_into_lists_and_objects_and_keeps_the_keys():
    r = {"questions": [{"n": "קבוצות 11", "points": 50, "note": f"כמו אצל Dana Levi ({EMAIL})"}], "Dana Levi": 1}
    assert privacy.scrub_all(r, NAMES) == {"questions": [{"n": "קבוצות 11", "points": 50, "note": "כמו אצל  ()"}],
                                           "Dana Levi": 1}
