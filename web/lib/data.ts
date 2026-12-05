// Reads the ranking CSVs written by the Python pipeline. Runs at build time only.
import fs from "node:fs";
import path from "node:path";
import Papa from "papaparse";

const DATA = path.join(process.cwd(), "..", "data");

export type Row = Record<string, string | number | null>;

function readCsv(file: string): Row[] {
  const text = fs.readFileSync(file, "utf8");
  const parsed = Papa.parse<Row>(text, { header: true, dynamicTyping: true, skipEmptyLines: true });
  return parsed.data;
}

function latest(dir: string, prefix: string): string | null {
  const full = path.join(DATA, dir);
  if (!fs.existsSync(full)) return null;
  const files = fs.readdirSync(full).filter((f) => f.startsWith(prefix) && f.endsWith(".csv")).sort();
  return files.length ? path.join(full, files[files.length - 1]) : null;
}

export type Ranking = { rows: Row[]; label: string };

export function draftRanking(kind: "redraft" | "keeper"): Ranking {
  const file = latest("rankings", kind + "_");
  if (!file) return { rows: [], label: "" };
  const season = path.basename(file).match(/(\d{4})/)?.[1] ?? "";
  return { rows: readCsv(file), label: season };
}

export function weeklyRanking(): Ranking {
  const file = latest("projections", "");
  if (!file) return { rows: [], label: "" };
  const m = path.basename(file).match(/(\d{4})_round_(\d+)/);
  return { rows: readCsv(file), label: m ? `${m[1]} Round ${Number(m[2])}` : "" };
}

export type News = {
  status: string; detail: string; injuryStatus: string; injury: string; checked: string; season: number; round: number;
};

let newsCache: Map<string, News> | null = null;

/** Injury and team news for the next round, by player_id (written by `fieldsource news`). */
export function playerNews(): Map<string, News> {
  if (newsCache) return newsCache;
  const file = path.join(DATA, "news", "status.csv");
  const map = new Map<string, News>();
  if (fs.existsSync(file)) {
    for (const r of readCsv(file)) {
      map.set(String(r.player_id), {
        status: String(r.status ?? ""), detail: String(r.detail ?? ""),
        injuryStatus: String(r.injury_status ?? ""), injury: String(r.injury ?? ""), checked: String(r.checked ?? ""),
        season: Number(r.season), round: Number(r.round),
      });
    }
  }
  newsCache = map;
  return map;
}

/**
 * Adds injury news to draft ranking rows. Only the injury list counts here: being left
 * out of one week's team says little about a whole season.
 */
export function withNews(rows: Row[]): Row[] {
  const news = playerNews();
  if (!news.size) return rows;
  return rows.map((r) => {
    const n = news.get(String(r.player_id));
    if (!n || !n.injuryStatus) return r;
    return { ...r, status: n.injuryStatus === "out" ? "injured" : n.injuryStatus, status_detail: n.injury };
  });
}

/** When team news was last checked, as a date in Adelaide time, or "". */
export function newsChecked(): string {
  const times = [...playerNews().values()].map((n) => n.checked).filter(Boolean).sort();
  const last = times[times.length - 1];
  if (!last) return "";
  const d = new Date(last.replace("Z", ":00Z"));
  if (Number.isNaN(d.getTime())) return "";
  return d.toLocaleString("en-AU", { timeZone: "Australia/Adelaide", weekday: "short", day: "numeric",
    month: "short", hour: "numeric", minute: "2-digit" });
}
