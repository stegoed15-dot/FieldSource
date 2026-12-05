import RankingTable from "@/components/RankingTable";
import { newsChecked, weeklyRanking } from "@/lib/data";
import { weeklyTrend, withTrend } from "@/lib/trend";

export const metadata = { title: "Weekly projections · FieldSource" };

export default function Weekly() {
  const { rows, label } = weeklyRanking();
  const checked = newsChecked();
  return (
    <>
      <h1>Weekly projections {label && <span className="sub">{label}</span>}</h1>
      <p className="lead">Projected AFL Fantasy score this round, with a likely low to high range.
        Players who are injured or not named in their team are projected 0; substitutes get about a third.</p>
      <p className="news-line">
        {checked ? `Injury list and team selections last changed ${checked} (Adelaide time).`
          : "No current injury or team news yet. It appears once the season's injury lists and teams are out."}
      </p>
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
