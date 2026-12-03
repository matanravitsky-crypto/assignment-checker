"""The zoom pass keeps a box on what its anchor quotes, and inside its own part (LA4, round r15/r16, 2026-12-02)."""
from grading import locate
from grading.grade import Mark


def mark(anchor: str, text: str = "שגוי: -2", part: str = "4ב", page: int = 4, y: float = 500) -> Mark:
    return Mark(page, 560, y, 600, y + 20, text, part=part, deduct=2.0, row="4.1", anchor=anchor)


def test_a_similar_matrix_is_not_the_one_the_anchor_quotes():
    # 0664 4ב: the anchor's row, and the matrix of 4ג the box moved onto twice
    m = mark("המטריצה האחרונה בסעיף 4ב, אחרי R1-2R2=R1, שורה 1: 1 0 0 | 1 -2")
    assert not locate.fits(m, "1 0 | 1 2 0", locate.WRONG_LINE)
    assert locate.fits(m, "1 0 0 | 1 −2", locate.WRONG_LINE)


def test_a_sign_counts():
    m = mark("שורה 2: 0 1 -3 | 5")
    assert not locate.fits(m, "0 1 3 | 5", locate.WRONG_LINE)
    assert locate.fits(m, "0 1 −3 | 5", locate.WRONG_LINE)


def test_a_row_operation_is_not_the_entries_of_a_matrix():
    # 0664 4א r16: the note on the notation of a row operation, moved onto "-1, 1" inside a matrix
    m = mark("R2-R1=R2", text="הערה: פעולת שורה כותבים עם חץ", part="4א")
    assert locate.fits(m, "R₂−R₁=R₂", locate.WRONG_LINE)
    assert not locate.fits(m, "-1 1", locate.WRONG_LINE)


def test_an_anchor_with_few_numbers_is_checked_as_before():
    m = mark("a≠0 , a≠1", text="חסר: A^-1", part="2ג")
    assert locate.fits(m, "a≠0, a≠1", locate.WRONG_LINE)


def place(label: str, page: int, y0: float) -> Mark:
    return Mark(page, 900, y0, 980, y0 + 25, label)


PLACES = [place("4א", 4, 30), place("4ב", 4, 330), place("4ג", 4, 590)]


def test_the_part_of_a_height_is_from_its_start_to_the_next():
    assert locate.part_at(PLACES, 4, 500) == "4ב"
    assert locate.part_at(PLACES, 4, 690) == "4ג"
    assert locate.part_at(PLACES, 5, 100) is None  # no start on that page: cannot tell


def test_side_by_side_parts_are_not_told_apart():
    assert locate.part_at([place("8א", 2, 100), place("8ב", 2, 110)], 2, 300) is None


def test_a_box_moved_into_another_part_goes_back():
    old = mark("1 0 0 | 1 -2", y=500)
    new = mark("1 0 0 | 1 -2", y=680)
    assert locate.stay_in_part([new], [old], PLACES) == [old]


def test_a_box_moved_inside_its_part_stays():
    old = mark("1 0 0 | 1 -2", y=500)
    new = mark("1 0 0 | 1 -2", y=420)
    assert locate.stay_in_part([new], [old], PLACES) == [new]


def test_a_moved_box_remembers_where_the_grader_put_it():
    m = mark("x=0", text="שגוי: x=0", y=500)
    crop = locate.Crop(i=1, mark=0, page=4, area=(0, 400, 1000, 600), png=b"", size=(1000, 1000))
    out, moved = locate.apply('{"boxes": [{"i": 1, "found": true, "x0": 100, "y0": 100, "x1": 300, "y1": 200, "read": "x=0"}]}',
                              [crop], [m], Mark)
    assert moved == 1 and out[0].before == [560, 500, 600, 520] and out[0].anchor == m.anchor


def test_a_close_up_stays_around_its_box_when_rounding_leaves_it_a_hair_short():
    # 0664 2ג: 301.29-323.63 grew to 179.99999999 of 180, and the crop went to the bottom of the page (820-1000)
    a, b = locate._band(301.29113730600864, 323.62778422283026, 60, 180)
    assert a <= 301.3 and b >= 323.6 and abs((b - a) - 180) < 1e-6


def test_a_band_at_the_edge_of_the_page_keeps_its_size():
    assert locate._band(5, 10, 20, 180) == (0, 180)
    assert locate._band(990, 995, 20, 180) == (820, 1000)
    assert locate._band(100, 600, 60, 180) == (40, 660)


def test_a_condition_is_not_the_row_of_a_matrix():
    # 0809 2ד: the row "0 α²+2α−1 0", and the box moved onto "α≠0, (α²+2α−1≠0" lower on the page
    m = mark("המטריצה השלישית בסעיף, שורה 2: 0 α²+2α−1 0", text="שגוי: α²+2α−1", part="2ד")
    assert not locate.fits(m, "α≠0 , (α²+2α−1≠0", locate.WRONG_LINE)
    assert locate.fits(m, "0 α²+2α−1 0", locate.WRONG_LINE)
    assert locate.fits(mark("α≠0 , α≠1", text="חסר: A^-1", part="2ג"), "a≠0, a≠1", locate.WRONG_LINE)
