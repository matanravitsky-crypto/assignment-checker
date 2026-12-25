// Two questions about the page itself: is there math to draw, and how to find a field again after a redraw.

// the dilemmas of a draft (GET api/new/rubric/dilemmas): how many wait and how many were decided
// formulas as Claude writes them, in the shapes plain-math.js draws: \frac32, an arrow over a letter, a small matrix in one line
export function mathReady(text) {
  return String(text == null ? "" : text)
    .replace(/\\[dt]?frac\s*(\d)\s*(\d)/g, "\\frac{$1}{$2}")
    .replace(/\\(?:vec|overrightarrow)\s*(?:\{([^{}]*)\}|([A-Za-z]))/g, (_, a, b) => { const x = (a || b || "").trim(); return x.length === 1 ? `${x}\u20d7` : x; })
    .replace(/\\begin\{([pbv]?)matrix\}([\s\S]*?)\\end\{\1matrix\}/g, (_, k, body) => {
      const rows = body.split("\\\\").map((r) => r.split("&").map((c) => c.trim()).join(", ")).filter(Boolean).join("; ");
      return k === "b" ? `[${rows}]` : k === "v" ? `|${rows}|` : `(${rows})`;
    });
}
// a form field without an id, found again after the page is drawn: its tag and data-* attributes (a radio: its value too)
export function fieldSelector(el) {
  const tag = String((el && el.tagName) || "").toLowerCase(), data = Object.entries((el && el.dataset) || {});
  if (!["input", "textarea", "select"].includes(tag) || !data.length) return "";
  const q = (v) => String(v).replace(/["\\]/g, "\\$&").replace(/\n/g, "\\a ");
  const attrs = data.map(([k, v]) => `[data-${k.replace(/[A-Z]/g, (c) => "-" + c.toLowerCase())}="${q(v)}"]`);
  return tag + attrs.join("") + (el.type === "radio" ? `[value="${q(el.value)}"]` : "");
}
