"""The user's remarks as permanent regression tests (the loop with the person: every remark is checked every round).

    python regress.py add <skill> --layer rubric --work 0586 --section 14א --points 5 --why "<the remark, in their words>"
    python regress.py add <skill> --layer rules --work 0586 --section 14א --note-has "ראו הערה" --why "..."
    python regress.py add <skill> --layer rules --work 0586 --section 14א --note-not "הפתרון הוא" --why "..."
    python regress.py add <skill> --layer engine --work 0586 --section 14א --has-mark --why "the −1 was not drawn"
    python regress.py add <skill> --layer rules --work 0586 --no-review --why "decided, not sent to a person"
    python regress.py check <skill> <round dir>      every case the round graded: pass or fail, and why
    python regress.py list <skill>                   the cases, grouped by layer

Every case names its layer (references/layers.json): where the fix belongs, so a rubric remark never edits the
skeleton and the other way round. A case checks one thing: a section's points, that its notes (the marks with that
section, and its comment) contain or do not contain a phrase, that it has a mark, or that the work did not go to a
person. Cases live in ~/.grading-skill-drafts/<skill>-regressions.jsonl (numbers, sections and phrases only, never a
name). `check` reads `<round>\\runs\\NNNN\\out\\*.json`, what `mark` wrote.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

DRAFTS = Path.home() / ".grading-skill-drafts"
LAYERS_FILE = Path(__file__).resolve().parents[1] / "references" / "layers.json"
KINDS = ("points", "note_has", "note_not", "has_mark", "no_review")


def layer_ids() -> list[str]:
    return [l["id"] for l in json.loads(LAYERS_FILE.read_text(encoding="utf-8"))["layers"]]


def cases_file(skill: str) -> Path:
    return DRAFTS / f"{skill}-regressions.jsonl"


def cases(skill: str) -> list[dict]:
    f = cases_file(skill)
    out = [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()] if f.is_file() else []
    for c in out:  # cases from before layers and kinds: a section's points, layer unknown
        c.setdefault("kind", "points")
        c.setdefault("layer", "?")
    return out


def add(skill: str, layer: str, work: str, why: str, kind: str, section: str = "", value=None) -> dict:
    if layer not in layer_ids():
        raise ValueError(f"layer must be one of {', '.join(layer_ids())} (references/layers.json)")
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {', '.join(KINDS)}")
    if kind != "no_review" and not section:
        raise ValueError("--section is needed for this kind of case")
    DRAFTS.mkdir(parents=True, exist_ok=True)
    case = {"layer": layer, "kind": kind, "work": work, "section": section, "why": why,
            "added": datetime.now().isoformat(timespec="seconds")}
    if kind == "points":
        case["points"] = float(value)
    elif kind in ("note_has", "note_not"):
        case["text"] = str(value)
    with cases_file(skill).open("a", encoding="utf-8") as f:
        f.write(json.dumps(case, ensure_ascii=False) + "\n")
    return case


def _ends(label: str, section: str) -> bool:
    return " ".join(str(label).split()).endswith(" ".join(section.split()))


def judge(case: dict, got: dict) -> tuple[bool, str]:
    """Does what `mark` wrote for the work pass this case? (pass, what was found)."""
    kind, section = case.get("kind", "points"), case.get("section", "")
    if kind == "no_review":
        review = (got.get("review") or "").strip()
        return not review, review or "לא נשלחה לאדם"
    q = next((q for q in got.get("questions", []) if _ends(q["label"], section)), None)
    if q is None:
        return False, f"אין סעיף {section}"
    if kind == "points":
        return abs(q["points"] - case["points"]) < 0.01, f"{q['points']:g}"
    marks = [m for m in got.get("marks", []) if _ends(m.get("part", ""), section)]
    if kind == "has_mark":
        return bool(marks), f"{len(marks)} סימונים"
    texts = [q.get("comment") or ""] + [m.get("text") or "" for m in marks]
    found = any(case["text"] in t for t in texts)
    return (found if kind == "note_has" else not found), (" | ".join(t for t in texts if t)[:160] or "אין הערות")


def round_dir(rnd: str | Path) -> Path:
    """A round's folder: a path, or a round's name under ~/.skill-bench/<id>/ (`pilot-r5`). A name that is in no
    assignment, or in two, is an error: a wrong name must not read as "0 of 0 passed"."""
    p = Path(rnd)
    if (p / "runs").is_dir():
        return p
    found = sorted(d for d in (Path.home() / ".skill-bench").glob(f"*/{p.name}") if (d / "runs").is_dir())
    if len(found) != 1:
        raise SystemExit(f"אין סבב בשם {rnd}" if not found else f"הסבב {rnd} קיים בכמה מטלות: תן את הנתיב המלא")
    return found[0]


def check(skill: str, rnd: Path) -> list[dict]:
    rnd = round_dir(rnd)
    out = []
    for c in cases(skill):
        marked = sorted((Path(rnd) / "runs" / c["work"] / "out").glob("*.json"))
        if not marked:
            continue
        ok, found = judge(c, json.loads(marked[-1].read_text(encoding="utf-8")))
        out.append({**c, "pass": ok, "got": found})
    return out


def _expected(c: dict) -> str:
    return {"points": f"ניקוד {c.get('points', 0):g}", "note_has": f"הערה עם \"{c.get('text')}\"",
            "note_not": f"בלי \"{c.get('text')}\"", "has_mark": "יש סימון", "no_review": "לא לאדם"}[c["kind"]]


def main(argv: list[str]) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="regress.py")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("skill")
    a.add_argument("--layer", required=True, choices=layer_ids())
    a.add_argument("--work", required=True)
    a.add_argument("--section", default="")
    a.add_argument("--why", required=True)
    what = a.add_mutually_exclusive_group(required=True)
    what.add_argument("--points", type=float)
    what.add_argument("--note-has")
    what.add_argument("--note-not")
    what.add_argument("--has-mark", action="store_true")
    what.add_argument("--no-review", action="store_true")
    c = sub.add_parser("check")
    c.add_argument("skill")
    c.add_argument("round", type=Path)
    ls = sub.add_parser("list")
    ls.add_argument("skill")
    x = p.parse_args(argv)
    if x.cmd == "add":
        kind, value = next((k, v) for k, v in (("points", x.points), ("note_has", x.note_has), ("note_not", x.note_not),
                                                ("has_mark", x.has_mark or None), ("no_review", x.no_review or None))
                           if v is not None)
        print(json.dumps(add(x.skill, x.layer, x.work, x.why, kind, x.section, value), ensure_ascii=False))
        return 0
    if x.cmd == "list":
        for layer in [*layer_ids(), "?"]:
            mine = [c for c in cases(x.skill) if c["layer"] == layer]
            if mine:
                print(f"{layer}: {len(mine)}")
                for c in mine:
                    print(f"  {c['work']} {c['section']}: {_expected(c)}  ({c['why']})")
        return 0
    res = check(x.skill, x.round)
    if not res:
        print(f"אף מקרה של {x.skill} לא נמצא בעבודות של הסבב הזה ({len(cases(x.skill))} מקרים רשומים)")
        return 1
    for r in res:
        print(f"{'עבר' if r['pass'] else 'נכשל'} [{r['layer']}]: {r['work']} {r['section']} צפוי {_expected(r)}, "
              f"התקבל {r['got']}  ({r['why']})")
    print(f"{sum(r['pass'] for r in res)} מתוך {len(res)} מקרים עברו")
    return 0 if all(r["pass"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
