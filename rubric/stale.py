"""Works graded with an older material (item 21, Plan B Task 14): reads only, never grades.

Every grading run writes `rubric_fp` (grade.context_fingerprint) into each work's notes. `stale_works` compares the notes of the
unapproved graded works with the fingerprint of the material that grades the assignment now, and says which are older, which have
no fingerprint (graded before this was written: "unknown", shown apart), which are mine or free (the ones the "regrade on the new
rubric" button may send) and how many others' works wait with each holder. A regrade is never started from here (ruling 7).

Cost of one call: one pass over the grade rows, the load of the grading context once (the pedagogy files, the key) and one small
JSON file read per unapproved graded work: about 1,000 reads of 5-30 KB for 1,000 works (a second or two on a synced folder,
slower while OneDrive downloads placeholders). Nothing is written.
"""
from __future__ import annotations

from pathlib import Path

from grading import grade
from moodle import claims


def stale_works(a_dir: Path) -> dict:
    """{"fingerprint", "older": [number], "unknown": [number], "approved": int, "mine": [number], "free": [number],
    "others": {holder: count}}. `older` and `unknown` are unapproved graded works whose note has another fingerprint or none (a notes
    file that is missing or broken counts as none); `mine` and `free` are the works of both lists that I hold or nobody holds,
    and `others` counts the rest by holder's name. Numbers and team names only, never a student."""
    a_dir = Path(a_dir)
    now = grade.context_fingerprint(a_dir)
    rows = grade.read_grades(a_dir)
    held = {grade.number_key(n): h["who"] for n, h in claims.read_all(a_dir).items()}
    me = claims.me()
    out = {"fingerprint": now, "older": [], "unknown": [], "approved": 0, "mine": [], "free": [], "others": {}}
    for n in sorted(rows):
        if grade.is_approved(rows[n]):
            out["approved"] += 1
            continue
        fp = grade.read_notes(a_dir, n).get("rubric_fp")
        if fp == now:
            continue
        out["unknown" if not isinstance(fp, str) or not fp else "older"].append(n)
        who = held.get(n)
        if who is None:
            out["free"].append(n)
        elif who == me:
            out["mine"].append(n)
        else:
            out["others"][who] = out["others"].get(who, 0) + 1
    out["older"].sort()
    out["unknown"].sort()
    return out
