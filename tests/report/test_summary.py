"""החלק הפותח של הדוח ("מה למדנו"): קיבוץ ניסוחים לנושאים בלי אדם, אחוזי תלמידים, עריכות, ההצעה מ-Claude והדפסה."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

import report
from report import model, render, suggest, summary
from stats import compute


def tags(*rows):
    """(ניסוח, סעיף, [תלמידים]) → ה-tags של compute.student_tags."""
    out: dict = {}
    for text, sec, ns in rows:
        out.setdefault(text, {}).setdefault(sec, set()).update(ns)
    return out


def S(first, last):
    return {f"{i:04d}" for i in range(first, last + 1)}


def data(t, graded=100, **kw):
    return {"graded": graded, "with_notes": graded, "labels": ["קבוצות 11א", "קבוצות 11ב", "קבוצות 12א"], "tags": t,
            "missing": set(), "unsure": 0, "section_grades": graded * 3, **kw}


def test_student_tags_counts_each_student_once_per_tag_and_only_checked_works():
    rows = {"1": {"grade": "90"}, "2": {"grade": "80"}, "3": {"grade": ""}}
    notes = {"1": {"mistakes": [["א", "א"], ["א"]], "submitted": [True, False], "unsure": [False, True]},
             "2": {"mistakes": [[], ["ב"]], "submitted": [True, True], "unsure": [False, False]},
             "3": {"mistakes": [["ג"], []], "submitted": [True, True], "unsure": [True, True]}}
    d = compute.student_tags(labels=["x", "y"], rows=rows, notes=notes, marked=set())
    assert d["graded"] == 2 and d["with_notes"] == 2                       # עבודה בלי ציון לא נספרת
    assert d["tags"]["א"] == {0: {"0001"}, 1: {"0001"}} and d["tags"]["ב"] == {1: {"0002"}} and "ג" not in d["tags"]
    assert d["missing"] == {"0001"} and d["unsure"] == 1 and d["section_grades"] == 4


def test_similar_wordings_are_one_theme_and_the_percentage_is_students_not_occurrences():
    t = tags(("כתב את הנקודה בלי סוגרי קבוצה", 0, S(1, 30)), ("כתב נקודה בלי סוגרי קבוצה", 1, S(20, 40)),
             ("שגיאה אחרת לגמרי בהוכחה", 2, S(50, 55)))
    th = summary.themes(data(t), [])
    assert [(x["count"], x["pct"]) for x in th] == [(40, 40), (6, 6)]      # 1..40: מי שטעה בשני הסעיפים נספר פעם אחת
    assert th[0]["n_variants"] == 2 and "קבוצה" in th[0]["name"]


def test_a_negation_or_a_reversed_inclusion_is_never_merged_into_the_same_theme():
    t = tags(("לא הגיע לסתירה בהוכחה", 0, S(1, 10)), ("הגיע לסתירה בהוכחה", 0, S(11, 20)),
             ("הוכיח $A\\subseteq B$ בלבד בלי כיוון שני", 1, S(21, 30)), ("הוכיח $B\\subseteq A$ בלבד בלי כיוון שני", 1, S(31, 40)))
    assert len(summary.themes(data(t), [])) == 4


def test_a_free_wording_joins_the_rubric_row_that_describes_it():
    canon = ["כתב את הנקודה בלי סוגרי קבוצה"]
    t = tags((canon[0], 0, S(1, 5)), ("הנקודה נכתבה בלי סוגרי קבוצה", 1, S(6, 9)))
    th = summary.themes(data(t), canon)
    assert len(th) == 1 and th[0]["count"] == 9 and th[0]["canon"] and th[0]["name"] == canon[0]


def test_a_missing_section_is_not_a_theme_and_rare_themes_are_dropped():
    t = tags(("סעיף חסר לגמרי (אין עבודה)", 0, S(1, 30)), ("טעות נדירה מאוד בהוכחה", 0, {"0001"}))
    assert summary.themes(data(t), ["סעיף חסר לגמרי (אין עבודה)"]) == []


def test_defaults_are_usable_without_any_edit_and_chart_and_text_share_one_number():
    t = tags(("כתב את הנקודה בלי סוגרי קבוצה", 0, S(1, 55)), ("נימוק לא פורמלי בהוכחה", 1, S(1, 28)),
             ("טעות קטנה בהצבה בשורה האחרונה", 2, S(60, 70)), ("שגיאה נדירה בכתיבת הפתרון", 2, S(80, 83)))
    sm = summary.build({"counts": {"approved": 3}}, data(t), [])
    assert [p["pct"] for p in sm["problems"]] == [55, 28]                     # שתי בעיות מרכזיות (14% ומעלה)
    assert [t["pct"] for t in sm["chart"]] == [55, 28, 11]                     # הגרף: 9% ומעלה
    chart_pct = {t["id"]: t["pct"] for t in sm["chart"]}
    assert all(chart_pct[th["id"]] == p["pct"] for p in sm["problems"] for th in p["themes"] if len(p["themes"]) == 1)
    assert [t["pct"] for t in sm["less"]] == [11, 4] and "נקודה" in sm["headline"] and "55%" in sm["headline"]


def test_merging_themes_into_one_problem_counts_each_student_once():
    t = tags(("כתב נקודה בלי סוגרי קבוצה", 0, S(1, 40)), ("כתב זוג בסוגריים עגולים בלבד", 1, S(30, 60)))
    ids = [x["id"] for x in summary.themes(data(t), [])]
    edits = summary.clean({"themes": {ids[0]: {"place": "p1"}, ids[1]: {"place": "p1"}}, "problems": {"p1": {"title": "התשובה לא נכתבת כקבוצה"}}})
    sm = summary.build({"counts": {}}, data(t), [], edits)
    assert len(sm["problems"]) == 1 and sm["problems"][0]["pct"] == 60 and sm["problems"][0]["title"] == "התשובה לא נכתבת כקבוצה"


def test_edits_are_cleaned_and_saved_beside_the_report(tmp_path):
    raw = {"headline": "  כותרת  ", "themes": {"ab12": {"place": "hidden", "name": "שם"}, "cd34": {"place": "nonsense"}, 5: {}},
           "problems": {"p1": {"recommendation": "להשוות על הלוח", "x": "y"}, "zzz": {"title": "no"}}}
    saved = summary.save_edits(tmp_path, raw, "אריאל")
    assert saved == {"themes": {"ab12": {"place": "hidden", "name": "שם"}}, "problems": {"p1": {"recommendation": "להשוות על הלוח"}},
                     "headline": "כותרת"}
    assert (tmp_path / "Reports" / "Summary edits.json").is_file() and summary.read_edits(tmp_path) == saved
    summary.save_edits(tmp_path, {}, "אריאל")
    assert not (tmp_path / "Reports" / "Summary edits.json").exists()


def themed_data():
    t = tags(("כתב את הנקודה בלי סוגרי קבוצה", 0, S(1, 55)), ("נימוק לא פורמלי בהוכחה", 1, S(1, 28)),
             ("טעות קטנה בהצבה בשורה האחרונה", 2, S(60, 70)))
    return data(t, missing=S(1, 12), unsure=6)


def themed_summary():
    return summary.build({"counts": {"approved": 33}, "copying": {"pairs": 1}}, themed_data(), [])


def test_suggestion_from_claude_becomes_edits_and_ignores_unknown_ids(tmp_path):
    sm = themed_summary()
    ids = [t["id"] for t in sm["themes"]]
    answer = {"problems": [{"title": "כתיבה כקבוצה", "themes": [ids[0], "nope"], "recommendation": "להשוות (0,0) מול {(0,0)}"},
                           {"title": "כפילות", "themes": [ids[0]], "recommendation": "x"}],
              "less": [ids[2]], "skip": [ids[1], "nope"]}
    seen = []
    out = suggest.suggest(tmp_path, sm, "אריאל", ask=lambda text: seen.append(text) or answer)
    assert out["themes"] == {ids[0]: {"place": "p1"}, ids[2]: {"place": "less"}, ids[1]: {"place": "hidden"}}
    assert out["problems"] == {"p1": {"title": "כתיבה כקבוצה", "recommendation": "להשוות (0,0) מול {(0,0)}"}}   # הכפילות נזרקה
    assert "כללים" in seen[0] and "נקודות" in seen[0] and ids[0] in seen[0]


def test_the_prompt_carries_no_student_numbers_and_the_suggestion_keeps_a_persons_names(tmp_path):
    sm = themed_summary()
    text = suggest.prompt(sm)
    assert "0001" not in text and "0055" not in text
    ids = [t["id"] for t in sm["themes"]]
    summary.save_edits(tmp_path, {"themes": {ids[0]: {"name": "שם של אדם"}}, "headline": "פתיחה שלי"}, "אריאל")
    out = suggest.suggest(tmp_path, sm, "אריאל", ask=lambda t: {"problems": [{"title": "ב", "themes": [ids[0]], "recommendation": ""}], "less": [], "skip": []})
    assert out["themes"][ids[0]] == {"place": "p1", "name": "שם של אדם"} and out["headline"] == "פתיחה שלי"


def test_claude_failure_is_a_hebrew_message_not_a_crash(monkeypatch):
    monkeypatch.setattr(suggest.claude_code, "find_claude", lambda: None)
    with pytest.raises(RuntimeError, match="לא מותקן"):
        suggest.ask_claude("x")


class Run:
    """Stands for subprocess.run of the claude CLI: keeps what it was given and answers `answer`."""

    def __init__(self, answer):
        self.answer, self.calls = answer, []

    def __call__(self, cmd, **kw):
        cwd = Path(kw["cwd"])
        self.calls.append({"cmd": cmd, **kw, "folder": cwd.name, "files": sorted(p.name for p in cwd.iterdir())})
        return subprocess.CompletedProcess(cmd, 0, json.dumps({"type": "result", "structured_output": self.answer}), "")


def test_the_defaults_build_exactly_todays_command_line(monkeypatch):
    """ask_claude is also every other part's one locked-down call to Claude Code (report.ask_claude): with no arguments
    beyond the text it runs exactly as it did for the report."""
    monkeypatch.setattr(suggest.claude_code, "find_claude", lambda: "claude")
    monkeypatch.delenv("REPORT_MODEL", raising=False)
    monkeypatch.setattr(suggest.settings, "get", lambda name, default=None: default)
    run = Run({"problems": [], "less": [], "skip": []})
    assert suggest.ask_claude("הטקסט", run=run) == {"problems": [], "less": [], "skip": []}
    (c,) = run.calls
    assert c["cmd"] == ["claude", "-p", "--no-chrome", "--no-session-persistence", "--setting-sources", "project",
                        "--strict-mcp-config", "--tools", "", "--output-format", "json", "--max-budget-usd", "1.0",
                        "--json-schema", json.dumps(suggest.SCHEMA, separators=(",", ":")),
                        "--model", "claude-sonnet-5-5"]
    assert c["input"] == "הטקסט" and c["timeout"] == 300 and c["capture_output"] is True and c["text"] is True
    assert c["encoding"] == "utf-8" and c["folder"].startswith("report-suggest-") and c["files"] == []
    assert not Path(c["cwd"]).exists()


def test_another_part_gives_its_own_model_budget_time_and_folder_and_keeps_the_same_lock(monkeypatch):
    monkeypatch.setattr(suggest.claude_code, "find_claude", lambda: "claude")
    run = Run({"items": []})
    schema = {"type": "object", "properties": {"items": {"type": "array"}}, "required": ["items"]}
    assert report.ask_claude("שאלה", run=run, schema=schema, model="claude-haiku-5-5", budget_usd=0.25, timeout_s=90,
                             prefix="understand-") == {"items": []}
    (c,) = run.calls
    cmd = c["cmd"]
    assert cmd[:11] == ["claude", "-p", "--no-chrome", "--no-session-persistence", "--setting-sources", "project",
                        "--strict-mcp-config", "--tools", "", "--output-format", "json"]
    assert cmd[cmd.index("--max-budget-usd") + 1] == "0.25" and cmd[cmd.index("--model") + 1] == "claude-haiku-5-5"
    assert json.loads(cmd[cmd.index("--json-schema") + 1]) == schema
    assert c["timeout"] == 90 and c["folder"].startswith("understand-") and c["files"] == []


def full_model(sm):
    return model.build({"title": "הגשה 1", "course": "Linear Algebra", "max_grade": 100, "computed_at": "2026-11-21T22:37:00",
                        "counts": {"submitted": 100, "graded": 100}, "grade": {"mean": 92.2, "median": 96, "histogram": {
                            "bins": [{"from": 0, "to": 50}, {"from": 50, "to": 100}], "counts": [10, 90]}},
                        "per_question": [{"label": "קבוצות 11א", "points": 3, "mean": 2.7, "graded": 100, "mistakes": []}]},
                       [], summary=sm, details={"title": "הגשה 1 - קבוצות"})


def test_the_opening_part_comes_first_and_the_cover_no_longer_repeats_its_numbers():
    html = render.render(full_model(themed_summary()), katex=False)
    assert html.index('class="sum"') < html.index('class="cover')
    sum_part = html[html.index('class="sum"'):html.index('class="cover')]
    assert "ממוצע 92.2" in sum_part and "חציון 96" in sum_part and "21/11/2026" in sum_part and "התפלגות הציונים" in sum_part
    cover = html[html.index('class="cover'):]
    assert 'class="tiles"' not in cover and 'class="hist"' not in cover[:cover.index("</header>")]
    assert "0001" not in sum_part and "הגשה 0016" not in sum_part


def test_the_main_problems_come_before_the_page_of_charts():
    html = render.render(full_model(themed_summary()), katex=False).split("<body>")[1]
    order = [html.index(x) for x in ("<h1>", "בעיות מרכזיות והמלצות", '<div class="p1 own-page">', "התפלגות הציונים",
                                     "תמונה כללית", 'class="cover')]
    assert order == sorted(order)


def test_without_an_opening_part_the_report_is_as_before():
    html = render.render(full_model(None), katex=False)
    assert 'class="sum"' not in html and 'class="tiles"' in html


def test_a_recommendation_has_its_own_lines_and_no_box_when_empty():
    sm = themed_summary()
    sm["problems"][0]["recommendation"] = "להשוות על הלוח\nכלל: שורה אחרונה היא התשובה"
    html = render.render(full_model(sm), katex=False)
    assert html.count("המלצה לשיעור:") == 1 and "<p>להשוות על הלוח</p><p>כלל: שורה אחרונה היא התשובה</p>" in html


def test_summary_view_has_no_student_sets():
    v = summary.view(themed_summary())
    assert json.dumps(v, ensure_ascii=False) and all("students" not in t and "by" not in t for t in v["themes"])
    assert "summary_view" in report.INTERFACE[""]


def test_a_summary_only_report_has_no_detail_and_is_not_saved_as_the_teams_latest(monkeypatch, tmp_path):
    """אריאל, 3-12-2026: אפשרות להוריד רק את עמוד הפתיחה, בלי הפירוט."""
    m = full_model(themed_summary())
    m["options"] = {**m["options"], "detail": False}
    html = render.render(m, katex=False)
    assert 'class="sum"' in html and 'class="cover' not in html and 'class="toc"' not in html and 'class="question"' not in html
    calls = []
    out = model.DEFAULT_OPTIONS
    assert out["detail"] is True
    from report import pdf
    pdf.build_pdf(m, to_pdf=lambda h, *a: calls.append(h) or b"%PDF")
    assert len(calls) == 1                       # בלי הדפסה שנייה למספרי עמודים בתוכן העניינים: אין תוכן עניינים
    assert not report._is_full({"detail": False})


def test_summary_only_without_a_summary_says_why(monkeypatch, tmp_path):
    monkeypatch.setattr(report, "_inputs", lambda d, st=None: ({"counts": {"graded": 1}}, [], {}))
    monkeypatch.setattr(report, "_summary_model", lambda *a: None)
    with pytest.raises(report.NothingToReport):
        report.generate(tmp_path, {"detail": False})


def test_themes_merged_into_one_line_count_each_student_once_and_can_be_split():
    """אריאל, 3-12-2026: אותה טעות בכמה ניסוחים היא שורה אחת, והמספר הוא איחוד התלמידים."""
    sm = themed_summary()
    a, b = sm["themes"][0], sm["themes"][1]
    shared = a["students"] & b["students"]
    merged = summary.build({"counts": {"approved": 0}}, themed_data(), [], summary.clean({"themes": {b["id"]: {"into": a["id"]}}}))
    head = next(t for t in merged["themes"] if t["id"] == a["id"])
    assert b["id"] not in {t["id"] for t in merged["themes"]}
    assert head["count"] == len(a["students"] | b["students"]) and head["count"] <= a["count"] + b["count"] - len(shared)
    assert [m["id"] for m in head["merged"]] == [b["id"]] and head["n_variants"] == a["n_variants"] + b["n_variants"]
    free = summary.build({"counts": {"approved": 0}}, themed_data(), [], summary.clean({}))   # בלי "into": הם נפרדים שוב
    assert {a["id"], b["id"]} <= {t["id"] for t in free["themes"]}


def test_a_suggestion_with_bullets_merges_the_listed_themes_and_keeps_old_answers_working():
    sm = themed_summary()
    ids = [t["id"] for t in sm["themes"]]
    e = suggest.to_edits({"problems": [{"title": "ב", "recommendation": "", "bullets": [{"name": "שורה", "themes": [ids[0], ids[1], "xxxxxxxx"]}, {"name": "", "themes": [ids[0]]}]}],
                          "less": [], "skip": []}, sm)
    assert e["themes"][ids[0]] == {"place": "p1", "name": "שורה"} and e["themes"][ids[1]] == {"into": ids[0]}
    old = suggest.to_edits({"problems": [{"title": "ב", "themes": [ids[0], ids[1]], "recommendation": ""}], "less": [], "skip": []}, sm)
    assert old["themes"][ids[0]] == {"place": "p1"} and old["themes"][ids[1]] == {"place": "p1"}
    assert all(t["pct"] >= suggest.PROMPT_MIN_PCT for t in sm["themes"] if t["id"] in suggest.prompt(sm))


def test_an_unsure_merge_is_not_saved_but_listed_for_a_person_to_approve():
    sm = themed_summary()
    ids = [t["id"] for t in sm["themes"]]
    maybe: list = []
    e = suggest.to_edits({"problems": [{"title": "ב", "recommendation": "", "bullets": [{"name": "שורה", "themes": [ids[0], ids[1]], "unsure": True}]}],
                          "less": [], "skip": []}, sm, None, maybe)
    assert e["themes"][ids[0]] == {"place": "p1", "name": "שורה"} and ids[1] not in e["themes"]
    assert maybe == [{"head": ids[0], "members": [ids[1]]}]
    sure: list = []
    e2 = suggest.to_edits({"problems": [{"title": "ב", "recommendation": "", "bullets": [{"name": "שורה", "themes": [ids[0], ids[1]], "unsure": False}]}],
                           "less": [], "skip": []}, sm, None, sure)
    assert e2["themes"][ids[1]] == {"into": ids[0]} and sure == []


def test_a_short_opening_keeps_what_follows_it_in_the_theme_name():
    assert summary._name("שגיאת צורה: השמיט את $t$, כתב $n$-יה באורך שגוי") == "שגיאת צורה: השמיט את $t$"
    assert summary._name("שגיאת צורה, כמו פסיק במקום + בין $2$ ל-$(-1+i)t$").startswith("שגיאת צורה: פסיק במקום")
    assert summary._name("כתב את הנקודה בלי סוגרי קבוצה, כמו (0,0)") == "כתב את הנקודה בלי סוגרי קבוצה"


def test_a_big_family_that_claude_left_out_becomes_one_central_problem():
    sm = themed_summary()
    for i, t in enumerate(sm["themes"][:3]):               # שלושה נושאים מאותו סוג, גדולים יחד
        t["variants"] = [{"text": f"טעות חשבון מספר {i}", "students": len(t["students"])}]
        t["pct"] = 5
    sm["graded"] = 20
    ids = [t["id"] for t in sm["themes"][:3]]
    fam = suggest.families(sm)
    assert fam and fam[0]["kind"] == "טעות חשבון" and set(fam[0]["ids"]) == set(ids)
    out = suggest.ensure_families({"themes": {ids[0]: {"place": "less"}}, "problems": {}}, sm)
    heads = [i for i in ids if out["themes"].get(i, {}).get("place", "").startswith("p")]
    assert len(heads) == 1 and all(out["themes"][i].get("into") == heads[0] for i in ids if i != heads[0])
    kept = suggest.ensure_families({"themes": {ids[0]: {"place": "p2"}}, "problems": {}}, sm)   # כבר בבעיה מרכזית: לא נוגעים
    assert kept["themes"] == {ids[0]: {"place": "p2"}}


def test_where_lists_the_top_sections_above_the_threshold_in_section_order():
    from report import summary, summary_render
    theme = {"by": {0: set(range(30)), 1: set(range(8)), 2: set(range(2)), 3: set(range(11)), 4: set(range(20))}}
    labels = ["2א", "2ב", "2ג", "4א", "4ב"]
    out = summary.where(theme, labels, {}, 100)
    assert [w["label"] for w in out] == ["2א", "4א", "4ב"]          # שלושת הגבוהים בסדר הסעיפים; 11% ו-8% נשארים בחוץ בלי קשר לסף
    assert [w["label"] for w in summary.where({"by": {0: {1}}}, labels, {}, 100)] == ["2א"]   # בלי סף: גם סעיף אחד קטן נכתב
    places = {"2א": ("2א", "u1_1"), "4א": ("4א", "u2_1")}
    html = summary_render._where({"where": out}, places)
    assert '<a href="#u1_1">2א</a>' in html and '<a href="#u2_1">4א</a>' in html
    assert ">4ב<" in html and "href" not in html.split("4ב")[0].split("4א")[-1]   # סעיף בלי יחידה בדוח: טקסט בלי קישור


def test_places_written_by_the_grader_are_not_repeated_next_to_the_brackets():
    from report import summary
    assert summary.strip_places("4ב/4ד: אין תשובה לשאלת היחידות כלל") == "אין תשובה לשאלת היחידות כלל"
    assert summary.strip_places('"כן" בלי נימוק (4ב/4ד)') == '"כן" בלי נימוק'
    assert summary.strip_places("טעות בבלוק הימני (לא נדרש ב-2ב)") == "טעות בבלוק הימני (לא נדרש ב-2ב)"   # באמצע משפט נשאר
