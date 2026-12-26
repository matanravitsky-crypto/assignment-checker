// The integrity banner (GET api/integrity).

// read as integrityBannerHTML of website/app.js reads it: the report of this assignment, without its "info" lines
export const INTEGRITY_LEVEL = { reject: "שגיאה", warn: "אזהרה", info: "ידיעה" };
export function integrityOf(list, a) {
  const r = a && Array.isArray(list) ? list.find((x) => x.course === a.courseFolder && x.folder === a.folder) : null;
  const problems = r ? (r.problems || []).filter((p) => p.level !== "info") : [];
  if (!problems.length) return { problems: [], text: "", fixable: 0, checkedAt: r ? r.checked_at || "" : "" };
  const s = r.summary || {};
  const text = `שלמות הנתונים: ${s.reject ? `${s.reject} שגיאות` : ""}${s.reject && s.warn ? ", " : ""}${s.warn ? `${s.warn} אזהרות` : ""}`;
  return { problems, text, reject: s.reject || 0, fixable: (r.fixable || []).length, checkedAt: r.checked_at || "" };
}
