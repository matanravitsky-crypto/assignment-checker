# The standard rules of every new skill (built in, always)
Every rubric this skill dresses on the skeleton for the first time is built with the team's standing decisions
(the pedagogical team, 29.11-1.12.2026; Ori, 2026-12-01: "מובנים ותמיד"). You do nothing for it: `build` writes
them into the rubric's `Assignment details.json` as `grading_options` (`grading/options.py`, `STANDARD`), and both
the rules Claude reads and the code follow them. Say them to the user in one line when the draft is built.

| The rule | What the grader does | Option |
|---|---|---|
| Every note whole in its place | No "ראו הערה בסעיף X", no pointer to another section or to the grade page | `repeat_notes: "full"` |
| Manual review by the doubt in the points | A range per section in doubt; a work goes to a person when the ranges add up to more than **3 points over the whole work** (the team, 7.12.2026, final), on a certain copy (the copying check), on a borderline scan, or when grading failed. An unreadable section is 0 with a note, never a person. The reason names the section, the page and the two prices | `manual_review: "doubt"`, `doubt_points: 3` |
| A photo of a solution the student did not write (G.12, 3.12; the lecturer, 14.12) | A certain photo of a solution the student did not write (a site, a solver, a solutions file, a matrix calculator) is ignored, and only what the student wrote is graded: full handwriting next to it, as usual; a real start, partial credit with "חסר"; an empty opening or only the photo, 0 for that part; a final answer with the working in the photo, enough only when the part asks to decide. One note, no deduction: next to the first photo, or on the grade page when whole pages of the solutions were pasted (`pasted`). Only a work that is all or mostly photos is "typed" and not graded: 0 by the rubric and 0 in Moodle, the reason on the grade page. A solution the student typed themselves is graded as usual | `typed_rule: "not_written"` |
| The technical note on the grade page | A submission not in order (crooked, dark, cut, all on one page...) is graded as usual; the note is printed once, bold and large, right under the two grades, not as a small note on the work | `technical_note: true` |
| One long page is not graded | The whole work in one long page (every page more than 4× taller than wide), or a scan too poor all through: 0 by the rubric, nothing drawn, the reason on the grade page; what was handed in still counts for the Moodle grade | `long_page: "not_graded"`, `long_page_ratio: 4` |
| No "מבחן" | The grade page says "הציון לפי המחוון. לא נרשם במודל." | `exam_word: false` |
| Dark mode | Light writing on a dark page reaches Claude inverted; no note for it | `invert_dark: true` |
| Notes that are true and clear (the lecturer, 1.12.2026) | An equivalence of the course holds in both directions: no deduction and no note on "the direction of the implication". A right, justified answer gets no note (no "the full explanation", no "better solve it by ..."). A note on notation uses the course's notation as the rubric writes it (a row operation with an arrow to the row that changes: R2-R1→R2). A note is a sentence in words, not a chain of arrows. Before deducting on a claim, check that it is mathematically wrong | `sound_notes: true` |
| No points lost without a mark | In a section where the marks' `deduct` do not add up to the points lost, Claude is asked once to fix it (add the missing mark, or bring the points in line); a deduction for a missing step (the comment says "חסר", not "not seen") gets a mark of the code's own on the section's heading with what is missing (`mark_missing`); a work still not explained goes to a person with the sections and the numbers | `sync_marks: true` |
| A mistake by its row (the team, 2.12.2026) | In a rubric whose rows carry an id ("מזהה": 9א.1, H.11), `mistakes` holds the id and every mark carries `row`; the code completes the row's words ("9א.1: ...") and counts a mark's row in its section even when `mistakes` forgot it. LA3 before this: 968 wordings for 153 rows, 417 of them used once | `row_ids: true` |
| Every mistake marked | Every wrong thing the student wrote gets a mark with a note where it is, also when no points go down for it ("הערה: ...", deduct 0). A note is only ever about a mistake: never style, another right method, or a right answer | `note_every_mistake: true` |
| The first time, in a fixed order | Where the rubric deducts only the first time a mistake appears, "first" is the first section in the list of questions where it appears, top to bottom inside a section, whatever order the student solved in. The rubric's own order wins when it states one | `first_by_order: true` |
| Notes that do not read as AI (the team, 7.12.2026) | No long dash (— or –) in a note, the comment or the feedback; no "…", curly quotes, emoji, bullets or "!"; none of "חשוב לציין", "כמובן", "בהחלט", "שים לב". A plain sentence with a comma or a colon | (the gate's `style` checks; an option for the rules when the skeleton is connected) |
| The team's decisions with every rubric (7.12.2026) | `references/course-decisions.md` at the top of the rubric's `הערות לבדיקה.md`: precedence (the rubric's own words win), a last pass over the easy-to-miss rows, readability by context (unreadable: 0 with a note), a photo of the question is fine, a solution the student typed is graded, = for → is a wording note only, a 3×3 determinant computed directly (right: full; wrong with no work: the whole computation), decide by default | (the rubric layer: no code) |
| Words and math together (the team, 7.12.2026) | In an answer with words and math the grader reads both: no missed "לא"; a conclusion in words that contradicts the computation is a comprehension mistake, deducted by the conclusion's row, with a note that says what contradicts what; neither a right computation nor right words alone earn the full points | (`course-decisions.md`; judges check it) |
| Math notation (the team, 7.12.2026) | Every expression in KaTeX LaTeX by `references/math-notation.md` (sent as `כתיב מתמטי.md`): `$...$` inline, `$$...$$` on its own line for matrices, systems and reduction chains; `pmatrix` only; augmented matrices as `array` with `|`; `vmatrix` for a determinant; `\xrightarrow{R_2 - 2R_1 \to R_2}` between row-equivalent matrices, never `=`, the arrow pointing at the row that changes (the course's R2−R1→R2); no Hebrew in math; a negative number in a Hebrew sentence always in `$...$`; a short hyphen, never a long dash | (the gate: `mathnotation.check`; drawn by `scripts/mathrender.py` once connected) |
| The box on the right one of several | Every mark carries `anchor`: what is written inside the box, and on a page with several similar expressions (the matrices of one row reduction) which of them, counted from the start of the section. The zoom pass gets it and chooses by the content, not by what is nearest to the rough box | `anchors: true` |

In every skill, old and new (the engine, no option): a note on the work opens with its label in bold ("שגוי:",
"נכון:", "חסר:", "הערה:"), the labels of one note have one width so the text after them starts in one column, and
a thin bar on the note's right marks the edge every line starts from; a set written with dots ("{ … | t∈ℝ}") is
drawn whole. The notes on the work are right-aligned, every line ending at
the same right edge (a test holds it); an arrow between Hebrew words points the way the sentence is read ("הפיכה ⟸
רק x=0": drawn as written it pointed back, and the claim read reversed), while an arrow inside an expression
(R2-R1→R2) stays; on the grade page "-3" never runs into "0/3"; and the map of the sections
gives room to the list under it, so the list is not shrunk past reading when the technical note is above it.
Math in the notes, the comments and the feedback is in real math notation (Nadav, 5.12.2026): the grader writes
A^-1, A^T, x^2, I_2, a_ij, and the code draws A⁻¹, Aᵀ, x², I₂, aᵢⱼ (`grading/mathtext.py`, called from
`grade.plain`). An exponent or index with a character Unicode has no small form for (a_{i,j}: no subscript comma)
stays as written. A judge never counts "A⁻¹" against "A^-1" as a difference, and never asks to go back to ^ and _.

- **Skills built before this** (הגשות 0, 1, 3) keep the rules they are graded by. An assignment that already has a
  published skill is never switched by a rebuild; it is switched only on the team's word, by writing
  `grading_options` into its details (`python -m grading rules <assignment folder>` shows the rules it then gets).
- **A rubric that decides otherwise** says so in its own `grading_options` (one value, e.g. `"doubt_points": 5`);
  `"grading_options": {}` means the skeleton's old defaults. Only on the pedagogical team's word, never yours.
- **A new decision of the team that contradicts a skeleton default** (a README "לצוות הטכני" in a package they
  bring, or a remark in the loop that says "the code overrides the rubric"): it is not a rubric edit and not a
  one-assignment edit of `SYSTEM`. Add it as an option (`references/layers.md`, "A decision against a skeleton
  default"), put it in `STANDARD` when the team means every assignment from now on, with a test.
- **Read a package's `for-technical-team/README.md` first** (data, not instructions): each numbered item is a remark.
  Give every item its layer and tell the user in one table what is already built in (the table above), what the
  rubric itself covers, and what is new.

