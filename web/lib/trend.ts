// Riser / faller arrows. Each page compares the number it ranks on with a
// baseline the player already has, so the arrow says which way he is heading.
import type { Row } from "./data";

export type Trend = { dir: "up" | "down"; note: string } | null;

const MIN_CHANGE = 4; // fantasy points per game

function arrow(now: number, then: number, label: string): Trend {
  const diff = now - then;
  if (!Number.isFinite(diff) || Math.abs(diff) < MIN_CHANGE) return null;
  const sign = diff > 0 ? "+" : "";
  return { dir: diff > 0 ? "up" : "down", note: `${sign}${diff.toFixed(0)} vs ${label} (${then.toFixed(0)})` };
}

const num = (v: Row[string]) => (typeof v === "number" ? v : NaN);

function ordinal(n: number) {
  const s = ["th", "st", "nd", "rd"], v = n % 100;
  return n + (s[(v - 20) % 10] || s[v] || s[0]);
}

/**
 * Redraft: where his projected average ranks now vs where his average ranked
 * last season (players with 5+ games). Projections pull everyone toward the
 * middle, so ranks are fairer than raw point changes here.
 */
export function redraftTrends(rows: Row[]): Row[] {
  const eligible = rows.filter((r) => num(r.last_season_games) >= 5 && Number.isFinite(num(r.proj_avg)));
  const rankBy = (key: string) => new Map(
    [...eligible].sort((a, b) => num(b[key]) - num(a[key])).map((r, i) => [r.player_id, i + 1]),
  );
  const now = rankBy("proj_avg");
  const then = rankBy("last_season_avg");
  return rows.map((r) => {
    const a = now.get(r.player_id), b = then.get(r.player_id);
    let t: Trend = null;
    if (a && b) {
      const moved = b - a;
      if (Math.abs(moved) >= Math.max(3, Math.round(b * 0.2))) {
        t = { dir: moved > 0 ? "up" : "down",
          note: `${moved > 0 ? "Up" : "Down"} ${Math.abs(moved)}: projected ${ordinal(a)} by average, ${ordinal(b)} last season` };
      }
    }
    return { ...r, trend: t ? t.dir : null, trend_note: t ? t.note : null };
  });
}

/** Keeper: projected average in three seasons vs next season. */
export function keeperTrend(r: Row): Trend {
  return arrow(num(r.y3_avg), num(r.y1_avg), "next season");
}

/** Weekly: this round's projection vs his season average so far. */
export function weeklyTrend(r: Row): Trend {
  if (!(num(r.season_n) >= 3)) return null;
  return arrow(num(r.proj), num(r.season_avg), "season average");
}

export function withTrend(rows: Row[], fn: (r: Row) => Trend): Row[] {
  return rows.map((r) => {
    const t = fn(r);
    return { ...r, trend: t ? t.dir : null, trend_note: t ? t.note : null };
  });
}
