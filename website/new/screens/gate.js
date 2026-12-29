// Before the site: connecting, "אין חיבור", and "איך קוראים לך?".
import { NA } from "../api.js";
import { lgBox, lgBtn } from "../core/help.js";
import { $, esc } from "../core/html.js";
import { ICON } from "../core/icons.js";
import { load, loadFresh, meSaved } from "../core/loading.js";
import { menu } from "../core/nav.js";
import { render } from "../core/router.js";
import { myName, S } from "../core/state.js";

const SETUP = "https://bodek-hacham.vercel.app/";

const BRAND = `<div class="brand"><span class="brand-mark" aria-hidden="true"><svg viewBox="0 0 32 32"><path d="M8 17l5 5 11-13" /></svg></span>
    <span class="brand-text"><strong>בודק חכם</strong><small>בדיקה אוטומטית של תרגילי בית</small></span></div>`;
function nameHTML() {
  const renaming = S.me && S.me.set;
  return `<form class="login-card" id="name-form" autocomplete="on">${BRAND}
      <h1>${renaming ? "שינוי השם" : "איך קוראים לך?"}</h1>
      <p>השם שלך בצוות: כך רואים מי לקח איזו עבודה ומי בדק. נשמר במחשב הזה, בלי סיסמה.</p>
      <div class="field"><label for="nm-name">השם שלך</label><input id="nm-name" name="name" autocomplete="given-name" maxlength="40" required value="${esc(S.nameDraft)}"></div>
      <button class="btn primary lg" type="submit" ${S.nameBusy ? "disabled" : ""}>${S.nameBusy ? "שומר…" : "המשך"}</button>
      ${renaming ? `<button class="btn ghost gate-cancel" type="button" data-act="name-cancel">ביטול</button>` : ""}
      ${S.nameError ? `<p class="gate-error" role="alert">${ICON.warn}<span>${esc(S.nameError)}</span></p>` : ""}
      <p class="login-note">${lgBtn("name")}</p>${lgBox("name", true)}
    </form>`;
}
function offlineHTML() {
  const why = NA.describeError(S.error);
  return `<div class="login-card">${BRAND}
      <h1>${S.error && S.error.status === 0 ? "אין חיבור למערכת" : "משהו חסר במחשב הזה"}</h1>
      <p class="gate-why">${ICON.warn}<span>${esc(why)}${/[.!?]$/.test(why) ? "" : "."}</span></p>
      <p>המספרים של הממשק באים מהמערכת שרצה במחשב הזה. כשהיא עולה, הדף מתחבר לבד.</p>
      <div class="gate-actions"><a class="btn primary" href="${SETUP}" target="_blank" rel="noopener">${ICON.link}להוראות החיבור</a>
        <button class="btn secondary" type="button" data-act="retry">לנסות שוב</button></div>
      <p class="login-note">${lgBtn("offline")}</p>${lgBox("offline", true)}
    </div>`;
}
// S.reading: the system answered and is reading the shared folder. After an update that is the whole folder
const loadingHTML = () => `<div class="login-card">${BRAND}<p class="gate-why muted">${S.reading ? "קורא את התיקייה המשותפת…" : "מתחבר למערכת במחשב הזה…"}</p>
      ${S.reading ? `<p class="gate-hint muted">אחרי עדכון של המערכת זה יכול לקחת דקה או שתיים. הדף ייפתח לבד, אין צורך לרענן.</p>` : ""}</div>`;

async function saveName(name) {
  S.nameDraft = name;
  if (!name.trim()) { S.nameError = "צריך לכתוב שם."; S.nameErrorNet = false; render(); return; }
  S.nameBusy = true; S.nameError = ""; S.nameErrorNet = false; render();
  try {
    S.me = await NA.setMe(name.trim());
    meSaved();
    S.naming = false;
    S.nameBusy = false;
    await loadFresh();  // a load a poll began before the save would bring the old name back
  } catch (e) {
    S.nameBusy = false;
    S.nameError = NA.describeError(e);
    S.nameErrorNet = e.status === 0;
    render();
  }
}

export const hooks = {
  gate: () => (S.loading ? loadingHTML() : S.error ? offlineHTML() : (S.me && !S.me.set) || S.naming ? nameHTML() : ""),
  loaded() { if (S.nameErrorNet) { S.nameError = ""; S.nameErrorNet = false; } },   // "no connection" from a name save: there is one now
  unsaved: () => S.naming || S.nameBusy || (S.me && !S.me.set && S.nameDraft.trim()),
  saving: () => S.nameBusy,
  input(t) { if (t.id === "nm-name") S.nameDraft = t.value; },
  submit(form, e) {
    if (form.id !== "name-form") return false;
    e.preventDefault();
    if (!S.nameBusy) saveName($("#nm-name").value);
    return true;
  },
  acts: {
    retry() { S.loading = true; S.error = null; render(); load(); },
    rename() { menu(false); S.naming = true; S.nameDraft = myName(); S.nameError = ""; render(); $("#nm-name")?.focus(); },
    "name-cancel"() { S.naming = false; S.nameError = ""; render(); },
    "sign-out"() { menu(false); if (window.BodekAuth) window.BodekAuth.signOut(); },
  },
};
