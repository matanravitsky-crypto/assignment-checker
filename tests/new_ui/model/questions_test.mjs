// website/new/model/questions.js. Run: node tests/new_ui/model/questions_test.mjs
import assert from "node:assert";
import * as NM from "../../../website/new/model/index.js";
import { run, test } from "../page.mjs";

test("shortLabels: the sheet's name is left out only when every section is of the same sheet", () => {
  assert.deepStrictEqual(NM.shortLabels(["דף וקטורים 8א", "דף וקטורים 8ב", "דף וקטורים 16"]), ["8א", "8ב", "16"]);
  assert.deepStrictEqual(NM.shortLabels(["קבוצות 11", "מרוכבים 6א"]), ["קבוצות 11", "מרוכבים 6א"]);
  assert.deepStrictEqual(NM.shortLabels(["8א", "דף 9"]), ["8א", "דף 9"]);
  assert.deepStrictEqual([NM.shortLabels(["8א"]), NM.shortLabels([]), NM.shortLabels(undefined)], [["8א"], [], []]);
});

await run();
