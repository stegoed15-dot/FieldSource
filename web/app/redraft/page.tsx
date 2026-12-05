import RankingTable from "@/components/RankingTable";
import { draftRanking } from "@/lib/data";

export const metadata = { title: "Redraft rankings · FieldSource" };

export default function Redraft() {
  const { rows, label } = draftRanking("redraft");
  return (
    <>
      <h1>Redraft rankings {label && <span className="sub">{label}</span>}</h1>
      <p className="lead">Draft order for this season only, as if every team drafts from scratch.
        Value is projected season points above a replacement-level player at the same position.</p>
      <RankingTable rows={rows} columns={[
        { key: "age", label: "Age", digits: 0, hideOnPhone: true },
        { key: "proj_avg", label: "Avg", digits: 1 },
        { key: "proj_games", label: "Games", digits: 0, hideOnPhone: true },
        { key: "value", label: "Value", digits: 0 },
      ]} />
    </>
  );
}
