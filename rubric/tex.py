"""MiKTeX במחשב הזה: איפה הוא, האם הוא באמת בונה את ה-PDF של המחוון, ואיך מתקינים אותו אחרי "כן" של אדם.

`find()` מחפש xelatex ב-PATH ואחר כך בתיקיות של MiKTeX (`DIRS`); `env()` מחזיר סביבה שה-bin שלו ראשון ב-PATH, לכל ריצה
של סקריפט של הסקיל שצריכה TeX. `ready()` רק קורא (בלי להריץ build): נמצא, נבדק, תקין. `check()` בונה PDF אמיתי מהמחוון
הקטן `TINY_RUBRIC` דרך make_pdf.py של הסקיל, בתיקייה זמנית מחוץ ל-OneDrive, ושומר את התוצאה לפי גרסת xelatex ב-
`<תיקיית העבודה>/tex-check.json`. כך הבדיקה היא אותה דרך שבה `pdf.render` בונה, ולא ה-`python` של המערכת (setup/check.ps1
בודק אותו ולא את הפייתון של השרת, והיה אומר "לא מוכן" גם במחשב טוב). `install` מריץ את ההתקנה של הסקיל (בלי Perl ובלי
עדכון חבילות); היא עשויה להתקין גם Python 3.12 ואת pymupdf ו-pillow, בערך 1 GB, 5 עד 15 דקות: האתר שואל לפני כן.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from grading import claude_cli
from moodle import atomic

from . import skill, work

which = shutil.which           # a name of its own so a test can say "not on the PATH"
CACHE = "tex-check.json"
INSTALL_TIMEOUT_S = 2 * 3600
TAIL = 1200                    # characters of a failed run's output that are kept

MISSING = "חסר MiKTeX במחשב הזה: התקנה של בערך ג'יגה אחד, 5 עד 15 דקות"
NOT_CHECKED = "MiKTeX נמצא ועוד לא נבדק"
READY = "MiKTeX מוכן"

# the smallest rubric.json that make_pdf.py accepts (tests/rubric/test_tex.py checks it against the validator)
TINY_RUBRIC = {
    "course": "בדיקה", "max_grade": 10,
    "questions": [{"n": "בדיקה 1", "points": 10, "sections": [{
        "letter": "א", "points": 10, "title": "חיתוך קבוצות", "answer": "$A \\cap B = \\{1\\}$",
        "steps": [{"desc": "מוצא את האיברים המשותפים", "points": 6}, {"desc": "כותב את התשובה בסימון נכון", "points": 4}],
        "errors": [{"desc": "מחסיר איבר משותף", "type": "חישוב", "regular": "2", "strict": "3"}]}]}]}


def _default_dirs() -> list[Path]:
    if sys.platform == "win32":
        return [Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "MiKTeX" / "miktex" / "bin" / "x64",
                Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "MiKTeX" / "miktex" / "bin" / "x64"]
    return [Path("/Library/TeX/texbin")]


DIRS = _default_dirs()
_EXE = "xelatex.exe" if sys.platform == "win32" else "xelatex"


def find() -> Path | None:
    """xelatex: first on the PATH, then in MiKTeX's own folders (a new install is not on a running process's PATH)."""
    on_path = which("xelatex")
    if on_path:
        return Path(on_path)
    for d in DIRS:
        if (Path(d) / _EXE).is_file():
            return Path(d) / _EXE
    return None


def env() -> dict[str, str]:
    """The environment of a run that needs TeX: this process's, with the folder of xelatex first in PATH."""
    out = dict(os.environ)
    found = find()
    if found is not None:
        out["PATH"] = str(found.parent) + os.pathsep + out.get("PATH", "")
    return out


_versions: dict[tuple, str] = {}


def _version(path: Path) -> str:
    """The first line of `xelatex --version`, remembered while the file does not change."""
    st = path.stat()
    key = (str(path), st.st_mtime_ns, st.st_size)
    if key not in _versions:
        try:
            p = claude_cli.run_bounded([str(path), "--version"], capture_output=True, timeout=60, encoding="utf-8", errors="replace")
            line = (p.stdout or "").strip().splitlines()[:1]
        except (OSError, subprocess.SubprocessError):
            line = []
        _versions[key] = line[0] if line else "unknown"
    return _versions[key]


def _cache_path() -> Path:
    return work.root() / CACHE


def _cached(version: str) -> dict | None:
    try:
        got = json.loads(_cache_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return got if isinstance(got, dict) and got.get("version") == version else None


def ready() -> dict:
    """{"found", "checked", "ok", "message"}: reads only. `checked` = a real build was tried with this xelatex version."""
    found = find()
    if found is None:
        return {"found": False, "checked": False, "ok": False, "message": MISSING}
    got = _cached(_version(found))
    if got is None:
        return {"found": True, "checked": False, "ok": False, "message": NOT_CHECKED}
    return {"found": True, "checked": True, "ok": bool(got.get("ok")), "message": str(got.get("message") or "")}


def tail(*parts: str | None) -> str:
    return "\n".join(p for p in parts if p).strip()[-TAIL:]


def check(timeout: float = 300) -> dict:
    """Builds `TINY_RUBRIC` for real (as `pdf.render` does) and remembers the result for this xelatex version. Returns ready()."""
    found = find()
    if found is None:
        return ready()
    version = _version(found)
    folder = Path(tempfile.mkdtemp(prefix="rubric-check-"))
    try:
        src = folder / "rubric.json"
        src.write_text(json.dumps(TINY_RUBRIC, ensure_ascii=False), encoding="utf-8")
        try:
            p = skill.run_script("make_pdf", str(src), env=env(), timeout=timeout)
            ok, message = p.returncode == 0, READY if p.returncode == 0 else "בניית PDF לא הצליחה: " + tail(p.stdout, p.stderr)
        except subprocess.TimeoutExpired:
            ok, message = False, f"בניית PDF לא הסתיימה תוך {int(timeout)} שניות"
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    _cache_path().parent.mkdir(parents=True, exist_ok=True)
    atomic.write_json_atomic(_cache_path(), {"version": version, "ok": ok, "message": message})
    return ready()


def worked() -> None:
    """A real rubric was just built with this xelatex (`pdf.render`): it is ready, and the screen asks for no separate check."""
    try:
        found = find()
        version = _version(found) if found is not None else None
        if version is None or (_cached(version) or {}).get("ok"):
            return
        _cache_path().parent.mkdir(parents=True, exist_ok=True)
        atomic.write_json_atomic(_cache_path(), {"version": version, "ok": True, "message": READY})
    except OSError:
        return                                               # only a note for the screen: the PDF is there


def install_command() -> list[str]:
    """The skill's own installer: on Windows install-windows.ps1 without Perl and without updating every package, else install-mac.sh."""
    setup = skill.SKILL / "setup"
    if sys.platform == "win32":
        return ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(setup / "install-windows.ps1"),
                "-NoPerl", "-NoUpdate"]
    return ["bash", str(setup / "install-mac.sh"), "--no-update"]


def install(job) -> dict:
    """The job function of the install: runs the installer, then `check` (so the screen says if it really works)."""
    job.step("install", message="מתקינים MiKTeX. זה לוקח כמה דקות, אפשר להמשיך לעבוד")
    p = claude_cli.run_bounded(install_command(), capture_output=True, timeout=INSTALL_TIMEOUT_S, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        raise RuntimeError("ההתקנה נכשלה: " + tail(p.stdout, p.stderr))
    job.step("check", message="בודקים שה-PDF נבנה")
    return check()
