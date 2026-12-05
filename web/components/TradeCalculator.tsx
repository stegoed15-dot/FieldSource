"use client";

import { useMemo, useState } from "react";
import { pickValue, verdict } from "@/lib/trade.mjs";
import { Avatar, ClubChip, PosBadges } from "./PlayerCell";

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
type Slot = "early" | "mid" | "late";
type Pick = { id: string; year: number; round: number; slot: Slot };
type Asset = { kind: "player"; player: TradePlayer } | { kind: "pick"; pick: Pick };

const ROUNDS = [1, 2, 3, 4, 5, 6];
const SLOT_LABEL: Record<Slot, string> = { early: "early", mid: "mid", late: "late" };

type Ctx = { mode: Mode; season: number; keepers: number; keeperValues: number[] };

function assetValue(a: Asset, ctx: Ctx): number {
  if (a.kind === "player") return a.player[ctx.mode];
  if (ctx.mode === "redraft") return 0; // picks only matter in keeper leagues
  return pickValue(ctx.keeperValues, {
    yearsAhead: a.pick.year - ctx.season, round: a.pick.round, slot: a.pick.slot, keepers: ctx.keepers,
  });
}

function assetId(a: Asset) {
  return a.kind === "player" ? a.player.id : a.pick.id;
}

function PickAdder({ season, onAdd }: { season: number; onAdd: (p: Pick) => void }) {
  const years = [season + 1, season + 2, season + 3];
  const [year, setYear] = useState(years[0]);
  const [round, setRound] = useState(1);
  const [slot, setSlot] = useState<Slot>("mid");
  return (
    <div className="pick-adder">
      <select aria-label="Draft year" value={year} onChange={(e) => setYear(Number(e.target.value))}>
        {years.map((y) => <option key={y} value={y}>{y}</option>)}
      </select>
      <select aria-label="Round" value={round} onChange={(e) => setRound(Number(e.target.value))}>
        {ROUNDS.map((r) => <option key={r} value={r}>Round {r}</option>)}
      </select>
      <select aria-label="Pick position" value={slot} onChange={(e) => setSlot(e.target.value as Slot)}>
        <option value="early">Early</option>
        <option value="mid">Mid</option>
        <option value="late">Late</option>
      </select>
      <button className="add-pick"
        onClick={() => onAdd({ id: `pick-${year}-${round}-${slot}-${Math.random().toString(36).slice(2, 7)}`, year, round, slot })}>
        Add pick
      </button>
    </div>
  );
}

function Side({ label, assets, all, onAdd, onRemove, ctx }: {
  label: string; assets: Asset[]; all: TradePlayer[]; ctx: Ctx;
  onAdd: (a: Asset) => void; onRemove: (id: string) => void;
}) {
  const [query, setQuery] = useState("");
  const matches = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (q.length < 2) return [];
    const taken = new Set(assets.map(assetId));
    return all.filter((p) => !taken.has(p.id) && `${p.name} ${p.team}`.toLowerCase().includes(q)).slice(0, 8);
  }, [query, all, assets]);

  return (
    <section className="side">
      <h2>{label}</h2>
      <input className="search" type="search" placeholder="Add a player" value={query}
        onChange={(e) => setQuery(e.target.value)} />
      {matches.length > 0 && (
        <ul className="matches">
          {matches.map((p) => (
            <li key={p.id}>
              <button onClick={() => { onAdd({ kind: "player", player: p }); setQuery(""); }}>
                <span className="name">{p.name}</span> <ClubChip team={p.team} /> <PosBadges positions={p.positions} />
              </button>
            </li>
          ))}
        </ul>
      )}
      {ctx.mode === "keeper" && <PickAdder season={ctx.season} onAdd={(pick) => onAdd({ kind: "pick", pick })} />}
      <ul className="picked">
        {assets.map((a) => {
          const id = assetId(a);
          const value = assetValue(a, ctx);
          const inactive = a.kind === "pick" && ctx.mode === "redraft";
          return (
            <li key={id} className={inactive ? "inactive" : ""}>
              {a.kind === "player" ? (
                <span className="asset">
                  <Avatar given={a.player.name.split(" ")[0]} surname={a.player.name.split(" ").slice(1).join(" ")} team={a.player.team} />
                  <span>
                    <span className="name">{a.player.name}</span>
                    <span className="meta"><ClubChip team={a.player.team} /> <PosBadges positions={a.player.positions} />
                      {a.player.age ? <span className="sub">Age {a.player.age.toFixed(0)}</span> : null}</span>
                  </span>
                </span>
              ) : (
                <span className="asset">
                  <span className="avatar pick-avatar" aria-hidden="true">R{a.pick.round}</span>
                  <span>
                  <span className="name">{a.pick.year} Round {a.pick.round} pick</span>
                  <span className="sub"> {SLOT_LABEL[a.pick.slot]}{inactive ? " · keeper only" : ""}</span>
                  </span>
                </span>
              )}
              <span className="num value">{inactive ? "–" : Math.round(value)}</span>
              <button className="remove" aria-label="Remove" onClick={() => onRemove(id)}>×</button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function ValueBar({ give, get }: { give: number; get: number }) {
  const total = give + get;
  const share = total > 0 ? (get / total) * 100 : 50;
  return (
    <div className="value-bar" role="img"
      aria-label={`You give ${Math.round(100 - share)}% of the total value, you get ${Math.round(share)}%`}>
      <div className="value-bar-labels">
        <span>You give <b>{Math.round(100 - share)}%</b></span>
        <span>You get <b>{Math.round(share)}%</b></span>
      </div>
      <div className="value-bar-track">
        <div className="value-bar-give" style={{ width: `${100 - share}%` }} />
        <div className="value-bar-get" style={{ width: `${share}%` }} />
        <div className="value-bar-mid" />
      </div>
    </div>
  );
}

export default function TradeCalculator({ players, season, keeperValues }: {
  players: TradePlayer[]; season: number; keeperValues: number[];
}) {
  const [mode, setMode] = useState<Mode>("redraft");
  const [keepers, setKeepers] = useState(4);
  const [a, setA] = useState<Asset[]>([]);
  const [b, setB] = useState<Asset[]>([]);
  const ctx: Ctx = { mode, season, keepers, keeperValues };
  const result = verdict(a.map((x) => assetValue(x, ctx)), b.map((x) => assetValue(x, ctx)));
  const ready = a.length > 0 && b.length > 0;

  return (
    <div>
      <div className="controls">
        <div className="tabs" role="tablist">
          {(["redraft", "keeper"] as Mode[]).map((m) => (
            <button key={m} role="tab" aria-selected={mode === m} className={mode === m ? "tab active" : "tab"}
              onClick={() => setMode(m)}>
              {m === "redraft" ? "Redraft value" : "Keeper value"}
            </button>
          ))}
        </div>
        {mode === "keeper" && (
          <label className="keepers">
            Keepers per team
            <input type="number" min={0} max={20} value={keepers}
              onChange={(e) => setKeepers(Math.max(0, Math.min(20, Number(e.target.value) || 0)))} />
          </label>
        )}
      </div>
      <div className="trade">
        <Side label="You give" assets={a} all={players} ctx={ctx}
          onAdd={(x) => setA([...a, x])} onRemove={(id) => setA(a.filter((x) => assetId(x) !== id))} />
        <Side label="You get" assets={b} all={players} ctx={ctx}
          onAdd={(x) => setB([...b, x])} onRemove={(id) => setB(b.filter((x) => assetId(x) !== id))} />
      </div>
      {ready && <ValueBar give={result.a} get={result.b} />}
      <div className={"verdict" + (ready ? "" : " muted") + (ready && !result.fair ? (result.winner === "B" ? " win" : " lose") : "")}>
        {!ready && "Add players or picks to both sides."}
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
        {mode === "keeper" &&
          " A draft pick is worth the player expected at that spot once every team has kept its players, discounted the further away the draft is (85% next year, 70% the year after, 55% after that)."}
      </p>
    </div>
  );
}
