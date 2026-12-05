import Link from "next/link";
import { draftRanking, weeklyRanking } from "@/lib/data";
import { LogoMark } from "@/components/Logo";

export default function Home() {
  const weekly = weeklyRanking();
  const season = draftRanking("redraft").label;
  const cards = [
    ["/weekly", "Weekly", "Start / sit", `Projected scores for ${weekly.label || "the next round"}: who to start and who to sit.`],
    ["/redraft", "Redraft", "Draft board", `${season} draft order for a league drafting from scratch.`],
    ["/keeper", "Keeper", "Startup draft", `${season} startup draft order. Younger players rise.`],
    ["/trade", "Trade", "Calculator", "Compare both sides of a trade on redraft or keeper value."],
  ];
  return (
    <>
      <section className="hero">
        <LogoMark size={64} />
        <div>
          <h1 className="hero-title">Rankings for AFL Fantasy Draft</h1>
          <p className="hero-sub">Weekly start/sit projections, redraft and keeper draft boards, and a trade calculator.</p>
        </div>
      </section>
      <div className="cards">
        {cards.map(([href, title, kicker, text]) => (
          <Link key={href} href={href} className="card">
            <span className="kicker">{kicker}</span>
            <h2>{title}</h2>
            <p>{text}</p>
          </Link>
        ))}
      </div>
    </>
  );
}
