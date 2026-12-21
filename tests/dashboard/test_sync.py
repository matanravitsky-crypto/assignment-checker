"""הסנכרון לוואן דרייב (dashboard/sync.py ו-/api/sync/ ב-web_server): מה השרת המקומי נותן לסקריפט בלשונית של הוואן דרייב."""
from __future__ import annotations

import http.client
import json

import pytest

from dashboard import sync
from moodle import paths

from tests.dashboard.helpers import COURSE, HW
from tests.layout import PERIOD

# הסנכרון מעלה תיקייה אחת מתוך תיקיית הנתונים בכל פעם: תיקיית השנה (הקורסים נמצאים בה, בתוך הסמסטרים).
# הנתיבים בתוכה: <סמסטר>/<קורס>/<מטלה>/...
YEAR, SEMESTER = PERIOD.split("/")
IN_YEAR = f"{SEMESTER}/{COURSE.split('/')[-1]}"

SHAREPOINT = "https://bgu365-my.sharepoint.com"


@pytest.fixture
def data(root, monkeypatch):
    """תיקיית הנתונים שממנה מעלים: אותה תיקייה כמו של האתר בבדיקות, עם מנעול וקובץ זמני שלא עולים."""
    monkeypatch.setenv("ASSIGNMENT_DATA", str(root))
    a = root / COURSE / HW
    (a / paths.PULL_LOCK).write_text("noa (PC) pid=1", encoding="utf-8")
    (a / "Grades.csv.tmp").write_text("half written", encoding="utf-8")
    (root.parent / "outside.txt").write_text("not in the data folder", encoding="utf-8")
    return root


def get(port, path, origin=None, method="GET"):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    conn.request(method, path, headers={"Host": f"localhost:{port}", **({"Origin": origin} if origin else {})})
    r = conn.getresponse()
    return r.status, dict(r.getheaders()), r.read()


def test_lists_every_course_file_but_locks_and_temp_files(data):
    assert YEAR in sync.courses()
    files = {f["path"]: f for f in sync.list_files(YEAR)}
    assert f"{IN_YEAR}/{HW}/{paths.TO_GRADE}/0001.pdf" in files and f"{IN_YEAR}/{HW}/{paths.KEY}" in files
    assert not any(p.endswith((paths.PULL_LOCK, ".tmp")) for p in files)
    # ZIP לעולם לא עולה: ה-ZIP של מודל שבתיקיית המטלה (conftest) ו-ZIP להחזרה למודל
    (data / COURSE / HW / paths.UPLOAD / "Graded - part 01.zip").write_bytes(b"PK")
    files = {f["path"] for f in sync.list_files(YEAR)}
    assert not any(p.lower().endswith(".zip") for p in files)
    with pytest.raises(FileNotFoundError):
        sync.read_file(YEAR, f"{IN_YEAR}/{HW}/{paths.UPLOAD}/Graded - part 01.zip")
    files = {f["path"]: f for f in sync.list_files(YEAR)}
    f = files[f"{IN_YEAR}/{HW}/{paths.TO_GRADE}/0001.pdf"]
    assert f["size"] == (data / YEAR / f["path"]).stat().st_size and f["mtime"] > 1_600_000_000_000


def test_only_files_inside_a_course_folder_are_read(data):
    assert sync.read_file(YEAR, f"{IN_YEAR}/{HW}/{paths.TO_GRADE}/0001.pdf").startswith(b"%PDF")
    for course, rel in ((YEAR, "../outside.txt"), (YEAR, "../../outside.txt"), ("..", "outside.txt"),
                        (YEAR, f"{IN_YEAR}/{HW}/{paths.PULL_LOCK}"), ("No such course", "x"), (PERIOD, "x")):
        with pytest.raises(FileNotFoundError):
            sync.read_file(course, rel)


def test_server_gives_the_lists_and_files_to_the_lecturers_onedrive_only(data, server):
    status, headers, body = get(server, "/api/sync/courses", SHAREPOINT)
    assert status == 200 and headers.get("Access-Control-Allow-Origin") == SHAREPOINT and YEAR in json.loads(body)["courses"]
    status, headers, body = get(server, "/api/sync/script.js", SHAREPOINT)
    assert status == 200 and b"__ecsSyncAll" in body and headers.get("Access-Control-Allow-Origin") == SHAREPOINT
    status, headers, body = get(server, f"/api/sync/list?course={YEAR}", SHAREPOINT)
    assert status == 200 and len(json.loads(body)["files"]) > 3
    path = f"{IN_YEAR}/{HW}/{paths.TO_GRADE}/0001.pdf".replace(" ", "%20")
    status, headers, body = get(server, f"/api/sync/file?course={YEAR}&path={path}", SHAREPOINT)
    assert status == 200 and body.startswith(b"%PDF")
    # Chrome שואל לפני שאתר פונה לשרת במחשב (preflight): רק הוואן דרייב, ורק לקריאה
    status, headers, _ = get(server, "/api/sync/list", SHAREPOINT, method="OPTIONS")
    assert status == 204 and headers.get("Access-Control-Allow-Private-Network") == "true"
    assert headers.get("Access-Control-Allow-Methods") == "GET"


def test_other_sites_and_other_addresses_get_no_access(data, server):
    # אתר אחר: השרת עונה (הוא במחשב), אבל בלי CORS הדפדפן לא נותן לאתר לקרוא את התשובה
    status, headers, _ = get(server, "/api/sync/courses", "https://evil.example")
    assert "Access-Control-Allow-Origin" not in headers
    status, _, _ = get(server, "/api/sync/list", "https://evil.example", method="OPTIONS")
    assert status == 403
    # הוואן דרייב לא מקבל CORS לשאר השרת (מצב, ציונים, פעולות)
    status, headers, _ = get(server, "/api/state", SHAREPOINT)
    assert "Access-Control-Allow-Origin" not in headers
    status, _, _ = get(server, "/api/state", SHAREPOINT, method="OPTIONS")
    assert status == 403
    status, _, _ = get(server, "/api/sync/file?course=Linear%20Algebra&path=../outside.txt", SHAREPOINT)
    assert status == 404


def test_top_level_files_sync_without_the_courses(data):
    """הקבצים שבתיקייה הראשית (README, "Pull only on this computer.txt") עולים בלי לעבור על הקורסים."""
    (data / "Pull only on this computer.txt").write_text("ori34 (OriLaptop)", encoding="utf-8")
    top = {f["path"] for f in sync.list_files("")}
    assert "Pull only on this computer.txt" in top and not any("/" in p for p in top) and YEAR not in top
    assert sync.read_file("", "Pull only on this computer.txt") == b"ori34 (OriLaptop)"
    for rel in (f"{IN_YEAR}/{HW}/{paths.KEY}", "../outside.txt"):
        with pytest.raises(FileNotFoundError):
            sync.read_file("", rel)
