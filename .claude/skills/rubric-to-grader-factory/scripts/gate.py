"""The gate: what a rule can check in a round's graded works is checked here, with no Claude and at no cost, before a
judge is spent on it and long before a person sees a work.

    python scripts/gate.py <moodle id> --round <R> --skill <name> [--numbers 0001 0002]

Reads `~/.skill-bench/<id>/<R>/runs/NNNN/out/* - graded.json` (what the skill's `mark` wrote) and the skill's own
rubric (`~/.claude/skills/<name>/assignment`), and reports per work, by number only:

  3  points lost in a part with no mark that says where (the marks' deduct do not add up to what was lost)
  3  a row the rubric deducts only the first time, deducted twice, or not in the first part by the order of questions
  2  a mark that deducts with no row of the rubric (a rubric whose rows carry ids)
  2  a mistake recorded in free words where the rubric's rows carry ids (the same mistake then gets many names)
  2  a mark with no anchor (a skill built with `anchors`): the zoom pass chose its place by what was nearest
  2  a pointer note ("ראו הערה בסעיף X") in a skill built with whole notes
  2  a note that found no place on its page and went to the grade page
  1  a note that does not open with its label ("שגוי:", "חסר:", "הערה:", "נכון:")

and, from `safety.py` (stage A, 2026-12-07, no API): the student's file against the marked PDF (ink lost, a grade of 0
or sections "not found" on a file with writing: the work is BLOCKED), what in the file can break the pipeline
(ink only in annotations, inline /Annots, /Rotate, CropBox, one long page), a box on blank paper, math the student
would see raw, a person asked for a doubt of 3 points or less (or not asked above 3), and identical files or pages
between works of the round.

Writes `<round>/gate.json` and prints one line per work and the totals. Exit code 3 when a work is blocked (grade it
again from a flattened copy: the command is printed), 1 when a finding of severity 2 or more is left: fix and grade again only the works it names. Every fault a person finds in a shown work that a rule
could have caught becomes a rule here.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))

from grading import grade  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import safety  # noqa: E402

LABELS = ("שגוי:", "חסר:", "הערה:", "נכון:", "צריך")
FIRST_TIME = re.compile(r"(?:[−\-]\s*1|מינוס 1)\s+בפעם הראשונה|מונה לכל המטלה")


def counters(rubric_text: str, ids: dict[str, str]) -> dict[str, str]:
    """The rows the rubric deducts only the first time in the assignment, each with the counter it belongs to: a rule
    whose own line says so ("**[H.11] ...: −1 בפעם הראשונה במטלה") is its own counter, and a table row whose deduction
    is such a rule ("| 9א.5א | ... | H.11 | ...") counts with it, so 9א.5א and 10.1א share the one deduction of H.11.
    A rule that only mentions another's counter as an exception ("חריג: G.6 ו-H.11 (מינוס 1 בפעם הראשונה ...)") is
    not one."""
    out: dict[str, str] = {}
    kinds: set[str] = set()  # a rule that counts each of several kinds apart ("לכל אחד מהסוגים"): its rows do not share
    for line in rubric_text.splitlines():
        s = line.strip()
        head = grade._ID_RULE.search(s)
        hit = FIRST_TIME.search(s)
        if head and head.group(1) in ids and hit and "חריג" not in s[:hit.start()]:
            out[head.group(1)] = head.group(1)
            if "לכל אחד מ" in s or "הערה בלבד." in s[:hit.start()] or s.count("הערה בלבד") > 1:
                kinds.add(head.group(1))  # several kinds under one id, some of them a note only: not one counter
    for line in rubric_text.splitlines():
        cells = [c.replace("`", "").replace("*", "").strip() for c in line.strip().strip("|").split("|")]
        if not line.strip().startswith("|") or len(cells) < 3 or cells[0] not in ids:
            continue
        rule = re.match(rf"({grade._ID})(?=$|[\s:,])", cells[2])
        if rule and rule.group(1) in out:
            out[cells[0]] = cells[0] if rule.group(1) in kinds else out[rule.group(1)]
    # a rule of several kinds cannot be checked by its id alone (LA1 G.6: a point without brackets is a note only, a
    # missing t∈ℝ deducts the first time; both are marked "G.6"): the judge of brief-marks.md checks it by eye
    return {row: counter for row, counter in out.items() if row not in kinds}


def check(work: dict, ctx, ids: dict[str, str], counter_rows: dict[str, str]) -> list[dict]:
    found: list[dict] = []

    def add(severity: int, kind: str, section: str, what: str) -> None:
        found.append({"severity": severity, "kind": kind, "section": section, "what": what})

    if work.get("not_graded"):
        return found
    labels = [q["label"] for q in work["questions"]]
    order = {" ".join(l.split()): i for i, l in enumerate(labels)}
    marks = work.get("marks") or []
    not_submitted = set(work.get("not_submitted") or [])
    by_part: dict[str, list[dict]] = {}
    for m in marks:
        by_part.setdefault(" ".join(str(m.get("part") or "").split()), []).append(m)
    opts = ctx.options
    for q in work["questions"]:
        label = " ".join(q["label"].split())
        lost = float(q["of"]) - float(q["points"])
        mine = by_part.get(label, [])
        marked = sum(float(m.get("deduct") or 0) for m in mine)
        if q["label"] not in not_submitted and abs(lost - marked) > 0.01:
            add(3, "points_without_mark", q["label"], f"ירדו {lost:g}, הסימונים מסבירים {marked:g}")
        if ids:
            for tag in q.get("mistakes") or []:
                if tag == grade.NO_ROW:  # counted, not a fault of the grader: a row the rubric may need
                    add(1, "no_row_in_rubric", q["label"], "; ".join(str(m.get("text") or "")[:50] for m in mine if not m.get("row")))
                elif not re.match(rf"^(?:{grade._ID})(?::|$)", tag) or tag.split(":")[0] not in ids:
                    add(2, "free_wording", q["label"], tag[:80])
    for m in marks:
        text = " ".join(str(m.get("text") or "").split())
        part = str(m.get("part") or "")
        if ids and opts["row_ids"] and float(m.get("deduct") or 0) > 0 and not m.get("row"):
            add(2, "deduction_without_row", part, text[:80])
        if opts["anchors"] and not m.get("anchor"):
            add(2, "no_anchor", part, text[:80])
        if opts["repeat_notes"] == "full" and text.startswith("ראו הערה"):
            add(2, "pointer_note", part, text[:80])
        if text and not text.startswith(LABELS):
            add(1, "no_label", part, text[:80])
    for row in sorted(set(counter_rows.values())):
        hits = sorted((m for m in marks if counter_rows.get(m.get("row") or "") == row),
                      key=lambda m: (order.get(" ".join(str(m.get("part") or "").split()), 999), m.get("page", 0), m.get("y0", 0)))
        paid = [m for m in hits if float(m.get("deduct") or 0) > 0]
        if len(paid) > 1:
            add(3, "counter_twice", row, "ירד ב-" + ", ".join(grade.part_name(m.get("part") or "") for m in paid))
        elif paid and paid[0] is not hits[0]:
            add(3, "counter_not_first", row, f"ירד ב-{grade.part_name(paid[0].get('part') or '')}, "
                                             f"הופיע קודם ב-{grade.part_name(hits[0].get('part') or '')}")
    for note in work.get("notes_moved_to_summary") or []:
        add(2, "note_off_the_page", "", str(note)[:80])
    return found


WRITTEN = 100  # dark pixels on a page shown 320 px on its longer side: handwriting (a ruled grid alone gives 0;
#                measured on LA3: tablet pages 350-2,000, a pale phone photo 100-220)


def written_pages(folder: Path) -> int:
    """How many pages of the student's own PDFs carry writing, as the files were handed in. A work graded "nothing
    found in any part" whose file is not empty is a fault of the pipeline until shown otherwise (LA3 0595,
    2026-12-01: handwriting stored as ink annotations reached the grader as blank squared paper and got 0).
    The gate itself now asks safety.work_findings; this stays for whoever counts written pages."""
    import pymupdf
    n = 0
    for f in sorted(Path(folder).glob("*.pdf")) if Path(folder).is_dir() else []:
        try:
            with pymupdf.open(f) as doc:
                n += sum(1 for page in doc if grade._ink(page) >= WRITTEN)
        except Exception:  # noqa: BLE001 - a file that cannot be opened is another check's business
            continue
    return n


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="gate.py")
    p.add_argument("id")
    p.add_argument("--round", required=True)
    p.add_argument("--skill", required=True)
    p.add_argument("--numbers", nargs="*")
    p.add_argument("--skills-dir", type=Path, default=Path.home() / ".claude" / "skills")
    p.add_argument("--bench", type=Path, default=Path.home() / ".skill-bench")
    a = p.parse_args(argv)
    ctx = grade.load_context(a.skills_dir / a.skill / "assignment")
    ids = grade.rubric_ids(ctx.rubric_text)
    counter_rows = counters(ctx.rubric_text, ids)
    rnd = a.bench / a.id / a.round
    report: dict = {"skill": a.skill, "rows_with_id": len(ids), "counter_rows": counter_rows, "works": {}}
    worst = 0
    prints: dict[str, dict] = {}
    for run in sorted((rnd / "runs").iterdir()):
        if a.numbers and run.name not in a.numbers:
            continue
        files = sorted((run / "out").glob("*graded*.json")) if (run / "out").is_dir() else []
        if not files:
            report["works"][run.name] = {"error": "no graded work"}
            print(f"{run.name}: לא נבדקה (אין קובץ תוצאה)")
            worst = max(worst, 3)
            continue
        work = json.loads(files[-1].read_text(encoding="utf-8"))
        found = check(work, ctx, ids, counter_rows)
        # the student's own files: `original\` when the round graded a flattened copy (bench.py run --flatten)
        source = run / "original" if (run / "original").is_dir() else run / "in"
        pdfs = sorted((run / "out").glob("*graded*.pdf"))
        found += safety.work_findings(source, pdfs[-1] if pdfs else None, work)
        prints[run.name] = safety.fingerprints(source)
        marks = work.get("marks") or []
        report["works"][run.name] = {"grade": work.get("grade"), "review": bool(work.get("review")), "marks": len(marks),
                                     "notes_without_deduction": sum(1 for m in marks if not float(m.get("deduct") or 0)),
                                     "findings": found}
        worst = max([worst, *[f["severity"] for f in found]])
        kinds: dict[str, int] = {}
        for f in found:
            kinds[f["kind"]] = kinds.get(f["kind"], 0) + 1
        print(f"{run.name}: ציון {work.get('grade')}, {len(marks)} סימונים, "
              + ("נקי" if not found else ", ".join(f"{k} ×{n}" for k, n in sorted(kinds.items()))))
    for number, dups in safety.duplicate_findings(prints).items():
        if dups:
            report["works"][number]["findings"] += dups
            worst = max([worst, *[f["severity"] for f in dups]])
            print(f"{number}: " + "; ".join(f["what"] for f in dups))
    report["blocked"] = sorted(n for n, w in report["works"].items() if safety.blocked(w.get("findings", [])))
    report["doubt_limit"] = safety.DOUBT_LIMIT
    graded = {n: json.loads(sorted((rnd / "runs" / n / "out").glob("*graded*.json"))[-1].read_text(encoding="utf-8"))
              for n, w in report["works"].items() if "error" not in w}
    report["review_rate"] = rr = safety.review_rate(graded)
    print(f"לבדיקה ידנית: {rr['sent']} מתוך {rr['works']} ({rr['rate']:.0%}; היעד עד {rr['target']:.0%})"
          + (f"; סיבות: {rr['by_reason']}" if rr["sent"] else "")
          + (f"; סעיפי הספק: {rr['doubt_sections']}" if rr["doubt_sections"] else ""))
    if rr["over"]:
        worst = max(worst, 2)
    (rnd / "gate.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    total = [f for w in report["works"].values() for f in w.get("findings", [])]
    print(f"סך הכול: {len(total)} ממצאים ב-{len(report['works'])} עבודות; חמורים (3): "
          f"{sum(1 for f in total if f['severity'] == 3)}, בינוניים (2): {sum(1 for f in total if f['severity'] == 2)}")
    if report["blocked"]:
        nums = " ".join(report["blocked"])
        print(f"חסומות (לא מציגים לאף אחד): {nums}. בדיקה חוזרת מעותק שטוח:\n"
              f"  python scripts/bench.py run {a.id} --skill {a.skill} --round {a.round}-flat --numbers {nums} --flatten")
        return 3
    return 1 if worst >= 2 else 0


if __name__ == "__main__":
    sys.exit(main())
