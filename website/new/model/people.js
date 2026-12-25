// How the page speaks to the person: the greeting, and the name of a role.

export const FEMALE = new Set();
export const greeting = (name) => (!name ? "" : `${FEMALE.has(name) ? "ברוכה הבאה" : "ברוך הבא"}, ${name}`);
// who is signed in, in the sidebar (website/auth.js ROLES); with no permissions list, as before
export const ROLE_NAMES = { admin: "אדמין", manager: "מנהל קורס", editor: "בודק תרגילים", viewer: "צופה" };
export const roleName = (me) => (me ? ROLE_NAMES[me.role] || String(me.role || "") : "בודק/ת תרגילים");

// the welcome line of the courses page for the person signed in: the first name of the permissions list, in a neutral
// form (the current site has no gendered one); no permissions list: greeting(), as before
export const firstName = (name) => String(name || "").trim().split(/\s+/)[0] || "";
export const hello = (me, name) => (me ? (firstName(me.name) ? `שלום, ${firstName(me.name)}` : "שלום") : greeting(name));
