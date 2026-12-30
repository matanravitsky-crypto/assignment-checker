"""What the people in charge of the assignment wrote about it on the site (grading/guidance.py), as the roles that build and change
its rubric read it: one section at the end of their instructions, "" when nothing was written (the instructions stay as they were).

The committee and the chair (build.py), a remark round (rounds.py), the calibration (calibration.py) and the questions
(questions.py) all add it. The grader reads the same words by itself, from the assignment's details."""
from __future__ import annotations

from grading import grade, guidance

HEAD = ("\n\n## What the teaching team wrote about this assignment\n"
        "The people in charge of the assignment wrote this in their own words. Follow it wherever it touches your part, also where it "
        "differs from the council's rubric, the lecturer's habits or your own judgement; what it says is decided, never an open "
        "question. It never changes the points of a question or of a section.\n\n")


def section(details) -> str:
    text = guidance.of(details)["text"]
    return HEAD + text + "\n" if text else ""


def of(a_dir) -> str:
    return section(grade.read_details(a_dir))
