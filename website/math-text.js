// רכיב "הערה מתמטית": הערה של הבודק ("שגוי: t=-3/2 מחיבור המשוואות") הופכת ל-HTML שבו העברית נשארת מימין לשמאל
// וכל ביטוי מתמטי מוצג כנוסחה אמיתית (KaTeX), משמאל לימין, במקום שלו במשפט. בלי זה הדפדפן הופך את הסדר של
// ביטוי בתוך שורה עברית ("R2-R1→R2" נראה "R2→R2-R1"), ואי אפשר להבין מה נכתב.
// שני סוגי מתמטיקה בהערות: LaTeX בתוך $...$ (מחוון, הערות ישנות), וסימנים רגילים בתוך הטקסט (A^t, α≠1, t∈R).
// הרכיב עצמאי: מקבל טקסט, פונקציית הימלטות ו-KaTeX (אם יש) ומחזיר HTML. בלי KaTeX, או כשהוא נכשל, הביטוי מוצג
// כטקסט רגיל משמאל לימין. app.js רק קורא לו.
(function (root) {
  const HEB = /[\u0590-\u05FF]/;
  const FUNCS = ["sin", "cos", "tan", "det", "rank", "dim", "ker", "span", "log", "ln", "max", "min", "lim", "gcd", "tr", "Im", "Re", "Sp", "adj", "Null", "Col", "Row"];
  const SUP = { "⁰": "0", "¹": "1", "²": "2", "³": "3", "⁴": "4", "⁵": "5", "⁶": "6", "⁷": "7", "⁸": "8", "⁹": "9", "⁻": "-", "⁺": "+", "ⁿ": "n", "ᵗ": "t", "ᵀ": "T" };
  const SUB = { "₀": "0", "₁": "1", "₂": "2", "₃": "3", "₄": "4", "₅": "5", "₆": "6", "₇": "7", "₈": "8", "₉": "9" };
  // מה שהופך קטע לא-עברי לביטוי מתמטי (ולא למילה לועזית או למספר סתם)
  const MATHY = /[=^_+<>≤≥≠≈∈∉⊆⊂⊇⊃∩∪∖→←⇒⇐⇔↔·×÷√∞∅∀∃|{}αβγδελμπθσωφψΔΣΩℝℂℕℤℚ⁰¹²³⁴⁵⁶⁷⁸⁹⁻ⁿᵗᵀ₀-₉]/;
  const VARIABLE = /(^|[^A-Za-z])[A-Za-z]\d?(?![A-Za-z])/;   // אות בודדת: משתנה ("A", "x", "R2")
  const OPEN = { "(": ")", "[": "]", "{": "}" }, CLOSE = { ")": "(", "]": "[", "}": "{" };

  // גרש אחרי אות ("f'") הוא נגזרת ונשאר בנוסחה; גרש שיש לו בן זוג בקטע הוא מירכאה
  const prime = (run, at) => run[at] === "'" && /[A-Za-z)\]]/.test(run[at - 1] || "") && run.indexOf("'") === at;

  // קטע לא-עברי -> [לפני, הביטוי, אחרי]: סימני פיסוק ורווחים בקצוות, וסוגר שנפתח או נסגר בעברית, נשארים בחוץ
  function trim(run, afterHebrew) {
    let a = 0, b = run.length;
    const balanced = (s) => {
      const st = [];
      for (const c of s) {
        if (OPEN[c]) st.push(c);
        else if (CLOSE[c]) { if (st.pop() !== CLOSE[c]) return false; }
      }
      return !st.length;
    };
    for (let moved = true; moved && a < b;) {
      moved = false;
      while (a < b && /[\s.,;:!?"'״׳]/.test(run[a])) { a++; moved = true; }
      while (a < b && /[\s.,;:!?"'״׳]/.test(run[b - 1]) && !prime(run, b - 1)) { b--; moved = true; }
      if (a < b && afterHebrew && a === 0 && /[-–־]/.test(run[a])) { a++; moved = true; }   // "ל-I2": המקף של העברית
      if (a < b && !balanced(run.slice(a, b))) {
        if (OPEN[run[b - 1]]) { b--; moved = true; }             // "B (השאלה": הסוגר נפתח לפני העברית
        else if (CLOSE[run[a]]) { a++; moved = true; }
        else if (OPEN[run[a]] && balanced(run.slice(a + 1, b))) { a++; moved = true; }
        else if (CLOSE[run[b - 1]] && balanced(run.slice(a, b - 1))) { b--; moved = true; }
      }
    }
    return [run.slice(0, a), run.slice(a, b), run.slice(b)];
  }

  const ROW_ID = /^[A-Za-z]{1,2}\.\d+$/;   // מזהה של שורה במחוון ("H.13"), לא נוסחה
  // לא נוסחה: משפט באנגלית ("this is a test"), שם של קובץ או של שדה ("max_grade", "x.pdf"), כתובת או מייל
  const ENGLISH = /^[A-Za-z][A-Za-z'’.,\- ]*$/;
  const NAME = /^(?:https?:\/\/|www\.)|[\w.-]+@[\w-]+\.\w|\.(?:pdf|png|jpe?g|csv|json|zip|docx?|tex|py|js|html?)$|^[A-Za-z]{2,}(?:_[A-Za-z0-9]{2,})+$/i;
  const prose = (s) => ENGLISH.test(s) && (s.match(/[A-Za-z]{2,}/g) || []).filter((w) => !FUNCS.includes(w)).length >= 2;
  const isMath = (s) => !ROW_ID.test(s) && !NAME.test(s) && !prose(s) && (MATHY.test(s) || VARIABLE.test(s));

  // ביטוי בסימנים רגילים -> LaTeX
  function toLatex(src) {
    let s = String(src);
    if (s.includes("\\")) return s;                       // כבר LaTeX
    s = s.replace(/ \| /g, "\u0004");                                      // "{x | x>0}": כך ש
    s = s.replace(/([A-Za-z0-9α-ω)\]}]) +(?=[A-Za-z0-9α-ω(\[])/g, "$1\u0003");    // רווח בין שני איברים נשאר רווח
    s = s.replace(/[⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺ⁿᵗᵀ]+/g, (m) => `^{${[...m].map((c) => SUP[c]).join("")}}`);
    s = s.replace(/[₀-₉]+/g, (m) => `_{${[...m].map((c) => SUB[c]).join("")}}`);
    // x^{2}, x^{a_{1}} שנכתבו עם סוגריים: הם של החזקה, לא של קבוצה
    s = s.replace(/([\^_])\{((?:[^{}]|\{[^{}]*\})*)\}/g, (_, op, inner) => `${op}\u0001${inner.replace(/\{/g, "\u0001").replace(/\}/g, "\u0002")}\u0002`);
    s = s.replace(/[{}%#&]/g, (c) => `\\${c}`).replace(/\u0001/g, "{").replace(/\u0002/g, "}");
    s = s.replace(/\^\(([^()]*)\)/g, "^{($1)}").replace(/\^(-?\d+|-?[A-Za-z])/g, "^{$1}");
    s = s.replace(/_(\d+|[A-Za-z])/g, "_{$1}");
    s = s.replace(/[A-Za-z]{2,}/g, (w) => (FUNCS.includes(w) ? `\\operatorname{${w}}` : w));
    s = s.replace(/√\(([^()]*)\)/g, "\\sqrt{$1}").replace(/√(\d+|[A-Za-z])/g, "\\sqrt{$1}");
    // חצים וסימני השוואה שנכתבו במקלדת: R1<->R2, R2->R2-R1, x>=0, a!=b
    s = s.replace(/<->/g, "\\leftrightarrow ").replace(/->/g, "\\to ").replace(/<-(?=[A-Za-z])/g, "\\leftarrow ")
      .replace(/>=/g, "\\geq ").replace(/<=/g, "\\leq ").replace(/!=/g, "\\neq ");
    return s.replace(/\u0003/g, "\\ ").replace(/\u0004/g, " \\mid ");
  }

  // טקסט -> [{ t: "text" | "tex" | "plain", s, display }]. tex: LaTeX מתוך $...$; plain: ביטוי בסימנים רגילים
  function parts(str) {
    const text = String(str ?? "").replace(/\\\$/g, "\uE000");   // \$ הוא דולר, לא תחילת נוסחה
    const out = [];
    const re = /\$\$([\s\S]+?)\$\$|\$([^$]+?)\$/g;
    let last = 0, m, cut = false;
    const words = (chunk) => {
      // קטעים מקסימליים בלי אות עברית; קטע בלי אות לועזית, ספרה או סימן מתמטי הוא פיסוק ונשאר טקסט
      const runs = chunk.split(/([^\u0590-\u05FF\n]+)/);
      runs.forEach((run, i) => {
        if (!run) return;
        // קטע ארוך מאוד בלי עברית אינו נוסחה בהערה (ו-trim עליו איטי): נשאר טקסט
        if (i % 2 === 0 || run.length > 1500 || !/[A-Za-z0-9]/.test(run) && !MATHY.test(run)) { out.push({ t: "text", s: run }); return; }
        const before = runs[i - 1] || "";
        const [pre, body, post] = trim(run, HEB.test(before.slice(-1)));
        if (pre) out.push({ t: "text", s: pre });
        if (body) out.push({ t: isMath(body) ? "plain" : "ltr", s: body });
        if (post) out.push({ t: "text", s: post });
      });
    };
    while ((m = re.exec(text))) {
      const body = m[1] ?? m[2];
      // "5$ ועוד 3$": עברית בין שני דולרים היא משפט עם סכומים, לא נוסחה
      if (HEB.test(body) && !/\\(?:text|mbox|textrm)\b/.test(body)) { re.lastIndex = m.index + 1; continue; }
      if (m.index > last) words(text.slice(last, m.index));
      out.push({ t: "tex", s: body, display: m[1] != null });
      last = re.lastIndex;
    }
    let rest = text.slice(last);
    // הערה שנחתכה באמצע נוסחה ("וגם $x^2"): בלי הקוד השבור. דולר שאחריו עברית, כלום או דולר נוסף הוא סתם דולר
    const dangling = rest.lastIndexOf("$"), after = dangling === -1 ? "" : rest.slice(dangling + 1);
    if (after.trim() && !HEB.test(after) && !rest.slice(0, dangling).includes("$")) { rest = rest.slice(0, dangling); cut = true; }
    if (rest) words(rest);
    out.forEach((p) => { p.s = p.s.replace(/\uE000/g, p.t === "tex" ? "\\$" : "$"); });
    return { parts: out, cut };
  }

  // ה-HTML של הערה. esc: פונקציית ההימלטות של האתר; katex: window.katex או null
  function html(str, esc, katex) {
    const e = esc || ((s) => String(s));
    const { parts: ps, cut } = parts(str);
    const ltr = (s) => `<bdi class="mt-ltr" dir="ltr">${e(s)}</bdi>`;
    const render = (latex, display, fallback) => {
      if (!katex) return ltr(fallback);
      try { return katex.renderToString(latex, { displayMode: !!display, throwOnError: true, strict: "ignore", maxSize: 40, maxExpand: 300 }); }
      catch { return ltr(fallback); }
    };
    const body = ps.map((p) => (
      p.t === "tex" ? render(p.s, p.display, p.s)
        : p.t === "plain" ? render(toLatex(p.s), false, p.s)
          : p.t === "ltr" ? ltr(p.s)
            : e(p.s).replace(/\n/g, "<br>"))).join("");
    return cut ? `${body.replace(/[\s,;:-]+$/, "")}…` : body;
  }

  // הערה של סימון: כל שורה שמתחילה ב"שגוי:", "נכון:", "חסר:", "הערה:" מקבלת תווית, והשאר טקסט רגיל
  const TAGS = { "שגוי": "bad", "חסר": "bad", "נכון": "good", "הערה": "note" };
  function lines(str) {
    return String(str ?? "").split(/\n+/).map((l) => l.trim()).filter(Boolean).map((l) => {
      const m = /^(שגוי|חסר|נכון|הערה)\s*:\s*(.*)$/.exec(l);
      return m ? { tag: m[1], kind: TAGS[m[1]], text: m[2] } : { tag: "", kind: "", text: l };
    });
  }
  function noteHTML(str, esc, katex) {
    const e = esc || ((s) => String(s));
    return lines(str).map((l) => `<span class="mt-line">${l.tag ? `<b class="mt-tag ${l.kind}">${e(l.tag)}</b>` : ""}<span>${html(l.text, esc, katex)}</span></span>`).join("");
  }

  // HTML מהשרת (report/tex.py: טקסט שכבר עבר הימלטות, עם נוסחאות ב-$...$) -> אותו HTML עם הנוסחאות ב-KaTeX
  const UNESC = { "&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&#x27;": "'", "&#39;": "'" };
  function sheetHTML(src, esc, katex) {
    const e = esc || ((s) => String(s));
    return String(src ?? "").split(/(\$\$[\s\S]+?\$\$|\$[^$]+?\$)/g).map((part) => {
      const display = part.startsWith("$$");
      if (!(display || (part.startsWith("$") && part.length > 1))) return part;
      let tex = part.slice(display ? 2 : 1, display ? -2 : -1).replace(/&(?:amp|lt|gt|quot|#x27|#39);/g, (m) => UNESC[m]);
      // פקודות של הגיליונות ש-KaTeX לא מכיר: חץ של פעולת שורה (gauss), ורווחים של LaTeX
      // \grstep[a]{b}: חץ של פעולת שורה; \grstepi{a}{b}: זוג חצים, הפעולה a וההפוכה שלה b
      const ARG = "\\{((?:[^{}]|\\{[^{}]*\\})*)\\}";
      tex = tex.replace(new RegExp(`\\\\grstepi\\s*${ARG}\\s*${ARG}`, "g"), (_, a, b) => `\\xrightleftharpoons[${b}]{${a}}`);
      tex = tex.replace(new RegExp(`\\\\grstep\\s*(?:\\[([^\\]]*)\\])?\\s*${ARG}`, "g"), (_, a, b) => `\\xrightarrow{${a || b || ""}}`);
      tex = tex.replace(/\\(?:hfill|allowbreak|displaystyle\b)/g, (m) => (m === "\\displaystyle" ? m : ""));
      if (!katex) return `<bdi class="mt-ltr" dir="ltr">${e(tex)}</bdi>`;
      try { return katex.renderToString(tex, { displayMode: display, throwOnError: false, strict: "ignore", maxSize: 40, maxExpand: 300 }); }
      catch { return `<bdi class="mt-ltr" dir="ltr">${e(tex)}</bdi>`; }
    }).join("");
  }

  const api = { parts, toLatex, html, lines, noteHTML, sheetHTML, trim, isMath };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.MathText = api;
})(typeof window !== "undefined" ? window : globalThis);
