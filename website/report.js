/* חלון "הפקת דוח": דוח PDF לסגל ההוראה על מטלה, ממודל הנתונים של המערכת במחשב (report/ ב-dashboard/web_server.py).
   החלון מצויר מעל הדף ולא בתוכו, כי האתר מצייר את עצמו מחדש כשהתיקייה משתנה והחלון היה נעלם באמצע בחירה.
   הדוח עצמו נבנה בשרת (Chrome שבמחשב מדפיס אותו), והאתר רק בוחר מה לכלול ומוריד את הקובץ. */
(function () {
  "use strict";
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const enc = encodeURIComponent;
  const OPTIONS = [
    ["summary", "עמוד פתיחה: מה למדנו (הטיוטה לעריכה למטה)"], ["detail", "פירוט לפי שאלה וסעיף (בלי זה: רק עמוד הפתיחה)"], ["cover", "עמוד ראשון של הדוח המפורט"], ["toc", "תוכן עניינים"], ["question_text", "נוסח השאלה"],
    ["solution", "פתרון המרצה"], ["mistakes", "טעויות נפוצות"],
  ];
  const DETAIL_ONLY = new Set(["cover", "toc", "question_text", "solution", "mistakes"]);   // חלות רק על הפירוט
  let overlay = null;

  const when = (iso) => { try { return new Date(iso).toLocaleString("he-IL", { dateStyle: "short", timeStyle: "short" }); } catch { return iso || ""; } };

  function close() {
    overlay?.remove();
    overlay = null;
    document.removeEventListener("keydown", onKey);
  }
  function onKey(e) { if (e.key === "Escape") close(); }

  function savedHTML(ctx, v) {
    const s = v.saved;
    if (!s) {
      return `<p>עוד לא נשמר דוח למטלה הזו. הדוח לא נבנה לבד: מפיקים אותו כאן, אחרי שעוברים על הטיוטה${v.complete ? "" : ` (נבדקו ${v.graded} מתוך ${v.submitted})`}.</p>`;
    }
    const url = `${ctx.base}api/report/file?course=${enc(ctx.course)}&assignment=${enc(ctx.assignment)}`;
    return `<p><b>הדוח האחרון שהופק:</b> ${esc(when(s.generated_at))}${s.by ? ` על ידי ${esc(s.by)}` : ""}.<br>
      מכיל <b>${s.graded}</b> מתוך <b>${s.submitted}</b> עבודות${s.complete ? "" : ", לפני שכולן נבדקו"}.</p>
      <a class="btn secondary small" href="${url}">הורד את הדוח השמור</a>`;
  }

  function treeHTML(v) {
    return v.questions.map((q, qi) => `<div class="rp-q">
      <label class="rp-row rp-qrow"><input type="checkbox" data-q="${qi}" checked><b>${esc(q.name)}</b></label>
      ${q.units.map((u) => `<label class="rp-row rp-urow"><input type="checkbox" data-unit="${esc(u.id)}" data-parent="${qi}" checked>${esc(u.title)}</label>`).join("")}
    </div>`).join("");
  }

  // עריכת הטעויות הנפוצות לפני ההפקה: ניסוח אחר או הסתרה. נשמר ליד הדוח וחל על כל דוח שיופק אחר כך (report/edits.py)
  function editHTML(v) {
    const units = v.questions.flatMap((q, qi) => q.units.map((u, ui) => ({ q, u, qi, ui }))).filter((x) => x.u.mistakes && x.u.mistakes.length);
    if (!units.length) return "";
    const info = v.edits_info ? `<p class="muted">עריכות שמורות${v.edits_info.saved_by ? ` על ידי ${esc(v.edits_info.saved_by)}` : ""}${v.edits_info.saved_at ? `, ${esc(when(v.edits_info.saved_at))}` : ""}.</p>` : "";
    return `<details class="rp-edit" data-edit ${v.edits_info ? "open" : ""}><summary>עריכת הטעויות הנפוצות לפני ההפקה (לא חובה)</summary>
      <div class="rp-edit-body">
        <p class="hint">אפשר לשנות את הניסוח של טעות או להסתיר אותה. העריכות נשמרות למטלה וחלות על כל דוח שיופק אחר כך. נוסחה כותבים בין סימני $, למשל $A\subseteq B$.</p>${info}
        ${units.map(({ q, u, qi, ui }) => `<div class="rp-edit-unit"><h4>${esc(q.name)} · ${esc(u.title)}</h4>
          ${u.mistakes.map((m, ri) => `<div class="rp-erow ${m.hidden ? "hidden" : ""}" data-row="${qi}:${ui}:${ri}">
            <textarea data-text aria-label="ניסוח הטעות">${esc(m.text)}</textarea><span class="rp-pct">${m.pct ?? "—"}% מהעבודות</span>
            <div class="rp-eact"><label class="rp-row"><input type="checkbox" data-hide ${m.hidden ? "checked" : ""}>הסתר את הטעות מהדוח</label>
              <button type="button" class="rp-restore" data-restore>החזר את הניסוח המקורי</button></div></div>`).join("")}
        </div>`).join("")}
        <div><button class="btn secondary small" data-save-edits>שמור עריכות</button></div>
      </div></details>`;
  }

  // עריכת עמוד הפתיחה ("מה למדנו"): ברירת המחדל שמישה בלי עריכה, ומשנים רק מה שלא נכון. המספרים לא נערכים: הם נגזרים מההגדרה שמוצגת ליד כל נושא
  const PLACES = (s) => [...new Set([...s.problems.map((p) => p.id), "p1", "p2", "p3", "p4", "p5", "p6"])].sort()
    .map((id) => [id, `בעיה מרכזית ${id.slice(1)}`]).concat([["less", "טעויות נוספות, פחות נפוצות"], ["hidden", "לא בדוח"]]);

  function summaryBody(s) {
    const places = PLACES(s);
    return `<p class="hint">הטיוטה מוכנה גם בלי עריכה. הנושאים הם טעויות דומות שקובצו אוטומטית, והאחוזים הם אחוז התלמידים שעשו אותן. את האחוזים לא עורכים: אם מספר נראה לא נכון, משנים את הנושא ששייכת אליו הטעות. אפשר לבקש מ-Claude הצעה לאיחוד הנושאים ולהמלצות, ואז לעבור עליה.</p>
      <div><button class="btn secondary small" data-suggest>הצע טיוטה עם Claude</button></div>
      <label class="rp-lab">שורת הפתיחה<textarea data-sum-headline rows="2">${esc(s.headline)}</textarea></label>
      <label class="rp-lab">משפט נוסף בפתיחה (לא חובה; כל שורה נפרדת)<textarea data-sum-intro rows="2">${esc(s.intro)}</textarea></label>
      <h4>הבעיות המרכזיות</h4>
      ${s.problems.length ? s.problems.map((p) => `<div class="rp-prob" data-prob="${esc(p.id)}">
        <input data-p-title value="${esc(p.title)}" aria-label="כותרת הבעיה"><span class="rp-pct">${p.pct}% מהתלמידים</span>
        <textarea data-p-lead rows="1" placeholder="משפט הסבר (לא חובה)" aria-label="הסבר">${esc(p.lead)}</textarea>
        <textarea data-p-rec rows="2" placeholder="המלצה לשיעור: פעולה אחת שהמרצה עושה בכיתה (לא חובה; כל שורה נפרדת)" aria-label="המלצה לשיעור">${esc(p.recommendation)}</textarea></div>`).join("")
        : '<p class="muted">אין נושא שהגיע לסף של בעיה מרכזית. אפשר לשייך נושאים לבעיה ברשימה שמתחת.</p>'}
      <h4>כל הנושאים</h4>
      ${s.themes.map((t) => `<div class="rp-th" data-th="${esc(t.id)}">
        <input data-t-name value="${esc(t.name)}" aria-label="שם הנושא"><span class="rp-pct">${t.pct}% (${t.count})</span>
        <select data-t-place aria-label="איפה הנושא מופיע">${places.map(([id, label]) => `<option value="${id}" ${id === t.place ? "selected" : ""}>${label}</option>`).join("")}</select>
        <small class="muted">${esc(t.how)}${t.n_variants > 1 ? `; מאחד ${t.n_variants} ניסוחים, למשל: ${esc((t.variants[0] || {}).text || "")}` : ""}</small>
        ${t.place !== "hidden" ? `<select class="rp-mergesel" data-merge="${esc(t.id)}" aria-label="אחד עם שורה אחרת"><option value="">אחד עם שורה אחרת…</option>${s.themes.filter((o) => o.id !== t.id && o.place !== "hidden").map((o) => `<option value="${esc(o.id)}">${o.pct}% ${esc(o.name)}</option>`).join("")}</select>` : ""}
        ${(t.merged || []).length ? `<div class="rp-merged"><small>אוחדו אליו (אותה טעות בניסוח אחר):</small>${t.merged.map((m) => `<div class="rp-m"><span>${m.pct}% ${esc(m.name)}</span><button class="btn ghost small" data-unmerge="${esc(m.id)}">הפרד</button></div>`).join("")}</div>` : ""}</div>`).join("")}
      <div><button class="btn secondary small" data-save-summary>שמור את הטיוטה</button></div>`;
  }

  function summaryHTML(v) {
    if (!v.summary) return "";
    const e = v.summary.edits || {}, edited = Object.keys(e.themes || {}).length || Object.keys(e.problems || {}).length || e.headline || e.intro;
    return `<details class="rp-edit" data-summary ${edited ? "open" : ""}><summary>טיוטה של עמוד הפתיחה, לעריכה לפני ההפקה</summary>
      <div class="rp-edit-body" data-summary-body>${summaryBody(v.summary)}</div></details>`;
  }

  // רק מה שהשתנה מברירת המחדל נשמר, כדי שהטיוטה תמשיך להתעדכן כשהנתונים משתנים
  function collectSummary(dlg, s) {
    const out = { themes: {}, problems: {} };
    for (const [tid, e] of Object.entries((s.edits || {}).themes || {})) {   // איחודים קיימים נשמרים, חוץ ממה שהופרד עכשיו
      if (e.into && !(dlg._unmerged || new Set()).has(tid)) out.themes[tid] = { into: e.into };
    }
    for (const [tid, head] of Object.entries(dlg._merges || {})) out.themes[tid] = { into: head };   // איחוד חדש שהאדם ביקש
    const hl = dlg.querySelector("[data-sum-headline]").value.trim(), intro = dlg.querySelector("[data-sum-intro]").value.trim();
    if (hl && hl !== s.headline_auto) out.headline = hl;
    if (intro) out.intro = intro;
    dlg.querySelectorAll("[data-th]").forEach((row) => {
      const t = s.themes.find((x) => x.id === row.dataset.th); if (!t) return;
      const name = row.querySelector("[data-t-name]").value.trim(), place = row.querySelector("[data-t-place]").value, e = {};
      if (name && name !== t.auto_name) e.name = name;
      if (place !== t.auto_place) e.place = place;
      if (Object.keys(e).length) out.themes[t.id] = { ...(out.themes[t.id] || {}), ...e };
    });
    dlg.querySelectorAll("[data-prob]").forEach((box) => {
      const p = s.problems.find((x) => x.id === box.dataset.prob); if (!p) return;
      const title = box.querySelector("[data-p-title]").value.trim(), lead = box.querySelector("[data-p-lead]").value.trim(), rec = box.querySelector("[data-p-rec]").value.trim(), e = {};
      if (title && title !== p.auto_title) e.title = title;
      if (lead) e.lead = lead;
      if (rec) e.recommendation = rec;
      if (Object.keys(e).length) out.problems[p.id] = e;
    });
    return out;
  }

  async function summaryCall(ctx, v, dlg, path, body) {
    const r = await fetch(ctx.base + path, {
      method: "POST", cache: "no-store", headers: { "Content-Type": "application/json", "X-Assignment-Checker": "1" },
      body: JSON.stringify({ course: ctx.course, assignment: ctx.assignment, ...body }),
    });
    const d = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(d.error || `הטיוטה לא נשמרה (שגיאה ${r.status})`);
    v.summary = d;
    dlg.querySelector("[data-summary-body]").innerHTML = summaryBody(d);
    dlg.dataset.dirtySum = "";
  }

  const saveSummary = (ctx, v, dlg) => summaryCall(ctx, v, dlg, "api/report/summary", { edits: collectSummary(dlg, v.summary) });

  // מה הצוות שינה: {מזהה סעיף: {ניסוח מקורי: {text, hidden}}}, רק מה שבאמת שונה
  function collectEdits(dlg, v) {
    const out = {};
    dlg.querySelectorAll("[data-row]").forEach((row) => {
      const [qi, ui, ri] = row.dataset.row.split(":").map(Number);
      const u = v.questions[qi].units[ui], m = u.mistakes[ri];
      const text = row.querySelector("[data-text]").value.trim(), hidden = row.querySelector("[data-hide]").checked;
      const e = {};
      if (text && text !== m.key) e.text = text;
      if (hidden) e.hidden = true;
      if (Object.keys(e).length) (out[u.id] ||= {})[m.key] = e;
    });
    return out;
  }

  async function saveEdits(ctx, v, dlg) {
    const r = await fetch(ctx.base + "api/report/edits", {
      method: "POST", cache: "no-store",
      headers: { "Content-Type": "application/json", "X-Assignment-Checker": "1" },
      body: JSON.stringify({ course: ctx.course, assignment: ctx.assignment, edits: { mistakes: collectEdits(dlg, v) } }),
    });
    if (!r.ok) {
      const d = await r.json().catch(() => ({}));
      throw new Error(d.error || `העריכות לא נשמרו (שגיאה ${r.status})`);
    }
    const nv = await r.json();
    v.questions = nv.questions; v.edits_info = nv.edits_info;
    dlg.dataset.dirty = "";
  }

  function paint(ctx, v) {
    const dlg = overlay.querySelector(".rp-dialog");
    if (!v.ready) {
      dlg.innerHTML = `<header><h2>הפקת דוח לסגל ההוראה</h2><button class="rp-x" data-close aria-label="סגור">×</button></header>
        <div class="rp-body"><p>עוד אין עבודות שנבדקו במטלה הזו, ולכן אין על מה להפיק דוח.</p></div>
        <footer><button class="btn ghost" data-close>סגור</button></footer>`;
      return;
    }
    dlg.innerHTML = `<header><div><h2>הפקת דוח לסגל ההוראה</h2><p class="muted">${esc(ctx.title || "")}</p></div>
        <button class="rp-x" data-close aria-label="סגור">×</button></header>
      <div class="rp-body">
        <section class="rp-saved" data-saved>${savedHTML(ctx, v)}</section>
        <p class="rp-basis">הדוח יתבסס על <b>${v.graded}</b> מתוך <b>${v.submitted}</b> עבודות שנבדקו עד עכשיו${v.complete ? "" : ". עוד לא כולן נבדקו, והמספרים עלולים להשתנות"}.</p>
        <div class="rp-cols">
        <fieldset class="rp-set"><legend>מה לכלול</legend>
          ${OPTIONS.map(([k, label]) => `<label class="rp-row ${DETAIL_ONLY.has(k) ? "rp-dep" : ""}"><input type="checkbox" data-opt="${k}" ${v.options[k] ? "checked" : ""}>${label}</label>`
            + (k === "solution" ? `<div class="rp-sub">
              <label class="rp-row"><input type="radio" name="rp-sol" value="full" checked>פתרון מלא</label>
              <label class="rp-row"><input type="radio" name="rp-sol" value="final">תשובה סופית בלבד (בסעיף שאין בו תשובה מסומנת יוצג הפתרון המלא)</label></div>` : "")).join("")}
        </fieldset>
        <fieldset class="rp-set"><legend>בחירת שאלות וסעיפים</legend><div class="rp-tree">${treeHTML(v)}</div></fieldset>
        </div>
        ${summaryHTML(v)}
        ${editHTML(v)}
        <p class="hint">דוח מלא נשמר כדוח האחרון של המטלה, וכל אחד בצוות יכול להוריד אותו. דוח עם בחירה חלקית, או רק עמוד הפתיחה, לא נשמר.</p>
      </div>
      <footer><button class="btn primary" data-go>הפק והורד PDF</button><button class="btn ghost" data-close>סגור</button>
        <span class="rp-status" role="status" aria-live="polite"></span></footer>`;
    syncParents(dlg);
    syncDetail(dlg);

    dlg.addEventListener("input", (e) => {
      if (e.target.closest("[data-row]")) dlg.dataset.dirty = "1";
      if (e.target.closest("[data-summary]")) dlg.dataset.dirtySum = "1";
    });
    dlg.addEventListener("change", (e) => {
      const t = e.target;
      if (t.matches("[data-merge]")) {   // "אחד עם שורה אחרת": הנושא (ומה שכבר אוחד אליו) נכנס לשורה שנבחרה
        if (!t.value) return;
        const me = v.summary.themes.find((x) => x.id === t.dataset.merge), status = dlg.querySelector(".rp-status");
        dlg._merges = { [t.dataset.merge]: t.value };
        (me?.merged || []).forEach((m) => { dlg._merges[m.id] = t.value; });
        status.textContent = "מאחד…";
        saveSummary(ctx, v, dlg).then(() => { dlg._merges = {}; status.textContent = "השורות אוחדו."; }).catch((err) => { dlg._merges = {}; status.textContent = err.message; });
        return;
      }
      if (t.dataset.opt === "detail") syncDetail(dlg);
      if (t.closest("[data-summary]")) { dlg.dataset.dirtySum = "1"; return; }
      if (t.matches("[data-hide]")) { t.closest("[data-row]").classList.toggle("hidden", t.checked); dlg.dataset.dirty = "1"; return; }
      if (t.dataset.q != null) dlg.querySelectorAll(`[data-parent="${t.dataset.q}"]`).forEach((c) => { c.checked = t.checked; });
      syncParents(dlg);
    });
    dlg.addEventListener("click", (e) => {
      if (e.target.closest("[data-close]")) close();
      else if (e.target.closest("[data-go]")) generate(ctx, v, dlg);
      else if (e.target.closest("[data-save-summary]")) {
        const status = dlg.querySelector(".rp-status");
        status.textContent = "שומר את הטיוטה…";
        saveSummary(ctx, v, dlg).then(() => { status.textContent = "הטיוטה נשמרה, והיא תופיע בדוח הבא."; }).catch((err) => { status.textContent = err.message; });
      } else if (e.target.closest("[data-unmerge]")) {
        const status = dlg.querySelector(".rp-status");
        (dlg._unmerged = dlg._unmerged || new Set()).add(e.target.closest("[data-unmerge]").dataset.unmerge);
        status.textContent = "מפריד…";
        saveSummary(ctx, v, dlg).then(() => { dlg._unmerged = new Set(); status.textContent = "הנושא הופרד לשורה נפרדת."; }).catch((err) => { status.textContent = err.message; });
      } else if (e.target.closest("[data-suggest]")) {
        const status = dlg.querySelector(".rp-status"), btn = e.target.closest("[data-suggest]");
        btn.disabled = true; status.textContent = "Claude מכין הצעה, זה לוקח כחצי דקה…";
        summaryCall(ctx, v, dlg, "api/report/summary/suggest", {})
          .then(() => { status.textContent = "ההצעה מוכנה. עברו עליה ושנו מה שלא נכון."; })
          .catch((err) => { status.textContent = err.message; }).finally(() => { btn.disabled = false; });
      }
      else if (e.target.closest("[data-restore]")) {
        const row = e.target.closest("[data-row]"), [qi, ui, ri] = row.dataset.row.split(":").map(Number);
        row.querySelector("[data-text]").value = v.questions[qi].units[ui].mistakes[ri].key;
        row.querySelector("[data-hide]").checked = false; row.classList.remove("hidden"); dlg.dataset.dirty = "1";
      } else if (e.target.closest("[data-save-edits]")) {
        const status = dlg.querySelector(".rp-status");
        status.textContent = "שומר את העריכות…";
        saveEdits(ctx, v, dlg).then(() => { status.textContent = "העריכות נשמרו, והן יופיעו בדוח הבא."; }).catch((err) => { status.textContent = err.message; });
      }
    });
  }

  // בלי פירוט: האפשרויות של הפירוט ובחירת השאלות והסעיפים מתעממות ולא נבחרות
  function syncDetail(dlg) {
    const on = dlg.querySelector('[data-opt="detail"]')?.checked !== false;
    dlg.querySelectorAll(".rp-dep input, .rp-tree input, [name=rp-sol]").forEach((c) => { c.disabled = !on; });
    dlg.querySelectorAll(".rp-dep, .rp-tree, .rp-sub").forEach((x) => { x.style.opacity = on ? "" : "0.45"; });
  }

  // תיבת השאלה: מסומנת כשכל הסעיפים שלה מסומנים, ובינייניים כשחלקם
  function syncParents(dlg) {
    dlg.querySelectorAll("[data-q]").forEach((q) => {
      const kids = [...dlg.querySelectorAll(`[data-parent="${q.dataset.q}"]`)];
      const on = kids.filter((c) => c.checked).length;
      q.checked = on === kids.length;
      q.indeterminate = on > 0 && on < kids.length;
    });
  }

  async function generate(ctx, v, dlg) {
    const status = dlg.querySelector(".rp-status"), btn = dlg.querySelector("[data-go]");
    const options = {};
    dlg.querySelectorAll("[data-opt]").forEach((c) => { options[c.dataset.opt] = c.checked; });
    options.solution_mode = dlg.querySelector('input[name="rp-sol"]:checked')?.value || "full";
    const all = [...dlg.querySelectorAll("[data-unit]")], chosen = all.filter((c) => c.checked);
    if (options.detail && !chosen.length) { status.textContent = "צריך לבחור לפחות סעיף אחד."; return; }
    if (!options.detail && !options.summary) { status.textContent = "צריך לסמן עמוד פתיחה או פירוט."; return; }
    options.units = !options.detail || chosen.length === all.length ? null : chosen.map((c) => c.dataset.unit);
    btn.disabled = true;
    status.textContent = "מפיק את הדוח, זה לוקח כמה עשרות שניות…";
    try {
      if (dlg.dataset.dirty) await saveEdits(ctx, v, dlg);   // עריכות שעוד לא נשמרו נכנסות לדוח הזה
      if (dlg.dataset.dirtySum) await saveSummary(ctx, v, dlg);
      const r = await fetch(ctx.base + "api/report", {
        method: "POST", cache: "no-store",
        headers: { "Content-Type": "application/json", "X-Assignment-Checker": "1" },
        body: JSON.stringify({ course: ctx.course, assignment: ctx.assignment, options }),
      });
      if (!r.ok) {
        const d = await r.json().catch(() => ({}));
        throw new Error(d.error || `המערכת במחשב החזירה שגיאה ${r.status}`);
      }
      const url = URL.createObjectURL(await r.blob());
      const a = document.createElement("a");
      a.href = url;
      a.download = `${(ctx.title || "דוח").replace(/[\\/:*?"<>|]+/g, " ").trim()} - ${options.detail ? "דוח לסגל" : "סיכום קצר"}.pdf`;
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 10000);
      status.textContent = "הדוח הורד.";
      // הדוח המלא נשמר: מרעננים את התיבה של הדוח השמור
      ctx.api(`api/report?course=${enc(ctx.course)}&assignment=${enc(ctx.assignment)}`).then((nv) => {
        const box = dlg.querySelector("[data-saved]");
        if (box) box.innerHTML = savedHTML(ctx, nv);
      }).catch(() => {});
    } catch (e) {
      status.textContent = e.message || "הדוח לא הופק.";
    } finally {
      btn.disabled = false;
    }
  }

  async function open(ctx) {
    close();
    overlay = document.createElement("div");
    overlay.className = "rp-overlay";
    overlay.innerHTML = `<div class="rp-dialog" role="dialog" aria-modal="true" aria-label="הפקת דוח"><p class="rp-body muted">טוען…</p></div>`;
    document.body.appendChild(overlay);
    overlay.addEventListener("click", (e) => { if (e.target === overlay) close(); });
    document.addEventListener("keydown", onKey);
    try {
      paint(ctx, await ctx.api(`api/report?course=${enc(ctx.course)}&assignment=${enc(ctx.assignment)}`));
    } catch (e) {
      overlay.querySelector(".rp-dialog").innerHTML = `<div class="rp-body"><p>${esc(e.message || "לא ניתן לטעון את פרטי הדוח.")}</p><button class="btn ghost" data-close>סגור</button></div>`;
      overlay.querySelector("[data-close]").addEventListener("click", close);
    }
  }

  window.ReportDialog = { open };
})();
