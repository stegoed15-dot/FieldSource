import { test } from "node:test";
import assert from "node:assert/strict";
import { sideScore, verdict } from "./trade.mjs";

test("one star beats two players with the same total value", () => {
  const r = verdict([1000], [500, 500]);
  assert.equal(r.winner, "A");
});

test("close trades are called fair", () => {
  const r = verdict([1000], [990]);
  assert.equal(r.fair, true);
  assert.equal(r.winner, null);
});

test("negative values count as zero", () => {
  assert.equal(sideScore([-200, 0]), 0);
});

test("empty sides are fair", () => {
  assert.equal(verdict([], []).fair, true);
});
