# What the gate checks (scripts/gate.py with scripts/safety.py)

Tests: `py -3 -m unittest discover -s scripts/tests`.

- **Blocked works (exit code 3).** The student's file against the marked PDF: ink that did not reach the marked
  page, a grade of 0, or half the sections "not found" on a file with writing whose written pages mostly carry no
  mark (a work that answers only some questions has its marks on the pages it wrote: hw4 0884, 7.12). A blocked work is never shown to
  anyone. Grade it again from a flattened copy, with the command the gate prints
  (`bench.py run ... --round <R>-flat --numbers ... --flatten`: every page drawn with its ink and annotations,
  /Rotate 0, CropBox = MediaBox; the originals stay in `runs\NNNN\original\`). If the flat copy grades right, the
  cause is the pipeline: a finding of layer `engine`, severity 3, with the work's number.
- **A work not graded by the course's rule** (1.12: one long page, or a scan poor all through; simulation 0, the
  course grade by the questions handed in, the reason on the grade page) is not blocked for its 0, but its ink is
  still checked against the marked PDF, and its reason against the file (severity 2, to fix before upload):
  `improper_scan_on_clean` (a scan reason or a "scan with an app" note on a clean tablet page, an app's export or a
  dark-mode page: hw2 0120, 0710, 0899), `improper_unexplained` (not one page, no long page and no scan reason), and
  `one_page_graded`: the whole work (more than one section handed in) on one page, graded anyway. The team (7.12):
  one page holding the whole work is not graded, however tall the page.
- **Risks in the file** (severity 1, counted): ink only in annotations, inline `/Annots`, `/Rotate`, a CropBox,
  one long page.
- **Boxes** with no writing inside (on blank paper) or off the page. A mark's box is in thousandths of the student's
  page, page 1 = the first student page (checked on three graded works, 7.12: read as PDF points, 6 of 11 boxes of
  one work fell "off the page").
- **Math the student would see raw:** LaTeX (`\to`, `\frac`), `$`, an index the drawing cannot shrink
  (`a_{i,j}`), ASCII arrows, a matrix as code, brackets that do not close.
- **AI-sounding notes:** a long dash, "…", curly quotes, emoji, "!", stock phrases.
- **Manual review:** sent for a doubt of 3 or less, a doubt above 3 not sent, a reason with no section; the
  round's review rate against the target (5%) with its reasons; identical files (severity 3) or written pages
  (severity 1) between works of the round.

## Math notation (the team's standard, 7.12)
`safety.math_issues` is `mathnotation.check`: a note's math must be in `$...$` / `$$...$$` as KaTeX LaTeX; found:
`bare_negative` (a negative number outside `$` in a Hebrew sentence), `hebrew_in_math`, `bmatrix`, `flat_matrix`,
`ascii_operator` (`->`, `!=`, `<=`, `*`...), `matrix_inline` (a matrix in `$...$` instead of `$$...$$`),
`equals_between_matrices`, `unsupported_command` (one the renderer does not draw), `latex_outside_math`,
`unbalanced_dollar`, `unbalanced_braces` (severity 2); `slash_fraction`, `math_outside_dollar` (severity 1).
`notetext.normalize` fixes the ones that need no guess.

## Release checklist (7.12)
`scripts/checklist.py` runs per work, after the gate: the same safety families plus `box_tiny`, `note_over_writing`,
`notes_overlap`, `unmarked_deduction`, `deduct_mismatch`, `advice_note`, `repeated_note` (warning), math after
`normalize`. Any severity 2 = not released. `references/release-checklist.md`.

