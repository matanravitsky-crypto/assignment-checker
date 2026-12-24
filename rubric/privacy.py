"""פרטים של אדם בטקסט שתפקיד של Claude כתב (Ruling C5, T8-scrub): הפונקציה האחת של החלק, לבנייה (`build.py`) ולמה שיבוא
אחריה (Tasks 10, 11).

`scrub(text, names)` מוחקת רק את מה שנמצא: כל שם מ-`names` (השם המלא, בכל רווח בין המילים, בלי הבדל בין אותיות גדולות
לקטנות; השמות של העבודות שנקראו, `grade.student_names`), כל כתובת מייל וכל רצף של 8 ספרות ויותר (מספר זהות; אותו כלל
ש-`dilemmas` מסרבת לפיו ב-Dilemmas.json). שום דבר אחר בטקסט לא זז: רווחים, הזחה של רשימות Markdown, שורות ו-LaTeX
נשארים כמו שהם. טקסט שאין בו כלום מאלה חוזר בייט בבייט.
"""
from __future__ import annotations

import re

PERSONAL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+|\d{8,}")     # an email, or a run of digits as long as an ID number


def _names(names) -> list[re.Pattern]:
    """הארוך קודם ("Dana Levi Cohen" לפני "Dana Levi"), ובשווים סדר קבוע (לא סדר של set), כל רווח בשם = כל רווח בטקסט."""
    clean = {" ".join(n.split()) for n in names or [] if isinstance(n, str) and len(n.strip()) >= 2}
    return [re.compile(re.escape(n).replace(r"\ ", r"\s+"), re.IGNORECASE) for n in sorted(clean, key=lambda n: (-len(n), n.lower(), n))]


def scrub(text: str, names) -> str:
    """`text` בלי השמות, המיילים ומספרי הזהות שבו, ובלי שום שינוי אחר."""
    if not isinstance(text, str) or not text:
        return text
    text = PERSONAL.sub("", text)             # first: "Dana Levi dana.levi@x" must lose the email whole before a reversed name eats half of it
    for name in _names(names):
        text = name.sub("", text)
    return text


def scrub_all(value, names):
    """`scrub` על כל מחרוזת בתוך dict/list (המפתחות כמו שהם)."""
    if isinstance(value, str):
        return scrub(value, names)
    if isinstance(value, list):
        return [scrub_all(v, names) for v in value]
    if isinstance(value, dict):
        return {k: scrub_all(v, names) for k, v in value.items()}
    return value
