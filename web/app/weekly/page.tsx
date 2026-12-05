import RankingTable from "@/components/RankingTable";
import { weeklyRanking } from "@/lib/data";
import { weeklyTrend, withTrend } from "@/lib/trend";

export const metadata = { title: "Weekly projections · FieldSource" };

export default function Weekly() {
  const { rows, label } = weeklyRanking();
  return (
    <>
      <h1>Weekly projections {label && <span className="sub">{label}</span>}</h1>
      <p className="lead">Projected AFL Fantasy score this round, with a likely low to high range.</p>
      <RankingTable rows={withTrend(rows, weeklyTrend)} tierKey="proj" showOpponent
        trendLegend="Projected at least 4 points above or below his season average (shows once he has played 3 games this season)."
        columns={[
        { key: "proj", label: "Proj", digits: 0, strong: true },
        { key: "low", label: "Low", digits: 0, hideOnPhone: true },
        { key: "high", label: "High", digits: 0, hideOnPhone: true },
      ]} />
    </>
  );
}
