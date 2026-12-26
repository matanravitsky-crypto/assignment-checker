// The return a person runs themselves: after their yes on the site, they open the grading page of the assignment in
// their own browser, press F12, paste this into the Console tab and press Enter (moodle/console_script.py builds it;
// Claude never opens Moodle). Moodle's page may not connect to this computer (BGU's Content-Security-Policy:
// connect-src 'self' https:), so it asks through the tab that opened it: the site's own tab (window.opener, one of
// __ORIGINS__), which passes each question to the system on this computer and the answer back (postMessage).
// It asks the system (with the run's own __TOKEN__) for the
// next ZIP of the batch, puts it into Moodle's "upload feedback files in a ZIP" form with the person's own session,
// and tells the system what Moodle answered; the system checks the count and writes the log, as with any driver.
// One ZIP at a time, each sent at most once. Moodle imports at once, so after the form is sent nothing is retried:
// an answer that cannot be read is reported as "unknown" and a person looks at Moodle.
// Then the grades, in the same run: it fetches Moodle's fresh grading worksheet and hands it to the system (which
// fills it by participant id), puts the filled sheet into Moodle's form, counts the grade lines of Moodle's
// confirmation page and confirms only when they are exactly the expected count. Otherwise it does not confirm, and
// nothing changes in Moodle.
// A bar at the top of the page says in Hebrew what is going on. Numbers only go back to the system, never a name.
(() => {
  const ID = "__ASSIGNMENT_ID__", ORIGINS = __ORIGINS__, TOKEN = "__TOKEN__";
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
  const OFFLINE = ROOT + VIEW + "?id=" + ID + "&plugin=offline&pluginsubtype=assignfeedback&action=viewpluginpage&pluginaction=";
  const LOGIN = "מודל ביקש להתחבר מחדש. מתחברים למודל, ואז לוחצים \"המשך\" באתר ומדביקים שוב.";
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  class Stop extends Error {
    constructor(status, message) { super(message || status); this.status = status; }
  }
  const waiting = new Map();
  let asks = 0;
  let peer = window.opener && !window.opener.closed ? window.opener : null;
  if (window.__bodekListener) window.removeEventListener("message", window.__bodekListener);
  window.__bodekListener = (e) => {
    const d = e.data;
    if (!peer || e.source !== peer || !ORIGINS.includes(e.origin) || !d || !waiting.has(d.bodekReply)) return;
    const done = waiting.get(d.bodekReply);
    waiting.delete(d.bodekReply);
    done(d);
  };
  window.addEventListener("message", window.__bodekListener);
  const home = (path, options) => new Promise((resolve, reject) => {
    if (!peer || peer.closed) return reject(new Error("no site tab"));
    const n = ++asks;
    const timer = setTimeout(() => { waiting.delete(n); reject(new Error("home timeout")); },
      (options && options.wait) || (path === "/next" ? 8000 : 180000));
    waiting.set(n, (d) => {
      clearTimeout(timer);
      if (!d.ok) return reject(new Error("home " + d.status));
      resolve({ json: async () => JSON.parse(new TextDecoder().decode(d.body)), blob: async () => new Blob([d.body]) });
    });
    const ask = { bodekAsk: n, path: path.slice(1) + (path.includes("?") ? "&" : "?") + "token=" + TOKEN,
                  method: (options && options.method) || "GET", body: (options && options.body) || null };
    for (const origin of ORIGINS) peer.postMessage(ask, origin);
  });
  const page = async (url, options) => {
    const r = await fetch(url, Object.assign({ credentials: "same-origin" }, options || {}));
    const text = await r.text();
    const doc = new DOMParser().parseFromString(text, "text/html");
    if (r.status === 404 || /\/login\//.test(r.url) || doc.querySelector('input[name="logintoken"]')) {
      throw new Stop("needs_login", LOGIN);
    }
    if (!r.ok) throw new Stop("error", "מודל ענה " + r.status + " במקום העמוד.");
    return { text, doc, url: r.url };
  };
  const fields = (f) => {
    const body = new URLSearchParams();
    for (const e of Array.from(f.elements)) {
      const type = (e.type || "").toLowerCase();
      if (!e.name || e.disabled || ["submit", "button", "reset", "file", "image"].includes(type)) continue;
      if ((type === "checkbox" || type === "radio") && !e.checked) continue;
      body.append(e.name, e.value);
    }
    return body;
  };
  const submitOf = (f) => Array.from(f.querySelectorAll('input[type="submit"], button[type="submit"]'))
    .find((b) => b.name && !/cancel/i.test(b.name));
  // Not the answer to the form: Moodle's message drawer and dialogs sit in every page with texts and numbers of
  // their own (on the real run the console showed a line of the drawer as "what Moodle answered")
  const aside = (e) => !!e.closest('table, [data-region="message-drawer"], [data-region="right-hand-drawer"], ' +
    '.drawer, [role="dialog"], .modal, nav, footer');
  const said = (doc) => {
    const seen = [];
    for (const e of doc.querySelectorAll('.alert, [role="alert"], .notifications > *, .generalbox, .notifysuccess, .notifyproblem')) {
      if (aside(e)) continue;
      const text = (e.textContent || "").replace(/\s+/g, " ").trim();
      if (text && text.length < 800 && !seen.includes(text)) seen.push(text);
    }
    return seen;
  };
  const numbersIn = (texts) => (texts.join(" ").match(/\d+/g) || []).map(Number).filter((n) => n < 1000000).slice(0, 50);
  const toDraft = async (blob, name, mime, options, repo, itemid, sesskey, what) => {
    const draft = new FormData();
    draft.append("repo_upload_file", new File([blob], name, { type: mime }));
    draft.append("sesskey", sesskey);
    draft.append("repo_id", repo.id);
    draft.append("itemid", itemid);
    draft.append("author", "");
    draft.append("title", name);
    draft.append("savepath", "/");
    draft.append("ctx_id", options.context.id);
    draft.append("client_id", options.client_id || "");
    draft.append("env", options.env || "filepicker");
    draft.append("maxbytes", options.maxbytes == null ? -1 : options.maxbytes);
    draft.append("areamaxbytes", options.areamaxbytes == null ? -1 : options.areamaxbytes);
    for (const type of options.accepted_types || []) draft.append("accepted_types[]", type);
    const drafted = await fetch(ROOT + "/repository/repository_ajax.php?action=upload",
      { method: "POST", body: draft, credentials: "same-origin" });
    const answer = await drafted.json().catch(() => null);
    if (!answer || answer.error || !(answer.file || answer.url)) {
      throw new Stop("error", "מודל לא קיבל את " + what +
        (answer && answer.error ? " (" + String(answer.error).slice(0, 200) + ")" : "") + ". שום דבר לא השתנה במודל.");
    }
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
  const fromHome = async (job) => {
    const got = await (await home("/zip?name=" + encodeURIComponent(job.name))).blob();
    const sum = hex(await crypto.subtle.digest("SHA-256", await got.arrayBuffer()));
    if (got.size !== job.size || sum !== job.sha256) {
      throw new Stop("error", "הקובץ שהגיע מהמחשב אינו זה שאושר. שום דבר לא עלה.");
    }
    return got;
  };

  const oneZip = async (job) => {
    sent = false;
    const blob = await fromHome(job);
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
    if (!options.accepted_types) options.accepted_types = [".zip"];
    await toDraft(blob, job.name, "application/zip", options, repo, item.value, sesskey, "קובץ ה-ZIP");
    if (job.dry_run) return { status: "dry_run_ok", fields: names };
    const body = fields(f);
    const go = submitOf(f);
    if (!go) throw new Stop("error", "בטופס של מודל לא נמצא כפתור הייבוא. שום דבר לא יובא.");
    body.append(go.name, go.value || "1");
    const action = new URL(f.getAttribute("action") || form.url, form.url).href;
    sent = true;
    let result = await page(action, { method: "POST", body });
    let c = uploadForm(result.doc);
    let listed = null;
    if (c && c.querySelector('input[name="confirm"]')) {
      sent = false;
      listed = Array.from(c.querySelectorAll("li")).filter((li) => (li.textContent || "").trim()).length;
      if (listed > job.expected || listed < 1) {
        throw new Stop("error", "בעמוד האישור של מודל רשומים " + listed + " קבצים לייבוא, וב-ZIP יש " + job.expected +
          ". לא אישרתי, ושום דבר לא יובא.");
      }
      const yes = submitOf(c);
      if (!yes) throw new Stop("error", "בעמוד האישור של מודל לא נמצא כפתור האישור. שום דבר לא יובא.");
      const confirm = fields(c);
      confirm.append(yes.name, yes.value || "1");
      sent = true;
      result = await page(new URL(c.getAttribute("action") || result.url, result.url).href, { method: "POST", body: confirm });
      c = uploadForm(result.doc);
      if (c) throw new Error("the form came back after the confirmation");
    } else if (c) {
      sent = false;
      throw new Stop("error", "מודל החזיר את טופס ההעלאה בלי לייבא (כנראה לא קיבל את הקובץ). שום דבר לא יובא.");
    }
    const seen = said(result.doc);
    const main = result.doc.querySelector('[role="main"], #region-main');
    if (main) {
      for (const e of main.querySelectorAll("li, p")) {
        const text = (e.textContent || "").replace(/\s+/g, " ").trim();
        if (!aside(e) && text && text.length < 300 && !seen.includes(text)) seen.push(text);
      }
    }
    return { status: "imported", numbers: numbersIn(seen), preview: listed, said: seen.slice(0, 3).join(" | ").replace(/\d{5,}/g, "") };
  };

  // After the upload: what Moodle holds now, read from Moodle itself. For every row of the grading table, the
  // SHA-256 of the feedback files and of the submission files, with the row's email (the worksheet ties it to the
  // participant id; it goes only to the system on this computer). Nothing is changed in Moodle: reads only.
  const verify = async (job) => {
    const rows = [], seen = new Set(), todo = [], view = {};
    const MAIL = /^[\w.+-]+@[\w-]+(\.[\w-]+)+$/;
    for (let p = 0; p < 400; p++) {
      const r = await page(ROOT + VIEW + "?id=" + ID + "&action=grading&page=" + p);
      let fresh = 0;
      if (p === 0) {  // how the person's table is set: a filter left on hides students, and the check must say so
        for (const s of r.doc.querySelectorAll("select")) {
          if (/filter|perpage|status/i.test(s.name || s.id || "")) view[(s.name || s.id).slice(0, 30)] = String(s.value).slice(0, 30);
        }
        view.url = (new URL(r.url).search || "").replace(/sesskey=[^&]*/, "").slice(0, 120);
      }
      for (const box of r.doc.querySelectorAll('input[name="selectedusers"]')) {
        const tr = box.closest("tr");
        if (!/^\d+$/.test(box.value) || seen.has(box.value) || !tr) continue;
        seen.add(box.value);
        fresh++;
        const mails = Array.from(new Set(Array.from(tr.cells).map((c) => (c.textContent || "").trim().toLowerCase()).filter((t) => MAIL.test(t))));
        const links = (part) => Array.from(new Set(Array.from(tr.querySelectorAll("a[href]"))
          .map((a) => new URL(a.getAttribute("href"), r.url).href).filter((h) => h.includes(part))));
        const row = { email: mails.length === 1 ? mails[0] : null, feedback: [], submission: [] };
        for (const u of links("/assignfeedback_file/feedback_files/")) todo.push([row.feedback, u]);
        if (job.submissions) for (const u of links("/assignsubmission_file/submission_files/")) todo.push([row.submission, u]);
        rows.push(row);
      }
      if (!fresh) break;
      say("מוודא מול מודל: נקראו " + rows.length + " שורות מטבלת ההגשות. לא לסגור את הלשונית.");
    }
    if (!rows.length) throw new Stop("error", "בטבלת ההגשות של מודל לא נמצאה אף שורה, אז אין מה לוודא. שום דבר לא השתנה.");
    let at = 0, done = 0;
    const one = async () => {
      while (at < todo.length) {
        const [list, url] = todo[at++];
        let item = { error: true };
        for (let i = 0; i < 3 && item.error; i++) {
          try {
            const r = await fetch(url, { credentials: "same-origin" });
            if (r.ok && !/\/login\//.test(r.url) && !(r.headers.get("content-type") || "").includes("text/html")) {
              const buf = await r.arrayBuffer();
              item = { size: buf.byteLength, sha256: hex(await crypto.subtle.digest("SHA-256", buf)) };
            }
          } catch (e) { await sleep(1500); }
        }
        list.push(item);
        if (++done % 10 === 0 || done === todo.length) {
          document.title = "וידוא " + done + "/" + todo.length;
          say("מוודא מול מודל: " + done + " מתוך " + todo.length + " קבצים נקראו והושוו. לא לסגור את הלשונית.");
        }
      }
    };
    await Promise.all([one(), one(), one(), one()]);
    return { status: "verified", rows, students: rows.length, message: JSON.stringify(view).slice(0, 390) };
  };

  const offlineForm = (doc) => {
    const mark = doc.querySelector('form input[name="pluginaction"][value="uploadgrades"]');
    return mark ? mark.closest("form") : null;
  };
  const worksheet = async () => {
    const r = await fetch(OFFLINE + "downloadgrades", { credentials: "same-origin" });
    const type = (r.headers.get("content-type") || "").toLowerCase();
    if (r.status === 404 || /\/login\//.test(r.url)) throw new Stop("needs_login", LOGIN);
    if (!r.ok) throw new Stop("error", "מודל ענה " + r.status + " במקום גיליון הציונים.");
    if (type.includes("html")) {
      const doc = new DOMParser().parseFromString(await r.text(), "text/html");
      if (doc.querySelector('input[name="logintoken"]')) throw new Stop("needs_login", LOGIN);
      return { status: "not_enabled" };
    }
    const sheet = await r.blob();
    if (!sheet.size) throw new Stop("error", "מודל החזיר גיליון ציונים ריק.");
    await home("/worksheet", { method: "POST", headers: { "Content-Type": "text/plain" }, body: sheet });
    return null;
  };
  // The lines of Moodle's confirmation page are told apart by Moodle's own strings. The page may be in another
  // language than the one the strings come in by default (a course that forces its language; seen at BGU,
  // 2026-12-21: 1000 lines and none recognized), so they are asked in the page's language, Hebrew and English too
  const plain = (t) => (t || "").replace(/[\u200e\u200f\u202a-\u202e\u2066-\u2069]/g, "").replace(/\s+/g, " ").trim();
  const template = async (sesskey, doc) => {
    const langs = Array.from(new Set([null, ((doc && doc.documentElement.lang) || "").toLowerCase().replace("-", "_") || null, "he", "en"]));
    const ask = [];
    for (const lang of langs) {
      for (const id of ["gradeupdate", "feedbackupdate"]) {
        ask.push(Object.assign({ stringid: id, component: "assignfeedback_offline" }, lang ? { lang } : {}));
      }
    }
    const r = await fetch(ROOT + "/lib/ajax/service.php?sesskey=" + encodeURIComponent(sesskey) + "&info=core_get_strings",
      { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" },
        body: JSON.stringify([{ index: 0, methodname: "core_get_strings", args: { strings: ask } }]) });
    const got = await r.json().catch(() => null);
    const data = got && got[0] && !got[0].error && Array.isArray(got[0].data) ? got[0].data : [];
    const line = (id) => {
      const all = [];
      for (const d of data) {
        const text = d.stringid === id ? d.string : null;
        if (!text || !/\{\$a->\w+\}/.test(text)) continue;
        const parts = text.split(/\{\$a->\w+\}/).map((p) => plain(p).replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
        if (parts.some((p) => p.length > 1)) all.push(new RegExp("^\\s*" + parts.join("[\\s\\S]*") + "\\s*$"));
      }
      return all.length ? { test: (t) => all.some((re) => re.test(t)) } : null;
    };
    return { grade: line("gradeupdate"), feedback: line("feedbackupdate") };
  };
  const grades = async (job) => {
    const blob = await fromHome(job);
    const form = await page(OFFLINE + "uploadgrades");
    const f = offlineForm(form.doc);
    if (!f) return { status: "not_enabled" };
    const options = pickerOptions(form.text) || {};
    const repo = Object.values(options.repositories || {}).find((r) => r && r.type === "upload");
    const item = f.querySelector('input[type="hidden"][name="gradesfile"]') ||
      Array.from(f.querySelectorAll('input[type="hidden"]')).find((i) => options.itemid && String(i.value) === String(options.itemid));
    const sesskey = (f.querySelector('input[name="sesskey"]') || {}).value;
    const names = Array.from(f.elements).map((e) => e.name).filter(Boolean);
    const go = submitOf(f);
    if (!repo || !item || !item.value || !sesskey || !(options.context && options.context.id) || !go) {
      throw new Stop("error", "טופס גיליון הציונים של מודל בנוי אחרת ממה שהסקריפט מכיר (שדות: " + names.join(", ") +
        "; העלאת קובץ: " + (repo ? "יש" : "אין") + "). שום ציון לא השתנה.");
    }
    const words = await template(sesskey, form.doc);
    if (!words.grade) throw new Stop("error", "מודל לא נתן את הנוסח של שורת ציון בעמוד האישור, אז אי אפשר לספור אותן. שום ציון לא השתנה.");
    if (!options.accepted_types) options.accepted_types = [".csv"];
    await toDraft(blob, job.name, "text/csv", options, repo, item.value, sesskey, "גיליון הציונים");
    const body = fields(f);
    // Hebrew Moodle cannot read the dates of its own worksheet, and then skips every row as "changed since";
    // the sheet was fetched from Moodle a moment ago, so it is the current one
    if (f.querySelector('[name="ignoremodified"]')) body.set("ignoremodified", "1");
    body.append(go.name, go.value || "1");
    const preview = await page(new URL(f.getAttribute("action") || form.url, form.url).href, { method: "POST", body });
    const c = offlineForm(preview.doc);
    if (!c || !c.querySelector('input[name="confirm"]') || !c.querySelector('input[name="importid"]')) {
      const why = said(preview.doc).slice(0, 2).join(" | ").replace(/\d{5,}/g, "");
      throw new Stop("error", "מודל לא הציג את עמוד האישור של הציונים" + (c ? " (החזיר את הטופס)" : "") +
        (why ? ": " + why.slice(0, 200) : "") + ". שום ציון לא השתנה.");
    }
    const lines = Array.from(c.querySelectorAll("li")).map((li) => plain(li.textContent)).filter(Boolean);
    let count = 0, other = 0;
    for (const text of lines) {
      const g = words.grade.test(text), fb = !!words.feedback && words.feedback.test(text);
      if (g && !fb) count++;
      else if (!fb) other++;
    }
    // every line of that list is one change, and the grade lines are the ones counted: exactly `expected` of them
    // is the match, whatever else Moodle lists next to them (a feedback comment per student)
    if (count !== job.expected) {
      return { status: "mismatch", preview: count,
               message: "בעמוד האישור של מודל " + lines.length + " שורות: " + count + " שינויי ציון, " + other +
                 " שלא זוהו, וצפויים " + job.expected + " שינויי ציון. לא אישרתי, ושום ציון לא השתנה." };
    }
    if (job.dry_run) return { status: "dry_run_ok", preview: count, fields: names };
    const yes = submitOf(c);
    if (!yes) throw new Stop("error", "בעמוד האישור של מודל לא נמצא כפתור האישור. שום ציון לא השתנה.");
    const confirm = fields(c);
    confirm.append(yes.name, yes.value || "1");
    sent = true;
    const result = await page(new URL(c.getAttribute("action") || preview.url, preview.url).href, { method: "POST", body: confirm });
    return { status: "imported", preview: count, numbers: numbersIn(said(result.doc)) };
  };

  const report = async (out) => {
    const body = JSON.stringify({ name: out.name, status: out.status, numbers: out.numbers || [],
                                  preview: out.preview == null ? null : out.preview,
                                  fields: out.fields || [], message: out.message || "", rows: out.rows || undefined });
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
  const connect = () => new Promise((resolve) => {
    if (peer) return resolve();
    const local = ORIGINS.find((o) => o.startsWith("http://127.0.0.1")) || ORIGINS[ORIGINS.length - 1];
    say("לחצו כאן כדי לחבר את העמוד הזה למערכת שבמחשב. תיפתח לשונית של האתר: משאירים אותה פתוחה וחוזרים לכאן.");
    const box = document.getElementById("bodek-upload");
    box.style.cursor = "pointer";
    box.onclick = () => {
      peer = window.open(local + "/#/return", "_blank");
      if (!peer) return say("Chrome חסם את פתיחת הלשונית. מאשרים חלונות קופצים לאתר הזה (בסרגל הכתובת) ולוחצים כאן שוב.", "bad");
      box.onclick = null;
      box.style.cursor = "";
      resolve();
    };
  });
  const run = async () => {
    window.__bodekUpload = "running";
    await connect();
    window.addEventListener("beforeunload", leave);
    say("מתחבר למערכת שבמחשב הזה...");
    // The site's tab may still be loading, and what is asked before it listens is lost. So first a question that
    // changes nothing (a file with no name) until anything comes back, also "no such file": then the bridge is up
    let up = false;
    for (let i = 0; i < 40 && !up; i++) {
      try {
        await home("/zip?name=", { wait: 1000 });
        up = true;
      } catch (e) {
        up = /^home \d/.test(String(e && e.message));
        if (!up) await sleep(300);
      }
    }
    const NOT_CONNECTED = "הלשונית הזו לא מחוברת לאתר. את מודל פותחים מהכפתור \"העתק את הסקריפט ופתח את מודל\" שבאתר, מדביקים בלשונית " +
      "שנפתחה, ומשאירים את לשונית האתר פתוחה. אם ההעלאה באתר כבר לא מחכה: לוחצים שם שוב. שום דבר לא עלה.";
    if (!up) return end(NOT_CONNECTED, "bad");
    let fails = 0, asked = false;
    for (;;) {
      let job;
      try {
        job = await (await home("/next")).json();
      } catch (e) {
        if (++fails >= 8) {
          return end(asked ? "הקשר עם המערכת שבמחשב נותק. בודקים באתר מה עלה, ולוחצים שם \"המשך\"."
            : NOT_CONNECTED, "bad");
        }
        await sleep(2000);
        continue;
      }
      fails = 0;
      asked = true;
      if (job.state === "done") return end(job.message || "ההעלאה הסתיימה.", job.ok ? "done" : "bad");
      if (!["zip", "worksheet", "grades", "verify"].includes(job.state)) { await sleep(1500); continue; }
      if (job.state === "zip") {
        document.title = "העלאה " + job.index + "/" + job.total;
        say((job.dry_run ? "בדיקה יבשה (שום דבר לא מיובא): " : "מעלה למודל: ") + "קובץ " + job.index + " מתוך " + job.total +
          ", " + job.expected + " עבודות. לא לסגור את הלשונית.");
      } else if (job.state === "verify") {
        document.title = "וידוא מול מודל";
        say("מוודא מול מודל שכל קובץ וכל ציון נמצאים אצל הסטודנט הנכון. לא לסגור את הלשונית.");
      } else {
        document.title = "העלאת ציונים";
        say(job.state === "worksheet" ? "מביא ממודל גיליון ציונים טרי. לא לסגור את הלשונית."
          : (job.dry_run ? "בדיקה יבשה של הציונים (שום ציון לא משתנה): " : "מעלה ציונים למודל: ") + job.expected + " שינויי ציון. לא לסגור את הלשונית.");
      }
      let out;
      try {
        sent = false;
        out = job.state === "zip" ? await oneZip(job) : job.state === "grades" ? await grades(job)
          : job.state === "verify" ? await verify(job) : await worksheet();
        if (out === null) continue;
      } catch (e) {
        out = { status: sent ? "unknown" : (e.status || "error"),
                message: sent ? "הטופס נשלח למודל, אבל התשובה לא נקראה. ייתכן שמודל קיבל אותו: בודקים במודל."
                  : String((e && e.message) || e).slice(0, 400) };
      }
      out.name = job.name || "worksheet";
      if (out.said) console.log("[העלאה] מודל ענה: " + out.said);
      if (!(await report(out))) {
        return end("מה שמודל ענה לא הגיע למערכת שבמחשב. " + (sent ? "ייתכן שמודל כבר קיבל את מה שנשלח: בודקים במודל לפני שממשיכים." : ""), "bad");
      }
    }
  };
  run().catch((e) => end("ההעלאה נעצרה: " + String((e && e.message) || e), "bad"));
})();
