"""The "מה קורה כאן" texts of website/new/app.js: every key that a screen asks for is written, and each task's new
panel has its own (NEW_KEYS grows with the tasks of the plan)."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NEW_KEYS = {"ready"}
NEW_KEYS |= {"copying"}
NEW_KEYS |= {"sync", "integrity", "folder"}
NEW_KEYS |= {"courses-edit"}
NEW_KEYS |= {"activity"}
NEW_KEYS |= {"stats"}
NEW_KEYS |= {"reference"}
NEW_KEYS |= {"understand"}
NEW_KEYS |= {"details"}
RUBRIC_KEYS = {"rubricStart", "rubricBuilding", "rubricElsewhere", "rubricDilemmas", "rubricSamples", "rubricApprove", "rubricApproved"}
NEW_KEYS |= RUBRIC_KEYS


def lg_keys(src: str) -> tuple[set[str], set[str]]:
    """(the keys of `const LG = {...}`, the keys used by lgBtn("k") / lgBox("k") / `lg: "k"`)."""
    start = src.index("const LG = {")
    end = src.index("\n  };", start)
    body = src[start + len("const LG = {"):end]
    defined = set(re.findall(r"^    \"?([\w-]+)\"?: \[", body, re.M))
    used = set(re.findall(r"lg(?:Btn|Box)\(\s*[\"']([\w-]+)[\"']", src[end:]))
    used |= set(re.findall(r"\blg:\s*[\"']([\w-]+)[\"']", src))
    return defined, used


def test_every_what_happens_here_key_is_written():
    src = (ROOT / "website" / "new" / "app.js").read_text(encoding="utf-8")
    defined, used = lg_keys(src)
    assert defined and used, "lg_keys found nothing: its patterns no longer match app.js"
    assert used - defined == set()
    assert NEW_KEYS <= defined


def test_lg_keys_reads_the_map_and_its_users():
    src = 'const LG = {\n    a: ["t", ["x"]],\n    b: ["t", ["x"]],\n  };\nlgBtn("a"); lgBox("c", true); panel("x", y, { lg: "b" });'
    assert lg_keys(src) == ({"a", "b"}, {"a", "c", "b"})


def test_the_what_happens_here_of_claude_reading_the_free_text_is_four_lines_at_most():
    """The rule of every "מה קורה כאן": at most 4 lines (Task 6c review)."""
    src = (ROOT / "website" / "new" / "app.js").read_text(encoding="utf-8")
    start = src.index('    understand: ["Claude, מה הבנת?", [')
    entry = src[start:src.index("]],\n", start)]
    lines = re.findall(r'^\s+["`]', entry.split("[", 2)[2], re.M)
    assert 1 <= len(lines) <= 4, entry



def test_the_what_happens_here_of_the_details_is_four_lines_at_most():
    src = (ROOT / "website" / "new" / "app.js").read_text(encoding="utf-8")
    start = src.index('    details: ["')
    entry = src[start:src.index("]],\n", start)]
    lines = re.findall(r'^\s+["`]', entry.split("[", 2)[2], re.M)
    assert 1 <= len(lines) <= 4, entry


def test_the_what_happens_here_of_the_rubric_screen_are_four_lines_at_most():
    """Plan B, Task 4: one for each phase of the rubric screen, 2 to 4 short lines (the rule of every "מה קורה כאן")."""
    src = (ROOT / "website" / "new" / "app.js").read_text(encoding="utf-8")
    for key in sorted(RUBRIC_KEYS):
        start = src.index(f"    {key}: [")
        entry = src[start:src.index("]],\n", start)]
        lines = re.findall(r'^\s+["`]', entry.split("[", 2)[2], re.M)
        assert 2 <= len(lines) <= 4, (key, entry)


def test_every_phase_of_the_rubric_screen_has_a_panel_and_a_text():
    src = (ROOT / "website" / "new" / "app.js").read_text(encoding="utf-8")
    defined, used = lg_keys(src)
    start = src.index("const RUBRIC_PHASES = {")
    table = src[start:src.index("\n  };", start)]
    phases = re.findall(r"^    (\w+): \{ title", table, re.M)
    assert phases == ["start", "importing", "building", "interrupted", "elsewhere", "dilemmas", "samples", "approve", "publishing",
                      "delivered", "approved"]
    assert set(re.findall(r'lg: "(\w+)"', table)) <= defined


def test_the_rubric_page_is_drawn_after_every_action():
    """A finished action turns its busy mark off, and the server's answer may be the same as before (saving the table):
    `rbRead` skips a drawing that shows nothing new, so there it must be told to draw. Otherwise every button stays off."""
    src = (ROOT / "website" / "new" / "app.js").read_text(encoding="utf-8")
    after = re.findall(r"S\.rb\.(?:busy = \"\"|texBusy = false);\s*clearTimeout\(S\.rb\.timer\);\s*await rbRead\(([^)]*)\)", src)
    assert after == ["A, true"] * 2
