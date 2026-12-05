// Club abbreviations and colours, used for the club chips and player avatars.
// Only plain colours and short codes: no club logos or other club artwork.
export type Club = { code: string; bg: string; fg: string };

const CLUBS: Record<string, Club> = {
  "Adelaide Crows": { code: "ADE", bg: "#002B5C", fg: "#FFD200" },
  "Brisbane Lions": { code: "BRL", bg: "#7A003C", fg: "#FDBE57" },
  "Carlton": { code: "CAR", bg: "#0E1E2D", fg: "#FFFFFF" },
  "Collingwood": { code: "COL", bg: "#000000", fg: "#FFFFFF" },
  "Essendon": { code: "ESS", bg: "#CC2031", fg: "#000000" },
  "Fremantle": { code: "FRE", bg: "#2A0D54", fg: "#FFFFFF" },
  "Geelong Cats": { code: "GEE", bg: "#1C3C63", fg: "#FFFFFF" },
  "Gold Coast SUNS": { code: "GCS", bg: "#D93E39", fg: "#F6BD00" },
  "GWS GIANTS": { code: "GWS", bg: "#F15C22", fg: "#FFFFFF" },
  "Hawthorn": { code: "HAW", bg: "#4D2004", fg: "#FBBF15" },
  "Melbourne": { code: "MEL", bg: "#0F1131", fg: "#CC2031" },
  "North Melbourne": { code: "NTH", bg: "#013B9F", fg: "#FFFFFF" },
  "Port Adelaide": { code: "PTA", bg: "#008AAB", fg: "#000000" },
  "Richmond": { code: "RIC", bg: "#000000", fg: "#FED102" },
  "St Kilda": { code: "STK", bg: "#ED0F05", fg: "#000000" },
  "Sydney Swans": { code: "SYD", bg: "#ED171F", fg: "#FFFFFF" },
  "West Coast Eagles": { code: "WCE", bg: "#003087", fg: "#F2A900" },
  "Western Bulldogs": { code: "WBD", bg: "#014896", fg: "#E31937" },
};

export function club(name: unknown): Club {
  const n = String(name ?? "");
  return CLUBS[n] ?? { code: n.slice(0, 3).toUpperCase(), bg: "#5b6560", fg: "#FFFFFF" };
}
