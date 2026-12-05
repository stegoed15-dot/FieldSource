"use client";

import { useMemo, useState } from "react";
import { verdict } from "@/lib/trade.mjs";

export type TradePlayer = {
  id: string;
  name: string;
  team: string;
  positions: string;
  age: number | null;
  redraft: number;
  keeper: number;
};

type Mode = "redraft" | "keeper";

function Side({ label, picked, all, onAdd, onRemove, mode }: {
  label: string; picked: TradePlayer[]; all: TradePlayer[]; mode: Mode;
  onAdd: (p: TradePlayer) => void; onRemove: (id: string) => void;
}) {
  const [query, setQuery] = useState("");
  const matches = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (q.length < 2) return [];
    const taken = new Set(picked.map((p) => p.id));
    return all.filter((p) => !taken.has(p.id) && `${p.name} ${p.team}`.toLowerCase().includes(q)).slice(0, 8);
  }, [query, all, picked]);

  return (
    <section className="side">
      <h2>{label}</h2>
      <input className="search" type="search" placeholder="Add a player" value={query}
        onChange={(e) => setQuery(e.target.value)} />
      {matches.length > 0 && (
        <ul className="matches">
          {matches.map((p) => (
            <li key={p.id}>
              <button onClick={() => { onAdd(p); setQuery(""); }}>
                {p.name} <span className="sub">{p.team} · {p.positions}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
      <ul className="picked">
        {picked.map((p) => (
          <li key={p.id}>
            <span>
              <span className="name">{p.name}</span>
              <span className="sub"> {p.positions}{p.age ? ` · ${p.age.toFixed(0)}` : ""}</span>
            </span>
            <span className="num">{Math.round(p[mode])}</span>
            <button className="remove" aria-label={`Remove ${p.name}`} onClick={() => onRemove(p.id)}>×</button>
          </li>
        ))}
      </ul>
    </section>
  );
}

export default function TradeCalculator({ players }: { players: TradePlayer[] }) {
  const [mode, setMode] = useState<Mode>("redraft");
  const [a, setA] = useState<TradePlayer[]>([]);
  const [b, setB] = useState<TradePlayer[]>([]);
  const result = verdict(a.map((p) => p[mode]), b.map((p) => p[mode]));
  const ready = a.length > 0 && b.length > 0;

  return (
    <div>
      <div className="tabs" role="tablist">
        {(["redraft", "keeper"] as Mode[]).map((m) => (
          <button key={m} role="tab" aria-selected={mode === m} className={mode === m ? "tab active" : "tab"}
            onClick={() => setMode(m)}>
            {m === "redraft" ? "Redraft value" : "Keeper value"}
          </button>
        ))}
      </div>
      <div className="trade">
        <Side label="You give" picked={a} all={players} mode={mode}
          onAdd={(p) => setA([...a, p])} onRemove={(id) => setA(a.filter((p) => p.id !== id))} />
        <Side label="You get" picked={b} all={players} mode={mode}
          onAdd={(p) => setB([...b, p])} onRemove={(id) => setB(b.filter((p) => p.id !== id))} />
      </div>
      <div className={"verdict" + (ready ? "" : " muted")}>
        {!ready && "Add players to both sides."}
        {ready && result.fair && "Fair trade: within 5% either way."}
        {ready && !result.fair && result.winner === "B" &&
          `You win this trade by ${Math.round(result.margin * 100)}%.`}
        {ready && !result.fair && result.winner === "A" &&
          `You lose this trade by ${Math.round(result.margin * 100)}%.`}
      </div>
      <p className="note">
        Values are points above a replacement-level player at the same position
        ({mode === "redraft" ? "this season" : "over five seasons, weighted toward the next"}).
        Stars count for more than their raw total, so two average players don&apos;t automatically beat one star.
      </p>
    </div>
  );
}
