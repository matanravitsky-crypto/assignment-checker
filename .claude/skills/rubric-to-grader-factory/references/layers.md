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

## What happens before what (one work)

| Step | What | Layer | Where |
|---|---|---|---|
| 1 | Files → one PDF; a long one-page scan cut into about-A4 pages | engine | `grade.submission_pdf`, `split_tall` |
| 2 | Each page → an image with the orange grid, nothing skipped | engine | `render.render_page`, `one_submission.prepare` (`pages.json`) |
| 3 | What Claude reads: rules, then course rules + rubric + material, then the pages | rules + 1-3 | `grade.SYSTEM`, `context_text`, `with_universal_rules` |
| 4 | Claude grades: per section points, tags, comment, place; marks; feedback | rules | the answer JSON (`SCHEMA`) |
| 5 | The code checks the answer: points cut to the rubric, tags snapped to rows, ranges summed, every page read | engine | `parse_answer`, `canonical_tag`, `spread`, `PagesNotRead` |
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
| "a page was not read" | engine | `PagesNotRead`, `unseen_pages` | exit code 3 |
| "the skill saved to the Desktop, I wanted the folder" | procedure | `SKILL.md` step 5 | dry run |

## Rules for the loop

- Log every remark with its layer: `regress.py add <skill> --layer <id> ...` (points, or a note that must / must not
  contain a phrase). `regress.py check` runs all of them every round.
- Fix only in the remark's layer. A rubric remark never edits `grade.py`; a skeleton fix is checked on a second
  assignment before it is kept (it changes every skill).
- In the round's report, the table "what changed where" has the layer as its first column.
