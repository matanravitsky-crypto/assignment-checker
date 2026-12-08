# The ink guard in the system: where to connect it (not connected yet)

`scripts/ink_guard.py` is ready and tested (`scripts/tests/test_ink_guard.py`, and one real LA2 tablet work,
2026-12-07). The team decided to connect it to the system later; until then the factory uses it in its own rounds
only (`bench.py --flatten`, the gate). This page is the work order for the day it is connected: the engine layer
(`layers.md`), checked on a second assignment like every skeleton change.

## What it fixes (measured on the real work)

The work was written on a tablet (PDFium): every page's handwriting and the pasted question sit in inline `/Stamp`
and `/Ink` annotations (`/Annots [<<...>>]`). `insert_pdf`, which builds the one PDF the grader reads, drops them:
ink per page after the copy 0, 0, 0, 0; the grader saw squared paper and gave 0. With the guard first, the same
copy keeps 7,216 / 4,808 / 10,736 / 4,296 pixels (the student sees 6,824 / 4,457 / 10,061 / 3,979).

## The three places

| # | When | Call | In the system (names from `layers.md`; check them in the code) |
|---|---|---|---|
| 1 | The submission is taken from Moodle, before anything reads it | `ink_guard.normalize(files, <work>/normalized.pdf)` | first line of `grade.submission_pdf`: everything after it (`split_tall`, rendering, `mark_pdf`) reads `normalized.pdf`. Keep the student's files as they are, beside it |
| 2 | `normalize` raises `InkLost` | the work is not graded | the work goes to a person with the reason ("דיו שלא ניתן לשמר, עמ' N"); never graded from a page without its ink |
| 3 | The end of the run, every work, before upload or return | `ink_guard.final_check(<student files>, <graded.pdf>, graded_json)` | after `mark_pdf`, before `moodle/grades.py` uploads or the skill returns the PDF. `blocked`: not uploaded, not returned; graded once more from `normalized.pdf`; blocked again: to a person with the findings |

Step 3 runs on every work, not only on grades of 0: a page whose ink did not reach the marked PDF is blocked
whatever the grade. It costs about a tenth of a second a page and no API.

## What it costs and changes

- A page with an annotation, a /Rotate or a CropBox becomes a picture at 200 dpi (A4: 1654 x 2339 px, above the
  1568 px the grader reads). Any other page is copied as it is: an ordinary scan is not touched.
- The file grows (the real work: 868 KB to 1,070 KB).
- Grades, marks and the zoom pass then work on exactly the page the student sees: rotation and CropBox are gone
  before anything measures a coordinate (the cause of notes that "fall off" a rotated page, `lessons.md` 1.12).

## Tests to run after connecting

1. `py -3 -m unittest discover -s <factory>/scripts/tests` (the guard alone).
2. The system's tests (`python -m pytest`).
3. The works known to have lost ink (LA3 0595 and the 5 of 1,063; the 7 in LA2 and 5 in LA4 that were waiting):
   graded again, none with 0 for "an empty file", and `gate.py` with no `ink_lost`.
4. Five ordinary scanned works graded before and after: the same grades (their pages are copied untouched).
