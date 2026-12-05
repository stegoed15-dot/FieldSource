import test from "node:test";
import assert from "node:assert/strict";
import { tierBreaks } from "./tiers.mjs";

test("breaks at a big drop", () => {
  const t = tierBreaks([100, 99, 98, 97, 70, 69, 68, 67]);
  assert.deepEqual(t, [1, 1, 1, 1, 2, 2, 2, 2]);
});

test("keeps tiers at least three long and no longer than the cap", () => {
  const t = tierBreaks([100, 60, 59, 58, 57], { minSize: 3 });
  assert.equal(t[1], 1);
  const flat = tierBreaks(Array.from({ length: 30 }, (_, i) => 100 - i), { maxSize: 10 });
  assert.equal(Math.max(...flat), 3);
});

test("handles an empty list", () => {
  assert.deepEqual(tierBreaks([]), []);
});
