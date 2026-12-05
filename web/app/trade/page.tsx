import TradeCalculator, { type TradePlayer } from "@/components/TradeCalculator";
import { draftRanking } from "@/lib/data";

export const metadata = { title: "Trade calculator · FieldSource" };

export default function Trade() {
  const { rows: redraft, label } = draftRanking("redraft");
  const keeperValues = draftRanking("keeper").rows.map((r) => Number(r.value) || 0).sort((x, y) => y - x);
  const keeper = new Map(draftRanking("keeper").rows.map((r) => [String(r.player_id), Number(r.value) || 0]));
  const players: TradePlayer[] = redraft.map((r) => ({
    id: String(r.player_id),
    name: `${r.given_name} ${r.surname}`,
    team: String(r.team ?? ""),
    positions: String(r.positions ?? ""),
    age: typeof r.age === "number" ? r.age : null,
    redraft: Number(r.value) || 0,
    keeper: keeper.get(String(r.player_id)) ?? 0,
  }));
  return (
    <>
      <h1>Trade calculator</h1>
      <TradeCalculator players={players} season={Number(label) || new Date().getFullYear()}
        keeperValues={keeperValues} />
    </>
  );
}
