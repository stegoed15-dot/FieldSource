// Trade maths, shared by the page and the tests.
//
// Each player is worth their value over replacement (redraft: this season; keeper: five
// seasons). Values are raised to a power above 1 before adding, so one star is worth more
// than two players whose values add up to the same total: a roster spot can only hold one.

export const STAR_POWER = 1.25;
export const FAIR_MARGIN = 0.05;

export function sideScore(values) {
  return values.reduce((sum, v) => sum + Math.pow(Math.max(Number(v) || 0, 0), STAR_POWER), 0);
}

export function verdict(aValues, bValues) {
  const a = sideScore(aValues);
  const b = sideScore(bValues);
  const top = Math.max(a, b);
  if (top === 0) return { a, b, winner: null, margin: 0, fair: true };
  const margin = Math.abs(a - b) / top;
  if (margin < FAIR_MARGIN) return { a, b, winner: null, margin, fair: true };
  return { a, b, winner: a > b ? "A" : "B", margin, fair: false };
}

// Future draft picks (keeper mode).
//
// In a keeper league the best players are kept, so next year's draft starts after them.
// A pick is worth the keeper value of the player who would go at that spot once every
// team has kept its players, discounted for how far away the draft is.
export const PICK_DISCOUNT = [0.85, 0.7, 0.55];  // next year's draft, the one after, ...
export const SLOT = { early: 2, mid: 5, late: 9 }; // pick within a 10-team round

export function pickValue(sortedKeeperValues, { yearsAhead, round, slot, keepers, teams = 10 }) {
  const within = typeof slot === "number" ? slot : SLOT[slot] ?? SLOT.mid;
  const index = keepers * teams + (round - 1) * teams + (Math.min(within, teams) - 1);
  const value = sortedKeeperValues[index] ?? 0;
  const discount = PICK_DISCOUNT[Math.max(yearsAhead, 1) - 1] ?? PICK_DISCOUNT[PICK_DISCOUNT.length - 1];
  return Math.max(value, 0) * discount;
}
