import Link from "next/link";
import { draftRanking, weeklyRanking } from "@/lib/data";

export default function Home() {
  const weekly = weeklyRanking();
  const season = draftRanking("redraft").label;
  const cards = [
    ["/weekly", "Weekly projections", `Projected scores for ${weekly.label || "the next round"}: who to start and who to sit.`],
    ["/redraft", "Redraft rankings", `${season} draft order for a league drafting from scratch.`],
    ["/keeper", "Keeper rankings", `${season} startup draft order. Younger players rise.`],
    ["/trade", "Trade calculator", "Compare both sides of a trade on redraft or keeper value."],
  ];
  return (
    <div className="cards">
      {cards.map(([href, title, text]) => (
        <Link key={href} href={href} className="card">
          <h2>{title}</h2>
          <p>{text}</p>
        </Link>
      ))}
    </div>
  );
}
