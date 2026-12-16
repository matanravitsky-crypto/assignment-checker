# Brief: are the notes true, needed and clear (added to every judge's brief)

You read marked works as the course's lecturer would. For every note on the work (`annotations`) and every
section comment, answer four questions. A "no" is a finding with the work, the section, the note's text, and
one sentence of why; severity 3 when points were deducted, 2 otherwise.

1. **Is it mathematically true?** Check the claim the note calls wrong against the mathematics, not against the
   wording of the solution. An equivalence (if and only if) holds in both directions: "A is invertible ⇔ Ax=0 has
   only the trivial solution ⇔ A is row-equivalent to I ⇔ its canonical form has no zero row". A student who
   argues from either side is right, and a note about "the direction of the implication" there is wrong.
2. **Is it needed?** A right, justified answer gets no note. "The full explanation is ...", "better solve it by
   row reduction" on an inverse found correctly by the formula, a remark on a method the rubric accepts: not needed.
3. **Is the notation the course's?** A note that corrects notation must use the notation the rubric itself
   writes. In this course a row operation is written with an arrow to the row that changes (R2-R1→R2), not with
   "=". A note that proposes a notation of its own is a finding even when the student's notation was off.
4. **Would the student understand it without you?** A sentence in words: what is wrong and why. A chain of arrows
   ("הפיכה ⇒ קנונית I3"), a fragment, or a note that needs the rubric open beside it, is a finding.

5. **Does it read as written by a person?** No long dash (— or –), no "…", curly quotes, emoji, bullets or "!",
   none of "חשוב לציין", "כמובן", "בהחלט", "שים לב". The team's word (7.12.2026): such notes "shout AI". Severity 2.
   The gate counts these by rule; you judge what a rule cannot: a sentence that is stiff, padded or over-polite.

6. **Is the math drawn as math?** Read the note on the marked page, not in the JSON. Raw code the student
   should never see (`\to`, `\frac`, `$`, `a_{i,j}`, `[[1,2],[3,4]]`), a minus or an arrow that jumped to the other
   end of a Hebrew line, a matrix or a vector broken over lines, a fraction written so it reads two ways: severity
   2, `engine` (the drawing) or `rules` (what the grader wrote). Quote what you saw and what was meant.

Name the layer of each finding: `rubric` when a row of the rubric says what the note says (quote the row: the
pedagogical team changes it, never you), `rules` when the grader added it on its own.

Evidence (LA assignment 4, 1.12.2026, five works the lecturer read): a point deducted for "infinitely many
solutions ⇒ A is not invertible" (true: the conditions are equivalent); "the full explanation: ..." on a right
answer; "better to solve by (A|I)" on an inverse found by the formula; "R2-R1=R2" proposed as the right notation;
and a three-line note of arrows the lecturer could not follow.
7. **Two readings of the rubric?** When the rubric names the same step twice in different words ("או דירוג מלא" in
   the steps, "מוביל בכל עמודה" in a row), a deduction that takes the strict reading is a finding, severity 2
   (hw5 0034 15א, 7.12). Report the two places so the rubric is fixed before the round.

