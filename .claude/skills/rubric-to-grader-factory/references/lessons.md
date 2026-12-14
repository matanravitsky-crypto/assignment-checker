# What the loop has learned (read before grading or judging; add at the end of every round)

Every agent of the loop (grader, judge) reads this file first. It is the experience of earlier rounds, so the next
round starts where the last one stopped. Keep each lesson to what it teaches and the evidence; newest at the end of
its part. Never a student's name; works by number only.

## Grading (for the grader agents)
- **Grade in batches of 5 per agent** (the skill's own step 6: `rubric` and `rules` once). Measured 2026-11-27:
  ~65K tokens and ~2.5-3 min per work, against ~224K and ~5 min for one work per agent, at the same level.
- **Each work in its own work folder**, named after the work; delete only your own (a parallel run lost a folder to
  another's cleanup).
- **Before writing answer.json:** for every full-points section, compare the final answer with the line it was copied
  from, sign by sign (LA1 0488: a minus lost on the way to the boxed answer got 7/7).
- **One-sided operations** are the most missed reading (LA0 0926 8ד: only the left side multiplied by (1+i)): read
  each line against the one before, both sides.
- **The rubric's rows, word for word, as tags**; the code snaps a shortened row back, but a paraphrase splits the
  statistics.
- **Two rows that fit:** take the more specific one (LA1 0762 8ב: "circular reasoning" −3, not "missing" −4).
- **Notes the student reads:** "יש ל..." for an instruction, never a plural imperative ("בדקו", "הציבו").
- **Without the zoom pass** (no signed-in Claude Code) marks on two-column pages and notes near handwriting land
  badly; check those pages in `preview` and fix the spots by hand.

## Judging (for the judge agents)
- **Run-to-run noise is 1-4 points** for the same grader on the same work; a single 1-point difference is not a
  finding, the same choice in two works is.
- **Measured levels** (2026-11-27): the dressed skill vs the system on LA0: mean gap 0.95 then 0.4 points, 19 of 30
  identical; on LA1, 270 of 280 sections by the rubric. A round far below this is a regression: say so first.
- **Where gaps come from, in order of frequency:** (1) the rubric lets two readings through (step table vs error
  rows, LA1 8א; two rows fit, LA1 8ב; LA0 7א/7ד); (2) a missing row (a slip the next line corrects, LA1 15א; a
  wrong point after a correct t, LA1 14א); (3) a reading miss; (4) marking only. Classify honestly: an R finding is
  not fixed by the skeleton.
- **A TA's grade is gold only where it follows the rubric**: LA0 0954, the TA gave 8/8 where the rubric gives 2/8.
  Report such a case as P, not as an error of the skill.
- **Check the summary page** every time: the grade, and the Moodle grade's basis (by questions handed in when
  `per_question` is "any").

## Cost (for the orchestrator)
- The system itself: ~$0.52 grading + ~$0.07 zoom per work (Opus; 18-19/11).
- A calibration round of 10 works in 2 batches ≈ 650K tokens; a judge on 5 works ≈ 250-300K tokens.
- Re-grade only the works a change touches; never a whole sample again for one fix.

## Rounds
- 2026-11-27, LA0 (grade-linear-0) rounds 1-2, LA1 (grade-linear-1, the pedagogical package) rounds 1-2: the
  lessons above. Skeleton fixes: tags snapped to rows, numbered part names, imperatives (also before ":"), Moodle
  grade per question and its wording, final copy check, own work folder only.
- 2026-11-27, LA1 comparison, grade-linear-1 vs the pedagogical package run with exercise-grader, 20 works (15
  judged, 210 sections): points by the rubric 208 vs 205, marking 2.47 vs 2.33, feedback 2.67 vs 2.47; grades equal
  on 16 of 20, mean gap 0.25. Where they differed the rubric backed grade-linear-1, or the rubric itself let two
  readings through (8ב "בכל סדר כתיבה" vs 8ב.7). The package's run invented a deduction with no row (0511 8ב) and
  explained the Moodle grade by sections. Lessons for graders: (1) the rubric's 0-point rows and fixed notes
  (§G.14: "L=", a mis-copied given) were missed in 4 of 5 works: a last pass over them, with their tags; (2) a
  "missing" note when the thing is there in another form (t,s∈ℝ³) is false: look again first; (3) a 0-point note
  still gets its tag in `mistakes`, or the statistics miss it.
- 2026-11-27, decisiveness (Ori: "שההחלטיות תשתפר"): LA1 0586 went to a person with 9 points of ranges, mostly 14א
  with no row, while another grader priced the same slip in 0485 by 15א's row and decided. The skeleton now says:
  a mistake with no row in its section takes the row of the same mistake elsewhere, with no range; a range only for
  one real doubt. Judges: a range that a row elsewhere would have closed is a G finding (severity 2).
- 2026-11-27, finish: notes' white backdrop lowered from 0.8 to 0.55 so handwriting shows through (judges in 4
  works, and the pedagogical team's request).
- 2026-11-27, round 3 judges (judge 4-5): a rule stated in words without the computation the step asks for
  ("same ratio, so parallel") got full points (0645 11ב): a step is earned only when done on the page. A deduction
  with no tag in `mistakes` is invisible to the statistics (0586 14א). Re-grade of 0586 with the decisiveness rule:
  80 with 9 points of ranges and manual review became 82 with no range and no review, the same grade as the
  pedagogical package's run.
- 2026-11-28, the rubric PDF path (grade-linear-1-pdf, LA1): the transcription lost nothing (the judge compared it word
  for word with the pedagogical package in every disputed section; 100 error rows in both). Round 1, 10 works: 7
  matched the settled grade, and 0762 8ב was right where both earlier skills had erred. The miss: 0232 8א, three
  points on one line priced as "did not show they are not on a line" (−1 instead of −4): the grader never computed it.
  Skeleton fix: compute a checkable claim on the student's own numbers before choosing the row; a missing step is
  tagged in the step's own words, not by another section's row.
- 2026-11-28, the manual queue measured against people (LA0, 1,099 works, 33 queued = 3%; a TA approved all 33).
  Of the 30 with a grade, the system's own grade was within 2 points of the TA's in 26 (10 identical, mean gap 1.2).
  The queue's reasons: which of two rows applies (most), a symbol read two ways, a mistake no row names, and 3 works
  photographed as one long page (259 px wide at MAX_SIDE: unreadable; one got 100 where the TA gave 92). Fixes: the
  engine cuts a page more than twice as tall as wide into about-A4 pages on blank rows (`grade.split_tall`, in
  `submission_pdf`, so grading, the marked PDF and the site agree); the rules' decision order (סדר ההכרעה): the row
  whose condition matches the page most literally, then the smaller deduction; a reading by what the student did
  with it next, then in the student's favour; a mistake with no row by the same mistake's row elsewhere; one number,
  no range; a self-check of every deduction before answering.
- 2026-11-28, decisive round 1 (the 32 queued works + 8 controls, agents, grade-linear-0): queue 32 → 0, but against
  the TA the mean gap rose from 1.2 to 2.2, always upward (46 sections above the TA, 28 below). "The smaller
  deduction when tied" and "in the student's favour" were wrong: the TAs took the row that names the mistake even
  when it deducts more (11ג: set equal to a point, same parameter), deducted a conclusion not written (A=B after one
  inclusion, "ℝ" for A∩B) and gave nothing for a computation whose result cannot be seen. Fixed in the decision
  order; never infer a tie-break from which way people moved the bot without reading their notes.
- 2026-11-28, decisive round 2 (the 30 works with a TA grade): queue 0, mean gap to the TA 2.2, now downward (-1.1).
  The same work graded in rounds 1 and 2 differed by 2.4 on average: the gap is mostly a grader's own noise. The
  bias left: two deductions in one section for one mistake (a wrong pair, then the A≠B it cost; 11ג in 12 works).
  Rule 6 of the decision order: one mistake, one deduction; a missing conclusion is deducted only by its own row.
- 2026-11-28, decisive round 3 (rule 6 added; the 12 works furthest from the TA in round 2): queue 0, mean gap to the
  TA 4.3 -> 2.4, the size of a grader's own run-to-run noise; 0427 76 = TA (85 in round 1, 72 in round 2). The one
  large gap left (0954, 5 points) is a section where the TA gave 8/8 against the rubric's row.
- 2026-11-28, critics loop on marks and notes (references/layers.md now routes every finding). Round 3, 4 critics on
  12 works: 83 findings (rules 44, engine 35, rubric 2, course 2), about 12 of severity 3. Fixed in the rules (what
  "שגוי:" quotes, no answer for a comprehension mistake, "ראו הערה" only to the same mistake, the box on the mistake
  itself, a self-check of repeated form errors and of the final answer against every row) and the engine ("ב-(-1)",
  dots and number lists in right-to-left text, "שימו לב" from the marks). Round 4, the 6 works the critics hit
  hardest: 13 of 13 regression cases pass, queue 0, gap to the TA 2.2 with no lean (-0.2); 2 critics: 33 findings on
  6 works (5.5 a work, was 6.9), 2 of severity 3. Left: the ✓ above its section (the section's first-line box from
  the grader, with the zoom pass off), a dropped term priced by cause or by outcome (decision step 7 added), and two
  rubric questions (a general pair: -3 or -6 in 11ג; a row for "ℝ" in 12ד). A critic's claim about drawing is
  checked by rendering before it is fixed: "math drawn reversed" was a misreading, "6, 7, 8א" reversed was real.

## 2026-11-28/29: the pilot on LA1 (a rubric PDF in, 5 works the team graded as the reference)
- Round 0 (agent grader, no zoom): 9 points off the team over 5 works; 2 judges: the team right in 7 of 10 gaps.
  Two rules causes: a row for a wrong point priced a slip in a helper difference vector (decision step 8), and
  "missing" written without searching the section, words included (step 9). After them: 2 points off, 5/5 cases.
- Cost: the skill's own Claude grading step by step = $1.6-2.4 a work (25-48 turns re-reading the conversation). `run.py
  grade` sends the system's one request ($0.38-0.47); a Sonnet operator ($0.17) instead of Opus ($0.63) gave the
  same grades. Total $0.64 a work, the system's $0.62.
- The reference can be wrong or one of two valid readings: G.6 "the first time in the assignment" was taken at 11ב by
  the pilot and at 13ג by the team, the same total. Judge by the rubric, not by the reference.
- Still open: 0250 15א (the solution not checked in the unused equation): -2 in r0/r1, 0 in r2/r3 (grader noise).

## 2026-12-01: decisions the rubric cannot carry (the package of LA assignment 4)

- The pedagogical team's README for the technical team listed 11 items "the rubric does not solve: the code
  overrides what it says, or does not read it". Six were skeleton defaults the team had decided against
  (pointer notes, manual review only for an unreadable part, a long page cut and graded, the scan note as a
  small mark, the word "מבחן", dark pages as they are). They are now grading options, standard in every new
  skill (`SKILL.md`, "The standard rules"). Lesson: when a package says "the code overrides the rubric", look
  for the sentence in `SYSTEM` or the function that does it, and make the decision an option; a note in the
  rubric loses to a sentence in the rules that says the opposite, and to code that rewrites the answer.
- The same sentence can live in three places: the rules (`SYSTEM`), the course rules sent with every rubric
  (`universal-rules.json`: "ראו הערה בסעיף X") and the code (`see_first`). An option that changes one and not
  the others leaves Claude with two instructions. Change all three (`options.fill`, `options.course_rules`, the
  code path) and test each.
- Two items were already done and only needed their numbers checked (`per_question = "any"`: 100 / 100 / 67 /
  33 / 0 for assignment 4; pages are rendered with PyMuPDF, never `pdftoppm`). Check before building.
- Not built: turning a page that lies on its side before reading (it needs a way to know which way is up).
  Until then such a work is graded as it is and gets the technical note. Not measured yet on real works: how
  many works the range rule sends to a person. Measure it on the first sample of a new skill and say the number.

## 2026-12-01, round 2: what the first rounds of grade-linear-4 showed

- Points deducted with no mark for them (0664: 3 lost, the marks explained 1) were hidden, not fixed:
  `deduct_tags` only dropped the "-N". The rule in `SYSTEM` ("the marks of a section add up to what was lost")
  was never enforced. A rule Claude must keep and the code can check is checked by the code: the code asks Claude
  once to fix exactly those sections, and sends what is still wrong to a person (`sync_marks`). It costs one more
  request, only for a work that needs it. How often that is on real works is not measured yet: count it in the
  first sample of every new skill and say it with the cost.
- A remark on drawing ("the notes are centred") is checked against the code before anything is changed: here the
  notes were already right-aligned, and a test now holds every line to the same right edge. When the person still
  sees it, ask for the work and the page: on a rotated page the note's backdrop and its text can part.
- Adding something to the grade page takes room from everything under it, and the lower part shrinks silently
  until it cannot be read (the technical note cut the list of deductions to 4 points of height in a work of 22
  sections). After any change to the grade page, look at page 1 of a work with many sections and many deductions.

## 2026-12-01, round 3: the lecturer read five works of grade-linear-4

- Six remarks, none on arithmetic: a point deducted for the "direction" of a statement that is an equivalence
  (twice); a note of "the full explanation" on a right answer; a recommendation of another method on a right
  answer; a correction that proposed a notation the course does not use ("R2-R1=R2"; the course writes an arrow to
  the row that changes); a note the lecturer could not follow (a chain of arrows). The judges had passed all of
  them: they compared the notes with the rubric, not with the mathematics. Now `brief-notes.md` goes into every
  judge's brief, and the rules of a new skill say the same to the grader (`sound_notes`).
- Where the rubric's own row says what the wrong note said (a row on the direction of an implication), the
  grader was obeying it: report the row to the pedagogical team as a question, with the lecturer's sentence.
  Never change the row yourself, and never leave it for the rules to override quietly.
- "The notes are not right-aligned": in the works as they are now every line of a note ends at the same right
  edge (measured on the ink, under 1 point), and a test draws the lecturer's own examples and measures it on
  Windows, Linux and macOS. The screenshot that showed lines 14 points apart was of an earlier round. When a
  remark on drawing cannot be reproduced, say so and ask which file it was seen in; do not "fix" what is right.
- Four of the five marked PDFs were pictures (a file over the size limit is flattened, `mark_pdf`): their notes
  cannot be searched or measured. Judges read such pages as images.
- "Fix the alignment to the right" turned out to be the arrow. Every note with "⇒" between Hebrew words was
  drawn with the arrow pointing right, back at the words before it, so "invertible ⇒ only x=0" read as its
  converse: the very "direction" the same notes deducted for. Brackets were mirrored in right-to-left text,
  arrows were not. Now an arrow standing between words is mirrored and drawn long (`rtl._flow_arrow`); an arrow
  inside a left-to-right expression is left alone. A remark on how something looks may name the wrong cause:
  draw the person's own example before and after, and show it to them.
- Many trials cost nothing when they need no Claude: the 7,329 distinct notes the grader really wrote in LA3
  (16,143 in all) were laid out at four widths each, 29,316 trials, and checked by rule (a set seen whole, a
  bracket never closing before it opens, a minus before its number). One real fault came out, in 814 notes:
  "{ … | t∈ℝ}" was drawn "{| t∈ℝ … }". A handful of invented examples had not shown it. Before changing how
  text is drawn, run the real notes through the rule checker, and look at a gallery and at one dense real page
  before and after (a saved grading drawn again, never a new grading).
- A look that costs room is paid for on the student's page: indenting the lines under a label made notes of
  three lines into four, and they covered more handwriting. It was dropped; the labels' equal width gives the
  column without it. Count the lines before and after any change to a note's look.
- Reading a rendered Hebrew image back as text is unreliable for mixed directions (a vector "(0 1 -1|2)" was
  read back reversed although it was drawn right). Check direction on the layout's pieces, or on a large
  crop of one note, not on a transcription of a whole page.

## 2026-12-02, round 4: five gaps the pedagogical team found in the skeleton, and a work graded 0 for being "empty"

- The five gaps (the box on the wrong one of several similar matrices; one mistake under many wordings; who goes to a
  person; every mistake marked with a note; the note the first time, in a fixed order) had all passed the judges of
  rounds 1-3. The judges compared points with the rubric; nobody was asked whether each box sits on the very thing
  its note is about, or whether a mistake with no deduction was marked at all. A question no judge is asked is not
  checked: `brief-marks.md` now asks it, with five counts that are compared between rounds.
- "The same mistake in different wordings" had a cause in the code, not in the grader: `rubric_rows` knew only
  tables whose first column is "טעות", and the pedagogical team's format starts with "מזהה". For LA1 and LA3 it read
  0 rows, so no tag was ever snapped to its row: LA3 has 968 wordings for 153 rows (417 used once), LA1 558 for 126.
  When a remark describes what the grader "does", first check what the code gave it to work with.
- A rule a program can check is checked by a program before a judge or a person sees the work (`scripts/gate.py`).
  On its first run it found, at no cost, a point deducted with no row (LA3 0084 10א) and two mistakes in free words.
- A work whose handwriting was stored as ink annotations reached the grader as blank squared paper and got 0 "for an
  empty file" (LA3 0595; 5 works of 1,063, and 7 and 5 more waiting in LA2 and LA4). `insert_pdf` drops annotations
  written inline in the page's `/Annots`; the copy is now compared with its source and a page that lost its ink goes
  in as a picture. A grade of 0, or "not found" in every section, on a file that is not empty is a fault of the
  pipeline until shown otherwise: look at the page the grader was sent, not at the student's file.
- Round r4a, measured (LA3 5 works, LA1 5 works, 3 judges): 109 of 110 sections by the rubric in LA3; 88 of 90 boxes
  on the very thing their note is about, none on the wrong one of several matrices; the first-time deductions in the
  first section by order in all works; no work sent to a person; grades within 2 points of the earlier grading.
  The two wrong boxes had a right anchor and were moved by the close-up onto other writing (0552 13ב, 0512 9א): a box
  whose close-up reads something else than its anchor now goes back where the grader put it (checked on 0552).
- What a work costs, and what does not make it cheaper (LA3, Opus, the system's path with no operator): about
  $0.02 a page to read it, $0.40-0.70 for 20-35K output tokens (mostly thinking), $0.10-0.45 for the zoom pass
  (about a cent a mark), and $0.3 more when the marks do not add up and Claude is asked again. A work of 9 pages
  cost about $0.75, one of 23-26 pages $1.0-1.4; LA1 (14 sections, 6-8 pages) $0.5-0.65. Tried on the same works:
  medium effort instead of high: 10-28% fewer output tokens, the same grades, about 8% of a work's cost; Sonnet as
  the grader: 55-60% of the cost, but 14 of 110 sections differed (13 of them more lenient) and 71 marks where
  Opus wrote 90: not good enough; Haiku for the zoom pass: 65K output tokens and $1.95 where Sonnet takes $0.11;
  Sonnet at medium effort for the zoom: 15% cheaper and 5 of 11 boxes elsewhere. So the model and the zoom stay;
  the next things worth measuring are a smaller page image for pages written on a tablet (41% of the page tokens;
  it failed on phone scans) and a shorter answer for a part with full points.
- The smaller page image, measured properly (12 tablet works of LA3, each graded twice with the same rules: side
  1568 and high effort against side 1200 and medium effort; an Opus judge settled what differed): the grade request
  cost $0.60 instead of $0.83 a work (28%; about 21% of the whole work with the zoom). 247 of 264 sections the same;
  of the 17 that differed the page backed the full-size grading in 7 and the cheap one in 7, and 3 hung on rubric
  wording. But the cheap grading wrote 179 marks where the full one wrote 197, and of 12 marks it lacked in three
  works 10 were real mistakes; and once it read "3x₁+5x₂=30" as "3x₁+3x₂=30", which cost that student 3 points in
  two sections. So 1200 is not good enough on tablet pages either: the grade holds, the notes and one reading in
  twelve works do not. Not measured apart: medium effort alone at full size (3 works earlier: same grades, as many
  marks, about 8% cheaper). A paired run (the same works, both ways, a judge only on what differs) cost $17 for the
  gradings and answered what three unpaired works could not.
- Round r4b (the three LA3 works and the one LA1 work the fixes touched, graded again): the gate clean in all four,
  70 of 70 boxes on the very thing their note is about (88 of 90 before), the two boxes the close-up had moved are
  where they belong. Still there, all in the engine's placing of notes on a dense page: 4 notes over handwriting,
  one over the printed question, three notes nearer another box than their own with no line to theirs. And the
  grader used G.15 (the rubric's paragraph on what to do with no row) as the row of a deduction in two works: an id
  is not a mistake row only because it has an id.
- The factory's own rounds wasted money the grading does not: five works started together each wrote the rules and
  the rubric to the cache ($0.32-0.39 a work), and every work paid $0.16 for an operator that only runs three
  commands. `bench.py run` now runs the first work alone; when asked what a work costs, say the cost of the system's
  path, not the round's.
- "Every mistake marked" is mostly already there in a rubric with note rows: LA3 had 9-25 marks a work before and
  after, half of them notes with no deduction. On the densest page (four matrices, six marks) a note covered part of
  the next matrix, and the judges found three notes drawn over writing or over the printed question. Look at the
  densest page of the sample after any rule that adds notes.
- A rule with several kinds under one id cannot be checked by its id (LA1 G.6: a point without brackets is a note
  only, a missing t∈ℝ deducts the first time, both marked "G.6"): the gate skips it and the marks judge checks it.
  A rubric that gives each kind its own row (LA3 21.8, H.1, H.3) can be checked by the gate.

### r4c, the same day: where a note goes on a crowded page (engine)
- **Why notes sat on handwriting:** the note was tried only where it touches its box and in the margins, at one
  size. With large tablet writing (`hand_scale` 1.4) every such place was written on, and a divider or a badge made
  the written place the cheapest. Now: free paper anywhere near the box, and the same note at 85% and 72%.
- **A pasted photo is not free paper.** A tablet work carries the photo of the printed question; its blank parts
  pass the ink mask. The PDF's image list does not help (the photo is cropped in the app, graph paper is a tiled
  picture): `Ink.pasted` finds it by the shade of its paper. An ordinary scan has none.
- **Redraw before re-grading.** A placement change is checked first by drawing the marks of an earlier round again
  (`graded.json` holds them, no Claude), with the note size forced large; only then two real works.
- **G.15-like rows:** a rubric paragraph that says what a mistake with no row costs is a legitimate row for a
  deduction. A judge that counts it as "no row" is told so in its brief.
- **Measured (0084, re-graded):** 0 notes on handwriting, 0 on the photo of the question (r4b: 2 and 3).

## 2026-12-05: math notation in the notes (Nadav's request, engine)
- **The fonts were never the problem.** The notes are drawn by `rtl.write` (TextWriter, Arial plus Segoe UI Symbol
  for what Arial lacks), which draws I₂, A⁻¹, Aᵀ, aᵢⱼ, ℝ³, ≠ correctly; Nadav's warning (Helvetica draws I₂ as "I·")
  is about `insert_text` without a font file, which the notes do not use. What kept "A^-1" on the page was the
  grader's own instruction ("plain text, no indices").
- **Now:** the grader writes ^ and _ (A^-1, I_2, a_ij), and `grade.plain` turns them into A⁻¹, I₂, aᵢⱼ through
  `grading/mathtext.py`, all or nothing per exponent or index, and only with characters a font here can draw.
  a_{i,j} stays as written (no subscript comma in Unicode). Not `insert_htmlbox` with <sub>: its bidi reversed
  minus signs in Hebrew lines before (`rtl.py`, 2026-11-13).
- **Judges:** A⁻¹ against A^-1 is the same note, not a wording difference. The close-up (`locate.matches`) compares
  both through `mathtext.flat`.

## 2026-12-07: stage A, the safety net in the gate (no API)
- **The team's decisions:** the doubt limit is 3 points over the whole work, final; fewer works to a person than
  today all the same (target 5% of a round); notes must not read as AI (no long dash, stock phrases, emoji).
- **A grade of 0 on a written file blocks the work.** `safety.py` compares the student's ink (annotations drawn)
  with the ink on the marked page (red marks left out). Before, the gate caught only a work where every section was
  "not found"; a work with one page lost, or a grade of 0 with some sections found, went through.
- **The fallback is a flat copy**, not a fix in place: every page drawn as displayed into a PDF of pictures,
  /Rotate 0, CropBox = MediaBox (`safety.flatten`, `bench.py --flatten`). When the flat copy grades right, the
  skeleton needs the same at its input: a finding of layer `engine`.
- **Calibrated on one real work** (an LA2 tablet work the team had seen go out empty, made by PDFium): every
  page's writing and the pasted question sit in inline `/Stamp` and `/Ink` annotations (`/Annots [<<...>>]`);
  without them the page is bare squared paper. `page.annots()` does not see inline annotations at all, so they are
  now read from `/Annots` itself. The first thresholds missed it: at 36 dpi and a cut at 110 the 0.9 pt pen gave
  35-74 pixels a page, under `WRITTEN`. Now 72 dpi and a cut at 200: 4,000-10,000 pixels a written page, 0 on the
  squared paper. On this work the gate gives: `inline_annots` and `ink_in_annots` on all 4 pages; a copy made with
  `insert_pdf` (the system's way) keeps 0 pixels on every page, so `ink_lost` ×4 and `zero_with_ink`: blocked. The
  flat copy keeps 105-108% of the ink in the page itself (anti-aliasing at 200 dpi), no annotations, no finding, and
  grows 868 KB → 1,070 KB.
- **Still not calibrated:** `INK_KEPT` 40% against a pale phone photo, and the unit and page of a mark's box (no
  real `graded.json` seen yet). Check them on the first real round.
- Two saves of the same PDF are not the same bytes (the ID and the date change): identical files mean a copy of
  the student's own file, and an identical page hash may only be the printed question every student pasted.

## 2026-12-07: stage B, the long rubric (prompts and briefs, no API)
- **Why details slip in a long rubric:** the grader reads the rules, the course rules, the whole rubric (LA3: 22
  sections, 153 rows) and every page in one request, and the general rules had no stated rank against a section's
  own row (G.15 used as a deduction row, 2.12). The factory cannot split the grader's request without the system;
  it can rank (precedence in `course-decisions.md`), point (the checklist of easy-to-miss rows), and split the
  judges by section groups so the check does not have the same blind spot.
- **Not measured yet:** whether the checklist in `הערות לבדיקה.md` lowers the misses of 0-point rows and fixed notes
  (4 of 5 works on LA1, 27.11). Measure it on the first long rubric: the same works with and without it, the
  judges counting only those rows. Splitting the grader's own request per question is a work order for the
  skeleton only if this is not enough (it multiplies the page tokens).
- **Words and math together (the team, 7.12).** A student who computes right and concludes wrong in words (or the
  other way round) did not understand; a grader that reads only the math gives full points, and one that misses a
  "לא" deducts for a right answer. Now in `course-decisions.md` for the grader and in both judges' briefs as a
  severity 3 question. Not checkable by a rule: count such findings per round and write the number here.

## 2026-12-07: the team's math notation, and drawing it
- The team decided every expression in a note is KaTeX LaTeX (`math-notation.md`), with matrices as matrices. The
  system draws notes as plain text on one line (`rtl.write`), so LaTeX would reach the student raw: the standard is
  useless without a renderer. Nothing here renders LaTeX (no LaTeX, no KaTeX, no matplotlib), and installing one on
  every teammate's computer is a cost, so `mathrender.py` draws the standard's own subset with PyMuPDF: boxes for
  text, scripts, fractions, grids (pmatrix, vmatrix, array with bars, cases), arrows with a stacked label.
- Found while drawing it: a Bezier drawn with `Shape.finish()` is closed by default (`closePath=True`): every
  parenthesis came out doubled. And `"" in "()"` is True in Python: an array with no delimiters got parentheses.
- Read direction on the pieces, not on the picture (again): "-3, לא 3" looked like "3-," in the image and was
  drawn right; the list of pieces showed it.
- Before: `notetext.clean` flattened LaTeX to Unicode on one line (a_{i,j} broke, \frac{1}{2}x read as 1/(2x), a
  one-backslash row separator after JSON decoding kept the matrix raw). Now `normalize` keeps the LaTeX and fixes
  only what needs no guess; `plain` is the fallback.
- The team also asked for a short hyphen where a dash is needed, never a long one.

## 2026-12-07: the row operation points at the row that changes
- The first version of the notation standard wrote `R_2 \to R_2 - 2R_1`; the team corrected it (7.12): the course
  writes R2−2R1→R2, the arrow pointing at the row that changes. The gate reports the other way (`reversed_row_op`)
  and `notetext.normalize` turns it round (the row on the left of the arrow appears again on its right: no guess).
- The renderer drew a minus in math as a hyphen, too short next to a plus: it is now a minus sign (U+2212).

## 2026-12-07: seven hw2 works the team flagged, through the ink guard
- 0585, 0718, 0808: the real ink bug. Every stroke in inline `/Ink` and `/Stamp` annotations, none in the page's
  content. They were graded again (the upload batch's "3 re-graded works only"), and the marked PDFs now hold the ink.
  A copy made the old way (`insert_pdf`) has 0 ink on every page, and `final_check` blocks all three
  (`ink_lost`, `zero_with_ink`); `normalize` keeps 4,141-14,589 dark pixels a page.
- 0120, 0710, 0851, 0899: no ink lost (the original's ink is all in the marked PDF, and the files in the upload ZIPs
  are byte for byte the folder's). Each is the whole work on one page; the system did not grade them, by the
  course's rule. But the gate skipped not-graded works altogether: lost ink called "a poor scan" would have passed.
  Now the ink of a not-graded work is checked, and its reason against the file: 0120 (a vector tablet page, ratio
  1.92) and 0710 (an app's export, 1.78) read "scan quality", 0899 (dark mode, fine by the course) "scan with an app".
  The team then decided: the whole work on one page is not graded, however tall the page (0120 and 0710 rightly so).
- Twelve ordinary works of the round: no finding, except 0900, whose writing is in inline `/Ink` too, and whose marked
  PDF kept it: the same risk, met by the re-pull.
- `rubric_lint` on the installed rubrics: dates (1.12, 4.12) and ids defined in running text are not references; a
  cell holding only a work number ("0160") was read as the row's points, now not.

## 2026-12-07: three random works graded, and our layer on them
- hw2 0299, hw2 0229, hw4 0884 through `ink_guard.normalize` (clean files: every page kept as it was), then the
  installed graders (the fast way, one request a work), then the gate, `normalize`, `mathrender` and `tighten`.
- Grades: two works matched the system's grades section by section; the third differed by 2 points in one
  section (4ב). 0884 answered only questions 2 and 4; its page 3 (question 4's general derivation) had no mark, so the
  grader asked for `--all-pages-read`, as its procedure says.
- What it found in our layer, all fixed:
  - A mark's box is in thousandths of the page, not PDF points: the gate called 6 of 11 boxes of 0299 "off the page".
  - `not_found_with_ink` blocked 0884, a work that answered 5 of 17 sections: now only when most written pages carry
    no mark too (what a grader that saw blank pages leaves).
  - `tighten` shrank boxes in dense writing to a fragment (a whole fraction became "1-α"): the expression joins its
    neighbours into one blob running out of the box. Now the box stays when the ink dropped inside it outweighs the
    ink kept. On these works the zoom pass's boxes were good already; `tighten` is a net for loose boxes, not more.
  - `mathrender` scrambled notes in plain Unicode (the old rules): only numbers and Latin words were left-to-right
    islands, so "R1-R2/α→R1" came out "R1→α/R2-R1". Now a stretch with no Hebrew letter between strong signs is one
    island, as in Unicode's bidi rules.
  - `normalize` put a $ around a negative inside brackets ("(1 0 | 3 -1)") and cut the expression: now only a
    negative standing alone in the sentence. And "A^-1" outside $ becomes $A^{-1}$.
- Notes that break the standard: 10 of 81 before `normalize` (bare negatives; row operations outside $), 4 after,
  all row operations in plain text that are now drawn correctly. The grader still writes the old way: the rules are
  not connected.

## 7.12 - hw2 0389 and 0131 redrawn (notelayout + notetext + mathrender)
- "Still not math notation" (A^-1 raw): it came from the system's current drawing, not from the grader's text.
  `normalize` now upgrades plain math to LaTeX, including Unicode indices (R₂, A⁻¹; ¹²³ are Latin-1, not U+207x).
- Two direction bugs found only by reading character positions, not by eye: "R₂−R₁→R₂" lost its last ₂ to
  the left (subscripts missing from the island's end class), and "(המטריצה ללא ...)" kept an unmirrored bracket
  (a bracket alone was taken as a left-to-right island). Both fixed and tested.
- Many notes on one page: placed together with `notelayout`, numbered list at the foot when there is no room.

## 7.12 - hw5 0034 (one point too many off in 15א)
- 15א: ‏-1 on "criterion missing" for a full row reduction with "ולכן ... קיים פתרון יחיד". The rubric names the
  criterion twice ("או דירוג מלא" in the steps, "מוביל בכל עמודה" for the reduction route and 15א.0); the grader took
  the strict one. Team decision: a full reduction with a conclusion is the criterion (course-decisions.md).
- 6א: the "חסר" dashed box was a tiny box on blank paper next to the student's frame; the rubric places it right
  after the section's last line, or on the example itself.
- New drawing: an arrow at the edge of an island next to Hebrew ("det(A)=0 ⇒ קולינאריים") pointed away from the
  conclusion. Islands now start and end on a letter, digit or bracket; the arrow is mirrored with the Hebrew.

