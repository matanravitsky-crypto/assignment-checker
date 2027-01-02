"""Moving submissions between Moodle and the grader, without student names.

Two things live here (see moodle/README.md):
- the core: the shared folder's names and rules, which every part uses and which uses nothing outside itself:
  paths, settings, shared_folder, atomic, schema, grades, claims, lock, claude_code, access, reviewed, course_settings (tools/modules.py, CORE);
- the Moodle steps: pull (ingest, anonymize, pull_check), return (upload, upload_log, send, send_grades,
  moodle_table) and the Claude-in-Chrome driver (claude_driver).
"""

# הממשק: מה שחלקים אחרים מותר להם לקחת מכאן. כל השאר פנימי, ואפשר לשנות אותו בלי לשאול אף חלק אחר.
# tests/test_modularity.py נופל כשקוד מחוץ לחלק לוקח משהו שלא ברשימה. "*" = כל מה שלא מתחיל ב-_ (הליבה).
INTERFACE = {
    # the core
    "paths": "*", "settings": "*", "shared_folder": "*", "atomic": "*", "schema": "*",
    "grades": "*", "claims": "*", "lock": "*", "claude_code": "*", "access": "*",
    "reviewed": "*", "course_settings": "*",
    # the pull
    "console_script": ["build", "build_count", "build_upload", "since_ms", "grading_url"],
    "ingest": ["ingest", "keep_downloads", "find_download", "find_downloads", "wait_for_download", "name_from_zip", "parts_progress", "pulls", "pulled_by", "INCOMPLETE", "LIST",
               "NO_FOLDERS"],
    "anonymize": ["check_key", "key_conflicts", "submission_conflicts", "KeyBroken", "KEY_EMPTY"],
    "pull_check": ["read", "PullCheckFailed"],
    "moodle_count": ["view", "taken", "counted"],
    "return_check": ["check", "read", "ReturnCheckFailed"],
    "moodle_verify": ["check", "write", "read", "summary", "mark_missing", "CannotVerify"],
    # the return
    "upload": ["prepare_upload", "find_worksheet", "INSTRUCTIONS_FILE"],
    "upload_log": ["read_log", "read_batch", "last_hashes", "file_hash", "log_conflicts"],
    "send": ["prepare_batch", "run_batch", "current_batch", "MoodleDriver", "UploadResult", "UPLOAD_LOCK"],
    "send_grades": ["send_grades", "pending", "wait_for_worksheet", "WORKSHEET_WAIT_S", "WORKSHEET_NAME",
                    "GradesResult"],
    "moodle_table": ["build", "save_worksheet"],
    # opening a course (with its year, semesters and assignment folders) from the site
    "new_folders": ["options", "add_course", "open_years", "hebrew_title", "NewFolderError", "MAX_ASSIGNMENTS"],
    # Claude Code and Chrome on this computer
    "claude_driver": ["ClaudeChromeDriver", "open_chrome", "find_claude", "auth_status", "NOT_INSTALLED",
                      "NOT_LOGGED_IN"],
}
