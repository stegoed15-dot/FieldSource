"use client";

import { useMemo, useState } from "react";
import type { Row } from "@/lib/data";

export type Column = { key: string; label: string; digits?: number; hideOnPhone?: boolean };

const POSITIONS = ["All", "DEF", "MID", "RUC", "FWD"] as const;

function fmt(v: Row[string], digits?: number) {
  if (v === null || v === undefined || v === "") return "";
  if (typeof v === "number" && digits !== undefined) return v.toFixed(digits);
  return String(v);
}

export default function RankingTable({ rows, columns }: { rows: Row[]; columns: Column[] }) {
  const [pos, setPos] = useState<(typeof POSITIONS)[number]>("All");
  const [query, setQuery] = useState("");

  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    let list = rows;
    if (pos !== "All") {
      list = rows
        .filter((r) => r[`rank_${pos}`] !== null && r[`rank_${pos}`] !== "")
        .sort((a, b) => Number(a[`rank_${pos}`]) - Number(b[`rank_${pos}`]));
    }
    if (q) {
      list = list.filter((r) =>
        `${r.given_name} ${r.surname} ${r.team}`.toLowerCase().includes(q),
      );
    }
    return list;
  }, [rows, pos, query]);

  return (
    <div>
      <div className="controls">
        <div className="tabs" role="tablist">
          {POSITIONS.map((p) => (
            <button key={p} role="tab" aria-selected={pos === p} className={pos === p ? "tab active" : "tab"}
              onClick={() => setPos(p)}>
              {p}
            </button>
          ))}
        </div>
        <input className="search" type="search" placeholder="Search player or club" value={query}
          onChange={(e) => setQuery(e.target.value)} />
      </div>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th className="num">{pos === "All" ? "Rank" : pos}</th>
              <th>Player</th>
              {columns.map((c) => (
                <th key={c.key} className={(c.digits !== undefined ? "num" : "") + (c.hideOnPhone ? " wide" : "")}>
                  {c.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {shown.map((r) => (
              <tr key={String(r.player_id)}>
                <td className="num">{pos === "All" ? r.rank : r[`rank_${pos}`]}</td>
                <td>
                  <div className="name">{r.given_name} {r.surname}</div>
                  <div className="sub">{r.team} · {r.positions}</div>
                </td>
                {columns.map((c) => (
                  <td key={c.key} className={(c.digits !== undefined ? "num" : "") + (c.hideOnPhone ? " wide" : "")}>
                    {fmt(r[c.key], c.digits)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
        {shown.length === 0 && <p className="empty">No players match.</p>}
      </div>
    </div>
  );
}
