// Everything a player profile page needs, gathered from the CSVs at build time.
import fs from "node:fs";
import path from "node:path";
import Papa from "papaparse";
import { draftRanking, playerNews, weeklyRanking, type News, type Row } from "./data";

const DATA = path.join(process.cwd(), "..", "data");

export type Game = {
  season: number; round: number; opponent: string; home: boolean;
  score: number; tog: number | null; disposals: number | null; date: string;
};

export type SeasonLine = { season: number; games: number; avg: number; high: number; low: number; tog: number | null; tons: number };

export type Profile = {
  id: string; given: string; surname: string; team: string; positions: string; age: number | null;
  games: Game[]; seasons: SeasonLine[];
  redraft: Row | null; keeper: Row | null; weekly: Row | null;
  redraftCount: number; keeperCount: number; weeklyLabel: string; draftSeason: string;
  news: News | null;
};

const n = (v: unknown): number | null => {
  const x = typeof v === "number" ? v : Number(v);
  return v === null || v === undefined || v === "" || !Number.isFinite(x) ? null : x;
};

let gamesCache: Map<string, Game[]> | null = null;

/** All games for every player, oldest first. */
function allGames(): Map<string, Game[]> {
  if (gamesCache) return gamesCache;
  const dir = path.join(DATA, "player_stats");
  const files = fs.existsSync(dir) ? fs.readdirSync(dir).filter((f) => f.endsWith(".csv")).sort() : [];
  const map = new Map<string, Game[]>();
  for (const f of files) {
    const text = fs.readFileSync(path.join(dir, f), "utf8");
    const rows = Papa.parse<Row>(text, { header: true, dynamicTyping: true, skipEmptyLines: true }).data;
    for (const r of rows) {
      const score = n(r.afl_fantasy_points);
      if (score === null) continue;
      const id = String(r.player_id);
      const g: Game = {
        season: Number(r.season), round: Number(r.round), opponent: String(r.opponent ?? ""),
        home: String(r.is_home).toLowerCase() === "true",
        score, tog: n(r.tog_pct), disposals: n(r.disposals), date: String(r.utc_start ?? ""),
      };
      if (!map.has(id)) map.set(id, []);
      map.get(id)!.push(g);
    }
  }
  for (const list of map.values()) list.sort((a, b) => a.date.localeCompare(b.date));
  gamesCache = map;
  return map;
}

function seasonLines(games: Game[]): SeasonLine[] {
  const by = new Map<number, Game[]>();
  for (const g of games) by.set(g.season, [...(by.get(g.season) ?? []), g]);
  return [...by.entries()].sort((a, b) => b[0] - a[0]).map(([season, gs]) => {
    const scores = gs.map((g) => g.score);
    const togs = gs.map((g) => g.tog).filter((t): t is number => t !== null);
    return {
      season, games: gs.length,
      avg: scores.reduce((s, x) => s + x, 0) / gs.length,
      high: Math.max(...scores), low: Math.min(...scores),
      tog: togs.length ? togs.reduce((s, x) => s + x, 0) / togs.length : null,
      tons: scores.filter((x) => x >= 100).length,
    };
  });
}

let profilesCache: Map<string, Profile> | null = null;

/** One profile for every player on any of the three ranking pages. */
export function allProfiles(): Map<string, Profile> {
  if (profilesCache) return profilesCache;
  const redraft = draftRanking("redraft");
  const keeper = draftRanking("keeper");
  const weekly = weeklyRanking();
  const index = (rows: Row[]) => new Map(rows.map((r) => [String(r.player_id), r]));
  const rd = index(redraft.rows), kp = index(keeper.rows), wk = index(weekly.rows);
  const games = allGames();
  const news = playerNews();
  const ids = new Set([...rd.keys(), ...kp.keys(), ...wk.keys()]);
  const map = new Map<string, Profile>();
  for (const id of ids) {
    const base = rd.get(id) ?? kp.get(id) ?? wk.get(id)!;
    const gs = games.get(id) ?? [];
    map.set(id, {
      id, given: String(base.given_name ?? ""), surname: String(base.surname ?? ""),
      team: String(base.team ?? ""), positions: String(base.positions ?? ""),
      age: n(rd.get(id)?.age ?? kp.get(id)?.age),
      games: gs, seasons: seasonLines(gs),
      redraft: rd.get(id) ?? null, keeper: kp.get(id) ?? null, weekly: wk.get(id) ?? null,
      redraftCount: redraft.rows.length, keeperCount: keeper.rows.length,
      weeklyLabel: weekly.label, draftSeason: redraft.label || keeper.label,
      news: news.get(id) ?? null,
    });
  }
  profilesCache = map;
  return map;
}
