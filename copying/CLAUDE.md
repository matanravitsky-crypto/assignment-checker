# copying/: notes for Claude

Moved from the root `CLAUDE.md` on 2026-12-03 (it loads only when Claude reads, writes or edits a matching file). The root keeps the safety rules and an index.

| Path | What |
|---|---|
| `copying/` | Suspected copying between submissions, no Claude and no tokens: `python -m copying <id>` only: the site's "העתקות" page was removed and a pull no longer starts it (Matan, 2026-11-10: "not needed"). Layer 0: the same file, or the same PDF document id / author / creation time. Layer 1: the same page (dHash for scans, rare shared 3-word sequences for typed pages). Writes `Copying check.json` (numbers and hashes only). Its README has the thresholds and what it can't catch |
