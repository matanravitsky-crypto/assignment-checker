"""מסירת מחוון משורת הפקודה, לסקיל rubric-builder (שלב 5):

  python -m rubric deliver <מזהה מטלה> --work <תיקיית העבודה> [--confirm-points N] [--line טקסט]

יציאה 0: נמסר. 2: המחוון משנה ניקוד של עבודות שכבר נבדקו (מודפס מספרן; שואלים אדם וחוזרים עם --confirm-points N).
1: לא נמסר (מודפס למה). מה שנכתב הוא מה ש-`rubric.deliver.deliver` כותב לאתר: ראו rubric/README.md.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from moodle import lock, paths, shared_folder

from . import deliver


def _num(x) -> str:
    return str(int(x)) if float(x).is_integer() else str(x)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    shared_folder.use_for_commands()
    p = argparse.ArgumentParser(prog="python -m rubric", description="מסירת מחוון לתיקייה הפדגוגית של מטלה")
    sub = p.add_subparsers(dest="command", required=True)
    d = sub.add_parser("deliver", help="מוסר את קבצי ריצת הסקיל ל-פדגוגי/")
    d.add_argument("assignment_id", help="מזהה המטלה במודל (id ב-Assignment details.json)")
    d.add_argument("--work", required=True, help="תיקיית העבודה של הריצה (~/.rubric-work/<מזהה>)")
    d.add_argument("--confirm-points", type=int, default=None, metavar="N",
                   help="מספר העבודות שכבר נבדקו, אחרי שאדם אישר שהמחוון משנה את הניקוד שלהן")
    d.add_argument("--line", default="", help="שורה שמתווספת ליומן השינויים")
    args = p.parse_args(argv)

    try:
        a_dir = paths.assignment_dir(args.assignment_id)
        work = Path(args.work)
        if not work.is_dir():
            print(f"תיקיית העבודה לא קיימת: {work}")
            return 1
        out = deliver.deliver(a_dir, deliver.from_work(work), by=lock.me(), confirm_points=args.confirm_points,
                              line=args.line)
    except deliver.PointsChange as e:
        print(str(e))
        for label in e.now:
            if e.new.get(label) != e.now[label]:
                print(f"  {label}: {_num(e.now[label])} ← {_num(e.new[label])}")
        print(f"אחרי שאדם אישר, מריצים שוב עם --confirm-points {e.count}")
        return 2
    except deliver.PartlyDelivered as e:
        print(str(e))
        return 1
    except (deliver.NotDelivered, FileNotFoundError, paths.TwoFolders, OSError) as e:
        print(f"לא נמסר: {e}")
        return 1
    print("נמסר: " + ", ".join(out["delivered"]))
    if out["archived"]:
        print("נשמר בארכיון: " + ", ".join(out["archived"]))
    print("ניקוד לשאלה: " + ", ".join(f"{label} {_num(pts)}" for label, pts in out["points"].items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
