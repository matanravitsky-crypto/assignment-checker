"""The made-up Moodle of the test server (tests/new_ui/fake_moodle.py): it answers the upload script as BGU's Moodle did
(a page that may not reach this computer, a confirmation list before anything is imported, a worksheet that is skipped
unless "ignoremodified" is ticked), and the server's own code reads what it gives. The whole upload in a browser is by hand:
python -m tests.new_ui.serve --moodle 8767."""
from __future__ import annotations

import csv
import io
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

import pytest

from moodle import moodle_verify, paths
from tests.new_ui import fake_moodle

ROOT = Path(__file__).resolve().parents[2]
MID = "99000001"


@pytest.fixture
def moodle(tmp_path):
    a = tmp_path / "2026-2027/A/Linear Algebra/Assignment 0"
    (a / paths.TO_GRADE).mkdir(parents=True)
    (a / paths.INFO).write_text(json.dumps({"id": MID}), encoding="utf-8")
    with (a / paths.KEY).open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["number", "anon_file", "participant_id", "original_folder", "original_file"])
        for n in range(1, 13):
            w.writerow([f"{n:04d}", f"{n:04d}.pdf", 1000 + n, f"Student {n:04d}_{1000 + n}_assignsubmission_file", "hw.pdf"])
            (a / paths.TO_GRADE / f"{n:04d}.pdf").write_bytes(b"work %d" % n)
    httpd, origin = fake_moodle.start(tmp_path, 0)
    yield origin
    httpd.shutdown()
    httpd.server_close()


def get(origin, query):
    with urllib.request.urlopen(f"{origin}{fake_moodle.VIEW}?id={MID}&{query}", timeout=10) as r:
        return r.read().decode("utf-8-sig"), r.headers


def post(origin, fields, path=fake_moodle.VIEW, kind="application/x-www-form-urlencoded", data=None, sent_from=None):
    req = urllib.request.Request(origin + path, data=data or urllib.parse.urlencode(fields).encode(), method="POST",
                                 headers={"Origin": sent_from or origin, "Content-Type": kind})
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.read().decode("utf-8")


def draft(origin, action, blob):
    parts = {"sesskey": fake_moodle.SESSKEY, "repo_id": "4", "itemid": fake_moodle.ITEM[action], "title": "file"}
    body = b"".join(b'--B\r\nContent-Disposition: form-data; name="%s"\r\n\r\n%s\r\n' % (k.encode(), v.encode()) for k, v in parts.items())
    body += b'--B\r\nContent-Disposition: form-data; name="repo_upload_file"; filename="f"\r\nContent-Type: application/zip\r\n\r\n' + blob + b"\r\n--B--\r\n"
    return json.loads(post(origin, {}, fake_moodle.ROOT + "/repository/repository_ajax.php", "multipart/form-data; boundary=B", body))


def form(action, **more):
    return {"id": MID, "pluginaction": action, "sesskey": fake_moodle.SESSKEY, "submitbutton": "Submit", **more}


def test_the_page_may_not_reach_this_computer_and_shows_the_table_in_pages(moodle):
    page, headers = get(moodle, "action=grading&page=0")
    assert "connect-src 'self' https:" in headers["Content-Security-Policy"]
    assert page.count('name=\'selectedusers\'') == 10 and get(moodle, "action=grading&page=1")[0].count("selectedusers") == 2


def test_files_are_imported_only_after_the_confirmation_list(moodle):
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("Student 0001_1001_assignsubmission_file/0001.pdf", b"marked 1")
        f.writestr("Student 0099_9999_assignsubmission_file/0099.pdf", b"not a student here")
    assert not draft(moodle, "uploadzip", z.getvalue()).get("error")
    sure = post(moodle, form("uploadzip"))
    assert sure.count("<li>") == 1 and "name='confirm'" in sure                      # the one Moodle knows
    assert "feedback_files" not in get(moodle, "action=grading")[0]                  # nothing imported yet
    post(moodle, form("uploadzip", confirm="1"))
    assert "/assignfeedback_file/feedback_files/1001/0001.pdf" in get(moodle, "action=grading")[0]


def test_a_worksheet_changes_grades_only_with_ignoremodified_and_a_confirmation(moodle, tmp_path):
    sheet, _ = get(moodle, "pluginaction=downloadgrades")
    rows = list(csv.reader(io.StringIO(sheet)))
    rows[1][fake_moodle.SHEET.index("Grade")] = "88"
    f = io.StringIO()
    csv.writer(f).writerows(rows)
    draft(moodle, "uploadgrades", f.getvalue().encode("utf-8-sig"))
    assert post(moodle, form("uploadgrades")).count("<li>") == 0
    assert re.findall("<li>(.*?)</li>", post(moodle, form("uploadgrades", ignoremodified="1"))) == ["Set grade for Student 0001 to 88"]
    post(moodle, form("uploadgrades", confirm="1"))
    saved = tmp_path / "sheet.csv"
    saved.write_text(get(moodle, "pluginaction=downloadgrades")[0], encoding="utf-8-sig", newline="")
    by_mail, grades, twice = moodle_verify._worksheet(saved)                         # the real check reads this sheet
    assert by_mail["student0001@example.com"] == "1001" and grades["1001"] == "88" and twice == 0


def test_a_form_of_another_page_is_refused(moodle):
    with pytest.raises(urllib.error.HTTPError):
        post(moodle, form("uploadzip"), sent_from="http://localhost:1")


_WITH_MOODLE = r"""
import json, sys
from pathlib import Path
from tests.new_ui import serve
serve.isolate(Path(sys.argv[1]), "Tester")
from dashboard import actions, web_server
from moodle import console_script, ingest, paths
with_moodle = sys.argv[2] == "moodle"
serve.patch(Path(sys.argv[1]), "none", moodle=with_moodle)
if with_moodle:
    serve.to_made_up_moodle("http://127.0.0.1:8767")
out = {"url": console_script.grading_url("99000001"), "origin": web_server.MOODLE_ORIGIN, "downloads": str(paths.downloads_dir())}
here = (["http://localhost:8766"], "t" * 32)
for name, call in (("upload", lambda: console_script.build_upload("99000001", *here)), ("pull", lambda: console_script.build("99000001")),
                   ("count", lambda: console_script.build_count("99000001", *here)), ("chrome", lambda: actions.require_moodle()),
                   ("7zip", lambda: ingest.run_7z(["i", "-bso0"])), ("python", lambda: actions.subprocess.run([sys.executable, "-c", ""]))):
    try:
        call(); out[name] = "ran"
    except (actions.UserError, RuntimeError) as e:
        out[name] = str(e)
print(json.dumps(out, ensure_ascii=False))
"""


@pytest.mark.parametrize("kind", ["moodle", "none"])
def test_the_scripts_are_built_only_for_a_made_up_moodle_and_chrome_never_opens(tmp_path, kind):
    r = subprocess.run([sys.executable, "-c", _WITH_MOODLE, str(tmp_path), kind], cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", timeout=120, check=False, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout.strip().splitlines()[-1])
    if kind == "moodle":
        assert out["url"].startswith("http://127.0.0.1:8767/moodle/") and out["origin"] == "http://127.0.0.1:8767"
        assert out["upload"] == out["pull"] == out["count"] == out["7zip"] == "ran"
        assert Path(out["downloads"]).parent == tmp_path                             # not the Downloads of whoever tries it
    else:
        assert all("שרת בדיקה" in out[k] for k in ("upload", "pull", "count", "7zip"))
    assert "שרת בדיקה" in out["chrome"] and "שרת בדיקה" in out["python"]


def test_the_table_says_who_submitted_and_a_download_goes_to_the_given_folder(tmp_path):
    a = tmp_path / "2026-2027/A/Linear Algebra/Assignment 0"
    (a / paths.TO_GRADE).mkdir(parents=True)
    (a / paths.INFO).write_text(json.dumps({"id": MID}), encoding="utf-8")
    (a / paths.KEY).write_text("number,anon_file,participant_id\n0001,0001.pdf,1001\n", encoding="utf-8-sig")
    (a / paths.TO_GRADE / "0001.pdf").write_bytes(b"work")
    (tmp_path / "downloads").mkdir()
    httpd, origin = fake_moodle.start(tmp_path, 0, more=2, downloads=tmp_path / "downloads")
    try:
        page, _ = get(origin, "action=grading&page=0")
        assert "עדכון אחרון (הגשה)" in page and page.count("name='selectedusers'") == 6 and page.count("<td class='cell c4'>-</td>") == 3
        ask = urllib.parse.urlencode({"id": MID, "operation": "downloadselected", "selectedusers": "310000,310002", "sesskey": fake_moodle.SESSKEY}).encode()
        with urllib.request.urlopen(urllib.request.Request(origin + fake_moodle.VIEW, method="POST", headers={"Origin": origin}, data=ask), timeout=10) as r:
            assert zipfile.ZipFile(io.BytesIO(r.read())).namelist() == ["Student M0_310000_assignsubmission_file/hw.pdf"]   # 310002 did not submit
        post(origin, {}, "/made-up/download?name=..%2Fx.zip", data=b"abc")
        assert (tmp_path / "downloads" / "x.zip").read_bytes() == b"abc" and not (tmp_path / "x.zip").exists()
    finally:
        httpd.shutdown()
        httpd.server_close()
