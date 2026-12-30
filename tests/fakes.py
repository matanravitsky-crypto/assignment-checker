"""A fake Moodle upload driver for the tests. The system itself only ever uploads to the real Moodle."""
from __future__ import annotations

import time
from pathlib import Path

from moodle.send import UploadResult


class FakeDriver:
    """A driver that never touches Moodle: gives `results` one by one, then says every ZIP went through.

    Tests only. `delay` seconds per ZIP.
    """

    def __init__(self, results: list[UploadResult] | None = None, delay: float = 0.0):
        self.results = list(results or [])
        self.delay = delay
        self.calls: list[str] = []  # names of the ZIPs it was given

    def upload_zip(self, info: dict, zip_path: Path, expected: int, dry_run: bool,
                   sha256: str | None = None) -> UploadResult:
        self.calls.append(zip_path.name)
        if self.delay:
            time.sleep(self.delay)
        if self.results:
            return self.results.pop(0)
        if dry_run:
            return UploadResult("dry_run_ok", rows=expected)
        return UploadResult("imported", rows=expected, imported=expected)


class FakeGradesDriver(FakeDriver):
    """FakeDriver that also "has" Moodle's grading worksheet: `download_worksheet` writes `sheet` (rows of a CSV) into
    `downloads` as Chrome would, and `upload_grades` answers with `grades_result`, or by default a preview that
    matches and an import. `uploaded` keeps the CSV rows it was given."""

    def __init__(self, downloads: Path, sheet: list[list[str]], *, download_status: str = "started",
                 grades_result=None, **kwargs):
        super().__init__(**kwargs)
        self.downloads, self.sheet, self.download_status = downloads, sheet, download_status
        self.grades_result = grades_result
        self.uploaded: list[tuple[list[list[str]], int, bool]] = []

    def download_worksheet(self, info: dict) -> dict:
        if self.download_status == "started":
            import csv
            with open(self.downloads / f"Grading worksheet-{info['id']}.csv", "w", encoding="utf-8-sig", newline="") as f:
                csv.writer(f).writerows(self.sheet)
        return {"status": self.download_status, "message": ""}

    def upload_grades(self, info: dict, csv_path: Path, expected: int, dry_run: bool, sha256: str | None = None):
        import csv
        from moodle.send_grades import GradesResult
        with open(csv_path, encoding="utf-8-sig", newline="") as f:
            self.uploaded.append((list(csv.reader(f)), expected, dry_run))
        if self.grades_result is not None:
            return self.grades_result
        if dry_run:
            return GradesResult("dry_run_ok", preview=expected, skipped=0)
        return GradesResult("imported", preview=expected, skipped=0, updated=expected)


# ---------- a fake Claude for the rubric builder's roles (grading.claude_jobs.run_role) ----------
def _labels_of(prompt: str) -> dict[str, float]:
    """The chair's own prompt says the question labels and their points ("never change them: <label>: <points>, ...")."""
    import re
    line = re.search(r"never change them: (.+)", prompt)
    out: dict[str, float] = {}
    for item in (line.group(1).split(", ") if line else []):
        label, _, points = item.rpartition(": ")
        try:
            out[label] = float(points)
        except ValueError:
            pass
    return out


def _made_up_rubric(points: dict[str, float]) -> dict:
    """A valid rubric.json for the labels: a question per label, one section, steps that add up to its points, two error rows
    (strict = regular + 1, capped at the section's points)."""
    def whole(x: float):
        return int(x) if float(x).is_integer() else x

    def question(label: str, p: float) -> dict:
        p = whole(p)
        steps = [{"desc": "מוצא את התשובה", "points": p}] if p <= 5 else [
            {"desc": "מוצא את התשובה", "points": p - 5}, {"desc": "כותב אותה בסימון נכון", "points": 5}]
        first = 1 if p >= 2 else p
        errors = [{"desc": "מחסיר איבר", "type": "חישוב", "regular": str(first), "strict": str(min(first + 1, p))},
                  {"desc": "כותב איחוד במקום חיתוך", "type": "הבנה", "regular": str(min(2, p)), "strict": str(min(3, p))}]
        return {"n": label, "points": p, "sections": [{"letter": "א", "points": p, "title": "חיתוך קבוצות",
                "answer": "$A \\cap B$", "steps": steps, "errors": errors}]}
    return {"course": "אלגברה לינארית", "max_grade": whole(sum(points.values())),
            "questions": [question(label, p) for label, p in points.items()]}


def fake_role(prompt: str, inputs: list, schema: dict, **kwargs) -> dict:
    """A `claude_jobs.run_role` that never runs Claude Code and answers by the schema it is given: the chair (a schema with
    `rubric`) gets a valid rubric for the labels its own prompt names, the new grader (`guesses`) two guesses on the first work
    it was given, any other role a short report (`text`). Tests only; it imports nothing above `moodle`."""
    props = set((schema or {}).get("properties") or {})
    if "markdown" in props and "points" in props:          # an imported rubric (schemas.IMPORT): a text source is given back as it is
        import re
        text = next((Path(p).read_text(encoding="utf-8") for p in inputs if Path(p).name == "source.txt"), None)
        if text is None:                                   # pages: three made-up questions of Assignment 1 and one doubtful word
            text = ("# מחוון מיובא\n\n| שאלה | נק' |\n|---|---|\n| וקטורים 3 | 30 |\n| וקטורים 5 | 30 |\n| וקטורים 8 | 40 |\n\n"
                    "## וקטורים 3\n\n| 3.1 | מכפלה סקלרית שגויה | −5 |\n| 3.2 | חסר נימוק | −2 |\n\n## וקטורים 8\n\n| 8.1 | [?] בהיטל | −5 |\n")
        rows = []
        for line in text.splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if line.lstrip().startswith("|") and len(cells) >= 2 and re.fullmatch(r"\d+(\.\d+)?", cells[1]):
                rows.append((cells[0], float(cells[1])))
        points = [{"label": label, "points": int(p) if p.is_integer() else p} for label, p in rows]
        return {"markdown": text, "points": points, "unsure": ["[?] בהיטל: לא ברור אם 5 או 6"] if "[?]" in text else [],
                "total": sum(p["points"] for p in points)}
    if "voices" in props:                                  # a remark round (schemas.ROUND) or a calibration (schemas.CALIBRATION): one patch on the first section it was given
        import json
        part = next((Path(p) for p in inputs if Path(p).name in ("rubric-part.json", "rubric.json")), None)     # a round's part, or a calibration's whole rubric
        q = json.loads(part.read_text(encoding="utf-8"))["questions"][0] if part else {}
        letter = ((q.get("sections") or [{}])[0]).get("letter", "א")
        return {"voices": "פותר: מסכים. סטודנט: ברור. מרצה: בסדר. מתרגל: להוסיף שורה. בודק: נתמך בדוח.",
                "patches": [{"q": q.get("n", ""), "letter": letter, "action": "add", "desc": "שורה חדשה מהוועדה", "type": "סימון",
                             "regular": "2", "strict": "3"},
                            {"q": q.get("n", ""), "letter": letter, "action": "note", "note": "הערה חדשה מהוועדה"}],
                "questions": ["האם להעלות את הניקוד של הסעיף? (הניקוד משתנה רק בעורך הטבלה)"]}
    if props == {"questions"}:                             # "עוד 10 שאלות" (schemas.QUESTIONS): two, then nothing is left to ask
        import json
        asked = next((json.loads(Path(p).read_text(encoding="utf-8")) for p in inputs if Path(p).name == "asked.json"), [])
        table = next((json.loads(Path(p).read_text(encoding="utf-8")) for p in inputs if Path(p).name == "rubric.json"), None)
        q = table["questions"][0]["n"] if table else ""
        new = [{"q": q, "letter": "א", "text": "פתרון נכון בדרך שלא נלמדה: לקבל?",
                "options": ["פתרון נכון בדרך שלא נלמדה: מתקבל במלואו", "פתרון נכון בדרך שלא נלמדה: מורידים 2"]},
               {"q": "", "letter": "", "text": "תשובה סופית בלי יחידות: מורידים?",
                "options": ["תשובה סופית בלי יחידות: הערה בלבד", "תשובה סופית בלי יחידות: מורידים 1"]}]
        return {"questions": [x for x in new if x["text"] not in {a["question"] for a in asked}]}
    if "rubric" in props:
        return {"rubric": _made_up_rubric(_labels_of(prompt)), "findings": "# ממצאים\n- חיתוך בלי נימוק, 3 מתוך 5\n",
                "methods": "# דרכי פתרון\n- לפי ההגדרה\n", "questions": []}
    if "guesses" in props:
        import json
        names = [Path(p).name for p in inputs]
        first = next((n.split("_")[0] for n in names if n.endswith(".jpg")), "0001")
        rubric = next((Path(p) for p in inputs if Path(p).name == "rubric.json"), None)
        q = json.loads(rubric.read_text(encoding="utf-8"))["questions"][0]["n"] if rubric else ""
        return {"guesses": [{"number": first, "q": q, "letter": "א", "text": "תשובה נכונה בלי נימוק: לא ברור כמה מורידים"},
                            {"number": first, "q": q, "letter": "א", "text": "סימון של חיתוך במקום איחוד: טעות סימון או הבנה?"}],
                "fixes": [{"q": "", "letter": "", "text": "להוסיף שורת טעות: חיתוך ריק בלי נימוק (נימוק חסר, 2/3)",
                           "options": ["חיתוך ריק בלי נימוק: מורידים 2 (נימוק חסר)", "חיתוך ריק בלי נימוק: הערה בלבד"]}]}
    return {"text": "# דוח\n- טעות נפוצה בסעיף א (0002)\n"}


# ---------- a fake grading Claude (the `ask` of grading/grade.py) ----------
class FakeGrader:
    """An `ask` of grading/grade.py that never runs Claude: answers in the grading schema for `labels` (each worth `points`), like
    tests/new_ui/fake_folder.fake_answer: the work's own page images pick its points, so the same work gets the same answer
    every time, a question that lost points has a comment and a mark. `requests` keeps every request it was given; `say` is
    a made-up name it writes into the first comment and the feedback (a work whose own page shows the student's name).
    Tests only; it imports nothing above `moodle`."""
    LOST = (0, 0, 2, 5)
    COMMENTS = ("חסר נימוק", "טעות חישוב בשורה השנייה", "ההכלה בכיוון אחד בלבד")

    def __init__(self, labels, points: float = 50, say: str = ""):
        import threading
        self.labels, self.points, self.say = list(labels), points, say
        self.requests: list[dict] = []
        self.lock = threading.Lock()

    def system(self, i: int = -1) -> str:
        """The system text of request `i` as one string (the shared text of the assignment, where the rubric is)."""
        return "\n".join(b.get("text", "") for b in self.requests[i].get("system") or [] if isinstance(b, dict))

    def __call__(self, req: dict) -> str:
        import json
        import random
        import zlib
        with self.lock:
            self.requests.append(req)
        blocks = (req.get("messages") or [{}])[0].get("content") or []
        images = "".join(b["source"]["data"] for b in blocks if isinstance(b, dict) and b.get("type") == "image")
        rnd = random.Random(zlib.crc32(images.encode("ascii")))
        questions, marks = [], []
        for i, label in enumerate(self.labels):
            lost = rnd.choice(self.LOST)
            comment = rnd.choice(self.COMMENTS) if lost else "נכון"
            if i == 0 and self.say:
                comment = f"{comment} ({self.say} כתב את התשובה)"
            y0 = 100 + 400 * (i % 2)
            questions.append({"label": label, "points": self.points - lost, "comment": comment, "submitted": True,
                              "page": 1, "x0": 80, "y0": y0, "x1": 920, "y1": y0 + 200})
            if lost:
                marks.append({"page": 1, "x0": 100, "y0": y0 + 50, "x1": 900, "y1": y0 + 110, "text": comment, "part": label,
                              "deduct": lost})
        feedback = f"עבודה טובה{', ' + self.say if self.say else ''}. שימו לב לנימוקים."
        return json.dumps({"questions": questions, "feedback": feedback, "annotations": marks, "needs_review": False,
                           "review_reason": "", "review_kind": ""}, ensure_ascii=False)
