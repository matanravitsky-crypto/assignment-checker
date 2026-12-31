"""שלב 2: בדיקת העבודות עם Claude. ראו grading/README.md."""

# הממשק: מה שחלקים אחרים מותר להם לקחת מכאן. כל השאר פנימי, ואפשר לשנות אותו בלי לשאול אף חלק אחר.
# tests/test_modularity.py נופל כשקוד מחוץ לחלק לוקח משהו שלא ברשימה. "*" = כל מה שלא מתחיל ב-_ (הליבה).
INTERFACE = {
    "grade": [
        # הבדיקה
        "grade_assignment", "pending", "claude_ask", "sheet_zoom", "default_model", "Ask", "DEFAULT_PARALLEL",
        # one work graded as grade_assignment grades it, with nothing written (rubric/samples.py: the draft's sample works)
        "grade_offline",
        # which material graded a work (rubric_fp in its notes) and which grades it now (rubric/stale.py, item 21)
        "context_fingerprint",
        "GradingError", "NoApiKey", "NoRubric", "ClaudeLimit", "is_limit",
        # המחוון, המכוון וחומר הבדיקה
        "Question", "load_context", "require_rubric", "official_key", "read_details", "question_labels", "docx_text", "to_points",
        "parse_points", "pedagogy_files", "pedagogy_text", "pedagogy_points",
        # השמות של העבודות (rubric/privacy.py מוחק אותם מכל מה שתפקידי הבנייה כותבים)
        "student_names",
        "KEY_MEDIA", "SOLUTION",
        # מה שהבדיקה כתבה
        "read_grades", "read_notes", "notes_path", "marked_files", "is_approved", "number_key",
        "submission_files", "submission_numbers", "review_queue", "submission_pdf", "submission_pdf_stamp",
        # הבדיקה הידנית
        "save_review",
    ],
    "claude_cli": ["run_bounded"],
    "claude_jobs": ["run_role", "RoleFailed", "Job", "start", "ROLE_TIMEOUT_S"],
    "sample": ["build", "BadOut"],
    "guidance": ["of", "KEY", "LEVELS", "MAX_TEXT"],        # what the team wrote about one assignment on the site
    "grade_edit": ["connect_database", "connect_stats", "connect_moodle_table", "history", "history_all",
                   "EditIncomplete", "ReasonRequired", "ACTION_FAILED"],
}
