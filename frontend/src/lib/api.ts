import type { Opportunity, OpportunityLeg, Source } from "@/types/arbitrage";
import { sportFromKey } from "@/lib/sports";

const API_BASE = (process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000").replace(/\/$/, "");

/** Fallback only; the real window comes from the backend's /meta (poll interval + buffer). */
export const DEFAULT_FRESH_SECONDS = 330;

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
  source?: string; // absent on older backends: treat as live
  legs: ApiLeg[];
}

/** The API returns naive UTC datetimes (no "Z"); parse them as UTC, not local time. */
export function parseUtc(s: string): Date {
  const hasTz = /(Z|[+-]\d{2}:?\d{2})$/.test(s);
  return new Date(hasTz ? s : `${s}Z`);
}

/** Freshness is a function of "now", so recompute it at render time rather than trusting fetch time. */
export function withFreshness(o: Opportunity, freshSeconds: number, now: number): Opportunity {
  const isFresh = (now - o.updatedAt.getTime()) / 1000 <= freshSeconds;
  return o.isFresh === isFresh ? o : { ...o, isFresh };
}

export function mapOpportunity(
  o: ApiOpportunity,
  freshSeconds: number = DEFAULT_FRESH_SECONDS,
  now: number = Date.now(),
): Opportunity | null {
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
    isFresh: (now - updatedAt.getTime()) / 1000 <= freshSeconds,
    source: o.source === "demo" ? "demo" : "live",
  };
}

export interface ApiMeta {
  pollIntervalSeconds: number;
  freshWindowSeconds: number;
  /** Health of the live feed: paused = polling stopped to protect the API quota. */
  live: { paused: boolean; lastUpdated: Date | null };
}

export async function fetchMeta(signal?: AbortSignal): Promise<ApiMeta> {
  const res = await fetch(`${API_BASE}/meta`, { signal, cache: "no-store" });
  if (!res.ok) throw new Error(`API responded ${res.status}`);
  const m = (await res.json()) as {
    poll_interval_seconds: number;
    fresh_window_seconds: number;
    live?: { paused?: boolean; last_updated?: string | null };
  };
  return {
    pollIntervalSeconds: m.poll_interval_seconds,
    freshWindowSeconds: m.fresh_window_seconds,
    live: {
      paused: m.live?.paused === true,
      lastUpdated: m.live?.last_updated ? parseUtc(m.live.last_updated) : null,
    },
  };
}

export async function fetchOpportunities(source: Source, signal?: AbortSignal): Promise<Opportunity[]> {
  const res = await fetch(`${API_BASE}/opportunities?min_roi=0&source=${source}`, { signal, cache: "no-store" });
  if (!res.ok) throw new Error(`API responded ${res.status}`);
  const data = (await res.json()) as ApiOpportunity[];
  return data.map((o) => mapOpportunity(o)).filter((o): o is Opportunity => o !== null);
}
