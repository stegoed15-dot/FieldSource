export declare const STAR_POWER: number;
export declare const FAIR_MARGIN: number;
export declare function sideScore(values: number[]): number;
export declare function verdict(a: number[], b: number[]): {
  a: number; b: number; winner: "A" | "B" | null; margin: number; fair: boolean;
};
export declare const PICK_DISCOUNT: number[];
export declare const SLOT: { early: number; mid: number; late: number };
export declare function pickValue(
  sortedKeeperValues: number[],
  pick: { yearsAhead: number; round: number; slot: "early" | "mid" | "late" | number; keepers: number; teams?: number },
): number;
