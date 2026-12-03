# stats/: notes for Claude

Moved from the root `CLAUDE.md` on 2026-12-03 (it loads only when Claude reads, writes or edits a matching file). The root keeps the safety rules and an index.

| Path | What |
|---|---|
| `stats/` | The statistics database: per assignment and per question, averages, distribution, common mistakes, review counts. Numbers only. Saved as a derived `Statistics/<course>/Assignment N.json` in the data folder (recomputed when the grades or notes change, after every grading run and approval), shown in the site's "סטטיסטיקה" tab (`#/stats`, `GET /api/stats`), read from the CLI with `python -m stats show <id>` / `show --all --brief` / `rebuild` / `export --sqlite`. The skill `stats-db` explains it. Claude reads statistics only through it, never from `Grades by` or `Grading notes` by hand. Plan and phases: `docs/Statistics database plan.md` |
