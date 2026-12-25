// What the page keeps in this browser.
// ---------- השלבים שהאתר הנוכחי מריץ: משיכה, בדיקה והחזרה ----------
// the current site's choices saved on this computer (website/app.js store: the same origin and keys): how many to
// grade or take, and what goes with a grading run (the model, the instructions)
export const store = {
  get(k, d) { try { const v = localStorage.getItem("ac:" + k); return v == null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem("ac:" + k, JSON.stringify(v)); } catch {} },
};
