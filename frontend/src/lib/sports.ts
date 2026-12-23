import type { Sport } from "@/types/arbitrage";

export const sportLabels: Record<Sport, string> = {
  nba: "NBA",
  nfl: "NFL",
  ncaaf: "NCAAF",
  mlb: "MLB",
  nhl: "NHL",
  soccer: "Soccer",
};

export const sportColors: Record<Sport, string> = {
  nba: "bg-orange-500/15 text-orange-400 border-orange-500/30",
  nfl: "bg-emerald-500/15 text-emerald-400 border-emerald-500/30",
  ncaaf: "bg-sky-500/15 text-sky-400 border-sky-500/30",
  mlb: "bg-red-500/15 text-red-400 border-red-500/30",
  nhl: "bg-cyan-500/15 text-cyan-400 border-cyan-500/30",
  soccer: "bg-lime-500/15 text-lime-400 border-lime-500/30",
};

/** Map backend sport keys (e.g. "basketball_nba") to the frontend Sport type. */
export function sportFromKey(key: string): Sport | null {
  const map: Record<string, Sport> = {
    basketball_nba: "nba",
    americanfootball_nfl: "nfl",
    americanfootball_ncaaf: "ncaaf",
    baseball_mlb: "mlb",
    icehockey_nhl: "nhl",
  };
  if (map[key]) return map[key];
  return key.startsWith("soccer_") ? "soccer" : null;
}
