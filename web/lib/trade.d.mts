export declare const STAR_POWER: number;
export declare const FAIR_MARGIN: number;
export declare function sideScore(values: number[]): number;
export declare function verdict(a: number[], b: number[]): {
  a: number; b: number; winner: "A" | "B" | null; margin: number; fair: boolean;
};
