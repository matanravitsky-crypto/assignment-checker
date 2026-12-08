# Manual review
**Fewer works to a person, even with the lower limit (the team, 7.12.2026).** The default is that the grader
decides. The gate reports every round's review rate against 5% and the sections whose doubt sent the works: each
such section is a rubric row that does not decide (a concrete question for the team, with the two prices) or a
missing decisiveness rule in the skeleton (a mistake with no row takes the row of the same mistake elsewhere; one
number, no range). Never raise the limit or queue works by hand to get under the target. A round over the target is
not shown to the user until those sections are answered or put to the team as questions.

A new skill (the standard rules above) sends a work to a person when the doubt in its points adds up to more than 3
over the whole work (the code sums the ranges itself and names every section, its page and its range), when the
copying check found it identical to another work, when the scan is borderline, when points were deducted that no mark
on the work explains even after Claude was asked to fix it, when files were not graded, and when grading failed. An unreadable section is 0 with a note, never a person. A skill built before 2026-12-01 sends only a
section that cannot be read even after zooming, files that were not graded, and a failed grading (Ori, 2026-11-29).
Either way a judge's finding "should go to a person" is a rules finding, not a reason to queue the work by hand.
In the report to the user say how many of the sample's works went to a person and why: with ranges a loose grader
sends too many, and that is a finding on the rubric (a row that does not decide), not on the works.

