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
