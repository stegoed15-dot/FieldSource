// Splits a ranked list into tiers wherever the drop to the next player is much
// bigger than the drops around it. Returns the tier number (1-based) per row.
export function tierBreaks(values, { window = 8, factor = 2.0, minSize = 3, maxSize = 14 } = {}) {
  const n = values.length;
  const tiers = new Array(n).fill(1);
  if (n === 0) return tiers;
  const gaps = values.map((v, i) => (i === 0 ? 0 : Math.max(0, values[i - 1] - v)));
  let tier = 1;
  let size = 1;
  for (let i = 1; i < n; i++) {
    const lo = Math.max(1, i - window);
    const hi = Math.min(n - 1, i + window);
    let sum = 0;
    let count = 0;
    for (let j = lo; j <= hi; j++) if (j !== i) { sum += gaps[j]; count++; }
    const local = count ? sum / count : 0;
    const big = gaps[i] > 0 && gaps[i] > factor * local;
    if ((big && size >= minSize) || size >= maxSize) { tier++; size = 0; }
    tiers[i] = tier;
    size++;
  }
  return tiers;
}
