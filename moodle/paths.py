"""Where student data lives, and what every folder and file is called.

The shared folder (the lecturer's OneDrive) has a folder per academic year, in it a folder per semester
(A = fall, B = spring, C = summer), in it a folder per course and, in it, a folder per assignment, with plain
English names that say what each one is (the README files inside explain them in Hebrew):

    Exercise Checking System/                    data folder (ASSIGNMENT_DATA)
     2026-2027/                                    academic year
      A/                                           semester (A fall, B spring, C summer): the "period"
       Linear Algebra/                              course
        Assignment 0 - Sets and Complex Numbers/   assignment
          1 - Submissions to grade/   0001.pdf ...   numbered submissions, for grading
          2 - Graded with comments/   0001.pdf ...   marked by the grader
          3 - Ready to upload to Moodle/             built for the upload to Moodle
          Assignment details.json                    Moodle id, questions, rules, rubric
          Grades.csv                                 number,grade,feedback (older grades, approvals by hand)
          Grades by <name>.csv                       each grader's own grades (see grades.py)
          Who grades what/<name>.json                the numbers each grader took (see claims.py)
          Grading notes/              0001.json ...  per-question comments, mistakes, marks, why a person should look
          Key - number to student.csv                the key: number -> Moodle participant
          Copying check.json                         suspected copying between numbers (python -m copying)
          Moodle download <date>.zip                 the ZIP exactly as Moodle gave it
          Earlier versions/<date>/    0001.pdf ...   files a newer download replaced (nothing is deleted)
          Key history/                               the key as it was before each pull changed it
          README.txt

The extracted ZIP stays on the downloader's computer only, in the same
course/assignment layout under the work folder (ASSIGNMENT_WORK): students'
file names there break OneDrive sync, and it can be rebuilt from the ZIP.
"""

import json
import os
import re
import socket
from pathlib import Path

TO_GRADE = "1 - Submissions to grade"
MARKED = "2 - Graded with comments"
UPLOAD = "3 - Ready to upload to Moodle"
INFO = "Assignment details.json"
# In INFO of a practice assignment (a course to try the system in): the Moodle number its works are pulled from. Its own
# "id" is a made-up number that Moodle does not have (99 + the number), so nothing can go back to the real students from it
PRACTICE_OF = "practice_of"
COURSE_INFO = "Course details.json"      # in the COURSE folder, written when the site opens a course: its Hebrew name for the site
GRADES = "Grades.csv"
GRADES_BY = "Grades by {}.csv"           # one per grader, so two graders never write the same file (grades.py)
CLAIMS = "Who grades what"               # folder: one "<name>.json" per grader, the numbers they took (claims.py)
REVIEWED_SECTIONS = "Sections"           # in REVIEWED: "<name>.json", the sections of each work that person went over (reviewed.py)
REVIEWED = "Who reviewed what"           # in the assignment folder: one "<name>.json" per person, the numbers they went over (reviewed.py)
COURSE_SETTINGS = "Course settings"      # in the COURSE folder: one "<name>.json" per person who saved the settings (course_settings.py)
TASKS = "Who does what"                  # in the COURSE folder: who took the pull or the return of each assignment (claims.py)
# What the grader said about each submission, per number (0001.json): per-question comments and mistakes, the marks
# on the pages, and why it needs a person. Numbers only, never names. The site's manual review reads it
NOTES = "Grading notes"
KEY = "Key - number to student.csv"
# Every grade next to the Moodle participant id it belongs to (moodle/moodle_table.py): derived from the grades and the
# key, rebuilt on every grading, edit and upload. The upload fills Moodle's worksheet from it
MOODLE_TABLE = "Grades for Moodle.csv"
# Moodle's grading worksheet, downloaded with every pull (moodle/moodle_table.py, save_worksheet), WITHOUT the columns
# that identify a person (name, email, ID number...): only Moodle's participant identifier and the grading columns.
# Filled from Grades for Moodle.csv on every grading and edit, so it always holds the grades as they are now
MOODLE_WORKSHEET = "Moodle grading worksheet.csv"
# The activity log (activity_log/): who did what and when, e.g. every grade edit with its reason. A folder in the
# assignment folder with one "<who>.jsonl" per writer, so OneDrive never merges two versions of a file
ACTIVITY_LOG = "Activity log"
# Suspected copying: pairs of numbers whose files, PDF metadata or page images match, and what each file looked like
# (hashes only: no names, no metadata values). Written by copying/check.py, read by the site's "העתקות" page
COPYING = "Copying check.json"
README = "README.txt"
# The lecturer's or TA's grading material, in the assignment folder: rubric, solutions, accepted methods (.md/.txt).
# Grading sends all of it to Claude. "פדגוגי" is the name the team gave it; "Pedagogy" works too.
PEDAGOGY = ("Pedagogy", "פדגוגי")
# A sheet or an official solution that the site's upload replaced moves here, "Earlier material/<date time>/<file>":
# nothing is ever deleted (like EARLIER for submissions)
EARLIER_MATERIAL = "Earlier material"
# The lecturer's official grading key (המכוון), uploaded from the site's grading step. In the assignment folder:
# "Official key/" holds the file as given (PDF, image, Word or text) and "Official key.txt" the text sent to Claude
# (pasted, or read out of a Word file). The points per question go in Assignment details.json, "official_key_points".
# When there is a key, grading follows it before any other rubric. A replaced key moves to "Earlier official keys/<date>/"
OFFICIAL_KEY = "Official key"
# What the rubric-builder skill (.claude/skills/rubric-builder) writes into the pedagogy folder, and the site reads
RUBRIC_MD = "Rubric.md"                       # the grading bot's rubric
RUBRIC_PDF = "Rubric.pdf"                     # the same rubric for people
RUBRIC_NOTES = "Working notes"                # the committee's folder: rubric.json, findings, the agents' reports
RUBRIC_JSON = "rubric.json"                    # in RUBRIC_NOTES: the one source the rubric builder renders Rubric.md and Rubric.pdf from
RUBRIC_LOG = "Rubric PDF changelog.md"        # in RUBRIC_NOTES: every round of remarks, and the approval
# The new interface's rubric part (rubric/): a run's lock, the draft that is never sent to grading until the TA approves it,
# the open questions of a run, the TA's remarks, and what the grading round learned (a proposal, never applied by itself)
RUBRIC_LOCK = "Rubric run in progress.txt"    # in RUBRIC_NOTES: "<name> (<PC>) <time>" or "<user> (<host>) pid=N", younger than 24 hours = a run
RUBRIC_DRAFT = "Draft"                        # in RUBRIC_NOTES: the working copy of the rubric files, next to the approved ones
DILEMMAS = "Dilemmas.json"                    # in RUBRIC_NOTES: what the committee could not decide, for the TA
RUBRIC_REMARKS = "Rubric remarks"             # in RUBRIC_NOTES: one file per person with the remarks they gave
GRADING_NOTES_MD = "הערות לבדיקה.md"          # in the pedagogy folder: notes for the grading bot (a top-level .md, so grading sends it)
LEARNED_PROPOSALS = "Learned rule proposals"  # in the COURSE folder: rules the grading rounds suggest, waiting for a person
# One grading skill per assignment, built from its approved rubric (tools/assignment_skill.py), in the COURSE folder:
# "<course>/Grading skills/<skill name>/". Not in the assignment folder and not at the top of the data folder, where
# the site would take it for an assignment or a course
GRADING_SKILLS = "Grading skills"
OFFICIAL_KEY_TEXT = "Official key.txt"
OFFICIAL_KEY_OLD = "Earlier official keys"
# A pull never deletes or overwrites a submission: a file that a newer download replaces (a resubmission, or a
# second file that is gone) moves here first, "Earlier versions/<date>/0001.pdf". The key before every change goes
# to "Key history" (not next to the key: a "Key - number to student*.csv" there counts as an OneDrive conflict copy)
EARLIER = "Earlier versions"
KEY_HISTORY = "Key history"
DOWNLOAD_PREFIX = "Moodle download"
# Every Moodle download is kept, as Moodle gave it, on the computer that pulled only (it has the students' names, and
# 2-3 GB per pull would fill OneDrive): <ASSIGNMENT_WORK>/Backup - Moodle downloads/<course>/<assignment>/
BACKUP = "Backup - Moodle downloads"
# In the assignment folder: one row per pull (when, who, how many), so every computer sees when it was pulled
PULL_LOG = "Pull log.csv"
# In the assignment folder: how many submitted in Moodle and how many were not pulled yet, as the pull script read them
# there, and who was already asked for (moodle_count.py)
MOODLE_COUNT = "Moodle count.json"
# The shared folder is the course's OneDrive folder ("YallaLinearit", or "<owner> - YallaLinearit" as OneDrive names
# it). in_shared_folder says whether a folder is inside it; since 2026-10-29 a local copy may pull too (the pull
# owner's key is the one key), so nothing refuses a pull by it any more
SHARED_COURSE_FOLDER = "YallaLinearit"
# The statistics database (stats/): in the data folder, next to the courses. One JSON per assignment, by slot
# ("Statistics/<course>/Assignment N.json"), derived from the grades and notes and recomputed whenever they change,
# plus one CSV of every assignment and question. Numbers only
STATISTICS = "Statistics"
STATS_FILE = "Assignment {}.json"
STATS_EXPORT = "All assignments.csv"
# The permissions list (moodle/access.py): in the data folder, next to the courses. Who may enter the system, in
# which role and for which courses; only an admin changes it, and every change is one line in the log
ACCESS = "Access"
PERMISSIONS = "Permissions.json"
PERMISSIONS_LOG = "Permissions log"
SIGN_IN_LOG = "Sign-in log"                 # in Access: who signed in and when, a file per computer (dashboard/auth.py)
COURSE_INFO = "Course details.json"         # in a course folder made from the site: its Hebrew title, who made it, when
NOT_COURSES = (STATISTICS, ACCESS)            # folders of the data folder's top that are not a course
FOR_BOT = "For bot"                           # next to the data folder in the lecturer's OneDrive: the exercise sheets with full solutions (NN-*-sheet.tex, the newer ones in "new/")
REPORTS = "Reports"                         # in each assignment folder: the saved reports
REPORT_PDF = "Lecturers report.pdf"         # in Reports/: the latest full report for the teaching staff
REPORT_INFO = "Lecturers report.json"       # next to it: when, by whom, how many of how many works
REPORT_SUMMARY = "Summary edits.json"        # in Reports/: the team's edits of the report's opening part (themes, wording, recommendations)
REFERENCE_EDITS = "Reference edits.json"    # in Reports/: the team's own wording of a question, an answer or a solution, shown in the manual review next to the work
REPORT_EDITS = "Report edits.json"          # in Reports/: the team's edits of the report's text (mistakes reworded or hidden), kept for every later report
REPORT_MERGES = "Mistake merges.json"      # in Reports/: which common-mistake wordings Claude was sure are the same remark (report/merge.py), per section
PULL_LOCK = "Pull in progress.txt"      # in the assignment folder while a pull runs (see lock.py)
UPLOAD_LOCK = "Upload in progress.txt"  # in the assignment folder while an upload to Moodle runs
# The last pull's check, in the assignment folder: nothing lost, missed, doubled or changed (pull_check.py)
PULL_CHECK = "Pull check.json"
PULL_REPORT = "Pull report.txt"      # the same, in Hebrew for a person: how many came, how many were expected
# The last return's check, in the assignment folder: every file in every ZIP against the key, the marked file and the
# grade (return_check.py), and the same in Hebrew
RETURN_CHECK = "Return check.json"
RETURN_REPORT = "Return check.txt"
# The check after an upload: what Moodle holds per student against what was sent (moodle_verify.py), numbers only
UPLOAD_VERIFICATION = "Upload verification.json"
UPLOAD_VERIFICATION_REPORT = "Upload verification.txt"
# Moodle's pages for one assignment (its cmid, the "id=" of the assignment's address), for the steps a person follows.
# The upload page for feedback ZIPs takes a dragged file; the grades page needs "Offline grading worksheet" on
MOODLE_ASSIGN = "https://moodle.bgu.ac.il/moodle/mod/assign/view.php?id={id}"
MOODLE_GRADING_PAGE = MOODLE_ASSIGN + "&action=grading"
MOODLE_UPLOAD_ZIP_PAGE = MOODLE_ASSIGN + "&plugin=file&pluginsubtype=assignfeedback&action=viewpluginpage&pluginaction=uploadzip"
MOODLE_UPLOAD_GRADES_PAGE = MOODLE_ASSIGN + "&plugin=offline&pluginsubtype=assignfeedback&action=viewpluginpage&pluginaction=uploadgrades"
MOODLE_DOWNLOAD_GRADES_PAGE = MOODLE_ASSIGN + "&plugin=offline&pluginsubtype=assignfeedback&action=viewpluginpage&pluginaction=downloadgrades"
UPLOAD_SHORTCUT = "Open the upload page in Moodle.url"      # a double-click opens the feedback ZIP page (in the batch folder)
GRADES_SHORTCUT = "Open the grades upload page in Moodle.url"
# In "3 - Ready to upload to Moodle" (upload.py, upload_log.py, send.py, send_grades.py)
UPLOAD_STEPS = "Upload steps.txt"                        # the steps and a checklist for an upload by hand
UPLOAD_LOG = "Upload log.csv"                            # what went up, per number (numbers only)
UPLOAD_BATCH = "Upload batch.json"                       # the current batch: each ZIP and file with its sha256
GRADES_WORKSHEET = "Grades for Moodle worksheet.csv"     # Moodle's worksheet filled by "Prepare return"
GRADES_RUN_FILE = "Grades for Moodle - this upload.csv"  # the worksheet one grades upload sends
GRADES_UPLOAD_LOG = "Grades upload log.csv"              # which grades went up
# In the data folder: one line per Claude Code grading run, tokens and cost only (grading/claude_cli.py, dashboard/usage.py).
# Each computer writes its own (usage_log). USAGE_LOG is the one file they all wrote until 2026-12-31: OneDrive made a full
# copy of it whenever two computers graded together, 1,314 copies (2 GB) in a month
USAGE_LOG = "Grading usage.jsonl"
USAGE_LOGS = "Grading usage*.jsonl"          # every one of them, for reading
# The folders' default names (data_dir, work_dir), and the system folder's name inside the synced course folder
DATA_FOLDER = "Exercise Checking System"
WORK_FOLDER = "Moodle originals"
# in the work folder: the pages of submissions as JPEG, drawn once for the manual review screen (dashboard/actions.py).
# Local only, never in OneDrive: works carry names. One folder per submission as it is now, removed after two weeks unused
PAGE_CACHE = "Page cache"
VIEW_CACHE = "View cache"  # the site's view of each assignment, kept so a restart doesn't build all of them again
USAGE_CACHE = "Usage cache"  # what was read of the usage logs, so a restart reads only the ones that changed


def data_dir() -> Path:
    return Path(os.environ.get("ASSIGNMENT_DATA", Path.home() / DATA_FOLDER))


def work_dir() -> Path:
    return Path(os.environ.get("ASSIGNMENT_WORK", Path.home() / WORK_FOLDER))


def usage_log() -> Path:
    """The usage log this computer writes: nobody else writes it, so the sync never has two versions of it."""
    return data_dir() / f"{Path(USAGE_LOG).stem} by {re.sub(r'[^A-Za-z0-9_.-]+', '-', socket.gethostname()) or 'computer'}.jsonl"


def downloads_dir() -> Path:
    """Where Chrome saves what it downloads from Moodle (ZIPs, parts, the grading worksheet)."""
    return Path(os.environ.get("DOWNLOADS_DIR") or Path.home() / "Downloads")


# A semester ("period") folder is <year>/<semester>, e.g. 2026-2027/A. Inside it the layout is what the data folder used to
# be: <course>/<assignment>, plus "Statistics". So the period folder is the "root" the course and assignment code works on
SEMESTERS = ("A", "B", "C")                  # A = fall, B = spring, C = summer
SEMESTER_NAMES = {"A": "סמסטר א׳", "B": "סמסטר ב׳", "C": "סמסטר קיץ"}
YEAR_FOLDER = re.compile(r"\d{4}-\d{4}")


def period_dirs(root: Path | None = None) -> list[Path]:
    """Every <year>/<semester> folder that exists under the data folder (or under `root`), oldest first."""
    root = Path(root) if root is not None else data_dir()
    if not root.is_dir():
        return []
    out = []
    for year in sorted(p for p in root.iterdir() if p.is_dir() and YEAR_FOLDER.fullmatch(p.name)):
        out += [year / s for s in SEMESTERS if (year / s).is_dir()]
    return out


def period_dir(year: str, semester: str) -> Path:
    """The folder of one semester, e.g. period_dir("2026-2027", "A")."""
    return data_dir() / year / semester


def period_dir_of(assignment_dir: Path) -> Path:
    """The semester folder an assignment is in: <year>/<semester>."""
    return Path(assignment_dir).parent.parent


def period_of(assignment_dir: Path) -> tuple[str, str]:
    """("2026-2027", "A") for an assignment in that semester."""
    p = period_dir_of(assignment_dir)
    return p.parent.name, p.name


def course_of(assignment_dir: Path) -> str:
    """The course folder's name, e.g. "Linear Algebra"."""
    return Path(assignment_dir).parent.name


def course_name(course) -> str:
    """The course's folder name from a course id: "Linear Algebra" from "2026-2027/A/Linear Algebra". A plain name stays
    as it is. Permissions (moodle/access.py) are given per course name, so they hold in every semester."""
    return str(course).replace("\\", "/").rstrip("/").rpartition("/")[2]


def root_of(assignment_dir: Path) -> Path:
    """The data folder an assignment is in: <root>/<year>/<semester>/<course>/<assignment>."""
    return Path(assignment_dir).parent.parent.parent.parent


def hebrew_year(year: str) -> str:
    """The Hebrew name of an academic year: "2026-2027" -> 'תשפ"ז'; "" for anything else."""
    if not YEAR_FOLDER.fullmatch(str(year)):
        return ""
    n = (int(str(year)[5:]) + 3760) % 1000
    letters = ""
    for value, letter in ((400, "ת"), (300, "ש"), (200, "ר"), (100, "ק"), (90, "צ"), (80, "פ"), (70, "ע"), (60, "ס"), (50, "נ"),
                          (40, "מ"), (30, "ל"), (20, "כ"), (16, "טז"), (15, "טו"), (10, "י"), (9, "ט"), (8, "ח"), (7, "ז"), (6, "ו"),
                          (5, "ה"), (4, "ד"), (3, "ג"), (2, "ב"), (1, "א")):
        while n >= value:
            letters, n = letters + letter, n - value
    return letters if len(letters) < 2 else f'{letters[:-1]}"{letters[-1]}'


def period_label(year: str, semester: str) -> str:
    """For people: "2026-2027 · סמסטר א׳"."""
    return f"{year} · {SEMESTER_NAMES.get(semester, semester)}"


def course_id(course_dir: Path) -> str:
    """What names a course everywhere (the site, the statistics, the tasks): "2026-2027/A/Linear Algebra".
    A course comes back every semester, so its name alone is not enough."""
    return "/".join(Path(course_dir).parts[-3:])


def course_id_of(assignment_dir: Path) -> str:
    return course_id(Path(assignment_dir).parent)


def is_course(assignment_dir: Path, course: str) -> bool:
    """Is this assignment in the course `course`: given as the full id, or (on the command line) by its name alone?"""
    return course in (course_id_of(assignment_dir), course_of(assignment_dir))


def assignment_dirs(root: Path | None = None) -> list[Path]:
    """Every <year>/<semester>/<course>/<assignment> folder that has its details file."""
    return sorted(p.parent for period in period_dirs(root) for p in period.glob(f"*/*/{INFO}"))


def read_info(assignment_dir: Path) -> dict:
    with open(assignment_dir / INFO, encoding="utf-8") as f:
        return json.load(f)


class TwoFolders(ValueError):
    """Two assignment folders carry the same Moodle id (a copied folder): a pull or upload could go to the wrong one."""


def read_info_or_none(assignment_dir: Path) -> dict | None:
    """The details, or None when the file is unreadable (a broken file is datastore doctor's to report, not a crash here)."""
    try:
        d = read_info(assignment_dir)
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) else None


def find_assignment(assignment_id: str) -> Path | None:
    found = [f for f in assignment_dirs() if str((read_info_or_none(f) or {}).get("id")) == str(assignment_id)]
    if len(found) > 1:
        raise TwoFolders(f"Moodle id {assignment_id} is in {len(found)} assignment folders: "
                         + ", ".join(str(f.relative_to(data_dir())) for f in found))
    return found[0] if found else None


def assignment_dir(assignment_id: str) -> Path:
    found = find_assignment(assignment_id)
    if found is None:
        raise FileNotFoundError(f"No assignment with Moodle id {assignment_id} under {data_dir()}")
    return found


def backup_dir(assignment_dir: Path) -> Path:
    """Where this computer keeps the assignment's Moodle downloads (never in OneDrive)."""
    return work_dir() / BACKUP / assignment_dir.relative_to(data_dir())


def in_shared_folder(path: Path) -> bool:
    """Is this folder inside the course's synced OneDrive folder, where the one key of every assignment lives?"""
    name = SHARED_COURSE_FOLDER
    # Split on both separators so a Windows path is read the same way on any OS (CI runs on Linux)
    parts = [p for p in re.split(r"[\\/]", str(Path(path).resolve())) if p][:-1]  # the folder itself is not its own parent
    return any(p == name or p.endswith(f" - {name}") or p.startswith(f"{name} - ") for p in parts)


def original_dir(assignment_dir: Path) -> Path:
    """The extracted ZIP for an assignment, on this computer only."""
    return work_dir() / assignment_dir.relative_to(data_dir())


def files_by_number(folder: Path, pattern: str = "*") -> dict[str, list[Path]]:
    """Files named 0001 or 0001-2 (an extra file of the same submission), grouped by number, in order.

    The same as grading.grade.files_by_number: moodle/ can't import grading/, which loads PyMuPDF.
    """
    out: dict[str, list[tuple[int, Path]]] = {}
    for p in folder.glob(pattern) if folder.is_dir() else []:
        m = re.fullmatch(r"(\d+)(?:-(\d+))?", p.stem)
        if p.is_file() and m:
            out.setdefault(m.group(1), []).append((int(m.group(2) or 1), p))
    return {n: [p for _, p in sorted(files)] for n, files in sorted(out.items())}
