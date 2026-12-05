import RankingTable from "@/components/RankingTable";
import { weeklyRanking } from "@/lib/data";

export const metadata = { title: "Weekly projections · FieldSource" };

export default function Weekly() {
  const { rows, label } = weeklyRanking();
  return (
    <>
      <h1>Weekly projections {label && <span className="sub">{label}</span>}</h1>
      <p className="lead">Projected AFL Fantasy score this round, with a likely low to high range.</p>
      <RankingTable rows={rows} columns={[
        { key: "opponent", label: "Opp", hideOnPhone: true },
        { key: "proj", label: "Proj", digits: 0 },
        { key: "low", label: "Low", digits: 0, hideOnPhone: true },
        { key: "high", label: "High", digits: 0, hideOnPhone: true },
      ]} />
    </>
  );
}
