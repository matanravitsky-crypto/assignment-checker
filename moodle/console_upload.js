// The return a person runs themselves: after their yes on the site, they open the grading page of the assignment in
// their own browser, press F12, paste this into the Console tab and press Enter (moodle/console_script.py builds it;
// Claude never opens Moodle). It asks the system on this computer (__HOME__, with the run's own __TOKEN__) for the
// next ZIP of the batch, puts it into Moodle's "upload feedback files in a ZIP" form with the person's own session,
// and tells the system what Moodle answered; the system checks the count and writes the log, as with any driver.
// One ZIP at a time, each sent at most once. Moodle imports at once, so after the form is sent nothing is retried:
// an answer that cannot be read is reported as "unknown" and a person looks at Moodle.
// A bar at the top of the page says in Hebrew what is going on. Numbers only go back to the system, never a name.
(() => {
  const ID = "__ASSIGNMENT_ID__", HOME = "__HOME__", TOKEN = "__TOKEN__";
  const VIEW = "/mod/assign/view.php";
  const COLORS = { work: "#1a5fb4", done: "#1e7b34", bad: "#b3261e" };
  let last = "";
  const say = (text, kind) => {
    let box = document.getElementById("bodek-upload");
    if (!box) {
      box = document.createElement("div");
      box.id = "bodek-upload";
      box.dir = "rtl";
      box.style.cssText = "position:fixed;top:0;left:0;right:0;z-index:99999;padding:14px 20px;" +
        "font:bold 18px Arial,sans-serif;color:#fff;text-align:center;box-shadow:0 2px 8px rgba(0,0,0,.4)";
      document.body.appendChild(box);
    }
    box.style.background = COLORS[kind || "work"];
    box.textContent = text;
    if (text !== last) console.log("[העלאה] " + text);
    last = text;
  };
  if (window.__bodekUpload === "running") {
    say("העלאה כבר רצה בלשונית הזו. חכו שתסתיים.", "bad");
    return;
  }
  if (!location.pathname.endsWith(VIEW) || new URLSearchParams(location.search).get("id") !== ID) {
    say("זה לא עמוד ההגשות של המטלה הזו. פתחו את הקישור שקיבלתם עם הסקריפט והדביקו שוב. שום דבר לא עלה.", "bad");
    return;
  }
  const ROOT = location.pathname.slice(0, -VIEW.length);
  const FORM = ROOT + VIEW + "?id=" + ID + "&plugin=file&pluginsubtype=assignfeedback&action=viewpluginpage&pluginaction=uploadzip";
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  class Stop extends Error {
    constructor(status, message) { super(message || status); this.status = status; }
  }
  const home = async (path, options) => {
    const r = await fetch(HOME + path + (path.includes("?") ? "&" : "?") + "token=" + TOKEN, options);
    if (!r.ok) throw new Error("home " + r.status);
    return r;
  };
  const page = async (url, options) => {
    const r = await fetch(url, Object.assign({ credentials: "same-origin" }, options || {}));
    const text = await r.text();
    const doc = new DOMParser().parseFromString(text, "text/html");
    if (r.status === 404 || /\/login\//.test(r.url) || doc.querySelector('input[name="logintoken"]')) {
      throw new Stop("needs_login", "מודל ביקש להתחבר מחדש. מתחברים למודל, ואז לוחצים \"המשך\" באתר ומדביקים שוב.");
    }
    if (!r.ok) throw new Stop("error", "מודל ענה " + r.status + " במקום העמוד.");
    return { text, doc, url: r.url };
  };
  const pickerOptions = (text) => {
    const at = text.indexOf("M.form_filepicker.init(");
    const start = at < 0 ? -1 : text.indexOf("{", at);
    if (start < 0) return null;
    let depth = 0, inside = false;
    for (let i = start; i < text.length; i++) {
      const c = text[i];
      if (inside) {
        if (c === "\\") i++;
        else if (c === '"') inside = false;
      } else if (c === '"') inside = true;
      else if (c === "{") depth++;
      else if (c === "}" && --depth === 0) {
        try { return JSON.parse(text.slice(start, i + 1)); } catch (e) { return null; }
      }
    }
    return null;
  };
  const uploadForm = (doc) => {
    const mark = doc.querySelector('form input[name="pluginaction"][value="uploadzip"]');
    return mark ? mark.closest("form") : null;
  };
  const hex = (buffer) => Array.from(new Uint8Array(buffer)).map((b) => b.toString(16).padStart(2, "0")).join("");
  let sent = false;

  const oneZip = async (job) => {
    sent = false;
    const blob = await (await home("/zip?name=" + encodeURIComponent(job.name))).blob();
    const sum = hex(await crypto.subtle.digest("SHA-256", await blob.arrayBuffer()));
    if (blob.size !== job.size || sum !== job.sha256) {
      throw new Stop("error", "קובץ ה-ZIP שהגיע מהמחשב אינו זה שאושר. שום דבר לא עלה.");
    }
    const form = await page(FORM);
    const f = uploadForm(form.doc);
    if (!f) throw new Stop("error", "בעמוד ההעלאה של מודל לא נמצא טופס קובצי המשוב. שום דבר לא עלה.");
    const options = pickerOptions(form.text) || {};
    const repo = Object.values(options.repositories || {}).find((r) => r && r.type === "upload");
    const hidden = Array.from(f.querySelectorAll('input[type="hidden"]'));
    const item = f.querySelector('input[type="hidden"][name="feedbackzip"]') ||
      hidden.find((i) => options.itemid && String(i.value) === String(options.itemid));
    const sesskey = (f.querySelector('input[name="sesskey"]') || {}).value;
    const context = options.context && options.context.id;
    const names = Array.from(f.elements).map((e) => e.name).filter(Boolean);
    if (!repo || !item || !item.value || !sesskey || !context) {
      throw new Stop("error", "הטופס של מודל בנוי אחרת ממה שהסקריפט מכיר (שדות: " + names.join(", ") +
        "; העלאת קובץ: " + (repo ? "יש" : "אין") + "). שום דבר לא עלה.");
    }
    const draft = new FormData();
    draft.append("repo_upload_file", new File([blob], job.name, { type: "application/zip" }));
    draft.append("sesskey", sesskey);
    draft.append("repo_id", repo.id);
    draft.append("itemid", item.value);
    draft.append("author", "");
    draft.append("title", job.name);
    draft.append("savepath", "/");
    draft.append("ctx_id", context);
    draft.append("client_id", options.client_id || "");
    draft.append("env", options.env || "filepicker");
    draft.append("maxbytes", options.maxbytes == null ? -1 : options.maxbytes);
    draft.append("areamaxbytes", options.areamaxbytes == null ? -1 : options.areamaxbytes);
    for (const type of options.accepted_types || [".zip"]) draft.append("accepted_types[]", type);
    const drafted = await fetch(ROOT + "/repository/repository_ajax.php?action=upload",
      { method: "POST", body: draft, credentials: "same-origin" });
    const answer = await drafted.json().catch(() => null);
    if (!answer || answer.error || !(answer.file || answer.url)) {
      throw new Stop("error", "מודל לא קיבל את קובץ ה-ZIP" +
        (answer && answer.error ? " (" + String(answer.error).slice(0, 200) + ")" : "") + ". שום דבר לא יובא.");
    }
    if (job.dry_run) return { status: "dry_run_ok", fields: names };

    const body = new URLSearchParams();
    for (const e of Array.from(f.elements)) {
      const type = (e.type || "").toLowerCase();
      if (!e.name || e.disabled || ["submit", "button", "reset", "file", "image"].includes(type)) continue;
      if ((type === "checkbox" || type === "radio") && !e.checked) continue;
      body.append(e.name, e.value);
    }
    const go = Array.from(f.querySelectorAll('input[type="submit"], button[type="submit"]'))
      .find((b) => b.name && !/cancel/i.test(b.name));
    if (!go) throw new Stop("error", "בטופס של מודל לא נמצא כפתור הייבוא. שום דבר לא יובא.");
    body.append(go.name, go.value || "1");
    const action = new URL(f.getAttribute("action") || form.url, form.url).href;
    sent = true;
    const result = await page(action, { method: "POST", body });
    const again = uploadForm(result.doc);
    if (again && again.querySelector('input[name="confirm"]')) {
      sent = false;
      throw new Stop("error", "מודל ביקש אישור נוסף לפני הייבוא, והסקריפט לא מאשר במקומך. שום דבר לא יובא: מעלים את ה-ZIP הזה ביד.");
    }
    if (again) {
      sent = false;
      throw new Stop("error", "מודל החזיר את טופס ההעלאה בלי לייבא (כנראה לא קיבל את הקובץ). שום דבר לא יובא.");
    }
    const seen = [];
    for (const e of result.doc.querySelectorAll('.alert, [role="alert"], .notifications > *, .generalbox, .notifysuccess, .notifyproblem')) {
      if (e.closest("table")) continue;
      const text = (e.textContent || "").replace(/\s+/g, " ").trim();
      if (text && text.length < 800 && !seen.includes(text)) seen.push(text);
    }
    const numbers = (seen.join(" ").match(/\d+/g) || []).map(Number).filter((n) => n < 1000000).slice(0, 50);
    return { status: "imported", numbers, said: seen.slice(0, 3).join(" | ") };
  };

  const report = async (out) => {
    const body = JSON.stringify({ name: out.name, status: out.status, numbers: out.numbers || [],
                                  fields: out.fields || [], message: out.message || "" });
    for (let i = 0; i < 5; i++) {
      try {
        await home("/result", { method: "POST", headers: { "Content-Type": "text/plain" }, body });
        return true;
      } catch (e) { await sleep(2000); }
    }
    return false;
  };

  const leave = (e) => { e.preventDefault(); e.returnValue = ""; };
  const title = document.title;
  const end = (text, kind) => {
    window.__bodekUpload = "ended";
    window.removeEventListener("beforeunload", leave);
    document.title = title;
    say(text, kind);
  };
  const run = async () => {
    window.__bodekUpload = "running";
    window.addEventListener("beforeunload", leave);
    say("מתחבר למערכת שבמחשב הזה...");
    let fails = 0, asked = false;
    for (;;) {
      let job;
      try {
        job = await (await home("/next")).json();
      } catch (e) {
        if (++fails >= 5) {
          return end(asked ? "הקשר עם המערכת שבמחשב נותק. בודקים באתר מה עלה, ולוחצים שם \"המשך\"."
            : "הדפדפן לא הגיע למערכת שבמחשב הזה. אם Chrome שאל אם לאפשר לאתר גישה לרשת המקומית או לאפליקציות " +
              "במחשב: מאשרים, מרעננים ומדביקים שוב. אם ההעלאה באתר כבר לא מחכה: לוחצים שם שוב ומדביקים את הסקריפט החדש. שום דבר לא עלה.", "bad");
        }
        await sleep(2000);
        continue;
      }
      fails = 0;
      asked = true;
      if (job.state === "done") return end(job.message || "ההעלאה הסתיימה.", job.ok ? "done" : "bad");
      if (job.state !== "zip") { await sleep(1500); continue; }
      document.title = "העלאה " + job.index + "/" + job.total;
      say((job.dry_run ? "בדיקה יבשה (שום דבר לא מיובא): " : "מעלה למודל: ") + "קובץ " + job.index + " מתוך " + job.total +
        ", " + job.expected + " עבודות. לא לסגור את הלשונית.");
      let out;
      try {
        out = await oneZip(job);
      } catch (e) {
        out = { status: sent ? "unknown" : (e.status || "error"),
                message: sent ? "הטופס נשלח למודל, אבל התשובה לא נקראה. ייתכן שמודל ייבא: בודקים במודל."
                  : String((e && e.message) || e).slice(0, 400) };
      }
      out.name = job.name;
      if (out.said) console.log("[העלאה] מודל ענה: " + out.said);
      if (!(await report(out))) {
        return end("מה שמודל ענה לא הגיע למערכת שבמחשב. " + (sent ? "ייתכן שמודל ייבא את הקובץ: בודקים במודל לפני שממשיכים." : ""), "bad");
      }
    }
  };
  run().catch((e) => end("ההעלאה נעצרה: " + String((e && e.message) || e), "bad"));
})();
