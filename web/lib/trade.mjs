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
