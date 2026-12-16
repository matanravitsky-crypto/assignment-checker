# Skeleton and rubric: the layers, the order, and where every remark goes

A grading skill = **the skeleton** (the same for every assignment) + **the rubric of X** (only this assignment).
The skeleton has four layers, the rubric two. `layers.json` is the short form; `regress.py add` takes its `id`.

| # | Layer (`id`) | Changes for | Lives in |
|---|---|---|---|
| 1 | **The rubric** (`rubric`) | this assignment | `פדגוגי/Rubric.md` from `rubric.json`, `הערות לבדיקה.md` |
| 2 | **Assignment material** (`material`) | this assignment | `Assignment details.json`, `Solutions.md`, `Solution methods.md`, `Manual review rules.md`, `Official solution.pdf` |
| 3 | **Course rules** (`course`) | every assignment of the course | `rubric-builder/assets/universal-rules.json` ("כללים לכל מחוון") |
| 4 | **Grading rules** (`rules`) | every grading | `grading/grade.py` `SYSTEM`: how to grade, the decision order, manual review, marks, feedback, the schema |
| 5 | **The engine** (`engine`) | every grading | `grading/render.py`, `grade.py` code, `locate.py`, `summary.py`, `one_submission.py`, `moodle/grades.py` |
| 6 | **The procedure** (`procedure`) | how a skill is run | `grading/skill/SKILL.md` outside the rubric slots, `tools/assignment_skill.py` `SLOTS` |

1-2 = the rubric. 3-6 = the skeleton. The skill package (`Grading skills/<name>/`, `~/.claude/skills/<name>/`) is
**built** from them and never edited by hand: a fix goes to its layer, then `build` again.

## A decision against a skeleton default: an option, built into every new skill

Some things the skeleton decides by itself, in the rules and in the code, without asking the rubric: what a repeated
note says, when a person is asked, what happens to one long page, where the note on a bad scan goes. When the
pedagogical team decides otherwise, the rubric cannot change it (the code overrides the rubric, or never reads it).
Such a decision is a **grading option** (`grading/options.py`):

- `DEFAULTS`: how the skeleton behaved until 2026-12-01. An assignment with no `grading_options` in its details
  (הגשות 0, 1, 3) is graded exactly so: the same `SYSTEM` byte for byte, the same schema, the same code.
- `STANDARD`: what every new skill gets. `tools/assignment_skill.py build` writes it into the details of a rubric
  dressed for the first time (an assignment with no published skill yet); the rubric's own values win over it.
- An option changes both halves together: the sentences Claude reads (`options.fill` replaces named pieces of
  `grade._SYSTEM_TEMPLATE`; `options.course_rules` does the same for "כללים לכל מחוון") and what the code does
  with the answer (`parse_answer`, `doubt_review`, `full_notes`, `set_not_graded`, `grade_one`, `summary._notice`).

To add one (a new decision of the team): (1) a name and its default in `DEFAULTS`, the default being today's
behaviour; (2) the sentence(s) in the rules that say the opposite, cut into a named piece of `_SYSTEM_TEMPLATE` with
the old words kept in `_system_text.DEFAULT` (the test `test_the_rules_without_options_are_what_they_always_were`
holds the hash of the unchanged rules); (3) the code path, behind the option; (4) into `STANDARD` when the team
means every assignment from now on; (5) tests in `tests/grading/test_options.py`; (6) a line in the table of
`SKILL.md`. Layer for `regress.py`: `rules` when it is about what Claude writes, `engine` when about what the code does.

## What happens before what (one work)

| Step | What | Layer | Where |
|---|---|---|---|
| 0 | Which rules this assignment is graded by: its `grading_options` over the skeleton's defaults | material → rules + engine | `options.read`, `grade.system_for`, `schema_for` |
| 1 | Files → one PDF; a long one-page scan cut into about-A4 pages (and, by option, read but not graded: `one_long_page`) | engine | `grade.submission_pdf`, `split_tall` |
| 2 | Each page → an image with the orange grid, nothing skipped | engine | `render.render_page`, `one_submission.prepare` (`pages.json`) |
| 3 | What Claude reads: rules, then course rules + rubric + material, then the pages | rules + 1-3 | `grade.SYSTEM`, `context_text`, `with_universal_rules` |
| 4 | Claude grades: per section points, tags, comment, place; marks; feedback | rules | the answer JSON (`SCHEMA`) |
| 5 | The code checks the answer: points cut to the rubric, tags snapped to rows, ranges summed, every page read; by option, marks that do not add up to the points lost are sent back to Claude once | engine | `parse_answer`, `canonical_tag`, `spread`, `PagesNotRead`, `synced_answer` |
| 6 | The zoom pass puts each box on its handwriting | engine | `locate.py` (`--no-zoom` skips it) |
| 7 | Marks drawn: box, "−N", note with backdrop, ✓ / ✗ / "5/7" by each section, "ראו הערה בסעיף X" | engine | `mark_pdf`, `see_first`, `plain`, `NOTE_BACKDROP` |
| 8 | Summary page: grade by the rubric, course grade, section map, deductions | engine (+ material for the policy) | `summary.py`, `moodle/grades.py` (`moodle_grade` in the details) |
| 9 | The skill saves the PDF and answers the user | procedure | `SKILL.md` steps 5-6 |

## Where a remark goes (ask in this order; the first yes wins)

1. **Is it about this assignment only?** (this section, this question, these points) → `rubric`, or `material` when it
   is the question, its points, the official solution, an accepted method, or the Moodle grade policy.
2. **Would the team say it about every assignment of the course?** → `course`. Not on one assignment's word: it is a
   question for the team first.
3. **Is it about what Claude decided or wrote?** (which row, how strict, what a note says, where a box should be,
   the feedback, review yes/no) → `rules`.
4. **Is it about what the code did?** (a page missing or cut badly, a box drawn off the place Claude gave, a note
   covering the writing, a wrong ✓, the summary page's layout, the grade's arithmetic) → `engine`.
5. **Is it about running the skill?** (what it asked, where it saved, the reply, installing) → `procedure`.

A remark that fits two layers is split into two cases. A remark that changes points without saying why is asked
back before it goes anywhere: points only on the person's word, and the reason decides the layer.

## Examples (real remarks of the loops so far, and their place)

| Remark | Layer | Exactly where | Test |
|---|---|---|---|
| "8 of 8 here, the rubric gives this step 2" | rubric | the row of that section | points of the section |
| "a student who wrote the pair as -1+i explained it: full points" | rubric | an accepted form in the section | points |
| "the Moodle grade counts only the questions handed in" | material | `moodle_grade.per_question` in the details | Moodle grade |
| "straight scans only, every assignment" | course | `universal-rules.json` | note text in two assignments |
| "two rows fit: take the one that names the mistake" | rules | decision order, step 1 | points + the tag |
| "a computation whose result cannot be seen earns nothing" | rules | decision order, step 2 | points |
| "one mistake, one deduction" | rules | decision order, step 6 | points |
| "the note gives away the whole solution" | rules | `annotations` / `comment` wording rules | note must not contain |
| "write 'ראו הערה בסעיף X' the second time" | rules (+ engine draws it) | marks rules; `see_first` | note text |
| "the box is on blank paper next to the mistake" | engine (zoom) or rules (coordinates) | `locate.py`, or the grid rule in `annotations` | mark place |
| "the note hides the student's writing" | engine | `NOTE_BACKDROP`, note placement in `mark_pdf` | visual check |
| "the −1 is missing next to a box" | engine | `part_label` (section name of the mark) | unit test + work |
| "one long photo, unreadable" | engine | `split_tall` | unit test + work |
| "every note whole, no 'ראו הערה בסעיף X'" (the team, ד47) | option `repeat_notes` | `options._FULL_NOTES`, `grade.full_notes` | note must not contain "ראו הערה" |
| "more than 3 points of doubt goes to a person; unreadable is 0, not a person" (§G.15) | option `manual_review` | `options._DOUBT`, `grade.doubt_review` | review yes/no + the reason |
| "the technical note on the grade page, bold" (1.12) | option `technical_note` | `options._TECHNICAL`, `summary._notice` | visual check of page 1 |
| "one long page is not graded" (1.12) | option `long_page` | `grade.one_long_page`, `set_not_graded` | unit test + work |
| "dark mode is fine, invert before reading" | option `invert_dark` | `render.is_dark` | unit test + work |
| "3 points went down and the marks explain 1" (LA4 0664) | option `sync_marks` | `grade.unexplained`, `synced_answer`, `flag_unexplained` | the section's marks add up; review yes/no |
| "the −3 sits on the 0/3 and reads −30/3" (LA4 0001) | engine | `summary._cell`, `CELL_GAP` | unit test |
| "the notes should look written by a careful hand" (Ori, 1.12) | engine | `rtl.layout(labels=True)`, `LABELS`, `grade._write` (`NOTE_BAR`) | unit tests + the gallery |
| "the set is drawn broken: {| t∈ℝ … }" | engine | `rtl._SET`, `segments` | unit test |
| "the arrow is backwards" (the lecturer, 1.12) | engine | `rtl._flow_arrow`, `ARROWS` | unit test: the pieces of the line |
| "the notes should be right-aligned" (the lecturer, 1.12) | engine | `grade._write`, `rtl.write` (`align="right"`) | unit test: every line ends at one right edge |
| "write A⁻¹ and I₂, not A^-1 and I_2" (Nadav, 5.12) | engine (+ rules: the sentence on math in `annotations`) | `grading/mathtext.symbols` from `grade.plain`, `rtl.drawable`; `locate.matches` compares through `mathtext.flat` | unit test: `tests/grading/test_mathtext.py` |
| "the list under the map is too small to read" | engine | `summary.summary_page` (the map's budget), `BODY_READABLE` | unit test: smallest text on page 1 |
| "the red box sits on the wrong one of several similar matrices" (the team, 2.12) | option `anchors` | `options._ANCHORS` (what Claude writes), `locate.ANCHOR_INTRO`, `locate.fits` (how the close-up chooses) | `brief-marks.md` count "wrong_one_of_several"; unit test |
| "the same mistake is recorded in different wordings" (2.12) | option `row_ids` | `grade.rubric_ids`, `_mistakes`, the mark's `row` | gate: `free_wording`, `deduction_without_row` |
| "every mistake is marked with a note, also with no deduction" (2.12) | option `note_every_mistake` | `options._EVERY_MISTAKE` (replaces the three sentences that forbade a free note) | `brief-marks.md` count "mistakes_not_marked" |
| "the note the first time a mistake appears, in a fixed order" (2.12) | option `first_by_order` | `options._FIRST_BY_ORDER` | gate: `counter_twice`, `counter_not_first` |
| "only a photo of a solution the student did not write is typed, and then the work is not graded" (v47, 3.12) | option `typed_rule` | `options._NOT_WRITTEN`, `grade.parse_answer` (`set_not_graded`), `course_grade` | unit test |
| "a page was not read" | engine | `PagesNotRead`, `unseen_pages` | exit code 3 |
| "the skill saved to the Desktop, I wanted the folder" | procedure | `SKILL.md` step 5 | dry run |

## Rules for the loop

- Log every remark with its layer: `regress.py add <skill> --layer <id> ...` (points, or a note that must / must not
  contain a phrase). `regress.py check` runs all of them every round.
- Fix only in the remark's layer. A rubric remark never edits `grade.py`; a skeleton fix is checked on a second
  assignment before it is kept (it changes every skill).
- In the round's report, the table "what changed where" has the layer as its first column.
- A rule the grader must keep and a program can check goes into `scripts/gate.py` the day it is written, so the
  next round finds its breach for free. A rule only an eye can check goes into a judge's brief as a question with a
  count (`brief-marks.md`).
