"""בניית מחוון באתר החדש: הקבצים של הסקיל rubric-builder, תיקיית העבודה המקומית והטיוטה. ראו rubric/README.md."""

# הממשק: מה שחלקים אחרים מותר להם לקחת מכאן. כל השאר פנימי, ואפשר לשנות אותו בלי לשאול אף חלק אחר.
# tests/test_modularity.py נופל כשקוד מחוץ לחלק לוקח משהו שלא ברשימה.
INTERFACE = {
    "skill": ["SKILL", "FACTORY", "WRITE_LINE", "RETURN_LINE", "SkillChanged", "roles", "role_prompt", "section",
              "script", "load", "run_script"],
    "work": ["ROOT", "IDLE_DAYS", "root", "folder", "pages_dir", "delete_pages", "deletes_on", "sweep"],
    "draft": ["LOCK_MINUTES", "SOURCE", "pedagogy_dir", "notes_dir", "draft_dir", "Busy", "Conflict", "busy", "holding", "keep",
              "writing", "conflict_copies", "read_state", "write_state", "read_rubric", "save_rubric", "rubric_sha",
              "open_draft", "discard", "set_aside", "approved_after_delivery", "RENDERED_FILES", "rendered_hashes", "rendered_files_match"],
    "materials": ["materials", "files"],
    "tex": ["DIRS", "MISSING", "find", "env", "ready", "check", "install_command", "install"],
    "pdf": ["RenderFailed", "problems", "warnings", "render"],
    "edit": ["APPROVED_LINE", "STEPS", "NO_DRAFT", "question_points", "table_points", "question_matches", "coverage", "check_table", "rendered", "save_table", "render_again", "render_if_stale", "precheck",
             "approve", "SYNCING", "syncing"],
    "dilemmas": ["SOURCES", "SCOPES", "read", "counts", "add", "add_manual", "remove", "decide", "settle"],
    "patches": ["PatchFailed", "apply_to_draft"],
    "deliver": ["from_work", "from_draft", "Check", "precheck", "NotDelivered", "PointsChange", "PartlyDelivered", "section_rows", "label_matches", "question_labels", "rubric_points", "deliver"],
    "schemas": ["ERROR_TYPES", "TEXT", "RUBRIC", "MERGE", "NEW_GRADER", "ROUND", "CALIBRATION", "IMPORT", "QUESTIONS"],
    "questions": ["BLOCK", "COST", "refuse", "more"],
    "importing": ["KIND", "ACCEPT", "MAX_BYTES", "MAX_TEXT", "check_upload", "save_source", "match_points", "review", "refuse_unmatched",
                  "save_text", "run_import", "prompt", "lint_dilemmas", "delivered_import", "REIMPORT", "NO_ROUND", "table_rows"],
    "remarks": ["Rejected", "FOLDER", "SOURCES", "MAX_TEXT", "add", "read", "open_remarks", "mark_handled", "remove", "reopen"],
    "stale": ["stale_works"],
    "samples": ["N", "COST", "NO_DRAFT", "NONE_LEFT", "BUILDING", "SamplesTouched", "folder", "shown", "pick", "run_samples", "results", "view"],
    "rounds": ["relevant", "named", "agent_paragraphs", "run_round", "accept", "take_all", "read_all", "ROUND_COST", "NO_TABLE", "discard"],
    "calibration": ["MIN_GRADED", "COST", "IMPORTED", "NOT_YET", "BUILDING", "OPEN", "eligible", "notes_for", "imported", "open_count", "view", "run_calibration",
                    "close_decided", "uncounted"],
    "taught": ["add", "set_rule"],
    "learned": ["REPEATS", "NO_TEXT", "NotTaken", "proposals", "accept", "dismiss"],
    "build": ["WORKS", "GROUP", "FRESH", "NEW_GRADER_WORKS", "MAX_SIDE", "PAGE_WIDTH", "MERGE_RETRIES", "PARALLEL", "SONNET",
              "BuildFailed", "materials", "missing", "works_for", "pages", "groups", "run", "report"],
}
