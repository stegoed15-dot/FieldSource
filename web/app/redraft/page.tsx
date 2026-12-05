import RankingTable from "@/components/RankingTable";
import { draftRanking, withNews } from "@/lib/data";
import { redraftTrends } from "@/lib/trend";

export const metadata = { title: "Redraft rankings · FieldSource" };

export default function Redraft() {
  const { rows, label } = draftRanking("redraft");
  return (
    <>
      <h1>Redraft rankings {label && <span className="sub">{label}</span>}</h1>
      <p className="lead">Draft order for this season only, as if every team drafts from scratch.
        Value is expected games times projected points per game above a replacement-level player at
        the same position, so games a player misses are covered from your bench instead of counting as zero.</p>
      <RankingTable rows={withNews(redraftTrends(rows))} tierKey="value"
        trendLegend="Projected to rank higher or lower by average than he finished last season."
        columns={[
        { key: "age", label: "Age", digits: 0, hideOnPhone: true },
        { key: "proj_avg", label: "Avg", digits: 1 },
        { key: "proj_games", label: "Games", digits: 0, hideOnPhone: true },
        { key: "value", label: "Value", digits: 0, strong: true },
      ]} />
    </>
  );
}
