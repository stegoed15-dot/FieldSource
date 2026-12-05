"use client";

import { useMemo, useState } from "react";
import { club } from "@/lib/clubs";
import type { Game } from "@/lib/profiles";
import { roundLabel } from "@/lib/rounds";

const W = 640, H = 220, PAD_L = 34, PAD_R = 8, PAD_T = 10, PAD_B = 22;


/** Game-by-game fantasy scores for one season, with the season average as a dashed line. */
export default function ScoreChart({ games }: { games: Game[] }) {
  const seasons = useMemo(() => [...new Set(games.map((g) => g.season))].sort((a, b) => b - a), [games]);
  const [season, setSeason] = useState(seasons[0]);
  const list = games.filter((g) => g.season === season);
  const [picked, setPicked] = useState<number | null>(null);
  const sel = list[picked ?? list.length - 1];

  if (!seasons.length) return <p className="empty">No AFL games yet.</p>;

  const avg = list.reduce((s, g) => s + g.score, 0) / list.length;
  const top = Math.max(150, Math.ceil(Math.max(...list.map((g) => g.score)) / 50) * 50);
  const y = (v: number) => PAD_T + (H - PAD_T - PAD_B) * (1 - Math.max(v, 0) / top);
  const slot = (W - PAD_L - PAD_R) / Math.max(list.length, 10);
  const bar = Math.max(4, slot - 2);
  const ticks = Array.from({ length: top / 50 + 1 }, (_, i) => i * 50);

  return (
    <div className="score-chart">
      <div className="tabs season-tabs" role="tablist">
        {seasons.map((s) => (
          <button key={s} role="tab" aria-selected={s === season} className={`tab${s === season ? " active" : ""}`}
            onClick={() => { setSeason(s); setPicked(null); }}>{s}</button>
        ))}
      </div>
      <p className="readout" aria-live="polite">
        {sel && <span>
          <b>{sel.score}</b> pts · {roundLabel(sel.round)} {sel.home ? "vs" : "at"} {club(sel.opponent).code}
          {sel.tog !== null && <> · {sel.tog.toFixed(0)}% game time</>}
        </span>}
        <span className="readout-avg">Season avg <b>{avg.toFixed(1)}</b></span>
      </p>
      <svg viewBox={`0 0 ${W} ${H}`} role="img"
        aria-label={`${season} fantasy scores by round, average ${avg.toFixed(1)}`}>
        {ticks.map((t) => (
          <g key={t}>
            <line x1={PAD_L} x2={W - PAD_R} y1={y(t)} y2={y(t)} className="grid" />
            <text x={PAD_L - 6} y={y(t) + 5} className="axis" textAnchor="end">{t}</text>
          </g>
        ))}
        {list.map((g, i) => {
          const x = PAD_L + i * slot + (slot - bar) / 2;
          const h = Math.max(2, y(0) - y(g.score));
          const r = Math.min(4, bar / 2, h);
          const active = sel === g;
          return (
            <g key={i} onMouseEnter={() => setPicked(i)} onClick={() => setPicked(i)} className="bar-hit">
              <rect x={PAD_L + i * slot} y={PAD_T} width={slot} height={H - PAD_T - PAD_B} fill="transparent" />
              <path className={`bar${active ? " active" : ""}${g.score >= 100 ? " ton" : ""}`}
                d={`M${x},${y(0)} v${-(h - r)} q0,${-r} ${r},${-r} h${bar - 2 * r} q${r},0 ${r},${r} v${h - r} z`} />
              {(i === 0 || i === list.length - 1 || i % 5 === 0) && (
                <text x={x + bar / 2} y={H - 5} className="axis" textAnchor="middle">{roundLabel(g.round)}</text>
              )}
            </g>
          );
        })}
        <line x1={PAD_L} x2={W - PAD_R} y1={y(avg)} y2={y(avg)} className="avg-line" />
      </svg>
      <p className="note">Tap a bar to see that game. Gold bars are 100+ scores; the dashed line is his season average.</p>
    </div>
  );
}
