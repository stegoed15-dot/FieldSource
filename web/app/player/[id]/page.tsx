import type { Metadata } from "next";
import { notFound } from "next/navigation";
import BackLink from "@/components/BackLink";
import { Avatar, ClubChip, PosBadges, StatusBadge } from "@/components/PlayerCell";
import ScoreChart from "@/components/ScoreChart";
import { roundLabel } from "@/lib/rounds";
import { club } from "@/lib/clubs";
import { allProfiles, type Profile } from "@/lib/profiles";
import type { Row } from "@/lib/data";

export const dynamicParams = false;

export function generateStaticParams() {
  return [...allProfiles().keys()].map((id) => ({ id }));
}

type Props = { params: Promise<{ id: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const p = allProfiles().get(decodeURIComponent((await params).id));
  return { title: p ? `${p.given} ${p.surname} · FieldSource` : "Player · FieldSource" };
}

const num = (v: unknown) => (typeof v === "number" && Number.isFinite(v) ? v : null);
const f0 = (v: unknown) => { const x = num(v); return x === null ? "–" : x.toFixed(0); };
const f1 = (v: unknown) => { const x = num(v); return x === null ? "–" : x.toFixed(1); };

function posRanks(r: Row | null) {
  if (!r) return null;
  const list = ["DEF", "MID", "RUC", "FWD"].filter((p) => num(r[`rank_${p}`]) !== null);
  if (!list.length) return null;
  return (
    <span className="pos-ranks">
      {list.map((p) => <span key={p} className={`pos pos-${p}`}>{p} {String(r[`rank_${p}`])}</span>)}
    </span>
  );
}

function Tile({ label, big, sub, extra }: { label: string; big: string; sub?: React.ReactNode; extra?: React.ReactNode }) {
  return (
    <div className="tile">
      <div className="kicker">{label}</div>
      <div className="tile-big">{big}</div>
      {sub && <div className="tile-sub">{sub}</div>}
      {extra}
    </div>
  );
}

function lastN(p: Profile, k: number) {
  const g = p.games.slice(-k);
  return g.length ? g.reduce((s, x) => s + x.score, 0) / g.length : null;
}

export default async function PlayerPage({ params }: Props) {
  const p = allProfiles().get(decodeURIComponent((await params).id));
  if (!p) notFound();
  const c = club(p.team);
  const last = p.seasons[0];
  const last5 = lastN(p, 5);
  const wk = p.weekly, rd = p.redraft, kp = p.keeper;
  const recent = p.games.slice(-8).reverse();
  const y = Number(p.draftSeason) || new Date().getFullYear();
  const outlook = kp ? [1, 2, 3, 4, 5].map((i) => ({ season: y + i - 1, avg: num(kp[`y${i}_avg`]) })) : [];
  const outlookTop = Math.max(...outlook.map((o) => o.avg ?? 0), 1);

  return (
    <article className="profile">
      <BackLink />
      <header className="profile-head" style={{ borderTopColor: c.bg }}>
        <span className="profile-avatar"><Avatar given={p.given} surname={p.surname} team={p.team} /></span>
        <div>
          <h1 className="profile-name">{p.given} {p.surname}</h1>
          <div className="meta">
            <ClubChip team={p.team} /> <PosBadges positions={p.positions} />
            <span className="sub">{p.team}{p.age !== null ? ` · Age ${Math.floor(p.age)}` : ""}</span>
          </div>
          {p.news && (
            <div className="profile-news">
              <StatusBadge status={p.news.status} detail={p.news.detail} showNamed />
              <span>{p.news.detail || "No details"} · for {roundLabel(p.news.round)} {p.news.season}</span>
            </div>
          )}
        </div>
      </header>

      <section className="tiles">
        <Tile label={p.weeklyLabel ? `${p.weeklyLabel.replace(/^\d{4} /, "")} projection` : "This week"}
          big={wk ? f0(wk.proj) : "–"}
          sub={wk ? <>Range {f0(wk.low)}–{f0(wk.high)}{wk.opponent ? <> · vs {club(wk.opponent).code}</> : null}</> : "Not projected"} />
        <Tile label="Redraft rank" big={rd ? `#${rd.rank}` : "–"}
          sub={rd ? <>Proj avg {f1(rd.proj_avg)} · value {f0(rd.value)}</> : "Unranked"} extra={posRanks(rd)} />
        <Tile label="Keeper rank" big={kp ? `#${kp.rank}` : "–"}
          sub={kp ? <>Value {f0(kp.value)}</> : "Unranked"} extra={posRanks(kp)} />
        <Tile label={last ? `${last.season} average` : "Average"} big={last ? last.avg.toFixed(1) : "–"}
          sub={last ? <>{last.games} games{last5 !== null ? <> · last 5: {last5.toFixed(1)}</> : null}</> : "No AFL games yet"} />
      </section>

      <section className="panel">
        <h2>Scores by round</h2>
        <ScoreChart games={p.games} />
      </section>

      {p.seasons.length > 0 && (
        <section className="panel">
          <h2>Season by season</h2>
          <div className="table-scroll">
            <table className="stat-table">
              <thead><tr><th>Season</th><th className="num">Games</th><th className="num">Avg</th><th className="num">High</th>
                <th className="num">Low</th><th className="num">100+</th><th className="num">TOG</th></tr></thead>
              <tbody>
                {p.seasons.map((s) => (
                  <tr key={s.season}>
                    <td className="strong">{s.season}</td><td className="num">{s.games}</td>
                    <td className="num strong">{s.avg.toFixed(1)}</td><td className="num">{s.high}</td>
                    <td className="num">{s.low}</td><td className="num">{s.tons}</td>
                    <td className="num">{s.tog !== null ? `${s.tog.toFixed(0)}%` : "–"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {outlook.length > 0 && (
        <section className="panel">
          <h2>Keeper outlook</h2>
          <p className="note">Projected average for each of the next five seasons, if he plays, allowing for age.</p>
          <div className="outlook">
            {outlook.map((o) => (
              <div key={o.season} className="outlook-col">
                <div className="outlook-val">{f0(o.avg)}</div>
                <div className="outlook-track"><div className="outlook-bar" style={{ height: `${((o.avg ?? 0) / outlookTop) * 100}%` }} /></div>
                <div className="outlook-year">{o.season}</div>
              </div>
            ))}
          </div>
        </section>
      )}

      {recent.length > 0 && (
        <section className="panel">
          <h2>Recent games</h2>
          <div className="table-scroll">
            <table className="stat-table">
              <thead><tr><th>Game</th><th>Opp</th><th className="num">Score</th><th className="num">Disp</th><th className="num">TOG</th></tr></thead>
              <tbody>
                {recent.map((g, i) => (
                  <tr key={i}>
                    <td>{g.season} {roundLabel(g.round)}</td>
                    <td>{g.home ? "vs" : "at"} <ClubChip team={g.opponent} /></td>
                    <td className={`num strong${g.score >= 100 ? " ton-text" : ""}`}>{g.score}</td>
                    <td className="num">{g.disposals ?? "–"}</td>
                    <td className="num">{g.tog !== null ? `${g.tog.toFixed(0)}%` : "–"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </article>
  );
}
