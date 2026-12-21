/* חלון "הפקת דוח": דוח PDF לסגל ההוראה על מטלה, ממודל הנתונים של המערכת במחשב (report/ ב-dashboard/web_server.py).
   החלון מצויר מעל הדף ולא בתוכו, כי האתר מצייר את עצמו מחדש כשהתיקייה משתנה והחלון היה נעלם באמצע בחירה.
   הדוח עצמו נבנה בשרת (Chrome שבמחשב מדפיס אותו). האתר רק שואל מה להפיק, מבקש מ-Claude לקבץ טעויות דומות,
   נותן לאדם לאשר כל איחוד (אריאל, 2026-12-04: "רק לאשר או לא לאשר, בלי עריכה"), ומוריד את הקובץ. */
(function () {
  "use strict";
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  // שם של טעות כותב נוסחאות ב-LaTeX: מוצג כסימנים רגילים, דרך הרכיב המשותף של האתר (plain-math.js)
  const pretty = (s) => (window.PlainMath ? window.PlainMath.html(s, esc) : esc(s));
  const enc = encodeURIComponent;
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
    if (!s) return "";
    const url = (window.BodekAuth ? window.BodekAuth.withKey : (u) => u)(`${ctx.base}api/report/file?course=${enc(ctx.course)}&assignment=${enc(ctx.assignment)}`);
    return `<p><a class="btn secondary small" href="${url}">הורד את הדוח האחרון (${esc(when(s.generated_at))})</a></p>`;
  }

  function treeHTML(v) {
    return v.questions.map((q, qi) => `<div class="rp-q">
      <label class="rp-row rp-qrow"><input type="checkbox" data-q="${qi}" checked><b>${esc(q.name)}</b></label>
      ${q.units.map((u) => `<label class="rp-row rp-urow"><input type="checkbox" data-unit="${esc(u.id)}" data-parent="${qi}" checked>${esc(u.title)}</label>`).join("")}
    </div>`).join("");
  }

  const head = (ctx) => `<header><div><h2>הפקת דוח</h2><p class="muted">${esc(ctx.title || "")}</p></div>
        <button class="rp-x" data-close aria-label="סגור">×</button></header>`;

  function paint(ctx, v) {
    const dlg = overlay.querySelector(".rp-dialog");
    if (!v.ready) {
      dlg.innerHTML = `${head(ctx)}<div class="rp-body"><p>עוד אין עבודות שנבדקו במטלה הזו.</p></div>
        <footer><button class="btn ghost" data-close>סגור</button></footer>`;
      dlg.addEventListener("click", (e) => { if (e.target.closest("[data-close]")) close(); });
      return;
    }
    dlg.innerHTML = `${head(ctx)}
      <div class="rp-body">
        ${savedHTML(ctx, v)}
        <div class="rp-cols">
        <fieldset class="rp-set"><legend>מה להפיק</legend>
          <label class="rp-row"><input type="radio" name="rp-mode" value="short">דוח מקוצר: טעויות נפוצות והמלצות לסגל בלבד</label>
          <label class="rp-row"><input type="radio" name="rp-mode" value="full" checked>דוח מלא</label>
          <div class="rp-sub">
            <label class="rp-row"><input type="radio" name="rp-sol" value="full" checked>פתרון מרצה מלא</label>
            <label class="rp-row"><input type="radio" name="rp-sol" value="final">תשובה סופית בלבד (בסעיף שאין בו תשובה מסומנת יוצג הפתרון המלא)</label></div>
        </fieldset>
        <fieldset class="rp-set"><legend>בחירת שאלות וסעיפים</legend><div class="rp-tree">${treeHTML(v)}</div></fieldset>
        </div>
      </div>
      <footer><button class="btn primary" data-go>הפק והורד PDF</button><button class="btn ghost" data-close>סגור</button>
        <span class="rp-status" role="status" aria-live="polite"></span></footer>`;
    syncParents(dlg);
    syncDetail(dlg);

    dlg.addEventListener("change", (e) => {
      const t = e.target;
      if (t.name === "rp-mode") syncDetail(dlg);
      if (t.dataset.q != null) dlg.querySelectorAll(`[data-parent="${t.dataset.q}"]`).forEach((c) => { c.checked = t.checked; });
      syncParents(dlg);
    });
    dlg.addEventListener("click", (e) => {
      if (e.target.closest("[data-close]")) close();
      else if (e.target.closest("[data-go]")) start(ctx, dlg);
    });
  }

  // בדוח מקוצר: בחירת הפתרון ובחירת השאלות והסעיפים מתעממות
  function syncDetail(dlg) {
    const on = dlg.querySelector('input[name="rp-mode"]:checked')?.value !== "short";
    dlg.querySelectorAll(".rp-tree input, [name=rp-sol]").forEach((c) => { c.disabled = !on; });
    dlg.querySelectorAll(".rp-tree, .rp-sub").forEach((x) => { x.style.opacity = on ? "" : "0.45"; });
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

  async function post(ctx, path, body) {
    const r = await fetch(ctx.base + path, {
      method: "POST", cache: "no-store", headers: { "Content-Type": "application/json", "X-Assignment-Checker": "1", ...(window.BodekAuth ? window.BodekAuth.headers() : {}) },
      body: JSON.stringify({ course: ctx.course, assignment: ctx.assignment, ...body }),
    });
    if (!r.ok) {
      const d = await r.json().catch(() => ({}));
      throw new Error(d.error || `המערכת במחשב החזירה שגיאה ${r.status}`);
    }
    return r;
  }

  // מה שהאדם בחר בחלון: סוג הדוח, הפתרון והסעיפים
  function readOptions(dlg, status) {
    const full = dlg.querySelector('input[name="rp-mode"]:checked')?.value !== "short";
    const options = full
      ? { summary: true, detail: true, cover: true, toc: true, question_text: true, solution: true, mistakes: true }
      : { summary: true, detail: false, cover: false, toc: false, question_text: false, solution: false, mistakes: false };
    options.solution_mode = dlg.querySelector('input[name="rp-sol"]:checked')?.value || "full";
    const all = [...dlg.querySelectorAll("[data-unit]")], chosen = all.filter((c) => c.checked);
    if (full && !chosen.length) { status.textContent = "צריך לבחור לפחות סעיף אחד."; return null; }
    options.units = !full || chosen.length === all.length ? null : chosen.map((c) => c.dataset.unit);
    return options;
  }

  // לחיצה על "הפק": Claude מקבץ טעויות דומות, והאדם מאשר כל איחוד. בלי איחודים להצגה: ישר להפקה
  async function start(ctx, dlg) {
    const status = dlg.querySelector(".rp-status"), btn = dlg.querySelector("[data-go]");
    const options = readOptions(dlg, status);
    if (!options) return;
    btn.disabled = true;
    status.textContent = "Claude מקבץ טעויות דומות, זה לוקח כחצי דקה…";
    let summary = null, note = "";
    try {
      summary = await (await post(ctx, "api/report/summary/suggest", {})).json();
    } catch (e) {
      note = `הקיבוץ של Claude לא הצליח (${e.message}). הדוח הופק עם הקיבוץ האוטומטי.`;
    }
    // רק איחוד ש-Claude לא בטוח בו מגיע לאדם; איחוד ברור כבר נשמר
    const byId = Object.fromEntries((summary?.themes || []).map((t) => [t.id, t]));
    const groups = (summary?.maybe || []).map((g) => ({ head: g.head, ids: [g.head, ...g.members], names: [g.head, ...g.members].map((id) => byId[id]?.name).filter(Boolean) })).filter((g) => g.names.length > 1);
    if (!groups.length) { btn.disabled = false; return generate(ctx, dlg, options, note); }
    approve(ctx, dlg, options, summary, groups);
  }

  // מסך האישור: רק מה ש-Claude לא בטוח בו. לכל ניסוח בנפרד: לאחד / להשאיר נפרד / למחוק (בלי עריכת טקסט)
  function approve(ctx, dlg, options, summary, groups) {
    dlg.innerHTML = `${head(ctx)}
      <div class="rp-body">
        <h3>Claude לא בטוח אם אלה אותה טעות</h3>
        <p class="rp-hint" style="margin:0 0 6px">בכל קבוצה, ניסוחים מסומנים יאוחדו לטעות אחת. ניסוח שלא מסומן נשאר בנפרד.</p>
        ${groups.map((g, i) => `<div data-group="${i}" style="border-top:1px solid #e3e6ee;padding:10px 0">
          ${g.names.map((n, k) => `<div data-item="${k}" style="display:flex;align-items:center;justify-content:space-between;gap:14px;padding:4px 0">
            <label class="rp-row" style="flex:1"><input type="checkbox" data-merge checked><span>${pretty(n)}</span></label>
            <label class="rp-row" style="white-space:nowrap"><input type="checkbox" data-remove>הסר מהדוח</label></div>`).join("")}
          </div>`).join("")}
      </div>
      <footer><button class="btn primary" data-go>הפק והורד PDF</button><button class="btn ghost" data-close>סגור</button>
        <span class="rp-status" role="status" aria-live="polite"></span></footer>`;
    dlg.onclick = async (e) => {
      if (e.target.closest("[data-close]")) return close();
      if (e.target.matches("[data-remove]")) { const row = e.target.closest("[data-item]"), m = row.querySelector("[data-merge]"); m.disabled = e.target.checked; row.style.opacity = e.target.checked ? ".5" : ""; return; }
      if (!e.target.closest("[data-go]")) return;
      const status = dlg.querySelector(".rp-status"), btn = dlg.querySelector("[data-go]");
      btn.disabled = true;
      try {
        const edits = JSON.parse(JSON.stringify(summary.edits || {}));
        edits.themes ||= {}; edits.problems ||= {};
        dlg.querySelectorAll("[data-group]").forEach((box) => {
          const g = groups[Number(box.dataset.group)];
          const picks = [...box.querySelectorAll("[data-item]")].map((row) => row.querySelector("[data-remove]").checked ? "delete" : row.querySelector("[data-merge]").checked ? "same" : "split");
          const place = edits.themes[g.head]?.place;
          const same = g.ids.filter((_, k) => picks[k] === "same");
          const anchor = same[0];
          g.ids.forEach((id, k) => {
            if (picks[k] === "delete") edits.themes[id] = { ...(edits.themes[id] || {}), place: "hidden", into: undefined };
            else if (picks[k] === "same" && id !== anchor && same.length > 1) edits.themes[id] = { into: anchor };
            else if (id === g.head) edits.themes[id] = { ...(edits.themes[id] || {}), into: undefined };   // הראשון נשאר במקומו
          });
          if (anchor && anchor !== g.head && place) edits.themes[anchor] = { ...(edits.themes[anchor] || {}), place, into: undefined };
        });
        status.textContent = "שומר…";
        await post(ctx, "api/report/summary", { edits });
        await generate(ctx, dlg, options, "");
      } catch (err) {
        status.textContent = err.message || "הדוח לא הופק.";
      } finally {
        btn.disabled = false;
      }
    };
  }

  async function generate(ctx, dlg, options, note) {
    const status = dlg.querySelector(".rp-status"), btn = dlg.querySelector("[data-go]");
    btn.disabled = true;
    status.textContent = "מפיק את הדוח, זה לוקח כמה עשרות שניות…";
    try {
      const r = await post(ctx, "api/report", { options });
      const url = URL.createObjectURL(await r.blob());
      const a = document.createElement("a");
      a.href = url;
      a.download = `${(ctx.title || "דוח").replace(/[\\/:*?"<>|]+/g, " ").trim()} - ${options.detail ? "דוח לסגל" : "סיכום קצר"}.pdf`;
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 10000);
      status.textContent = note || "הדוח הורד.";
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
