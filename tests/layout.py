"""The data folder's layout in the tests: <root>/<year>/<semester>/<course>/<assignment>.

A course is named everywhere (the site, the statistics, the tasks) by its id, the path "2026-2027/A/Linear Algebra"
(`paths.course_id`), so a test that builds `root / COURSE / HW` or passes `COURSE` to the dashboard uses the id.
"""
PERIOD = "2026-2027/A"                      # year/semester
LINEAR = "Linear Algebra"                   # a course's folder name (what the lecturer's details call it)
DISCRETE = "Discrete Mathematics"
LINEAR_ID = f"{PERIOD}/{LINEAR}"            # the course ids of the two courses in PERIOD
DISCRETE_ID = f"{PERIOD}/{DISCRETE}"
