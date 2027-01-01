"""The closing checklist of an assignment with instructions of its own (calculus_rules.SHEETS), asked for by the team on
2026-12-30: before a work is finished, every row of the rubric was looked at. The answer opens with one line for every row
(does it apply, and what is written in the work), so the marks are written from the list and not from memory; then the code
goes over the list itself. Rows that were skipped, and rows that apply and have no note on the work, are asked about once
more, and what is still open goes to a person."""
from __future__ import annotations

import json
import re

GENERAL = ("K", "N", "P")   # the rubric's rows for every section; G, R and W are rules, not rows
_ROW = re.compile(r"\|\s*([^\s|.]+)\.(\d+)\s*\|([^|]*)\|\s*([^\s|]+)\s*\|")
FINE = "תקין"               # a row that says what gets no note
# "only one of the two rules is named" (0049, 30.12: a full ✓ in two runs of five, for a section with the product rule
# alone): "no" is taken only with both rules quoted (_both_quoted), or when the row before it, "no rule at all", applies
# two rows whose notes are written as one ("חסר: ... תנאי לופיטל", or "כמו ב-135ג"): the note of one closes the other,
# or a work gets the same note twice (0045, 30.12)
ONE_NOTE = {"135ג.7": "135ג.6", "135ג.6": "135ג.7", "135ו.9": "135ו.8", "135ו.8": "135ו.9"}
# Lines that are not rows of the rubric: what is written has to be quoted, since a slip of one sign is read over (0045,
# 30.12: "f'(x) is increasing", 3x² for 3x³, S'=0=x, each missed in some of the runs). id -> (the sections that must be in
# the line, with the words that follow them when the first one is handed in; the rows its note may carry; None = also any row of the section)
READ = {"בדיקה.1": (("109", "ברציפות:", "לפני הגזירה:"), ("K.6", "P.1")), "בדיקה.2": (("112ב", "לפני המילה:"), ("N.8", "112ב.7")),
        "בדיקה.3": ((), ("N.8", "P.1")), "בדיקה.4": (("135ו",), None)}
_PRIME_RISES = re.compile(r"[fF]\s*['′’]\s*(\(\s*x\s*\))?\s*[-:\"]*\s*(עולה|יורדת)")
BOTH = {"98טו.8": "98טו.7", "98כ.8": "98כ.7"}
# "135ג בלי lim (135ו ב-K.5)": a section whose note of another row already says it has no place of its own
_ELSEWHERE = re.compile(r"(?<!\w)(?:[KNPG]|\d+[א-ת]+|109|116|121)\.\d")
# The single word above an arrow is easily misread: "תזכורת" (a reminder) was read as "שרשרת" (0049, 30.12), so alone it
# counts only when the line says it was told apart from it. In a phrase with "כלל" or beside the product rule it can't be
# "תזכורת", and "הרכבה" is the lecture's own word ("כלל השרשרת: גזירה של הרכבה"): 23 of the first 205 works waited for a
# person over these, with both rules written in them (31.12)
_RULE = {"שרשרת": re.compile(r"כללי? (?:ה?(?:מכפלה|כפל)\s*)?[+,]?\s*ו?ה?שרשרת|(?:מכפלה|כפל)\s*[+,ו]\s*ו?ה?שרשרת|"
                             r"שרשרת\s*[+,]?\s*ו?(?:כלל |נגזרת )?ה?(?:מכפלה|כפל)|(?<!\w)ו?[בהל]?הרכבה|(?<!\w)מורכבת(?!\w)|(?:נגזרת|חוקי?) (?:נגזרת )?ה?שרשרת|(?<!\w)(?:ו?ה|ו|\+ ?)שרשרת|"
                             r"שרשרת(?=.*לא תזכורת)|[)\w\]]['′’]"),
         "מכפלה": re.compile(r"מכפלה(?!:)|(?<!\w)[בהל]?מכפלת(?!\w)|(?:נגזרת|כללי?|חוקי?|גזירת) (?:של )?ה?כפל(?!\w)|"
                             r"(?<!\w)ו?כפל (?:של )?(?:נגזרות|נגזרת|גזירות|פונ)|"
                             r"['′’].*\+.*['′’]")}
_NOT_SAID = re.compile(r"\s*(אין|חסר|לא)(?!\w)|.*(בלי שם|בלי לציין|(?:לא|ולא) (?:צוין|צוינה|נכתב|נכתבה|מופיע|מופיעה))")


def _both_quoted(line: str) -> bool:
    """Whether the line quotes both rules, each by its name or its formula (an inner derivative still with its prime; a sum
    of two products with a prime in each). The computation itself, 10(5+2x)⁹·2, is a use of a rule and not its name."""
    said = {name: re.split(r"[;|]", line.split(name + ":", 1)[1])[0] for name in _RULE if name + ":" in line}
    said = {k: re.sub(r"[A-Za-z]\s*['′’]\s*\(x\)\s*=", "", v) for k, v in said.items()}   # "f'(x)=" is what every line opens with
    return len(said) == 2 and all(not _NOT_SAID.match(v) and _RULE[k].search(v) for k, v in said.items())


def _named(line: str) -> bool:
    """Whether a "no" in BOTH that was asked twice still quotes words of the page for each rule, in a wording _RULE does not
    know. 14 of the 15 works a person opened over this had both rules written (1.1.2027). "אין", the computation alone (no
    words) or "תזכורת" still goes to a person."""
    said = [re.split(r"[;|]", line.split(name + ":", 1)[1])[0] for name in _RULE if name + ":" in line]
    return len(said) == 2 and all(not _NOT_SAID.match(v) and re.search(r"[א-ת]{3}", v)
                                  and ("תזכורת" not in v or "לא תזכורת" in v) for v in said)


RULES = """

צ'קליסט הסיום (checklist), השדה הראשון בתשובה. ממלאים אותו לפני שכותבים את הסימונים, ואי אפשר לסיים בלעדיו:
- טקסט אחד לכל מזהה בטבלאות של המחוון, לפי הסדר: כל השורות של כל סעיף שהוגש (98ז.1, 98ז.2 וכן הלאה), ואחריהן כל שורות K, N ו-P, שנבדקות פעם אחת על כל העבודה. לא מדלגים על שורה, גם כשברור שהיא לא חלה. שורות של סעיף שלא הוגש לא כותבים.
- לכל שורה חוזרים אל הדף ומחפשים אותה שם. המבנה: "מזהה|כן|מה כתוב בדף" כשהשורה חלה, ו-"מזהה|לא|למה" כשלא. קצר מאוד: עד 6 מילים ב"כן" ועד 3 ב"לא". למשל "98טו.8|כן|רק כלל המכפלה", "121.10|לא|כתוב x₁<x₂<x₃", "112ב.4|לא|".
- בשורות K, N ו-P עוברים על כל הסעיפים, אחד אחד, ולא עוצרים במקום הראשון. ב"כן" כותבים כל סעיף שבו ההערה צריכה להיכתב, ומה כתוב שם, בלי הגבלת המילים: "N.8|כן|112ב f'(x) עולה; 116 S'=0=x=17/4". לכל סעיף שנכתב שם יש סימון משלו עם אותו row. חזרה שלפי הכללים לא מעירים עליה שוב לא כותבים.
- "כן" רק כשהתנאי של השורה מתקיים, ואז יש לה סימון ב-annotations עם אותו row. כשהערה של שורה אחרת כבר אומרת את אותו דבר: "לא", עם המזהה של אותה שורה. בשורת "תקין" שמתקיימת: "כן", בלי סימון.
- ארבע שורות אחרונות, "בדיקה.1" עד "בדיקה.4". בהן מצטטים מה כתוב בדף, אות אחרי אות, גם כשהכול תקין, בלי הגבלת המילים. "כן" כשנמצא משהו: קודם הסעיפים שבהם נמצא, ולכל אחד מהם יש סימון עם ה-row שכתוב כאן. מה שתקין נכתב אחרי "תקין:".
  - בדיקה.1, העתקה: בכל מקום שבו הפונקציה מהשאלה נכתבת שוב (גם בשם אחר, כמו g(x), וגם בהצבה) מצטטים אותה, חזקה אחרי חזקה. שונה מהשאלה: K.6. ב-109 מצטטים תמיד שני מקומות נפרדים: "ברציפות:", מה הוצב במונה, ו"לפני הגזירה:", הפונקציה בשורה שמעל הנגזרת, גם כשהנגזרת עצמה נכונה. לא נכתבה שם: "אין". למשל "בדיקה.1|כן|109 ברציפות: 3·1³/(1−2)², לפני הגזירה: g(x)=3x²/(x−2)²; תקין: 112ב x·∛(x−1)".
  - בדיקה.2, עולה ויורדת: מצטטים מה כתוב צמוד לכל "עולה" ו"יורדת", כולל תג. כתוב f' והכוונה ל-f: N.8. ב-112ב כותבים תמיד "לפני המילה:" ואת מה שכתוב בדף צמוד ל"עולה" או "יורדת", f(x), f'(x), "הפונקציה" או "אין". התג קטן ונוטים לפספס אותו: מסתכלים שוב על מה שבין ה-f לסוגריים בכל אחת מהשורות, ומשווים ל-f'(x) אחר באותו דף. "f(x)" כותבים רק כשבאמת אין שם שום סימן. למשל "בדיקה.2|כן|112ב לפני המילה: f'(x) יורדת, f'(x) עולה".
  - בדיקה.3, שרשרת שוויונות: "=" בין דברים שאינם שווים, כמו S'=0=x=17/4: N.8.
  - בדיקה.4, נגזרות והצבות: בכל סעיף עם לופיטל או הצבה בנגזרת מצטטים את הנגזרת כפי שנכתבה, ואת הערך שהוצב. עד איפה מגיע קו השבר: גורם שכתוב ליד השבר ולא מתחת לקו כופל אותו, −(π/2)·cos²(πx/2) ולא −π/(2cos²(πx/2)), וכך גם בהערה. נגזרת או ערך שגויים: השורה של הסעיף או P.1.
- 98טו.8 ו-98כ.8, גם ב"לא": "שרשרת: ...; מכפלה: ...", ובכל אחד מה שכתוב בסעיף, או "אין". מילה בודדת, למשל מעל חץ, קוראים אות אחרי אות: "תזכורת" היא לא "שרשרת", והיא לא שם של כלל. רק אם באמת כתוב "שרשרת" כותבים: "שרשרת: שרשרת, לא תזכורת". אותה מילה באותו כתב בשני סעיפים היא אותה מילה. מתחת ל"תזכורת" קובעת הנוסחה שכתובה שם. כך קוראים גם ב-98י.
- 98ז.4: דוגמה פתורה של כלל השרשרת שהסטודנט כתב בסעיף עצמו כדי להראות את הכלל, למשל "נראה כמו g(x)=(2x)², g'(x)=2(2x)·2", עם הכפל בנגזרת הפנימית, נחשבת ציון של הכלל: "לא", ובלי הערה.
- הצ'קליסט לא מוסיף דרישות. שורה שלא מתקיימת היא "לא", ולא מחפשים בכוח סיבה להעיר."""

ASK = ("בדיקת סיום של אותה עבודה. עברנו על הצ'קליסט בתשובה הקודמת שלך (למטה), והוא לא סגור:\n{gaps}\n"
       "חוזרים אל הדף עבור השורות האלה בלבד, ומחזירים רק את מה שנוסף, לא את כל התשובה:\n"
       "- checklist: טקסט לכל אחת מהשורות האלה, באותו מבנה.\n"
       "- annotations: סימון לכל שורה מהן שחלה ואין לה סימון. אם היא לא חלה, או שהערה אחרת כבר אומרת זאת: \"לא\" בצ'קליסט, ובלי סימון.\n"
       "- בשורות 98טו.8 ו-98כ.8: \"שרשרת: ...; מכפלה: ...\", ובכל אחד השם או הנוסחה שכתובים בסעיף הזה, או \"אין\". החישוב עצמו, 10(5+2x)⁹·2, הוא שימוש ולא ציון של הכלל. המילה \"תזכורת\" היא לא \"שרשרת\": קוראים אות אחרי אות, ורק אם באמת כתוב שרשרת: \"שרשרת, לא תזכורת\". אחד מהם \"אין\": השורה חלה.\n"
       "- בשורות \"בדיקה\": מצטטים שוב מהדף, והסימון הוא עם row של המחוון (K.6, N.8, P.1 או השורה של הסעיף), לא \"בדיקה\".\n"
       "- sections: רק סעיף שהסימן שלו משתנה בגלל הסימונים החדשים: points החדש, comment מעודכן, ו-deduct של הסימונים החדשים "
       "כך שסכום ה-deduct בסעיף שווה ל-1 פחות points. סעיף שלא משתנה לא כותבים.\n\nהתשובה הקודמת:\n{answer}")
REVIEW = "הצ'קליסט לא נסגר גם אחרי בדיקה חוזרת: {gaps}"
_LIST = {"type": "array", "items": {"type": "string"}}


def schema(out: dict) -> dict:
    """The answer's schema with the checklist first: what comes first is written first, and the marks follow from it."""
    return {**out, "properties": {"checklist": _LIST, **out["properties"]}, "required": ["checklist", *out["required"]]}


def _more(full: dict) -> dict:
    """What the second request returns: only the lines and the notes that are added, so it takes seconds and not minutes."""
    one = {"type": "object", "additionalProperties": False, "required": ["label", "points", "comment"],
           "properties": {"label": {"type": "string"}, "points": {"type": "number"}, "comment": {"type": "string"}}}
    return {"type": "object", "additionalProperties": False, "required": ["checklist", "annotations", "sections"],
            "properties": {"checklist": _LIST, "annotations": full["properties"]["annotations"],
                           "sections": {"type": "array", "items": one}}}


def _said(data: dict) -> dict[str, bool]:
    lines = [str(x).split("|") for x in data.get("checklist") or []]
    return {x[0].strip(): x[1].strip() == "כן" for x in lines if len(x) > 1 and x[1].strip() in ("כן", "לא")}


def _places(data: dict, handed: set) -> list[tuple[str, str]]:
    """The sections named in the lines of the general rows that apply: one note does not close a row of three sections
    (0045, 30.12: "f' is increasing" and "S'=0=x" were passed over, since another section had a note of N.8)."""
    lines = [str(x).split("|", 2) for x in data.get("checklist") or []]
    return [(x[0].strip(), q) for x in lines if len(x) == 3 and x[1].strip() == "כן" and x[0].split(".")[0].strip() in GENERAL
            for q in sorted(filter(None, handed))
            if any(re.search(rf"(?<!\w){re.escape(q)}(?!\w)", part) and not _ELSEWHERE.search(part) for part in re.split(r"[;()]", x[2]))]


def rows(rubric: str) -> dict[str, tuple[str, str]]:
    """The rows of the rubric's tables: id -> (the section, or K, N, P; the row's kind)."""
    return {f"{m[1]}.{m[2]}": (m[1], m[4]) for m in map(_ROW.match, rubric.splitlines()) if m}


def _ids(note: dict) -> list[str]:
    """The rows of a note: one, or two written together ("135ג.6, 135ג.7")."""
    return [r.strip() for r in str(note.get("row") or "").split(",")]


def gaps(raw: str, ctx) -> tuple[list[str], list[str]]:
    """(rows nobody looked at, rows that apply and have no note) in an answer."""
    try:
        data = json.loads(raw)
    except ValueError:
        return [], []
    if data.get("printed") or data.get("typed") or data.get("not_graded"):
        return [], []   # not graded: no list to close
    handed = {q.get("label") for q in data.get("questions") or [] if isinstance(q, dict) and q.get("submitted") is not False}
    if not handed:
        return [], []
    known = {k: v for k, v in rows(ctx.rubric_text).items() if v[0] in handed or v[0] in GENERAL}
    said = _said(data)
    notes = [a for a in data.get("annotations") or [] if isinstance(a, dict)]
    at = {(r, a.get("part")) for a in notes for r in _ids(a)}
    noted = {r for r, _ in at} | {ONE_NOTE[r] for a in notes for r in _ids(a) if r in ONE_NOTE and "תנאי לופיטל" in str(a.get("text"))}
    if any(isinstance(q, dict) and q.get("submitted") is False for q in data.get("questions") or []):
        noted.add("K.1")   # a section that was not handed in: the rubric puts its note on the summary page, not on the work
    bare = [k for k, (_, kind) in known.items() if said.get(k) and kind != FINE and k not in noted]
    line = {str(x).split("|")[0].strip(): str(x) for x in data.get("checklist") or []}
    unquoted = [k for k, none in BOTH.items() if k in known and said.get(k) is False and not said.get(none) and not _both_quoted(line[k])]
    read, open_ = _read(line, said, at, handed) if {"K.6", "N.8"} <= known.keys() else ([], [])
    return ([k for k in known if k not in said or k in unquoted] + read,
            bare + open_ + [f"{k} ב-{q}" for k, q in _places(data, handed) if k in known and known[k][1] != FINE and k not in bare and (k, q) not in at])


def _read(line: dict, said: dict, at: set, handed: set) -> tuple[list[str], list[str]]:
    """Of the lines of READ: (not written, or without the section that must be quoted; found something in a section that has no note)."""
    skipped, bare = [], []
    for k, (must, allowed) in READ.items():
        text = line.get(k, "")
        quoted = text.split("|", 2)[-1]
        if k not in said or (must and must[0] in handed and any(q not in quoted for q in must)) or (k == "בדיקה.2" and not said[k] and _PRIME_RISES.search(quoted)):
            skipped.append(k)
        elif said[k]:
            found = quoted.split("תקין:")[0]
            for q in sorted(filter(None, handed)):
                if re.search(rf"(?<!\w){re.escape(q)}(?!\w)", found) and not any(
                        part == q and (row in allowed if allowed else row == "P.1" or row.startswith(q + ".")) for row, part in at):
                    bare.append(f"{k} ב-{q}")
    return skipped, bare


def _text(skipped: list[str], bare: list[str]) -> str:
    return "\n".join(filter(None, [skipped and f"- שורות שלא נבדקו: {', '.join(skipped)}",
                                   bare and f"- שורות שחלות ואין להן סימון: {', '.join(bare)}"]))


def _with_more(raw: str, more: str) -> str:
    """The answer with the lines, the notes and the changed sections of the second request."""
    data, new = json.loads(raw), json.loads(more)
    lines = {str(x).split("|")[0].strip(): x for x in data.get("checklist") or []}
    lines.update({str(x).split("|")[0].strip(): x for x in new.get("checklist") or []})
    data["checklist"] = list(lines.values())
    there = {(a.get("part"), a.get("text")) for a in data.get("annotations") or []}   # never the same note twice in a section
    notes = [a for a in new.get("annotations") or [] if isinstance(a, dict) and (a.get("part"), a.get("text")) not in there]
    data["annotations"] = [*(data.get("annotations") or []), *notes]
    changed = {q.get("label"): q for q in new.get("sections") or [] if isinstance(q, dict)}
    for q in data.get("questions") or []:
        q["mistakes"] = [*(q.get("mistakes") or []), *(a["row"] for a in notes if a.get("part") == q.get("label") and a.get("row"))]
        if q.get("label") in changed:
            q["points"] = q["points_low"] = q["points_high"] = changed[q["label"]]["points"]
            q["comment"] = changed[q["label"]]["comment"]
    return json.dumps(data, ensure_ascii=False, indent=1)


def closed_answer(raw: str, ctx, images: list, ask, model: str) -> str:
    """The answer with its checklist closed: when the code finds it open, one short request about exactly those rows. What
    it adds is taken when fewer rows are open; the answer as it was otherwise, also when the request fails."""
    from . import grade
    found = gaps(raw, ctx)
    if not any(found):
        return raw
    req = grade.build_request(ctx, images, model)
    req["messages"][0]["content"].append({"type": "text", "text": ASK.format(gaps=_text(*found), answer=raw)})
    form = req["output_config"]["format"]
    req["output_config"] = {**req["output_config"], "format": {**form, "schema": _more(form["schema"])}}
    try:
        again = _with_more(raw, ask(req))
        grade.parse_answer(again, ctx, len(images))
    except (grade.GradingError, ValueError, KeyError, TypeError) as e:
        if isinstance(e, grade.GradingError) and grade.is_limit(str(e)):
            raise
        return raw
    return again if sum(map(len, gaps(again, ctx))) < sum(map(len, found)) else raw


def unmarked_pages(g, pdf: bytes) -> list[int]:
    """With a section that was not found: the written pages that no answer starts on and no mark sits on. The section may be
    there. An empty page or a list of the exercises has almost no ink (13 of 49 such works had a bare page, 3 a written one)."""
    if not g.submitted or all(g.submitted) or not any(g.submitted):
        return []
    import pymupdf
    used = {m.page for group in (g.places, g.marks, g.right_lines, g.answers) for m in group or [] if m.page}
    out = []
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        for i, page in enumerate(doc, 1):
            if i not in used:
                dots = page.get_pixmap(dpi=40, colorspace=pymupdf.csGRAY).samples
                if sum(x < 110 for x in dots) > 0.003 * len(dots):
                    out.append(i)
    return out


def ask_person(g, raw: str, ctx, pdf: bytes = b"") -> None:
    """A checklist that is still open after the second request: a person looks at those rows. And a section that was not
    found while a written page has no mark."""
    pages = unmarked_pages(g, pdf) if pdf and not g.not_graded else []
    if pages:
        gone = ", ".join(q.label for q, there in zip(ctx.questions, g.submitted) if not there)
        g.review = " ".join(filter(None, [g.review, f"סעיפים שלא נמצאו: {gone}. בעמודים {', '.join(map(str, pages))} יש כתב בלי שום סימון, וכדאי לבדוק אם הם שם."]))
        g.review_kind = g.review_kind or "missing"
    skipped, bare = gaps(raw, ctx)
    line = {str(x).split("|")[0].strip(): str(x) for x in json.loads(raw).get("checklist") or []} if skipped else {}
    skipped = [k for k in skipped if not (k in BOTH and _named(line.get(k, "")))]
    found = tuple([k for k in part if not k.startswith("בדיקה.")] for part in (skipped, bare))   # those only help to see
    if any(found) and not g.not_graded:
        g.review = " ".join(filter(None, [g.review, REVIEW.format(gaps=_text(*found).replace("\n", " "))]))
        g.review_kind = g.review_kind or "other"
