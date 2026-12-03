# tools/: notes for Claude

Moved from the root `CLAUDE.md` on 2026-12-03 (it loads only when Claude reads, writes or edits a matching file). The root keeps the safety rules and an index.

| Path | What |
|---|---|
| `tools/` | For developers: `modules.py` (who imports what, read from the code) and `extract_skill.py` (a part out to a skill; `copying` → `copying-check`, `grading` → `exercise-grader`). The dashboard also runs `extract_skill.install` at every start (`dashboard/skills.py`): every teammate's computer builds `exercise-grader` into `~/.claude/skills` from its own checkout, only when it is missing or behind, after copying a hand-made one (the old ZIP) to `~/.claude/skill-backups/`, and removes a skill it installed once its part is off `TEAM_SKILLS` (never one built or made by hand). `INSTALL_SKILLS=off` turns it off. Add, remove and test a skill: `docs/Modularity.md`; every `<part>/skill/` is built and run alone by `tests/integration/test_every_skill.py` |
