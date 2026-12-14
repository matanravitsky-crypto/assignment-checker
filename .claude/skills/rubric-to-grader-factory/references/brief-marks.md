# Brief: is every mark on the right thing, and is every mistake marked (added to one judge's brief each round)

You look at the marked pages as the student will: for each red box and its note, is the box on the very thing the
note speaks about? The pedagogical team's remarks of 2.12.2026 came from here, after the judges of earlier rounds
had passed the same works: they compared points with the rubric and did not look at where the boxes sat.

Read the marked PDF's pages as images (`preview`, then a larger crop of any page with three marks or more), next to
`out\NNNN - graded.json` (`marks`: page, box, `text`, `part`, `deduct`, and in a new skill `row` and `anchor`).

For every mark answer these, and write a finding for every "no":

1. **The right one of several.** On a page with several similar expressions (the matrices of one row reduction,
   the same equation on several lines, two answers), is the box on the one the note is about? Check it by the
   content: the entry or the sign the note calls wrong must be inside the box. A box on the matrix before or after
   the right one is severity 3 when points were deducted (the student is shown a correct matrix as wrong), 2
   otherwise. Say which one it sits on and which one it should sit on ("on the 2nd matrix, should be the 3rd, row 2").
   `layer`: `rules` when the `anchor` itself names the wrong one or is empty, `engine` when the anchor is right and
   the box is not on it.
2. **The first place.** A computation mistake is marked where the wrong value first appears, not where it is
   carried on. A box on a later line that only carries the mistake: severity 2, `rules`.
3. **Every mistake marked.** Go over each section line by line. A real mistake (a wrong computation, wrong
   notation, a wrong claim, a step the question asked for and is missing) with no mark and no note is a finding,
   also when no points go down for it: severity 3 when points were deducted in that section with no mark saying
   where, 2 otherwise. A note on something that is right, or on style, is a finding of `brief-notes.md`, not here.
4. **By the row.** In a rubric whose rows carry ids: does every mark that deducts have a `row`, is it a row of the
   rubric that describes this mistake, and does the section's `mistakes` carry the same row? The same mistake in two
   works under two rows, or under a free wording when a row exists: severity 2, `rules`.
5. **The first time.** For a mistake the rubric deducts only the first time (a counter over the assignment): is the
   deduction in the first section, by the order of the questions, where the mistake appears, and a note with 0 in
   every later one? The deduction in a later section, twice, or a later appearance with no note: severity 2
   (3 when the total is wrong), `rules`.
6. **A person only when needed.** `review` set: is the doubt in points more than the assignment's limit, or did
   the grading fail? A work sent for less, or a work with a real doubt of more than the limit not sent: severity 2,
   `rules`. An unreadable part is judged by what the assignment's material says about it.

7. **On the writing, not beside it.** Is the box on the student's writing, covering the whole expression its note
   is about and not much more? A box on blank paper next to it, cutting the expression in half, or spanning three
   lines for one sign: severity 2, `engine` when the anchor is right, `rules` when the grader gave a vague box.
8. **The note does not hide the writing.** A note drawn over handwriting or over the printed question: severity 2,
   `engine`. Count lines of the student's that you could not read because of a note.

Count, per work, and write into your report next to the findings:
`{"marks": <all>, "on_the_right_thing": <n>, "wrong_one_of_several": <n>, "mistakes_not_marked": <n>,
"deducting_marks_without_row": <n>, "box_not_on_writing": <n>, "notes_over_writing": <n>}`. These seven numbers are the round's score for marking: the orchestrator
compares them between rounds, so count the same way every time (a mark you could not judge counts in none).
