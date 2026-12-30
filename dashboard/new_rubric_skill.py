"""The assignment's grading skill (tools/assignment_skill.py), as the new interface builds and shows it.

- `skill_state(a_dir)`: the `skill` of the rubric's state: {"names": the published packages of the assignment, "published": there is
  one, "behind": {name: [what changed since it was built]}, "approved", "canPublish": a Moodle id, a delivered Rubric.md and an APPROVED
  rubric, "error"?: why the packages cannot be read};
- `skills_behind(course_dir)`: the skills of a course that miss a change, for the save of the course settings;
- `publish(a_dir, by)`: builds the package from the delivered rubric (into the course's Grading skills folder) and installs it on this
  computer (SKILLS_DIR, default ~/.claude/skills). Called by the approve job after the delivery (a failed build keeps the approval)
  and by POST /api/new/rubric/publish ("לבנות שוב"). A FIRST publish writes the standard `grading_options` into the assignment's
  details; an assignment with a published skill keeps its rules (the factory's own rule).
"""
from __future__ import annotations

from pathlib import Path

from grading import grade as grading
from moodle import paths
from rubric import draft

from . import actions

SKILLS_DIR: Path | None = None     # where a published skill is installed on this computer (None: ~/.claude/skills); the tests point it at a temp folder
PUBLISH_TRIES = 3                  # the last rename of a build is tried this many times (Windows: an indexer holds the new folder)
NO_ID = "אי אפשר לפרסם סקיל: למטלה אין מזהה במודל (Moodle id)"
NOT_APPROVED = "אי אפשר לפרסם סקיל: המכוון עוד לא אושר (הסקיל נבנה באישור)"
PRACTICE = "אי אפשר לפרסם סקיל ממטלת תרגול: סקיל מותקן אצל כל הצוות"
NOT_READ = "אי אפשר לפרסם סקיל: קובצי המטלה לא נקראו עכשיו (אולי נכתבים ברגע זה)"
NOT_DELIVERED = "אי אפשר לפרסם סקיל: עדיין אין מכוון שנמסר (פדגוגי/Rubric.md)"


def is_approved(a_dir: Path) -> bool:
    """The delivered rubric is approved: a מאושר line after the last delivery (rubric.draft.approved_after_delivery), and for a rubric
    delivered in the chat, which has no delivery line, the changelog's own say (what the factory writes in the manifest)."""
    from tools import assignment_skill
    got = draft.approved_after_delivery(a_dir)
    return got if got is not None else assignment_skill._approved(a_dir) is True


def can_publish(a_dir: Path) -> str | None:
    """None when the assignment's grading skill can be built, else the Hebrew line that says why not: a Moodle id, a delivered Rubric.md,
    and an APPROVED rubric (spec decision 4: the approval is the delivery and the build)."""
    details = grading.read_details(a_dir) or {}
    if not details.get("id"):
        return NO_ID
    if details.get(paths.PRACTICE_OF):
        return PRACTICE
    if not (draft.pedagogy_dir(a_dir) / paths.RUBRIC_MD).is_file():
        return NOT_DELIVERED
    if not is_approved(a_dir):
        return NOT_APPROVED
    return None


_skill_memo: dict[str, tuple[tuple, dict]] = {}      # assignment folder -> (signature of what the scan read, its answer)


def _skill_signature(a_dir: Path) -> tuple:
    """Size and mtime of everything the scan reads, without reading any of it: the files grading reads (assignment_skill.sources),
    the course's settings files, and each package's manifest and frozen settings. The scan runs again only when this changes."""
    from tools import assignment_skill

    def stat(p: Path):
        try:
            x = Path(p).stat()
            return (str(p), x.st_mtime_ns, x.st_size)
        except OSError:
            return (str(p), None, None)
    course = Path(a_dir).parent
    parts = [stat(f) for f in assignment_skill.sources(a_dir).values()]
    parts += [stat(f) for f in sorted((course / paths.COURSE_SETTINGS).glob("*.json"))]
    packages = assignment_skill.packages_dir_of(a_dir)
    for d in sorted(packages.iterdir()) if packages.is_dir() else []:
        parts += [stat(d / assignment_skill.MANIFEST), stat(d / assignment_skill.SNAPSHOT / assignment_skill.course_rules.FROZEN)]
    return tuple(parts)


def _skill_scan(a_dir: Path) -> dict:
    """{"names", "behind", "error"?}: the published packages and what changed since each was built (`stale` finds the assignment by its
    id: it reads every Assignment details.json of the data folder, hence the memo)."""
    from tools import assignment_skill
    out: dict = {"names": [], "behind": {}}
    try:
        out["names"] = assignment_skill.published_for(a_dir)
        root = assignment_skill.packages_dir_of(a_dir)
        for name in out["names"]:
            changes = assignment_skill.stale(root / name)
            if changes:
                out["behind"][name] = changes
    except (Exception, SystemExit) as e:        # noqa: BLE001 - a broken package is a line on the side panel, never a failed state
        out["behind"] = {}
        out["error"] = str(e) or type(e).__name__
    return out


def _publishable(a_dir: Path) -> tuple[str | None, bool]:
    """(can_publish's line, approved), never raising: a file that is being replaced right now reads as "not yet" on this poll."""
    try:
        return can_publish(a_dir), is_approved(a_dir)
    except (Exception, SystemExit):     # noqa: BLE001
        return NOT_READ, False


def skill_state(a_dir: Path, scan: bool = True) -> dict:
    """The assignment's grading skill (tools/assignment_skill.py): the packages published for it, which of them are behind the
    assignment's folder now (stale: files whose bytes differ, and the course's settings), whether the rubric is approved, and whether
    one can be built. It reads only, on every poll of the screen, so the scan is kept until the signature of its inputs changes, and
    `scan=False` (a job of this assignment runs here, and a build replaces the files the scan would hash) answers with the last scan."""
    why, approved = _publishable(a_dir)
    base = {"canPublish": why is None, "approved": approved}
    key = str(a_dir)
    memo = _skill_memo.get(key)
    try:
        if scan:
            sig = _skill_signature(a_dir)
            if memo is None or memo[0] != sig:
                memo = _skill_memo[key] = (sig, _skill_scan(a_dir))
    except (Exception, SystemExit) as e:        # noqa: BLE001
        return {"names": [], "published": False, "behind": {}, **base, "error": str(e) or type(e).__name__}
    got = memo[1] if memo else {"names": [], "behind": {}}
    out = {"names": list(got["names"]), "published": bool(got["names"]), "behind": {k: list(v) for k, v in got["behind"].items()}, **base}
    if "error" in got:
        out["error"] = got["error"]
    return out


def skills_behind(course_dir: Path) -> list[dict]:
    """The grading skills of a course that are behind their assignments or the course's settings: [{assignment, skill, changes}],
    for the course-settings save (a change of the settings is a change the skills do not have yet)."""
    from tools import assignment_skill
    out = []
    root = Path(course_dir) / paths.GRADING_SKILLS
    for package in sorted(root.iterdir()) if root.is_dir() else []:
        try:
            m = assignment_skill._manifest(package)
            if m is None:
                continue
            changes = assignment_skill.stale(package)
        except (Exception, SystemExit):        # noqa: BLE001
            continue
        if changes:
            out.append({"assignment": str(m.get("assignment", "")).rsplit("/", 1)[-1], "skill": package.name, "changes": changes})
    return out


def grading_runs(a_dir: Path) -> str:
    """Why no skill may be built now, "" when nothing stops it: a grading part runs on the assignment (its `Grading part * in
    progress.txt`, from any computer) or grading of it runs on this computer (actions.grade_status, named as the run was started). A
    first build writes the standard grading options into the details, and the works graded after that would follow other rules than
    the works graded before it in the same run (Ruling F1-publish-guard)."""
    parts = sorted(Path(a_dir).glob("Grading part * in progress.txt"))
    if parts:
        return f"בדיקה רצה על המטלה ({parts[0].name})"
    st = actions.grade_status()
    if st.get("running") and st.get("assignment") == Path(a_dir).name and paths.is_course(a_dir, str(st.get("course") or "")):
        return "בדיקה של המטלה רצה עכשיו במחשב הזה"
    return ""


def publish(a_dir: Path, by: str) -> dict:
    """Builds the assignment's grading skill from its delivered rubric and installs it on this computer (SKILLS_DIR), holding the
    assignment's run lock like every rubric job (approve holds it already: the same thread takes it again). The refusals of the factory
    (SystemExit with a text) and what Windows refuses are ValueErrors here, so the route and the approve job tell them like any other 400.
    It refuses (ValueError, nothing built or written) while grading runs (`grading_runs`): every caller gets the guard, the publish route
    and the approve job alike; the approval stands and the screen offers "לבנות שוב"."""
    from tools import assignment_skill
    moodle_id = (grading.read_details(a_dir) or {}).get("id")
    if not moodle_id:
        raise ValueError(NO_ID)
    with draft.holding(a_dir):
        why = grading_runs(a_dir)
        if why:
            raise ValueError(f"{why}: סקיל הבדיקה לא נבנה עכשיו, כי בנייה ראשונה משנה את כללי הבדיקה בפרטי המטלה באמצע הבדיקה. "
                             "בונים אותו (\"לבנות שוב\") אחרי שהבדיקה מסתיימת")
        try:
            built = assignment_skill.build(str(moodle_id), by=by, install_to=SKILLS_DIR, rename_tries=PUBLISH_TRIES)
        except SystemExit as e:
            raise ValueError(str(e.code) if e.code else "בניית הסקיל נכשלה") from e
        except OSError as e:
            raise ValueError(f"בניית הסקיל נכשלה: {e}. אפשר לנסות שוב") from e
    return {"skill": built["skill"], "version": built["version"], "installed": built["installed"]}
