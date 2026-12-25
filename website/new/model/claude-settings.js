// Claude's settings of the grading: the model, how many in parallel, the official solution. Saved in this browser.
import { GRADE_CLAUDE } from "./grading.js";

// website/app.js: localStorage "ac:instr.grade" is the text (a string); "ac:claude" the whole object {model, parallel,
// sendSolution} (state.claude, written whole by setPath/persistSetting on every change). The two sites read each other's
export const GRADE_MODELS = ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"];
export const claudeOf = (saved) => (saved && typeof saved === "object" && !Array.isArray(saved) ? saved : GRADE_CLAUDE);
// one setting changed: the same object with that key (as the current site's setPath does)
export const claudeWith = (saved, key, value) => ({ ...claudeOf(saved), [key]: value });
// how many in parallel, as the field allows: a whole number from 1 to 20
export const parallelOf = (v) => { const n = Math.round(Number(v)); return Number.isFinite(n) ? Math.min(20, Math.max(1, n)) : 1; };
