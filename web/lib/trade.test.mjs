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

import { pickValue } from "./trade.mjs";

const values = Array.from({ length: 200 }, (_, i) => 1000 - 5 * i); // 1000, 995, ...

test("a pick is worth the player left at that spot after keepers", () => {
  // 3 keepers x 10 teams = 30 kept; round 1 mid pick (5th) = 35th player = index 34
  assert.equal(pickValue(values, { yearsAhead: 1, round: 1, slot: "mid", keepers: 3 }), (1000 - 5 * 34) * 0.85);
});

test("later rounds, later slots and later years are worth less", () => {
  const base = { yearsAhead: 1, round: 1, slot: "early", keepers: 3 };
  const v = pickValue(values, base);
  assert.ok(pickValue(values, { ...base, slot: "late" }) < v);
  assert.ok(pickValue(values, { ...base, round: 2 }) < v);
  assert.ok(pickValue(values, { ...base, yearsAhead: 2 }) < v);
});

test("more keepers make picks worth less", () => {
  const base = { yearsAhead: 1, round: 1, slot: "mid" };
  assert.ok(pickValue(values, { ...base, keepers: 8 }) < pickValue(values, { ...base, keepers: 2 }));
});
