// Is Claude Code ready on this computer (GET api/ready): the one step that is missing.

// this computer's Claude Code, from GET api/ready (actions.readiness): install first, then sign-in, then ready. A running
// install or sign-in is busy (the panel asks again every READY_POLL_MS, and stops after READY_GIVE_UP_MS = LOGIN_MINUTES)
export const READY_POLL_MS = 3000, READY_GIVE_UP_MS = 600000;
export function readyStep(d) {
  const x = (step, text, busy = false) => ({ step, text, busy });
  if (!d) return x("unknown", "בודק אם Claude Code מותקן ומחובר במחשב הזה…");
  if (!d.installed) return d.installing ? x("installing", "מתקין את Claude Code… (כדקה)", true) : x("install", "Claude Code לא מותקן במחשב הזה.");
  if (!d.logged_in) {
    return d.login_running ? x("logging", "נפתח דף התחברות בדפדפן. אחרי ההתחברות זה יתעדכן לבד.", true)
      : x("login", "Claude Code מותקן, אבל לא מחובר לחשבון שלך.");
  }
  return x("ok", "Claude Code מחובר. אפשר לבדוק עבודות מהמחשב הזה.");
}
