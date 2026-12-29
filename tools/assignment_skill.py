"""A grading skill per rubric: the grading skeleton with one assignment's rubric dressed on it.

    skeleton (grading/skill/SKILL.md + the grading engine, the same in every grading skill)
  + rubric of assignment X (frozen when the TA approved it)
  = grade-<course>-<N>: a self-contained skill that grades only X

The skeleton is what tools/extract_skill.py builds for exercise-grader: the steps of SKILL.md and the system's own
grading code (grading/ and the core it needs). Its SKILL.md marks the places that belong to the rubric with
<!-- rubric-slot: <name> --> ... <!-- /rubric-slot -->; exercise-grader keeps what is there (the user brings a rubric in
any format), a skill for rubric X gets SLOTS below (the rubric is built in). Everything else is the skeleton, word for
word, so a lesson learned in grading reaches every rubric's skill.

Two halves, kept apart on purpose:
  the rubric package   <course>/Grading skills/<name>/ in the shared folder: assignment/ (a frozen copy of exactly what
                       grading reads from the assignment folder: Assignment details.json, the פדגוגי files grading sends,
                       the official key, Official solution.pdf, and the course's settings from the site as
                       Course settings.json when the course has any) and MANIFEST.json (name, version, who, when,
                       triggers, sha256 per file). Written only by `build`, after the TA's "מאושר" (the
                       rubric-to-grader-factory skill)
  the skill            ~/.claude/skills/<name>/ on each computer: assembled there from that computer's skeleton and the
                       package (`install`, also by the dashboard at every start). A newer skeleton (a fix in marking, a
                       new rule of the grader) reaches every rubric's skill by itself; the rubric changes only by `build`

    python tools/assignment_skill.py build <moodle id> [--draft] [--name grade-linear-1] [--by <who>] [--triggers "..."]
    python tools/assignment_skill.py check <moodle id>     the rubric (or the course's settings) changed since the build?
    python tools/assignment_skill.py list                  every package, its version, up to date or behind
    python tools/assignment_skill.py install               assemble every package into ~/.claude/skills (new or changed)
    python tools/assignment_skill.py whole <skill folder> <moodle id>   a skill with marks of its own, copied as it is

Never in a package or a skill: a submission, a grade, a name or the key table.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import time
import sys
from datetime import datetime
from pathlib import Path

if __package__ in (None, ""):  # run as a script: python tools/assignment_skill.py
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from grading import course_rules, grade, one_submission, options  # noqa: E402
from moodle import course_settings, paths  # noqa: E402
from tools import extract_skill  # noqa: E402

KIND = "assignment-grading-skill"   # the MANIFEST mark: install and replace only what carries it
MANIFEST = "MANIFEST.json"
SNAPSHOT = "assignment"             # the rubric, inside the package and inside the skill
SKELETON = "grading"                # the part whose skill is the skeleton (exercise-grader)
COURSE_SHORT = {"Linear Algebra": "linear", "Discrete Mathematics": "discrete"}
COURSE_HE = {"Linear Algebra": "אלגברה לינארית", "Discrete Mathematics": "מתמטיקה בדידה"}
_SLOT = re.compile(r"<!-- rubric-slot: ([a-z-]+) -->\n(.*?)\n<!-- /rubric-slot -->\n?", re.S)

# What a rubric's skill says in each slot of the skeleton (grading/skill/SKILL.md). {id} is the Moodle id
SLOTS = {
    "install": "",
    "ask": ("2. **The rubric is built into this skill:** `<skill>\\" + SNAPSHOT + "`, the assignment's approved rubric, "
            "frozen when it was approved (with the official key and the solutions, if the assignment has them). Never "
            "ask for a rubric. If the user attaches another one, say that this assignment has an approved rubric in "
            "the skill and ask which to grade by; grade by another only on their word, then as exercise-grader does.\n"
            "3. **The work is of this assignment.** If its pages plainly answer other questions, say so before grading."),
    "rubric": ("The rubric is the folder `<skill>\\" + SNAPSHOT + "` (use its absolute path): an assignment folder with "
               "`Assignment details.json` and `פדגוגי\\`, read exactly as the system reads the real one. Wherever a "
               "command below takes the rubric (`rubric`, `grade`, `mark`), pass that folder. Never write a `rubric.json` by hand."),
    "current": ("## Keeping it current\n\n"
                "This skill = the grading skeleton of this computer + the rubric package "
                "`<course>\\" + paths.GRADING_SKILLS + "\\<name>` in the shared folder. The system assembles it again at "
                "every start when either changed (`dashboard/skills.py`). A rubric that changed after approval is built "
                "again by the rubric team (`rubric-to-grader-factory`); in the repo, `python tools/assignment_skill.py check "
                "{id}` says whether it fell behind."),
}


# The model the skill's own Claude runs on. It only runs the commands and checks the preview: the grade itself is one
# request on the system's grading model (`run.py grade`, grade.DEFAULT_MODEL). Measured 2026-11-28 on 5 LA1 works:
# the same grades with a Sonnet operator, $0.64 a work against $1.20 with Opus (the system: $0.62).
OPERATOR_MODEL = "claude-sonnet-5-5"


def _sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _slot(folder: Path) -> str | None:
    m = re.match(r"Assignment (\d+)\b", folder.name)
    return m.group(1) if m else None


def default_name(folder: Path) -> str:
    """grade-linear-1-2026a, grade-discrete-0-2026a: the course, the slot (הגשה N) and the semester (year it starts, A/B/C)."""
    course = folder.parent.name
    short = COURSE_SHORT.get(course) or re.sub(r"[^a-z0-9]+", "-", course.lower()).strip("-") or "course"
    slot = _slot(folder)
    if slot is None:
        raise SystemExit(f"{folder.name}: not an \"Assignment N\" folder; give the skill a name with --name")
    year, semester = paths.period_of(folder)
    return f"grade-{short}-{slot}-{year[:4]}{semester.lower()}"


def sources(folder: Path) -> dict[str, Path]:
    """What the system's grading reads from the assignment folder, by its path inside the snapshot."""
    folder = Path(folder)
    out: dict[str, Path] = {}
    if (folder / paths.INFO).is_file():
        out[paths.INFO] = folder / paths.INFO
    for f in grade.pedagogy_files(folder):
        out[f"{f.parent.name}/{f.name}"] = f
    key = folder / paths.OFFICIAL_KEY
    if key.is_dir():
        for f in sorted(key.iterdir()):
            if f.is_file():
                out[f"{paths.OFFICIAL_KEY}/{f.name}"] = f
    for name in (paths.OFFICIAL_KEY_TEXT, grade.SOLUTION):
        if (folder / name).is_file():
            out[name] = folder / name
    return out


_NO_SETTINGS = {**course_settings.DEFAULT, "at": None, "by": None}   # course_settings.read of a course that saved none


def _settings_json(settings: dict) -> bytes:
    """A course's settings as a package keeps them. Bytes, not text: the same on every computer (a Mac checks a
    package built on Windows, where write_text would have written CRLF)."""
    return (json.dumps(settings, ensure_ascii=False, indent=1) + "\n").encode("utf-8")


def frozen_settings(home: Path) -> bytes | None:
    """What `build` freezes as assignment/Course settings.json (grading/course_rules.py FROZEN): the settings of the
    assignment's course in its own semester (the folder above it, <year>/<semester>/<course>: the same course in another
    semester keeps settings of its own), saved from the site, as grading reads them now (course_settings.read, with
    "at" and "by").
    None when the course has none saved: then the package has no such file, exactly as before the settings existed,
    and grades with no course block (a package's own folder has no course above it)."""
    s = course_settings.read(Path(home).parent)
    return None if s == _NO_SETTINGS else _settings_json(s)


def packages_dir_of(folder: Path) -> Path:
    return Path(folder).parent / paths.GRADING_SKILLS


def _approved(folder: Path) -> bool | None:
    """Does the rubric's changelog say מאושר? None when there is no changelog (a rubric not built by rubric-builder)."""
    for name in paths.PEDAGOGY:
        log = Path(folder) / name / paths.RUBRIC_NOTES / paths.RUBRIC_LOG
        if log.is_file():
            return "מאושר" in log.read_text(encoding="utf-8-sig", errors="replace")
    return None


def _clean(text: str) -> str:
    return " ".join(str(text or "").split())


def _manifest(folder: Path) -> dict | None:
    try:
        m = json.loads((Path(folder) / MANIFEST).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return m if isinstance(m, dict) and m.get("kind") == KIND else None


def _rmtree(folder: Path) -> None:
    """Removes a folder whose files may be read-only (OneDrive marks folders read-only)."""
    def writable(func, path, _exc):
        os.chmod(path, stat.S_IRWXU)
        func(path)
    shutil.rmtree(folder, onexc=writable) if sys.version_info >= (3, 12) else shutil.rmtree(folder, onerror=writable)


# ---------- the rubric package (shared folder) ----------
RENAME_PAUSE_S = 0.5                            # between the tries of `build(rename_tries=)`
DRAFTS = Path.home() / ".grading-skill-drafts"  # a draft's package: this computer only, never the shared folder


def build(assignment_id: str, name: str | None = None, by: str | None = None, triggers: list[str] | None = None,
          install_to: Path | None = None, draft: bool = False, drafts: Path | None = None,
          source: Path | None = None, rename_tries: int = 1) -> dict:
    """Freezes the assignment's rubric into <course>/Grading skills/<name>/ and assembles the skill on this computer
    (`install_to`, default ~/.claude/skills). Refuses a rubric without points for every question, and a copy that would
    not grade exactly like the assignment folder. `draft`: the package goes to ~/.grading-skill-drafts/ (this computer
    only), for the calibration round before the team gets it; the same build without it publishes. `rename_tries` (default 1: as it always was): how many times the last step, the
    rename of the finished folder into place, is tried when Windows refuses it (an indexer holding the folder), with a short
    pause between tries; only that step is repeated, after the copy has been checked."""
    home = paths.assignment_dir(assignment_id)  # the assignment the skill is for (its course, its slot, its works)
    # `source`: a rubric package someone brought (the pedagogical team's assignment folder: Assignment details.json and
    # פדגוגי/), dressed instead of the shared folder's own; a draft only, never published from here
    folder = Path(source) if source else home
    if source and not draft:   # before anything is written into it
        raise SystemExit("a rubric brought from outside is built as a --draft; publish only from the assignment folder")
    if source:
        supplement(Path(source), home)
    name = name or default_name(home)
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,62}", name):
        raise SystemExit(f"{name}: a skill name is lowercase letters, digits and '-'")
    # an assignment the team already has a published skill for keeps the rules it is being graded by
    standard = False if published_for(home) else standard_options(folder)
    try:
        rubric = one_submission.rubric(folder)
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001  (grade.load_context refuses an assignment without a rubric)
        raise SystemExit(f"the rubric of {folder.name} can't be read: {e}") from e
    missing = [q["label"] for q in rubric["questions"] if not q["points"]]
    if not rubric["questions"] or missing:
        raise SystemExit("no points for: " + (", ".join(missing) or "any question") + " (fix the rubric first)")
    info = paths.read_info(folder)
    files = sources(folder)
    # the course's settings go with the rubric: of the assignment's course, also for a brought rubric (supplement put
    # them in its folder too, so it reads them the same way and the check below holds)
    frozen = frozen_settings(home)
    dest = (Path(drafts) if drafts else DRAFTS) / name if draft else packages_dir_of(folder) / name
    old = _manifest(dest)
    if dest.exists() and any(dest.iterdir()) and old is None:
        raise SystemExit(f"{dest} exists and was not built by this tool: not touching it")
    slot = _slot(home)
    title = _clean(info.get("hebrew_title") or info.get("title") or home.name)
    course_he = COURSE_HE.get(home.parent.name, home.parent.name)
    phrases = ([f"תבדוק עבודה של הגשה {slot} ב{course_he}", f"תבדוק לפי המחוון של הגשה {slot}"] if slot is not None
               else []) + [f"בדיקה של {title}"]
    phrases += [t for t in (triggers or []) if t and t not in phrases]
    manifest = {"kind": KIND, "skill": name, "assignment_id": str(paths.read_info(home).get("id")),
                "assignment": f"{paths.course_id_of(home)}/{home.name}", "title": title, "course": course_he,
                "source": str(Path(source).resolve()) if source else None,
                "triggers": phrases, "version": (old or {}).get("version", 0) + 1,
                "built_at": datetime.now().isoformat(timespec="seconds"),
                "built_by": by or os.environ.get("GRADER_NAME") or os.environ.get("USERNAME") or os.environ.get("USER") or "?",
                "approved": _approved(folder),
                "files": {**{rel: _sha(f) for rel, f in files.items()},
                          **({course_rules.FROZEN: hashlib.sha256(frozen).hexdigest()} if frozen is not None else {})}}
    tmp = dest.with_name(dest.name + ".tmp")
    if tmp.exists():
        _rmtree(tmp)
    for rel, f in files.items():
        target = tmp / SNAPSHOT / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(f.read_bytes())
    if frozen is not None:
        (tmp / SNAPSHOT).mkdir(parents=True, exist_ok=True)
        (tmp / SNAPSHOT / course_rules.FROZEN).write_bytes(frozen)
    # grading takes the title and the course from the folder names when the details have none (grade.load_context);
    # inside the skill the folder is "assignment", so the copy carries them
    snap_info = tmp / SNAPSHOT / paths.INFO
    d = json.loads(snap_info.read_text(encoding="utf-8-sig"))
    d["title"] = d.get("title") or folder.name
    d["course_title"] = d.get("course_title") or folder.parent.name
    d.setdefault("id", manifest["assignment_id"])
    snap_info.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (tmp / MANIFEST).write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    same = one_submission.rubric(tmp / SNAPSHOT)
    if same["context"] != rubric["context"] or same["questions"] != rubric["questions"]:
        _rmtree(tmp)
        raise SystemExit("the copy does not grade like the assignment folder (context differs): nothing written")
    if dest.exists():
        _rmtree(dest)
    for attempt in range(max(1, int(rename_tries))):
        try:
            tmp.rename(dest)
            break
        except PermissionError:
            if attempt + 1 >= max(1, int(rename_tries)):
                raise
            time.sleep(RENAME_PAUSE_S)
    return {"skill": name, "package": str(dest), "version": manifest["version"], "files": len(files),
            "grading_options": d.get(options.KEY), "standard_options_written": standard,
            "course_settings": frozen is not None,
            "questions": rubric["questions"], "total_points": rubric["total_points"],
            "approved": manifest["approved"], "draft": draft, "installed": install_one(dest, install_to)}


def published_for(home: Path) -> list[str]:
    """The published packages (in the course's Grading skills folder) of this assignment, by its Moodle id."""
    mid = str(paths.read_info(home).get("id"))
    root = packages_dir_of(home)
    found = [(p, _manifest(p)) for p in (sorted(root.iterdir()) if root.is_dir() else []) if p.is_dir()]
    return [p.name for p, m in found if m and str(m.get("assignment_id")) == mid]


def standard_options(folder: Path) -> bool:
    """A rubric dressed on the skeleton for the first time gets the standard grading options (grading/options.py
    STANDARD: every note whole in its place, manual review by the doubt in the points, the technical note on the
    grade page, one long page not graded, no "מבחן", dark pages inverted), written into its Assignment details.json,
    so the system and the skill grade it the same way. What the rubric's own `grading_options` says stays and wins;
    `{}` keeps the skeleton's old defaults. An assignment that already has a published skill (`published_for`:
    built before 2026-12-01, or published since with its options in place) is never switched by a rebuild: that
    would change the rules of an assignment in the middle of its grading. True when the file was written."""
    path = Path(folder) / paths.INFO
    try:
        d = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        raise SystemExit(f"{path} can't be read: {e}") from e
    try:
        new = options.with_standard(d)
    except options.BadOptions as e:
        raise SystemExit(f"{paths.INFO}: {e}") from e
    if new == d:
        return False
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(new, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(path)
    return True


SUPPORT = ("Solutions", "Solution methods")  # files of פדגוגי that are not the rubric: the solutions and accepted methods


def _where(path: Path) -> str:
    return os.path.normcase(str(Path(path).resolve()))


def _within(path: Path, folder: Path) -> bool:
    p, f = _where(path), _where(folder)
    return p == f or p.startswith(f.rstrip("\\/") + os.sep)


def _brought_from_outside(source: Path, home: Path) -> None:
    """A rubric brought for a draft (--from) is a folder of its own: never the assignment folder, nor anything in the
    data folder (the shared folder the site and the team read), since supplement writes into it."""
    if _where(source) == _where(home):
        raise SystemExit(f"--from {source} is the assignment folder itself: build without --from (nothing written)")
    if _within(source, paths.data_dir()):
        raise SystemExit(f"--from {source} is inside the data folder {paths.data_dir()}: bring the rubric in a folder "
                         "of its own, outside it (nothing written)")


def supplement(source: Path, home: Path) -> list[str]:
    """A rubric brought from outside (a PDF made into a package) gets the assignment's own solutions from the shared
    folder: Solutions.md, Solution methods.md and Official solution.pdf, when the package has none of its own. The
    rubric stays the one that was brought; only what grading needs beside it is added (2026-11-28, Ori: "יש לך את כל
    העבודה בוואן דרייב"). Also the course's settings from the site, as Course settings.json, always as they are now
    (they are the course's, never the brought rubric's own): grading of the brought folder then reads the assignment's
    course, as the package built from it does. A course with none: written only over an earlier copy, as none.
    With settings to write, refuses before writing anything a folder that is the assignment folder itself or lies inside the data folder:
    those are the site's (the site's grading never reads a copy of the settings there, course_rules.settings_for)."""
    frozen, there = frozen_settings(home), source / course_rules.FROZEN
    if frozen is not None or there.exists():
        _brought_from_outside(source, home)
    added = []
    ped_home = next((home / d for d in paths.PEDAGOGY if (home / d).is_dir()), None)
    ped_src = next((source / d for d in paths.PEDAGOGY if (source / d).is_dir()), source / paths.PEDAGOGY[1])
    if ped_home:
        for f in sorted(ped_home.iterdir()):
            if f.is_file() and f.suffix.lower() in (".md", ".txt") and any(f.stem.startswith(s) for s in SUPPORT)                     and not (ped_src / f.name).exists():
                ped_src.mkdir(parents=True, exist_ok=True)
                (ped_src / f.name).write_bytes(f.read_bytes())
                added.append(f"{ped_src.name}/{f.name}")
    sol = home / grade.SOLUTION
    if sol.is_file() and not (source / grade.SOLUTION).exists():
        (source / grade.SOLUTION).write_bytes(sol.read_bytes())
        added.append(grade.SOLUTION)
    if frozen is not None or there.exists():
        new = frozen if frozen is not None else _settings_json(_NO_SETTINGS)
        if not there.is_file() or there.read_bytes() != new:
            there.write_bytes(new)
            added.append(course_rules.FROZEN)
    return added


def stale(package: Path) -> list[str]:
    """What changed in the assignment folder since the package was built: files whose bytes differ, are gone, or are
    new (a new file in פדגוגי, a key uploaded since), and Course settings.json when the course's settings now say
    something else than the ones the package froze (a package from before they existed froze none, the defaults).
    Who saved them and when don't count: a save of the same values again is no change. Empty = the package grades like
    the system does today."""
    m = _manifest(package)
    if m is None:
        raise SystemExit(f"{package} is not a rubric package")
    folder = Path(m["source"]) if m.get("source") else paths.assignment_dir(m["assignment_id"])
    home = paths.assignment_dir(m["assignment_id"]) if m.get("source") else folder
    now = {rel: _sha(f) for rel, f in sources(folder).items()}
    then = {rel: sha for rel, sha in m["files"].items() if rel != course_rules.FROZEN}
    behind = {rel for rel in set(now) | set(then) if now.get(rel) != then.get(rel)}
    if _says(_frozen_in(Path(package))) != _says(course_settings.read(home.parent)):
        behind.add(course_rules.FROZEN)
    return sorted(behind)


def _frozen_in(package: Path) -> dict | None:
    """The settings a package grades by: its frozen copy, or none (the defaults) without one. None = unreadable."""
    f = package / SNAPSHOT / course_rules.FROZEN
    if not f.is_file():
        return _NO_SETTINGS
    try:
        data = json.loads(f.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _says(settings: dict | None) -> str | None:
    """What settings say, for comparing: all of them (the Moodle part too: it decides a package's course grade) but
    who saved them and when."""
    if settings is None:
        return None
    return json.dumps({k: v for k, v in settings.items() if k not in ("at", "by")}, sort_keys=True, ensure_ascii=False)


def all_packages(data: Path | None = None) -> list[Path]:
    root = Path(data) if data else paths.data_dir()
    return sorted(p.parent for p in root.glob(f"*/*/*/{paths.GRADING_SKILLS}/*/{MANIFEST}") if _manifest(p.parent))


# ---------- the skill (this computer) = skeleton + package ----------
def skeleton_md() -> str:
    return (extract_skill.skill_source(SKELETON) / "SKILL.md").read_text(encoding="utf-8")


def slots(text: str) -> list[str]:
    return [m.group(1) for m in _SLOT.finditer(text)]


def skill_md(package: Path) -> str:
    """The skill's SKILL.md: a header from the rubric, then the skeleton's own text with its rubric slots filled."""
    m = _manifest(package)
    body = skeleton_md()
    names = slots(body)
    if sorted(names) != sorted(SLOTS):
        raise SystemExit(f"the skeleton's rubric slots are {names}, this tool fills {sorted(SLOTS)}: update SLOTS")
    body = body.split("\n---\n", 1)[1] if body.startswith("---\n") else body  # the skeleton's own front matter goes
    body = _SLOT.sub(lambda s: (SLOTS[s.group(1)].format(id=m["assignment_id"]) + "\n") if SLOTS[s.group(1)] else "", body)
    body = re.sub(r"^# .*$", f"# בדיקת {m['title']} ({m['course']}): השלד של הבדיקה עם המחוון של המטלה", body, count=1,
                  flags=re.M)
    rubric = one_submission.rubric(Path(package) / SNAPSHOT)
    rows = "\n".join(f"| {q['label']} | {q['points']:g} |" for q in rubric["questions"])
    quoted = ", ".join(f'"{p}"' for p in m["triggers"])
    approved = {True: "approved (מאושר)", False: "NOT marked מאושר in the rubric's changelog", None: "no changelog"}[m["approved"]]
    description = (f"Grade a student's work of {m['course']}, {m['title']} (Moodle id {m['assignment_id']}), by this "
                   f"assignment's own rubric, built in, and return the marked PDF exactly like the system does. Use when "
                   f"someone sends a work of this assignment and says {quoted}, or names this assignment. Not for other "
                   f"assignments: each has its own grade-<course>-<N> skill; exercise-grader grades with a rubric the "
                   f"user brings.")
    head = (f"---\nname: {m['skill']}\ndescription: {json.dumps(description, ensure_ascii=False)}\nmodel: {OPERATOR_MODEL}\neffort: {grade.EFFORT}\n---\n\n"
            f"> **The rubric of this skill:** {m['assignment']}, version {m['version']}, frozen {m['built_at'][:16].replace('T', ' ')} "
            f"by {m['built_by']} ({approved}). Total {rubric['total_points']:g} points, grade out of {rubric['max_grade']:g}.\n>\n"
            f"> | שאלה | נקודות |\n> |---|---|\n" + "\n".join("> " + r for r in rows.splitlines()) + "\n\n")
    return head + body.lstrip("\n")


def _ours(dest: Path) -> bool:
    return _manifest(dest) is not None


def up_to_date(package: Path, dest: Path) -> bool:
    """The skill holds this package's rubric and this computer's skeleton, as they are now."""
    there, mine = _manifest(dest), _manifest(package)
    if not there or not mine or {k: there.get(k) for k in ("version", "built_at", "files")} != \
            {k: mine.get(k) for k in ("version", "built_at", "files")}:
        return False
    try:
        if extract_skill.stale(dest) or (dest / "scripts" / "run.py").read_text(encoding="utf-8") != \
                extract_skill.RUN.format(part=SKELETON):
            return False
        return (dest / "SKILL.md").read_text(encoding="utf-8") == skill_md(package)
    except (OSError, ValueError, KeyError):
        return False


def install_one(package: Path, skills: Path | None = None) -> str:
    """Assembles one package into the skills folder: "installed", "updated", "up_to_date", or "kept" when a skill of
    that name there was not built by this tool (never touched)."""
    package = Path(package)
    skills = Path(skills) if skills else Path.home() / ".claude" / "skills"
    dest = skills / package.name
    if dest.exists() and any(dest.iterdir()) and not _ours(dest):
        return "kept"
    if dest.exists() and up_to_date(package, dest):
        return "up_to_date"
    action = "updated" if dest.exists() else "installed"
    tmp = skills / (package.name + ".tmp")
    if tmp.exists():
        _rmtree(tmp)
    skills.mkdir(parents=True, exist_ok=True)
    extract_skill.build(SKELETON, tmp)                     # the skeleton: SKILL.md's steps and the grading engine
    shutil.copytree(package / SNAPSHOT, tmp / SNAPSHOT, copy_function=shutil.copyfile)   # the rubric, frozen
    (tmp / MANIFEST).write_bytes((package / MANIFEST).read_bytes())
    (tmp / "SKILL.md").write_text(skill_md(package), encoding="utf-8")
    for extra in ("install.ps1",):                         # the skeleton's ZIP installer belongs to exercise-grader
        if (tmp / "scripts" / extra).is_file():
            (tmp / "scripts" / extra).unlink()
    if dest.exists():
        _rmtree(dest)
    tmp.rename(dest)
    return action


# ---------- a whole skill: one that marks in its own way (Calculus 1: half a ✓, "טוב מאוד") ----------
# The skeleton here has no such marks, so a skill assembled from it would grade that course wrongly. Until it does, the
# team that built the skill brings it whole: <course>/Grading skills/<name>/ holds WHOLE (its kind) and skill/ (every
# file of it), and it is copied as it is. Its code runs on every computer, so only the exact files the repo knows are
# installed: WHOLE_SKILLS (reviewed, with the repo) names each one with the hash of all its files. A computer whose
# code is older than this does not know the kind, and leaves such a package alone.
WHOLE = "WHOLE.json"
WHOLE_KIND = "whole-grading-skill"
WHOLE_SKILLS = Path(__file__).with_name("whole_skills.json")


def tree_sha(folder: Path) -> str:
    """One hash of every file of a skill, names and bytes (without what python leaves behind when it runs)."""
    folder, h = Path(folder), hashlib.sha256()
    files = {f.relative_to(folder).as_posix(): f for f in folder.rglob("*")
             if f.is_file() and "__pycache__" not in f.parts and f.name != "news-shown.txt"}
    for rel in sorted(files):
        h.update(f"{rel}\0{_sha(files[rel])}\n".encode("utf-8"))
    return h.hexdigest()


def whole_known() -> dict[str, str]:
    try:
        known = json.loads(WHOLE_SKILLS.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    return known if isinstance(known, dict) else {}


def pack_whole(skill: Path, course: Path) -> dict:
    """Puts a skill built on this computer into the course's Grading skills folder, whole. Returns its hash: until
    WHOLE_SKILLS says the same one, no computer installs it."""
    skill = Path(skill)
    m = _manifest(skill)
    if m is None or not (skill / "SKILL.md").is_file():
        raise SystemExit(f"{skill} is not a grading skill this tool built")
    dest = Path(course) / paths.GRADING_SKILLS / skill.name
    if dest.exists() and any(dest.iterdir()) and not (dest / WHOLE).is_file():
        raise SystemExit(f"{dest} exists and is not a whole skill: not touching it")
    tmp = dest.with_name(dest.name + ".tmp")
    if tmp.exists():
        _rmtree(tmp)
    shutil.copytree(skill, tmp / "skill", copy_function=shutil.copyfile,
                    ignore=shutil.ignore_patterns("__pycache__", "news-shown.txt"))
    inside = {**m, "source": None}   # a folder of the computer it was built on
    (tmp / "skill" / MANIFEST).write_bytes((json.dumps(inside, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    sha = tree_sha(tmp / "skill")
    (tmp / WHOLE).write_text(json.dumps({"kind": WHOLE_KIND, "skill": skill.name, "version": m["version"],
                                         "sha256": sha}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if dest.exists():
        _rmtree(dest)
    tmp.rename(dest)
    return {"skill": skill.name, "package": str(dest), "version": m["version"], "sha256": sha}


def install_whole(package: Path, skills: Path | None = None) -> str:
    """Copies a whole skill as it is, when its files are exactly the ones WHOLE_SKILLS names. The same answers as
    install_one."""
    package, name = Path(package), Path(package).name
    want = whole_known().get(name)
    skills = Path(skills) if skills else Path.home() / ".claude" / "skills"
    dest = skills / name
    if dest.exists() and any(dest.iterdir()) and not _ours(dest):
        return "kept"
    if want and dest.exists() and tree_sha(dest) == want:
        return "up_to_date"
    if not want or tree_sha(package / "skill") != want:
        raise SystemExit("the files in the shared folder are not the ones the code knows (tools/whole_skills.json): "
                         "not installed")
    if dest.exists() and (_manifest(dest) or {}).get("version", 0) > (_manifest(package / "skill") or {}).get("version", 0):
        return "kept"   # the computer that builds it, already on a newer version that was not published
    action = "updated" if dest.exists() else "installed"
    tmp = skills / (name + ".tmp")
    if tmp.exists():
        _rmtree(tmp)
    skills.mkdir(parents=True, exist_ok=True)
    shutil.copytree(package / "skill", tmp, copy_function=shutil.copyfile)
    if tree_sha(tmp) != want:   # it changed while it was copied (a sync in the middle)
        _rmtree(tmp)
        raise SystemExit("the skill changed while it was copied: not installed, the next start tries again")
    if dest.exists():
        _rmtree(dest)
    tmp.rename(dest)
    return action


def whole_packages(data: Path | None = None) -> list[Path]:
    root = Path(data) if data else paths.data_dir()
    return sorted(p.parent for p in root.glob(f"*/*/*/{paths.GRADING_SKILLS}/*/{WHOLE}"))


def install_all(skills: Path | None = None, data: Path | None = None) -> list[dict]:
    """Every rubric package of the data folder, assembled into ~/.claude/skills when new or changed. A package that
    fails (any error: a broken file in it too) is reported as "error" and the ones after it are still installed."""
    out = []
    home = Path(skills) if skills else Path.home() / ".claude" / "skills"
    todo = [(p, install_one) for p in all_packages(data)] + [(p, install_whole) for p in whole_packages(data)]
    for package, install in todo:
        try:
            out.append({"skill": package.name, "action": install(package, skills), "path": str(home / package.name)})
        except (Exception, SystemExit) as e:  # noqa: BLE001  (one broken package never stops the others)
            out.append({"skill": package.name, "action": "error", "error": str(e) or type(e).__name__})
    return out


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    from moodle import shared_folder
    shared_folder.use_for_commands()  # the synced shared folder, like every other command (moodle, grading, copying)
    p = argparse.ArgumentParser(prog="python tools/assignment_skill.py", description="A grading skill per rubric")
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("id")
    b.add_argument("--name")
    b.add_argument("--by")
    b.add_argument("--triggers", action="append", default=[], help="another phrase that starts the skill")
    b.add_argument("--draft", action="store_true", help="this computer only, for the calibration round")
    b.add_argument("--from", dest="source", type=Path, help="a rubric package brought from outside (with --draft)")
    c = sub.add_parser("check")
    c.add_argument("id")
    sub.add_parser("list")
    sub.add_parser("install")
    w = sub.add_parser("whole")
    w.add_argument("skill", type=Path)
    w.add_argument("id")
    a = p.parse_args(argv)
    if a.cmd == "build":
        print(json.dumps(build(a.id, a.name, a.by, a.triggers, draft=a.draft, source=a.source), ensure_ascii=False, indent=1))
        return 0
    if a.cmd == "whole":
        print(json.dumps(pack_whole(a.skill, paths.assignment_dir(a.id).parent), ensure_ascii=False, indent=1))
        return 0
    if a.cmd == "check":
        want = str(paths.read_info(paths.assignment_dir(a.id)).get("id"))
        found = [s for s in all_packages() if _manifest(s)["assignment_id"] == want]
        if not found:
            print("no grading skill for this assignment yet")
            return 1
        rc = 0
        for s in found:
            behind, m = stale(s), _manifest(s)
            print(f"{s.name}  v{m['version']}  built {m['built_at']} by {m['built_by']}: "
                  + ("up to date" if not behind else "the rubric changed since: " + ", ".join(behind)))
            rc = rc or (1 if behind else 0)
        return rc
    if a.cmd == "list":
        for s in all_packages():
            m = _manifest(s)
            try:
                state = "up to date" if not stale(s) else "behind the rubric"
            except (SystemExit, FileNotFoundError, paths.TwoFolders) as e:
                state = f"can't check: {e}"
            print(f"{s.name}  {m['assignment']}  v{m['version']}  {m['built_at'][:10]}  {state}")
        return 0
    for r in install_all():
        print(f"{r['skill']}: {r['action']}" + (f" ({r['error']})" if r.get("error") else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
