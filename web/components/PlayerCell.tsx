"use client";

import Link from "next/link";
import { club } from "@/lib/clubs";

const POS = ["DEF", "MID", "RUC", "FWD"];

export function PosBadges({ positions }: { positions: unknown }) {
  const list = String(positions ?? "").split("/").filter((p) => POS.includes(p));
  return (
    <span className="badges">
      {list.map((p) => <span key={p} className={`pos pos-${p}`}>{p}</span>)}
    </span>
  );
}

export function ClubChip({ team }: { team: unknown }) {
  const c = club(team);
  return (
    <span className="club" style={{ background: c.bg, color: c.fg }} title={String(team ?? "")}>{c.code}</span>
  );
}

export function Avatar({ given, surname, team }: { given: unknown; surname: unknown; team: unknown }) {
  const c = club(team);
  const initials = `${String(given ?? "").charAt(0)}${String(surname ?? "").charAt(0)}`;
  return (
    <span className="avatar" aria-hidden="true"
      style={{ background: c.bg, color: c.fg, boxShadow: `inset 0 0 0 2px ${c.fg}55` }}>
      {initials}
    </span>
  );
}

export function TrendArrow({ dir, note }: { dir: unknown; note: unknown }) {
  if (dir !== "up" && dir !== "down") return null;
  return (
    <span className={`trend trend-${dir}`} title={String(note ?? "")}
      aria-label={`${dir === "up" ? "Rising" : "Falling"}: ${String(note ?? "")}`}>
      {dir === "up" ? "▲" : "▼"}
    </span>
  );
}

const STATUS: Record<string, { label: string; tone: string }> = {
  out: { label: "Out", tone: "bad" },
  injured: { label: "Inj", tone: "bad" },
  test: { label: "Test", tone: "warn" },
  emergency: { label: "Emg", tone: "warn" },
  sub: { label: "Sub", tone: "warn" },
  named: { label: "Named", tone: "good" },
};

/** Injury or selection news. Lists leave "Named" out to keep rows quiet; profiles show it. */
export function StatusBadge({ status, detail, showNamed = false }: { status: unknown; detail?: unknown; showNamed?: boolean }) {
  const s = STATUS[String(status ?? "")];
  if (!s || (status === "named" && !showNamed)) return null;
  const note = String(detail ?? "");
  return (
    <span className={`status status-${s.tone}`} title={note || undefined} aria-label={note ? `${s.label}: ${note}` : s.label}>
      {s.label}
    </span>
  );
}

/** Link to a player's profile page. Remembers that he came from a list so Back returns there. */
export function PlayerLink({ id, children, className }: { id: unknown; children: React.ReactNode; className?: string }) {
  return (
    <Link href={`/player/${encodeURIComponent(String(id))}`} className={`player-link${className ? " " + className : ""}`}
      onClick={() => { try { sessionStorage.setItem("fs-from-list", "1"); } catch {} }}>
      {children}
    </Link>
  );
}

export default function PlayerCell({ id, given, surname, team, positions, trend, trendNote, opponent, status, statusDetail }: {
  id: unknown; given: unknown; surname: unknown; team: unknown; positions: unknown;
  trend?: unknown; trendNote?: unknown; opponent?: unknown; status?: unknown; statusDetail?: unknown;
}) {
  return (
    <div className="player">
      <Avatar given={given} surname={surname} team={team} />
      <div className="player-text">
        <div className="name">
          <PlayerLink id={id}>{String(given ?? "")} {String(surname ?? "")}</PlayerLink> <TrendArrow dir={trend} note={trendNote} />
          <StatusBadge status={status} detail={statusDetail} />
        </div>
        <div className="meta">
          <ClubChip team={team} />
          <PosBadges positions={positions} />
          {opponent ? <span className="vs">vs {club(opponent).code}</span> : null}
          {status && status !== "named" && statusDetail ? <span className="status-note">{String(statusDetail)}</span> : null}
        </div>
      </div>
    </div>
  );
}
