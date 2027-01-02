// The pull that counts first (Matan, 2026-12-31: "how many were pulled out of how many there are, from Moodle itself").
// A person pastes it into the Console of the assignment's grading page, like moodle/console_watch.js, which it holds
// (__PULL__: the whole pull script). The pull reads the grading table and calls window.__bodekChoose with what it found;
// here that goes to the tab that opened Moodle, the site's own tab (window.opener, at one of __ORIGINS__), and the pull
// waits until the person says there how many to take. One paste for the count and for the pull.
//   this page → the site  { bodekCount: TOKEN, users, submitted, waiting }
//   the site → this page  { bodekTake: TOKEN, limit }      0 = everyone who was not pulled yet
//   this page → the site  { bodekTaking: TOKEN }           it heard, and the download begins
// Numbers only, never a student. It changes nothing in Moodle.
(() => {
  const ORIGINS = __ORIGINS__, TOKEN = "__TOKEN__";
  // The next pull asks for what came in from an hour before this one was taken in (console_script.since_ms), so the
  // table that was read here may not wait long for an answer
  const CHOOSE_MS = 15 * 60 * 1000;
  const site = window.opener && !window.opener.closed ? window.opener : null;
  const tell = (what) => { for (const origin of ORIGINS) site.postMessage(what, origin); };
  if (window.__bodekStopWaiting) window.__bodekStopWaiting();  // pasted again: only the last one listens
  window.__bodekStopWaiting = null;
  window.__bodekChoose = (found) => new Promise((resolve) => {
    if (!site || site.closed) { resolve({ error: "no site tab" }); return; }
    tell({ bodekCount: TOKEN, users: found.users, submitted: found.submitted, waiting: found.waiting });
    if (!found.waiting) { resolve({ nothing: true }); return; }
    const bar = document.getElementById("bodek-pull");
    if (bar) bar.textContent = "במודל " + found.submitted + " הגשות, ומהן " + found.waiting +
      " עוד לא נמשכו. חוזרים לאתר ובוחרים כמה למשוך. לא לסגור את הלשונית.";
    const stop = () => { clearTimeout(timer); window.removeEventListener("message", hear); };
    const hear = (e) => {
      const d = e.data;
      if (e.source !== site || !ORIGINS.includes(e.origin) || !d || d.bodekTake !== TOKEN) return;
      if (!Number.isInteger(d.limit) || d.limit < 0) return;
      stop();
      tell({ bodekTaking: TOKEN });
      resolve({ limit: d.limit });
    };
    const timer = setTimeout(() => { stop(); resolve({ error: "no choice" }); }, CHOOSE_MS);
    window.__bodekStopWaiting = stop;
    window.addEventListener("message", hear);
  });
  window.__bodekFromSite = true;  // its last line sends the person back to the site, not to Claude
  __PULL__;
})();
