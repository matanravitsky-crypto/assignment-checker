"""שורת הפקודה של האתר המחובר.

  python -m dashboard serve        מפעיל את האתר המחובר לתיקייה (כמו start.bat)
  python -m dashboard where        מראה איפה נמצאת תיקיית המערכת
  python -m dashboard list         הקורסים והמטלות, עם מספר ההגשות

המשיכה וההחזרה עצמן: python -m moodle ingest|upload <מזהה מטלה> (ראו CLAUDE.md).
"""
from __future__ import annotations

import argparse
import os
import sys

from moodle import settings as cfg, shared_folder

from . import folder_view, keeper


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    outside = dict(os.environ)  # לפני .env: כך keeper מפעיל את השרת, והשרת קורא את .env בכל הפעלה מחדש
    cfg.load_env()
    p = argparse.ArgumentParser(prog="python -m dashboard", description="בודק חכם")
    sub = p.add_subparsers(dest="cmd", required=True)
    s_serve = sub.add_parser("serve", help="מפעיל את האתר המחובר לתיקייה")
    s_serve.add_argument("--port", type=int, default=8765)
    s_serve.add_argument("--no-open", action="store_true", help="לא לפתוח דפדפן")
    sub.add_parser("rehearse", help="חזרה לפני עדכון (dashboard/updater.py): האם הגרסה הזו עולה, וקריאת התיקייה מראש")
    sub.add_parser("where", help="איפה נמצאת תיקיית המערכת")
    sub.add_parser("list", help="קורסים ומטלות")
    s_access = sub.add_parser("access", help="התחברות והרשאות: מצב, או הקמה ראשונה עם המנהל הראשון")
    s_access.add_argument("action", nargs="?", default="status", choices=["status", "init", "add", "remove", "course"])
    s_access.add_argument("email", nargs="?", help="init/add/remove: המייל האוניברסיטאי. course: שם תיקיית הקורס באנגלית")
    s_access.add_argument("--name", default="", help="השם שיוצג")
    s_access.add_argument("--role", default="grader", choices=["admin", "manager", "grader"],
                          help="add: אדמין, מנהל קורס או בודק תרגילים (ברירת המחדל)")
    s_access.add_argument("--course", action="append", help="add: שם תיקיית הקורס; אפשר כמה פעמים. בלי זה: כל הקורסים")
    s_access.add_argument("--title", default="", help="course: שם הקורס בעברית")
    s_access.add_argument("--manager", default="", help="course: המייל של מנהל הקורס")
    args = p.parse_args(argv)

    if args.cmd == "serve":
        from .updater import WATCHED_PORT
        kept = keeper.kept()
        if args.port == WATCHED_PORT and not kept:
            return keeper.run(["--no-open"] if args.no_open else [], outside)
        from .web_server import serve
        code = serve(args.port, not args.no_open, kept)
        if code == keeper.RESTART:
            keeper.leave_soon()
        return code
    if args.cmd == "rehearse":
        from .web_server import rehearse
        rehearse()
        return 0

    try:
        root = shared_folder.find_root()
    except shared_folder.FolderNotFound as e:
        print(e)
        return 2

    if args.cmd == "where":
        print(root)
    elif args.cmd == "access":
        return _access(root, args)
    elif args.cmd == "list":
        for course_dir in folder_view.courses(root):
            print(f"{course_dir.name} ({folder_view.course_title(course_dir)})")
            items = folder_view.assignments(course_dir)
            for a in items:
                numbers = {r.get("number") for r in a.key_rows()}
                print(f"  {a.dir.name} (מזהה {a.details().get('id')}): {len(numbers)} הגשות")
            if not items:
                print("  עוד אין מטלות")
    return 0


def _access_change(root, args) -> int:
    """`access add <מייל> --role admin|manager|grader --name "<שם>" --course "<תיקייה>"`, `access remove <מייל>`,
    `access course "<תיקייה>" --title "<שם בעברית>" --manager <מייל>`. מי שמריץ את זה יושב ליד התיקייה עצמה, ולכן
    זה נרשם ביומן כ"הקמה". רק אחרי `access init`."""
    from moodle import access
    from . import actions, permissions
    if not args.email:
        print("חסר מייל (או שם תיקיית הקורס).")
        return 2
    try:
        if not access.enabled(root):
            raise access.AccessError('עוד אין רשימת הרשאות. קודם:  python -m dashboard access init <מייל> --name "<שם>"')
        if args.action == "remove":
            old = access.remove(root, access.SETUP, args.email)
            print(f"הוסר: {old['email']}")
        elif args.action == "course":
            if args.manager:
                permissions.course_manager(root, access.SETUP, args.manager, None)
            made = actions.new_course(root, args.email, args.title, access.SETUP)
            if args.manager:
                permissions.course_manager(root, access.SETUP, args.manager, made["folder"])
            print(f"נוצר הקורס {made['folder']} ({made['title']})" + (f", מנהל הקורס: {args.manager}" if args.manager else ""))
        else:
            known = {c.name for c in folder_view.courses(root) if folder_view.is_course(c)}
            missing = [c for c in args.course or [] if c not in known]
            if missing:
                raise access.AccessError(f"אין קורס בשם {', '.join(missing)}. הקורסים: {', '.join(sorted(known))}")
            role = "editor" if args.role == "grader" else args.role
            new = access.add(root, access.SETUP, args.email, args.name, role, courses=None if role == "admin" else args.course)
            where = "כל הקורסים" if not new.get("courses") else ", ".join(new["courses"])
            print(f"נוסף: {new['email']} ({args.role}" + ("" if role == "admin" else f", {where}") + ")")
    except (access.AccessError, actions.UserError) as e:
        print(e)
        return 2
    return 0


def _access(root, args) -> int:
    """`python -m dashboard access`: מה המצב. `access init <מייל> --name "<שם>"`: יוצר את רשימת ההרשאות עם המנהל
    הראשון, ומאותו רגע נכנסים לאתר רק בהתחברות. מכאן והלאה רק מנהל משנה, במסך "הרשאות" באתר."""
    from moodle import access
    from . import auth
    if args.action == "init":
        if not args.email:
            print('חסר המייל של המנהל הראשון:  python -m dashboard access init <מייל> --name "<שם>"')
            return 2
        if not auth.client_id():
            print("עוד אין רישום של בודק חכם ב-Google (GOOGLE_CLIENT_ID ב-.env, או CLIENT_ID ב-dashboard/auth.py).\n"
                  "בלי הרישום אף אחד לא יוכל להתחבר, גם לא המנהל, ולכן הרשימה לא נוצרה.")
            return 2
        try:
            first = access.init(root, args.email, args.name)
        except access.AccessError as e:
            print(e)
            return 2
        print(f"נוצרה רשימת הרשאות. המנהל הראשון: {first['email']}.\nמעכשיו נכנסים לאתר רק בהתחברות. הקובץ: {access.file(root)}")
        return 0
    if args.action in ("add", "remove", "course"):
        return _access_change(root, args)
    try:
        people = access.read(root)
    except access.Broken as e:
        print(f"רשימת ההרשאות לא תקינה, ולכן אף אחד לא נכנס: {e}\nהקובץ: {access.file(root)}")
        return 1
    if not people:
        print("אין רשימת הרשאות: האתר פתוח כמו תמיד, בלי התחברות.")
        return 0
    count = {r: sum(p["role"] == r for p in people) for r in access.ROLES}
    print(f"ההרשאות פעילות: {count['admin']} אדמינים, {count['manager']} מנהלי קורס, {count['editor']} בודקי תרגילים"
          + (f", {count['viewer']} צופים." if count["viewer"] else "."))
    print("הרישום ב-Google: " + ("קיים." if auth.client_id() else "חסר, ולכן אי אפשר להתחבר."))
    return 0


if __name__ == "__main__":
    sys.exit(main())
