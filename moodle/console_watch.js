// The pull a person runs themselves: they open the grading page of the assignment in their own browser, press F12,
// paste this into the Console tab and press Enter (moodle/console_script.py builds it; Claude never opens Moodle).
// __PARTS_SCRIPT__ is replaced by moodle/download_parts.js for this assignment: it starts the download in parts and
// answers at once. The rest here only tells the person what is going on, in Hebrew, in a bar at the top of the page,
// in the tab's title and in the console: how many parts are in, that the tab must stay open, and when it is done.
// Numbers only, never a student.
(() => {
  const started = __PARTS_SCRIPT__;
  const COLORS = { work: "#1a5fb4", done: "#1e7b34", bad: "#b3261e" };
  let last = "";
  const say = (text, kind) => {
    let box = document.getElementById("bodek-pull");
    if (!box) {
      box = document.createElement("div");
      box.id = "bodek-pull";
      box.dir = "rtl";
      box.style.cssText = "position:fixed;top:0;left:0;right:0;z-index:99999;padding:14px 20px;" +
        "font:bold 18px Arial,sans-serif;color:#fff;text-align:center;box-shadow:0 2px 8px rgba(0,0,0,.4)";
      document.body.appendChild(box);
    }
    box.style.background = COLORS[kind || "work"];
    box.textContent = text;
    if (text !== last) console.log("[משיכה] " + text);
    last = text;
  };
  // What download_parts.js says when it stops, as the person should read it
  const ERRORS = [
    [/not on the grading page/, "זה לא עמוד ההגשות של המטלה הזו. פתחו את הקישור שקיבלתם עם הסקריפט והדביקו שוב."],
    [/folders/, "האפשרות \"הורדת הגשות המאורגנות לתיקיות לפי סטודנט\" (ליד \"פעולות\") לא מסומנת. סמנו אותה, רעננו את העמוד והדביקו שוב."],
    [/already downloading/, "משיכה כבר רצה בלשונית הזו. חכו שתסתיים."],
    [/needs_login|did not open/, "מודל ביקש להתחבר מחדש. התחברו למודל, פתחו שוב את עמוד ההגשות והדביקו שוב."],
    [/no students/, "אין סטודנטים בטבלת ההגשות. בדקו שאין סינון בטבלה, רעננו והדביקו שוב."],
    [/no choice/, "עברו 15 דקות בלי בחירה. לוחצים שוב באתר ומדביקים שוב. שום דבר לא ירד."],
    [/no site tab/, "הלשונית של האתר לא נמצאה. פותחים את מודל מהכפתור שבאתר, ומדביקים שוב."],
    [/no submission dates/, "לא מצאתי בטבלה את העמודה \"עדכון אחרון (הגשה)\". מציגים אותה ומדביקים שוב."],
    [/did not arrive whole/, "הגשות של סטודנט אחד לא הגיעו שלמות אחרי שלושה ניסיונות. רעננו את העמוד והדביקו שוב."],
  ];
  const hebrew = (e) => {
    for (const [re, text] of ERRORS) if (re.test(e)) return text;
    return "המשיכה נעצרה: " + e;
  };
  const leave = (e) => { e.preventDefault(); e.returnValue = ""; };
  const title = document.title;
  const after = window.__bodekFromSite ? "אפשר לסגור את הלשונית ולחזור לאתר." : "אפשר לסגור את הלשונית ולכתוב ל-Claude: הורדתי.";
  window.__bodekFromSite = false;
  say("קורא את טבלת ההגשות...");
  started.then((r) => {
    if (!r || r.error) { say(hebrew(r ? r.error : "no answer"), "bad"); return; }
    if (r.nothing) { say("כל מה שהוגש במודל כבר נמשך. אפשר לסגור את הלשונית.", "done"); return; }
    window.addEventListener("beforeunload", leave);
    const timer = setInterval(() => {
      const s = window.__moodleParts || {};
      if (s.state === "saved" || s.state === "error") {
        clearInterval(timer);
        window.removeEventListener("beforeunload", leave);
        document.title = title;
      }
      if (s.state === "saved") {
        say(s.changed ? "המשיכה הסתיימה: " + s.changed + " סטודנטים ב-" + s.done + " חלקים, בתיקיית ההורדות. " +
          after : "אין הגשות חדשות מאז המשיכה האחרונה. " + after, "done");
      } else if (s.state === "error") {
        say(hebrew(s.error || "") + " שום דבר לא נקלט מהניסיון הזה.", "bad");
      } else {
        document.title = "משיכה " + s.done + "/" + s.parts;
        say("מוריד " + s.changed + " סטודנטים: חלק " + s.done + " מתוך " + s.parts + ". לא לסגור את הלשונית. " +
          "אם Chrome שואל אם לאפשר הורדה של כמה קבצים: לאשר.");
      }
    }, 2000);
  }).catch((e) => say(hebrew(String(e && e.message || e)), "bad"));
})();
