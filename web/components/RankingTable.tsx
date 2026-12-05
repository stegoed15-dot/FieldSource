"use client";

import { Fragment, useMemo, useState } from "react";
import type { Row } from "@/lib/data";
import { tierBreaks } from "@/lib/tiers.mjs";
import PlayerCell from "./PlayerCell";

export type Column = { key: string; label: string; digits?: number; hideOnPhone?: boolean; strong?: boolean };

const POSITIONS = ["All", "DEF", "MID", "RUC", "FWD"] as const;

function fmt(v: Row[string], digits?: number) {
  if (v === null || v === undefined || v === "") return "";
  if (typeof v === "number" && digits !== undefined) return v.toFixed(digits);
  return String(v);
}

export default function RankingTable({ rows, columns, tierKey, trendLegend, showOpponent = false }: {
  rows: Row[];
  columns: Column[];
  /** Column whose drops decide the tier breaks. */
  tierKey: string;
  /** What the green and red arrows mean on this page. */
  trendLegend: string;
  showOpponent?: boolean;
}) {
  const [pos, setPos] = useState<(typeof POSITIONS)[number]>("All");
  const [query, setQuery] = useState("");

  // Tiers come from the full list at this position, so a search doesn't move them.
  const ranked = useMemo(() => {
    let list = rows;
    if (pos !== "All") {
      list = rows
        .filter((r) => r[`rank_${pos}`] !== null && r[`rank_${pos}`] !== "")
        .sort((a, b) => Number(a[`rank_${pos}`]) - Number(b[`rank_${pos}`]));
    }
    const tiers = tierBreaks(list.map((r) => Number(r[tierKey]) || 0));
    return list.map((r, i) => ({ r, tier: tiers[i] }));
  }, [rows, pos, tierKey]);

  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return ranked;
    return ranked.filter(({ r }) => `${r.given_name} ${r.surname} ${r.team}`.toLowerCase().includes(q));
  }, [ranked, query]);

  const span = columns.length + 2;

  return (
    <div>
      <div className="controls">
        <div className="tabs" role="tablist">
          {POSITIONS.map((p) => (
            <button key={p} role="tab" aria-selected={pos === p}
              className={`tab${pos === p ? " active" : ""}${p !== "All" ? ` tab-${p}` : ""}`}
              onClick={() => setPos(p)}>
              {p}
            </button>
          ))}
        </div>
        <input className="search" type="search" placeholder="Search player or club" value={query}
          onChange={(e) => setQuery(e.target.value)} />
      </div>
      <p className="legend">
        <span className="trend trend-up">▲</span><span className="trend trend-down">▼</span> {trendLegend}
      </p>
      <div className="table-wrap">
        <table className="rank-table">
          <thead>
            <tr>
              <th className="num rank-col">{pos === "All" ? "#" : pos}</th>
              <th>Player</th>
              {columns.map((c) => (
                <th key={c.key} className={(c.digits !== undefined ? "num" : "") + (c.hideOnPhone ? " wide" : "")}>
                  {c.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {shown.map(({ r, tier }, i) => {
              const newTier = !query && (i === 0 || shown[i - 1].tier !== tier);
              return (
                <Fragment key={String(r.player_id)}>
                  {newTier && (
                    <tr className="tier-row">
                      <td colSpan={span}><span>Tier {tier}</span></td>
                    </tr>
                  )}
                  <tr>
                    <td className="num rank-col">{pos === "All" ? r.rank : r[`rank_${pos}`]}</td>
                    <td>
                      <PlayerCell id={r.player_id} given={r.given_name} surname={r.surname} team={r.team} positions={r.positions}
                        trend={r.status === "out" || r.status === "emergency" ? null : r.trend} trendNote={r.trend_note} opponent={showOpponent ? r.opponent : undefined}
                        status={r.status} statusDetail={r.status_detail} />
                    </td>
                    {columns.map((c) => (
                      <td key={c.key}
                        className={(c.digits !== undefined ? "num" : "") + (c.hideOnPhone ? " wide" : "") + (c.strong ? " strong" : "")}>
                        {fmt(r[c.key], c.digits)}
                      </td>
                    ))}
                  </tr>
                </Fragment>
              );
            })}
          </tbody>
        </table>
        {shown.length === 0 && <p className="empty">No players match.</p>}
      </div>
    </div>
  );
}
