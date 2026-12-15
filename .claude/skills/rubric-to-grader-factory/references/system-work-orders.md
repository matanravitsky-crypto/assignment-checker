# Work orders for the skeleton (written 2026-12-07)

Connected 2026-12-08 on branch ratson/connect-grader-factory-7-12 (not merged yet), each behind its own
grading_options key, off by default and on in STANDARD: the ink guard (ink_guard), the release checklist
(release_check), one page not graded (one_page), note style (note_style), doubt 3. Kept out on purpose: notelayout and
mathrender (the system's own note drawing came out better on hw5 0118). Code in grading/factory/, see grading/README.md.

What the factory cannot fix from outside the system, in the order to do it. The team connects them at the end of the
improvement work, on a branch, with the system's own tests and a second assignment (every skeleton change reaches
every skill). Each has a drop-in already tested here and an acceptance test the factory measures with no API.
File names are from `layers.md`; check them in the code before editing.

| # | What | Layer | Drop-in here | Acceptance (the factory measures) |
|---|---|---|---|---|
| 1 | Ink locked into every page at intake; every work checked against the original before it goes out | engine | `scripts/ink_guard.py` (`references/system-ink-guard.md`) | the known lost-ink works graded again: no `ink_lost`, no 0 for "an empty file"; five ordinary scans: same grades |
| 2 | A box on the very writing | engine | `scripts/placement.py` | redraw a saved round (`graded.json`, no Claude) before and after: `box_on_blank` 0; `brief-marks` count `box_not_on_writing` down |
| 3 | Notes in the team's math notation, drawn as math | engine (+ rules) | `scripts/mathrender.py`, `scripts/notetext.py`, `scripts/mathnotation.py` | a gallery of the standard's examples and 20 dense real notes; the gate's notation checks 0 on a round; no note over handwriting more than before |
| 4 | The team's decisions of 7.12 in `STANDARD` | rules + engine | `references/course-decisions.md` | `python -m grading rules <assignment>` shows them; gate `review_below_limit` 0 |
| 6 | Row operations in the report point at the row that changes | engine (`report/tex.py`) | the ready patch of the hw5 package (`row-ops-in-report.patch`, 87 tests) | the report shows R₂−2R₁→R₂; notes: `notetext.normalize` does the same |
| 7 | A close look for the grader in fast mode (small signs, a conclusion in small writing) | engine + rules | none (hw5 request 1) | hw5 0024 14א/14ב: "det=0 ולכן הפיכה" caught, the arrow not read as = |
| 8 | Counters in code: "the first time" by page order, "for each, up to N" capped | engine | none (hw5 request 6) | the same section the same points in two runs (`bench --repeat 2`) |
| 9 | `build` adds a `STANDARD` key a draft is missing | procedure (`tools/assignment_skill.py`) | none (hw5 request 7) | a draft from 4.12 gets `typed_rule`, `doubt_points: 3` |
| 10 | The not-graded reason matches the file | engine (`grade.set_not_graded`) | `safety.improper_findings` | hw2 0120, 0710, 0899 get the long-page reason, no "scan with an app"; any one-page work with more than one section is not graded (the team, 7.12) |
| 5 | The grader's request split by question group | rules + engine | none (only if 4 is not enough) | misses of easy-to-miss rows, with and without, judged by section group |

## 1. The ink guard
See `references/system-ink-guard.md`: `normalize` first in `grade.submission_pdf`, `InkLost` to a person,
`final_check` after `mark_pdf` and before the upload in `moodle/grades.py`. First, because 2 and 3 rely on it: after
`normalize` the page has no /Rotate and no CropBox, so the grader, the zoom pass and the drawing share one set of
coordinates.

## 2. Where a box sits
Today: the grader gives a box on a reduced page image with an orange grid; the zoom pass (`locate.py`) moves it by
its `anchor`; a box the close-up cannot match goes back where the grader put it. What is missing is a last local
step on the real page: `placement.tighten(page, box)` after `locate` and before `mark_pdf`.
- It takes the ink around the box, joins strokes into expressions (6 pt sideways, 2 pt up and down, so letters of a
  line join and lines do not), keeps those with at least half their ink inside the box, and returns the box around
  them. Blank paper or a box that only grazes writing: it does not move (`"blank"`, `"kept"`), and the gate counts it.
- Tried on a page of the real LA2 work: a box half on "+1 = 0" and half on blank paper, touching the next line,
  became a box on "+1 = 0" alone.
- Notes are not moved by it: their placement (`mark_pdf`, free paper near the box, 85% and 72% sizes) is r4c's.

## 3. What the student reads: the team's notation, drawn as math (7.12)
The team decided (7.12) that every expression in a note is KaTeX LaTeX (`references/math-notation.md`): `$...$`
inline, `$$...$$` on its own line for matrices, systems and reduction chains, `pmatrix`, `array` with `|`,
`vmatrix`, `cases`, `\xrightarrow` with the row operation over the arrow. Today `rtl.write` draws plain text on one
line, so such a note would reach the student as raw code. Three drop-ins, in this order in `grade.plain` / `mark_pdf`:
1. `notetext.normalize(note)`: what can be fixed without guessing (bmatrix to pmatrix, `->` to `\to`, `!=` to
   `\neq`, `*` to `\cdot`, a bare negative number in a Hebrew sentence wrapped in `$`, a long dash to a short
   hyphen, stock phrases dropped). Math stays LaTeX.
2. `mathrender.measure_note(note, size)` gives the note's width and height before it is placed: a matrix block is
   two or three lines tall, and the placement (free paper near the box, 85% and 72%) must be asked for that much.
   A note that fits nowhere near its box goes to the grade page, as today.
3. `mathrender.draw_note(page, note, rect, size)` draws it: Hebrew right to left with every `$...$`, number and Latin
   word as a left-to-right island (a minus never jumps to the other side), display blocks centred under the text,
   matrices with drawn parentheses, bars and braces, fractions stacked, indices and exponents small. Only PyMuPDF
   and the fonts already used (Arial, Segoe UI Symbol): nothing to install. It replaces `rtl.write` for notes;
   `rtl.layout`'s line wrapping is kept for long text lines (the drop-in breaks only at newlines).
4. `notelayout.draw(page, items, size)` places all the notes of a page together, top to bottom (7.12, "many notes
   on one page are still messy"): each on free paper right by its box (under, over, beside, then sliding along its
   line), never over writing, another box or another note; 85% and 72% if needed; still no room: a small numbered
   badge by the box and the note in a numbered list at the foot of the page (or the grade page). Only short lines,
   a white translucent background under each note. It replaces the note placement in `mark_pdf`; boxes stay where
   `placement` puts them.
- `normalize` also upgrades the plain math the grader writes today (R2-R1→R2, R₂, A^-1, A⁻¹, x_1, 1/2) to LaTeX,
  and flat matrices "(1 2; 3 4)" and "(1 1 | 8 ; 0 0 | 3)" to `pmatrix` / `array` with a bar: the saved rounds
  hold 227 matrix notes, all flat today. A bracket around Hebrew stays Hebrew (it is mirrored, not an island).
- Seen on hw2 0389 and 0131 (`בדיקת 3 עבודות`): the system's page and ours side by side.
- `notetext.plain` (the earlier flattening to Unicode on one line) stays only as the fallback if drawing fails.
- In the rules (`SYSTEM`, `annotations`): the notation standard replaces the sentence "plain text, ^ and _ only";
  as an option (`notation: "katex"`) in `STANDARD`, so old skills keep their rules byte for byte.
- Check: the standard's own examples and 20 dense real notes drawn in a gallery, before and after; the densest page
  of a round redrawn from its `graded.json` (no Claude) to count notes over handwriting, which must not rise.

## 4. The team's decisions in the skeleton
- `doubt_points: 3` in `STANDARD` (the team, 7.12, final; `STANDARD` has 5).
- The reason of a review in the schema: section, page and the two prices, required when the reason is doubt; the
  code refuses a doubt review without them and decides the section by the lower-doubt price instead of queueing.
- The decisions of `course-decisions.md` (precedence, readability, the question vs. the solution, = for →, the
  direct 3×3 determinant) belong in "כללים לכל מחוון" (`universal-rules.json`, the course layer) once the team
  confirms them for the whole course; until then the factory puts them in each new rubric's `הערות לבדיקה.md`.

## 5. Splitting the grader's request (only if needed)
The grader reads everything in one request (LA3: 22 sections, 153 rows, 9-26 pages). Splitting it by question group
would give each request only its rows, but every request reads the pages again: about $0.02 a page a group, so LA3
in 3 groups adds roughly $0.4-1.0 a work, and the cross-section rules (the first time in the assignment, one
mistake one deduction) need a last pass that sees all groups. First measure what the checklist in `הערות לבדיקה.md`
does (stage B, `lessons.md`); build this only if the easy-to-miss rows are still missed.

## 6-10. From the hw5 package (7.12) and hw2's not-graded works
- 6: the hw5 package's patch for `report/tex.py` is ready (`git apply`, `tests/report` 87 passed). The same rule in
  notes is `notetext.normalize` (`R_2 \to R_2 - 2R_1` becomes `R_2 - 2R_1 \to R_2`; also `\leftarrow`, `\gets`).
- hw5's patch for matrices in notes (`matrix-in-notes.patch`, `(0 -1; 1 0)` drawn by `rtl.py`) came before the
  team's notation standard (7.12: `pmatrix`). Connect one of the two, not both: `mathrender` draws the standard,
  and `notetext.normalize` turns `(0 -1; 1 0)` and `[[0,-1],[1,0]]` into `pmatrix`, so hw5's rubric (22 matrices
  in that form) keeps working with it.
- 7, 8, 9 and hw5's 8 (a round stopped by sleep: keep-awake or a warning at 5x the median) and 9 (`regress.py`)
  are the system's; the factory has no drop-in for them.
- 10: hw2 (7.12) gave four one-page works "not graded". The ink was there; the outcome follows the course's rule.
  But two clean tablet pages read "the scan quality does not allow grading" and "scan straight and bright with a
  scanning app", and a dark-mode page (fine by the course) the same note. In `set_not_graded` the reason comes from
  the cause found in code (`one_long_page`, or the grader's scan verdict on a page that is not clean), and the
  scanning-app note only for a page whose paper is a photo (`safety.paper_kind`). The team decided (7.12): the whole work
  on one page is not graded, however tall the page (0120 and 0710 are 1.8-1.9). So `one_long_page` becomes "one
  page in all, or every page over `long_page_ratio`", for a work with more than one section handed in.
