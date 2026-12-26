"""What the tests of the rubric screen share: made-up rubrics, and the calls to the test server."""
from __future__ import annotations

import json
import threading
from urllib.parse import quote

import pymupdf

from dashboard import new_jobs
from moodle import paths
from tests.dashboard.helpers import COURSE, HDR, HW, call


def _pdf(path, pages: int = 1) -> None:
    doc = pymupdf.open()
    for i in range(pages):
        doc.new_page().insert_text((72, 72), f"page {i}")
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(path))
    doc.close()


def _md_for(points: dict) -> str:
    """A Rubric.md as the rubric builder renders it: `rubric.json` in its first lines, then the points table."""
    rows = "\n".join(f"| {label} | {p} | א {p} |" for label, p in points.items())
    return ("# מחוון\n\n> הקובץ הזה נוצר מ-`rubric.json` על ידי הסקיל rubric-builder.\n\n## חלוקת הנקודות\n\n"
            f"| שאלה | נק' | סעיפים |\n|---|---|---|\n{rows}\n")


def state(server, course=COURSE, assignment=HW):
    return call(server, "GET", f"/api/new/rubric?course={quote(course)}&assignment={quote(assignment)}", headers=HDR)


def notes(a):
    return a / "Pedagogy" / paths.RUBRIC_NOTES if (a / "Pedagogy").is_dir() else a / "פדגוגי" / paths.RUBRIC_NOTES


LABELS5 = ["דף קבוצות 11", "דף קבוצות 12", "דף מספרים מרוכבים 6", "דף מספרים מרוכבים 7", "דף מספרים מרוכבים 8"]


def rubric_of(points=(20, 20, 20, 20, 20)) -> dict:
    """A made-up rubric.json for the test assignment's five labels (one section each, two steps)."""
    return {"course": "x", "max_grade": 100, "questions": [{"n": label, "points": p, "sections": [
        {"letter": "א", "points": p, "title": "t", "answer": "a",
         "steps": [{"desc": "שלב ראשון", "points": p - 5}, {"desc": "שלב שני", "points": 5}],
         "errors": [{"desc": "טעות", "type": "חישוב", "regular": "2", "strict": "3"}]}]} for label, p in zip(LABELS5, points)]}


class Render:
    """pdf.render without TeX: Rubric.md from the skill's render_md.py and a one-page Rubric.pdf; `fail` makes it raise."""
    fail = None

    def __call__(self, r, out):
        from rubric import skill
        if self.fail is not None:
            raise self.fail
        out.mkdir(parents=True, exist_ok=True)
        (out / "Rubric.md").write_text(skill.load("render_md").render(r), encoding="utf-8")
        _pdf(out / "Rubric.pdf")
        return out / "Rubric.md", out / "Rubric.pdf"


def set_points(a_dir, points=20):
    info = json.loads((a_dir / paths.INFO).read_text(encoding="utf-8"))
    info["rubric"] = {"questions": [{"label": l, "points": points} for l in LABELS5]}
    (a_dir / paths.INFO).write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")


def table_url(course=COURSE, assignment=HW):
    return f"/api/new/rubric/table?course={quote(course)}&assignment={quote(assignment)}"


def act(server, what, **body):
    return call(server, "POST", f"/api/new/rubric/{what}", {"course": COURSE, "assignment": HW, **body}, headers=HDR)


def finished(server, kind="approve"):
    """The job's final view. It waits on the registry, not on HTTP polls: a build or an approval replaces Assignment details.json
    (the first publish writes the standard options through a temp file), and on Windows a request that has the file open at that
    instant makes the replace fail. One request after the job has ended."""
    for _ in range(1500):
        jobs = [j for j in list(new_jobs._jobs.values()) if j.kind == kind]
        if jobs and not any(j.running for j in jobs):
            job = state(server)[1]["job"]
            if job and job["kind"] == kind and not job["running"]:
                return job
        threading.Event().wait(0.02)
    raise AssertionError(state(server)[1]["job"])


def dilemmas_of(server):
    return call(server, "GET", f"/api/new/rubric/dilemmas?course={quote(COURSE)}&assignment={quote(HW)}", headers=HDR)


def remark_it(server, **body):
    return act(server, "remark", **{"text": "ההורדה על סימון גבוהה מדי", "q": LABELS5[0], "letter": "א", **body})


def round_it(server, ids, **body):
    return act(server, "round", **{"ids": ids, "confirm": True, **body})


def _import_md(extra: str = "", points=(20, 20, 20, 20, 20), tails=None) -> str:
    """A rubric as a lecturer writes it: the points table (labels without the sheet word "דף"), then one error row."""
    tails = tails or [l.removeprefix("דף ") for l in LABELS5]
    rows = "\n".join(f"| {t} | {p} |" for t, p in zip(tails, points))
    return f"# מחוון מיובא\n\n| שאלה | נק' |\n|---|---|\n{rows}\n{extra}\n"


def import_it(server, text=None, name="rubric.md", **body):
    import base64
    data = base64.b64encode((_import_md() if text is None else text).encode("utf-8")).decode()
    return act(server, "import", **{"name": name, "data": data, "confirm": True, **body})


def approve_it(server, **body):
    st, got = act(server, "approve", **body)
    assert st == 202, got
    return finished(server)
