import type { Opportunity, OpportunityLeg } from "@/types/arbitrage";
import { sportFromKey } from "@/lib/sports";

const API_BASE = (process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000").replace(/\/$/, "");

/** A quote counts as "fresh" if the opportunity was refreshed within this window (worker polls every 5 min). */
export const FRESH_SECONDS = 330;

// ---- Backend response shapes (snake_case) ----
interface ApiLeg {
  outcome_key: string;
  outcome_label: string;
  book_key: string;
  book_title: string;
  odds_decimal: number;
}

interface ApiOpportunity {
  id: string;
  roi_percent: number;
  updated_at: string;
  sport_key: string;
  commence_time: string | null;
  home_team: string;
  away_team: string;
  market_key: string;
  legs: ApiLeg[];
}

/** The API returns naive UTC datetimes (no "Z"); parse them as UTC, not local time. */
export function parseUtc(s: string): Date {
  const hasTz = /(Z|[+-]\d{2}:?\d{2})$/.test(s);
  return new Date(hasTz ? s : `${s}Z`);
}

export function mapOpportunity(o: ApiOpportunity, now: number = Date.now()): Opportunity | null {
  const sport = sportFromKey(o.sport_key);
  if (!sport || !o.commence_time || o.legs.length < 2) return null;

  const updatedAt = parseUtc(o.updated_at);
  const legs: OpportunityLeg[] = o.legs
    // home first, then away, so cards render consistently
    .slice()
    .sort((a, b) => (a.outcome_key === "home" ? -1 : b.outcome_key === "home" ? 1 : 0))
    .map((l) => ({
      outcome: l.outcome_key,
      label: l.outcome_label,
      odds: l.odds_decimal,
      bookName: l.book_title,
    }));

  return {
    id: o.id,
    sport,
    homeTeam: o.home_team,
    awayTeam: o.away_team,
    commenceTime: parseUtc(o.commence_time),
    marketType: o.market_key,
    roi: o.roi_percent,
    legs,
    updatedAt,
    isFresh: (now - updatedAt.getTime()) / 1000 <= FRESH_SECONDS,
  };
}

export async function fetchOpportunities(signal?: AbortSignal): Promise<Opportunity[]> {
  const res = await fetch(`${API_BASE}/opportunities?min_roi=0`, { signal, cache: "no-store" });
  if (!res.ok) throw new Error(`API responded ${res.status}`);
  const data = (await res.json()) as ApiOpportunity[];
  const now = Date.now();
  return data.map((o) => mapOpportunity(o, now)).filter((o): o is Opportunity => o !== null);
}
