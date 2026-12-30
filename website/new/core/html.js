// Small helpers for building HTML: every text from outside goes through esc (or pretty, for one with math in it).
import * as NM from "../model/index.js";

export const $ = (sel, root = document) => root.querySelector(sel);
export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
export const plural = (n, one, many) => (n === 1 ? one : `${n} ${many}`);
// a text with commands and keys in it (the server's NO_KEY): escaped, each command or key kept left to right
export const ltrHTML = (text) => NM.ltrParts(text).map((p) => (p.ltr ? `<bdi dir="ltr">${esc(p.t)}</bdi>` : esc(p.t))).join("");
export const when = (iso) => {
  const m = String(iso || "").match(/^(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2}))?/);
  if (!m) return "—";
  return `${Number(m[3])}/${Number(m[2])}${m[1] !== String(new Date().getFullYear()) ? `/${m[1]}` : ""}${m[4] ? ` ${m[4]}:${m[5]}` : ""}`;
};
export const initials = (name) => String(name || "").split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join("");
export const dots = (n, on, cap = 300) => Array.from({ length: Math.min(n, cap) }, (_, i) => `<i class="d ${i < on ? "on" : "off"}"></i>`).join("");
export const num = (x) => (x == null || x === "" || !Number.isFinite(Number(x)) ? "—" : String(Number(x)));

// a grader's note: plain text whose formulas keep their direction inside a Hebrew line
export const noteHTML = (text) => NM.mathParts(text).map((p) => (p.ltr ? `<bdi dir="ltr">${esc(p.t)}</bdi>` : esc(p.t))).join("");
// a text with LaTeX in it ($...$): drawn by website/plain-math.js when it is there
export const pretty = (t) => (window.PlainMath ? window.PlainMath.html(NM.lowered(NM.mathReady(noRowName(t))), noteHTML) : noteHTML(noRowName(t)));
// the name grading keeps in the grade files for a mistake with no row (grading.NO_ROW), in the site's word for a rubric
const noRowName = (t) => String(t ?? "").replace("טעות בלי שורה במחוון", "טעות בלי שורה במכוון");
