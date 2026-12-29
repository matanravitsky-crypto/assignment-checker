"""הדוחות של הלשונית "סטטיסטיקה": דוח מקצועי לסגל ההוראה על מטלה, כ-PDF (ראו README.md).

- `model.py` מה נכנס לדוח (בלי HTML), `render.py` HTML להדפסה, `pdf.py` Chrome שמדפיס אותו, `sources.py` התשובות של המרצה,
  `store.py` הדוח השמור בתיקייה המשותפת.
- `view(assignment_dir)` מה שחלון "הפקת דוח" מציג לבחירה (וגם הדוח השמור), `generate(assignment_dir, options)` הדוח עצמו,
  `summary_view` / `save_summary` / `suggest_summary` החלק הפותח ("מה למדנו"): הטיוטה לעריכה, שמירת העריכות, והצעה מ-Claude.
  הדוח לא נבנה לבד: מופק בלחיצה על "הפקת דוח", אחרי שאדם עבר על הטיוטה (אריאל, 2026-12-03).
הדוח קורא את הסטטיסטיקה דרך `stats.read` בלבד, ולא מחשב שום מספר בעצמו.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path

import stats
from moodle import claims, grades, paths

from . import edits as _edits
from . import merge as _merge
from . import model as _model
from . import pdf as _pdf
from . import reference_edits as _reference_edits
from . import sources as _sources
from . import store as _store
from . import suggest as _suggest
from . import summary as _summary
from . import tex as _tex

# הממשק: מה שחלקים אחרים מותר להם לקחת מכאן. tests/test_modularity.py נופל כשקוד מחוץ לחלק לוקח משהו שלא ברשימה.
INTERFACE = {
    "": ["view", "generate", "saved", "saved_pdf", "is_complete", "filename", "DEFAULT_OPTIONS",
         "NothingToReport", "NoBrowser", "PdfFailed", "save_edits", "summary_view", "save_summary", "suggest_summary",
         "reference", "save_reference_edit", "REFERENCE_FIELDS", "ask_claude", "with_short_texts"],
}

DEFAULT_OPTIONS = _model.DEFAULT_OPTIONS
REFERENCE_FIELDS = _reference_edits.FIELDS
NothingToReport = _model.NothingToReport
NoBrowser = _pdf.NoBrowser
PdfFailed = _pdf.PdfFailed


def with_short_texts(st: dict, assignment_dir: Path) -> dict:
    """הסטטיסטיקה של מטלה לתצוגה באתר: ניסוח של טעות שמתחיל במזהה שיש לו טקסט קצר בעמודת "לדוח" מוחלף בו, ו-`short_texts`
    (מזהה -> טקסט) מצורף לרשימה שהאתר מחשב בעצמו. מחזיר עותק: הסטטיסטיקה השמורה לא משתנה. בלי עמודה: `st` כמו שהוא."""
    short = _sources.report_texts(Path(assignment_dir), marks=True)
    if not short or not st.get("per_question"):
        return st

    def one(m: dict) -> dict:
        rid = _model._rule_id(m.get("text"))
        return {**m, "text": short[rid]} if rid in short else m
    return {**st, "short_texts": short,
            "per_question": [{**q, "mistakes": [one(m) for m in q.get("mistakes") or []]} for q in st["per_question"]]}


def _inputs(assignment_dir: Path, st: dict | None = None) -> tuple[dict, list[dict], dict]:
    a = Path(assignment_dir)
    return st or stats.read(a), _sources.blocks(a), paths.read_info(a)


def save_edits(assignment_dir: Path, raw, by: str | None = None) -> dict:
    """שומר את עריכות הצוות בדוח (ניסוח אחר לטעות או הסתרה שלה) ומחזיר את מה שנשמר. הן חלות על כל דוח שיופק אחר כך."""
    return _edits.save(Path(assignment_dir), raw, by or claims.me() or "")


def _summary_model(a: Path, st: dict, blocks: list[dict]) -> dict | None:
    """החלק הפותח (`summary.build`), או None כשאי אפשר לבנות אותו (אין הערות בדיקה, אין מחוון): הדוח ממשיך בלעדיו."""
    try:
        data = stats.tag_students(a)
        return _summary.build(st, data, blocks, _summary.read_edits(a)) if data["graded"] else None
    except Exception:  # noqa: BLE001  # מחוון חסר, קובץ הערות פגום: הדוח המפורט עדיין נבנה
        return None


def summary_view(assignment_dir: Path) -> dict | None:
    """הטיוטה של החלק הפותח לחלון "הפקת דוח": נושאים, בעיות וגרף, והעריכות השמורות. None כשאין."""
    a = Path(assignment_dir)
    st, blocks, _ = _inputs(a)
    sm = _summary_model(a, st, blocks)
    return {**_summary.view(sm), "edits": _summary.read_edits(a)} if sm else None


def save_summary(assignment_dir: Path, raw, by: str | None = None) -> dict | None:
    """שומר את עריכות הטיוטה ומחזיר את הטיוטה החדשה."""
    _summary.save_edits(Path(assignment_dir), raw, by or claims.me() or "")
    return summary_view(assignment_dir)


def suggest_summary(assignment_dir: Path, by: str | None = None, ask=None) -> dict | None:
    """מבקש מ-Claude הצעה לקיבוץ הנושאים, לכותרות ולהמלצות, שומר אותה כעריכות (שאדם עובר עליהן) ומחזיר את הטיוטה.
    `RuntimeError` עם הסבר בעברית כש-Claude Code לא מותקן, לא מחובר או נכשל."""
    a = Path(assignment_dir)
    st, blocks, _ = _inputs(a)
    sm = _summary_model(a, st, blocks)
    if sm is None:
        raise RuntimeError("אין עדיין הערות בדיקה שאפשר לקבץ מהן נושאים")
    maybe: list = []
    _suggest.suggest(a, sm, by or claims.me() or "", ask, maybe)
    return {**summary_view(a), "maybe": maybe}   # maybe: איחודים ש-Claude לא בטוח בהם, לאישור אדם


def ask_claude(text: str, run=None, schema: dict | None = None, model: str | None = None, budget_usd: float | None = None,
               timeout_s: float | None = None, prefix: str | None = None) -> dict:
    """One call to this computer's Claude Code, locked down (`suggest.ask_claude`: no tools, an empty temp folder that is
    removed, strict MCP, no session, a JSON schema), for another part that asks Claude a question of its own
    (dashboard/new_understand.py): the flags are written once. `RuntimeError` in Hebrew when it did not answer."""
    given = {"run": run, "prefix": prefix}
    return _suggest.ask_claude(text, schema=schema, model=model, budget_usd=budget_usd, timeout_s=timeout_s,
                               **{k: v for k, v in given.items() if v is not None})


def is_complete(st: dict) -> bool:
    """כל ההגשות נבדקו, ואין עבודה שמחכה לאדם או שהבדיקה שלה נכשלה."""
    c = st.get("counts") or {}
    return bool(c.get("submitted")) and c.get("graded", 0) >= c["submitted"] and not c.get("needs_review") and not c.get("failed")


def _sha(st: dict, edits: dict | None = None, summary_edits: dict | None = None, merges: dict | None = None) -> str:
    """מה שהדוח נשען עליו: אותם קובצי ציונים והערות ואותן עריכות של הצוות = אותו דוח."""
    basis = {"sources": st.get("sources") or {}, "edits": (edits or {}).get("mistakes") or {}, "summary": summary_edits or {}, "merges": merges or {}}
    return hashlib.sha256(json.dumps(basis, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def _info(st: dict, by: str | None, edits: dict | None = None, summary_edits: dict | None = None, merges: dict | None = None) -> dict:
    c = st.get("counts") or {}
    return {"generated_at": datetime.now().isoformat(timespec="seconds"), "by": by or claims.me() or "",
            "graded": c.get("graded") or 0, "submitted": c.get("submitted") or 0, "needs_review": c.get("needs_review") or 0,
            "complete": is_complete(st), "sources": _sha(st, edits, summary_edits, merges)}


def saved(assignment_dir: Path) -> dict | None:
    """הפרטים של הדוח השמור (מתי, מי, וכמה עבודות), או None."""
    a = Path(assignment_dir)
    return _store.latest(a)


def saved_pdf(assignment_dir: Path) -> bytes | None:
    a = Path(assignment_dir)
    return _store.read_pdf(a)


def view(assignment_dir: Path) -> dict:
    """מה שהחלון מציג: האם יש על מה להפיק, השאלות והסעיפים לבחירה, והדוח השמור."""
    st, blocks, _ = _inputs(assignment_dir)
    c = st.get("counts") or {}
    edits = _edits.read(Path(assignment_dir))
    return {"ready": bool(c.get("graded")), "graded": c.get("graded") or 0, "submitted": c.get("submitted") or 0,
            "complete": is_complete(st), "questions": _model.view(st, blocks, edits, _merge.read(Path(assignment_dir)), _sources.report_texts(Path(assignment_dir))), "options": DEFAULT_OPTIONS,
            "saved": saved(assignment_dir), "summary": summary_view(assignment_dir), "edits_info": _edits.info(Path(assignment_dir)) if edits["mistakes"] else None}


def reference(assignment_dir: Path, labels: list[str]) -> list[dict]:
    """לבדיקה הידנית באתר: לכל תווית של המחוון (באותו סדר), מה נשאל ואיך המרצה פתר.
    `{"label", "stem", "question", "solutions": [..], "final": [..], "answer", "outline", "source", "edits"}`: הכול HTML שבו הנוסחאות
    נשארות ב-`$...$` (KaTeX באתר). source: "sheet" (גיליון התרגילים של המרצה: נוסח מלא ופתרון מלא), "rubric" (רק מה
    שבמחוון: כותרת הסעיף, התשובה וקווי הפתרון) או "" כשאין כלום. אותם מקורות כמו הדוח לסגל (`sources`).
    edits: הנוסח שהצוות כתב במקום (`reference_edits`): `{"question" | "final" | "solution": {"text", "by", "at"}}`, טקסט
    ולא HTML. הנוסח של המרצה נשאר בשדות הרגילים, כדי שאפשר יהיה לחזור אליו."""
    a = Path(assignment_dir)
    edits = _reference_edits.read(a)
    lookup = _sources.sheet_lookup(a, by_title=True)
    found: dict[str, dict] = {}
    for q in _model.group_units([{"label": str(lb)} for lb in labels], _sources.blocks(a)):
        sheet = lookup(q["name"])
        for u in q["units"]:
            block = u["block"] or {}
            for label, letter in zip(u["labels"], u["letters"]):
                part = sheet["parts"].get(letter) if sheet and sheet["parts"] else None
                item = {"label": label, "stem": "", "question": "", "solutions": [], "final": [], "answer": "",
                        "outline": "", "source": ""}
                if part or (sheet and not sheet["parts"]):
                    src = part or sheet
                    item.update(source="sheet", stem=_tex.to_html(sheet["text"]) if part else "",
                                question=_tex.to_html(src["text"]),
                                solutions=[_tex.to_html(x) for x in src["solutions"]],
                                final=[_tex.to_html(f"${x}$") for x in _tex.final_answers(src["solutions"])])
                elif block.get("title") or block.get("answer") or block.get("solution"):
                    answer, outline = _sources.solution_text(a, block)
                    item.update(source="rubric", question=_tex.to_html(_sources.question_text(a, block)),
                                answer=_tex.to_html(answer), outline=_tex.to_html(f"$${outline}$$") if outline else "")
                found[label] = item
    out = [found.get(str(lb)) or {"label": str(lb), "stem": "", "question": "", "solutions": [], "final": [],
                                   "answer": "", "outline": "", "source": ""} for lb in labels]
    return [{**item, "edits": edits.get(item["label"], {})} for item in out]


def save_reference_edit(assignment_dir: Path, label: str, field: str, text, by: str | None = None) -> dict:
    """הבדיקה הידנית: נוסח של הצוות לשאלה, לתשובה הסופית או לפתרון של סעיף (טקסט ריק מחזיר את נוסח המרצה).
    `ValueError` כשהשדה או הטקסט לא תקינים."""
    return _reference_edits.save(Path(assignment_dir), label, field, text, by or claims.me() or "")


def filename(assignment_dir: Path) -> str:
    """שם הקובץ להורדה. שם התיקייה באנגלית מכיל רק אותיות, ספרות, רווח ומקף."""
    a = Path(assignment_dir)
    return f"{a.parent.name} - {a.name} - report.pdf"


def _is_full(options: dict | None) -> bool:
    return not options or all(options.get(k) == v for k, v in DEFAULT_OPTIONS.items())


def generate(assignment_dir: Path, options: dict | None = None, by: str | None = None) -> dict:
    """מפיק דוח. מחזיר `{"pdf", "saved", "info"}`. רק דוח מלא (בלי בחירה של חלק מהסעיפים או מהפרקים) נשמר כדוח האחרון
    של המטלה, כדי שדוח חלקי לא ידרוס את זה שכולם מורידים. `NothingToReport` / `NoBrowser` / `PdfFailed` כשלא ניתן."""
    a = Path(assignment_dir)
    st, blocks, details = _inputs(a)
    edits = _edits.read(a)
    opts = {**DEFAULT_OPTIONS, **(options or {})}
    sm = _summary_model(a, st, blocks) if opts["summary"] else None
    if not opts["detail"] and sm is None:   # דוח שהוא רק עמוד הפתיחה: חייב להיות מה להציג בו
        raise NothingToReport("אין עמוד פתיחה להפיק" if not opts["summary"] else "אין עדיין הערות בדיקה שאפשר לבנות מהן עמוד פתיחה")
    merges = _merge.ensure(a, st, blocks) if opts["detail"] and opts["mistakes"] else {}   # Claude מאחד הערות שהוא בטוח שהן אותה הערה
    model = _model.build(st, blocks, options, details=details, edits=edits, summary=sm, merges=merges,
                         comments_only=grades.course_feedback_only(a),
                         report_texts=_sources.report_texts(a),
                         texts=lambda b: _sources.question_text(a, b), solutions=lambda b: _sources.solution_text(a, b),
                         lookup=_sources.sheet_lookup(a))
    data = _pdf.build_pdf(model)
    info = _info(st, by, edits, _summary.read_edits(a), merges)
    keep = _is_full(options)
    if keep:
        _store.save(a, data, info)
    return {"pdf": data, "saved": keep, "info": info}
