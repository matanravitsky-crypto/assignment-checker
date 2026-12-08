"""The grader factory's checks, taken into the grading engine (7.12.2026; the source and its tests:
`.claude/skills/rubric-to-grader-factory/scripts/`). No Claude and no API: pymupdf and numpy only.

- `ink_guard.normalize`: a submission's pages with their ink in the page itself, before anything reads them
  (`grading_options.ink_guard`).
- `ink_guard.final_check` and `checklist.run`: the release checklist on every marked work
  (`grading_options.release_check`); a work that fails goes to a person with the reason.
- `notetext.style`: a note's punctuation and stock phrases as a person writes them (`grading_options.note_style`).
"""
