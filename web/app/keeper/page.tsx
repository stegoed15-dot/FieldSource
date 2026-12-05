import RankingTable from "@/components/RankingTable";
import { draftRanking, withNews } from "@/lib/data";
import { keeperTrend, withTrend } from "@/lib/trend";

export const metadata = { title: "Keeper rankings · FieldSource" };

export default function Keeper() {
  const { rows, label } = draftRanking("keeper");
  return (
    <>
      <h1>Keeper rankings {label && <span className="sub">{label}</span>}</h1>
      <p className="lead">Startup draft order for keeper leagues. Value counts five seasons,
        weighted toward the next. Each season&apos;s points and games are learned from how players
        of the same age and output went in 2012 to 2026, including retirements, so younger players
        rise. New draftees are valued from what past picks at a similar spot went on to do.</p>
      <RankingTable rows={withNews(withTrend(rows, keeperTrend))} tierKey="value"
        trendLegend="Expected to average at least 4 points more or less in three seasons than next season."
        columns={[
        { key: "age", label: "Age", digits: 0 },
        { key: "y1_avg", label: "Y1 avg", digits: 0, hideOnPhone: true },
        { key: "y3_avg", label: "Y3 avg", digits: 0, hideOnPhone: true },
        { key: "value", label: "Value", digits: 0, strong: true },
      ]} />
    </>
  );
}
