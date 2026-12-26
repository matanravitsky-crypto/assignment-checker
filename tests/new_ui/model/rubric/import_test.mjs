// website/new/model/rubric/import.js. Run: node tests/new_ui/model/rubric/import_test.mjs
import assert from "node:assert";
import * as NM from "../../../../website/new/model/index.js";
import { run, test } from "../../page.mjs";

test("import: which files, and what it costs before the yes", () => {
  assert.deepStrictEqual(NM.IMPORT_ACCEPT, [".pdf", ".png", ".jpg", ".jpeg", ".docx", ".md", ".txt"]);
  assert.strictEqual(NM.IMPORT_MAX, 30000000);
  assert.strictEqual(NM.importCheck("rubric.PDF", 1000), "");
  assert.strictEqual(NM.importCheck("a.b.docx", 1000), "");
  for (const [name, size] of [["rubric.exe", 10], ["rubric", 10], ["rubric.pdf", 0], ["rubric.pdf", 30000001], ["", 5], [".md", 5]])
    assert.notStrictEqual(NM.importCheck(name, size), "", `${name} ${size}`);
  assert.strictEqual(NM.importCheck("rubric.pdf", 30000000), "");
  // tokens from the size: 6,000 for the brief and the answer's shape; a PDF page (about 150 KB) is 3,000 (read as an image, written back),
  // an image is one page, text is read once and written once (about 3 bytes a token); rounded up to a thousand
  assert.strictEqual(NM.importTokens("r.pdf", 300000), 12000);
  assert.strictEqual(NM.importTokens("r.pdf", 10), 9000);
  assert.strictEqual(NM.importTokens("r.png", 4000000), 9000);
  assert.strictEqual(NM.importTokens("r.md", 3000), 8000);
  assert.strictEqual(NM.importTokens("r.txt", 3001), 9000);
  assert.ok(NM.importTokens("r.pdf", 20000000) > NM.importTokens("r.pdf", 3000000));
  const line = NM.importCostLine("r.pdf", 300000);
  assert.ok(line.includes("≈ 12,000 טוקנים") && line.includes("Claude"), line);
  const ask = NM.importAsk("r.pdf", 300000, false);
  assert.ok(ask.startsWith(line) && ask.includes("r.pdf") && ask.trim().endsWith("?"), ask);
  assert.ok(NM.importAsk("r.pdf", 300000, true).includes("הטיוטה הקיימת"));
  assert.ok(!NM.importAsk("r.pdf", 300000, false).includes("הטיוטה הקיימת"));
});
test("importRows: the import's points against what grading uses now", () => {
  const info = { points: [{ label: "קבוצות 11", points: 25, match: "דף קבוצות 11" }, { label: "קבוצות 12", points: 20, match: "דף קבוצות 12" }, { label: "שאלה 9", points: 5, match: null }] };
  const rows = NM.importRows(info, { "דף קבוצות 11": 20, "דף קבוצות 12": 20, "דף מרוכבים 6": 10 });
  assert.deepStrictEqual(rows.map((r) => [r.label, r.got, r.expected, r.ok]), [["קבוצות 11", 25, 20, false], ["קבוצות 12", 20, 20, true],
    ["שאלה 9", 5, null, false], ["דף מרוכבים 6", null, 10, false]]);
  assert.deepStrictEqual(rows.map((r) => r.kind), ["differs", "same", "unmatched", "missing"]);
  assert.deepStrictEqual(NM.importRows({ points: [] }, {}), []);
  assert.deepStrictEqual(NM.importRows(null, null), []);
});
test("an assignment with no questions yet: the approve writes them from the rubric, and the screen says so", () => {
  const writes = [{ label: "8א", points: 7 }, { label: "8ב", points: 8 }, { label: "16", points: 8.5 }], points = writes.map((p) => ({ ...p, match: p.label }));
  assert.deepStrictEqual(NM.importRows({ points, writes }, {}).map((r) => [r.label, r.got, r.expected, r.ok, r.kind]),
    [["8א", 7, null, true, "new"], ["8ב", 8, null, true, "new"], ["16", 8.5, null, true, "new"]]);
  const line = NM.importWritesLine({ now: {}, writes });
  assert.ok(line.includes("3 סעיפים") && line.includes("23.5 נקודות") && line.includes("עוד אין שאלות"), line);
  assert.ok(!NM.importWritesLine({ now: { "דף 8": 15 }, writes }).includes("עוד אין שאלות"));
  assert.strictEqual(NM.importWritesLine({ now: {}, writes: null }), "");
  assert.strictEqual(NM.importWritesLine(null), "");
  assert.deepStrictEqual(NM.questionsToPick({}), []);                                   // no second "כל המטלה" in the select
  assert.deepStrictEqual(NM.questionsToPick({ rubric: [{ label: "8", points: 15 }] }).map((q) => q.label), ["8"]);
});
test("an imported rubric has one line saying it changes by importing again", () => {
  assert.ok(NM.REIMPORT_LINE.includes("ייבוא מחדש"));
  assert.strictEqual(NM.noRound({ imported: true, draft: null }), NM.REIMPORT_LINE);
  assert.ok(NM.noRound({ imported: false, draft: { kind: "imported" } }).includes("מתקנים את הטקסט"));      // a draft that was imported: no round either
  assert.strictEqual(NM.noRound({ imported: false, draft: { kind: "built" } }), "");
  assert.strictEqual(NM.noRound({ imported: false, draft: null }), "");
  assert.strictEqual(NM.noRound(null), "");
});

await run();
