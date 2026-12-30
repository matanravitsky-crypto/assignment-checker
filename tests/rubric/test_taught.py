"""Explaining to the system why its note is not good (rubric/taught.py): one file per writer, and a proposal for the course."""
import json

import pytest

from moodle import course_settings, paths
from rubric import learned, taught
from rubric.remarks import Rejected
from tests.rubric.conftest import LABELS
from tests.rubric.test_learned import _key

ME, OTHER = "דנה", "אורי"
WHY = "לא מורידים על זה: הסטודנט הסביר את המעבר במילים"


def test_an_explanation_is_a_proposal_at_once(assignment, course_dir):
    got = taught.add(assignment, ME, WHY, note="חסר נימוק", number="0001", q=LABELS[0])
    (p,) = learned.proposals(course_dir)
    assert p == {"id": f"note:{got['id']}", "kind": "note", "from": "Assignment 0", "label": LABELS[0], "by": ME,
                 "note": "חסר נימוק", "why": WHY, "text": WHY}
    assert "0001" not in json.dumps(taught.read(course_dir))                 # the number is never kept


def test_the_general_wording_replaces_only_the_text(assignment, course_dir):
    got = taught.add(assignment, ME, WHY, note="חסר נימוק")
    assert taught.set_rule(course_dir, ME, got["id"], "  הסבר במילים   הוא נימוק. ")
    (p,) = learned.proposals(course_dir)
    assert p["text"] == "הסבר במילים הוא נימוק." and p["why"] == WHY
    for bad in ("", "  ", "x" * (course_settings.MAX_LEARNED_TEXT + 1)):
        assert not taught.set_rule(course_dir, ME, got["id"], bad)
    assert not taught.set_rule(course_dir, ME, "none-1", "כלל")
    assert not taught.set_rule(course_dir, OTHER, got["id"], "כלל")           # only its writer's file
    assert learned.proposals(course_dir)[0]["text"] == "הסבר במילים הוא נימוק."


def test_accepting_it_makes_a_rule_the_grading_reads(assignment, course_dir):
    from grading import course_rules
    got = taught.add(assignment, ME, WHY)
    learned.accept(course_dir, f"note:{got['id']}", "הסבר במילים הוא נימוק", OTHER)
    assert learned.proposals(course_dir) == []
    assert "הסבר במילים הוא נימוק" in course_rules.for_assignment(assignment)
    assert taught.read(course_dir)[0]["why"] == WHY                           # what was explained stays


def test_dismissed_is_gone_for_everyone(assignment, course_dir):
    got = taught.add(assignment, ME, WHY)
    learned.dismiss(course_dir, f"note:{got['id']}", OTHER)
    assert learned.proposals(course_dir) == [] and len(taught.read(course_dir)) == 1


def test_each_writer_has_a_file_and_the_same_words_count_once(assignment, course_dir):
    a = taught.add(assignment, ME, WHY, note="חסר נימוק", q=LABELS[0])
    assert taught.add(assignment, ME, WHY, note="חסר נימוק", q=LABELS[0]) == a   # sent again after a lost answer
    b = taught.add(assignment, ME, "עוד הסבר")
    c = taught.add(assignment, OTHER, WHY, note="חסר נימוק", q=LABELS[0])
    assert len({a["id"], b["id"], c["id"]}) == 3
    assert sorted(p.name for p in taught.folder(course_dir).glob("*.json")) == sorted([f"{ME}.json", f"{OTHER}.json"])
    assert not list((course_dir / paths.LEARNED_PROPOSALS).glob("*.json"))    # the "done" files next to it are not touched


def test_the_works_student_is_removed_from_every_text(assignment, course_dir):
    _key(assignment, [("0001", "Dana Levi")])
    got = taught.add(assignment, ME, "Dana Levi כתבה נכון, x@y.com 123456789", note="הערה ל-Dana Levi", number="0001")
    assert "Dana" not in json.dumps(got) and "@" not in got["why"] and "123456789" not in got["why"]


@pytest.mark.parametrize("why, more", [("", {}), ("   ", {}), (None, {}), ("x" * 1001, {}), ("טוב", {"number": "../1"}), ("טוב", {"note": "x" * 1001})])
def test_a_bad_explanation_writes_nothing(assignment, course_dir, why, more):
    with pytest.raises(Rejected):
        taught.add(assignment, ME, why, **more)
    assert not taught.folder(course_dir).exists()


def test_my_unreadable_file_is_never_written_over(assignment, course_dir):
    taught.add(assignment, ME, WHY)
    path = taught.folder(course_dir) / f"{ME}.json"
    path.write_text("{half", encoding="utf-8")
    with pytest.raises(ValueError, match="לא נקרא"):
        taught.add(assignment, ME, "עוד")
    assert path.read_text(encoding="utf-8") == "{half" and learned.proposals(course_dir) == []
