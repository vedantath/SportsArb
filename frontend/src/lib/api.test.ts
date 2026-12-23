import { afterEach, describe, expect, it, vi } from "vitest";
import { fetchMeta, fetchOpportunities, mapOpportunity, parseUtc, withFreshness } from "@/lib/api";

const NOW = Date.parse("2026-12-22T12:00:00Z");

function apiOpp(overrides: Record<string, unknown> = {}) {
  return {
    id: "opp-1",
    roi_percent: 1.48,
    updated_at: "2026-12-22T11:58:00", // naive UTC, as the backend sends it
    sport_key: "americanfootball_nfl",
    commence_time: "2026-12-25T18:00:00",
    home_team: "Kansas City Chiefs",
    away_team: "Tennessee Titans",
    market_key: "h2h",
    legs: [
      { outcome_key: "away", outcome_label: "Tennessee Titans", book_key: "bovada", book_title: "Bovada", odds_decimal: 2.54 },
      { outcome_key: "home", outcome_label: "Kansas City Chiefs", book_key: "betmgm", book_title: "BetMGM", odds_decimal: 1.69 },
    ],
    ...overrides,
  };
}

describe("parseUtc", () => {
  it("treats timestamps without a zone as UTC, not local time", () => {
    expect(parseUtc("2026-12-22T12:00:00").toISOString()).toBe("2026-12-22T12:00:00.000Z");
    expect(parseUtc("2026-12-22T12:00:00.123456").getUTCSeconds()).toBe(0);
  });

  it("respects explicit zones", () => {
    expect(parseUtc("2026-12-22T12:00:00Z").toISOString()).toBe("2026-12-22T12:00:00.000Z");
    expect(parseUtc("2026-12-22T07:00:00-05:00").toISOString()).toBe("2026-12-22T12:00:00.000Z");
    expect(parseUtc("2026-12-22T14:00:00+02:00").toISOString()).toBe("2026-12-22T12:00:00.000Z");
  });
});

describe("mapOpportunity", () => {
  it("maps snake_case API fields to the UI model", () => {
    const o = mapOpportunity(apiOpp(), 330, NOW)!;
    expect(o).toMatchObject({
      id: "opp-1",
      sport: "nfl",
      homeTeam: "Kansas City Chiefs",
      awayTeam: "Tennessee Titans",
      marketType: "h2h",
      roi: 1.48,
    });
    expect(o.commenceTime.toISOString()).toBe("2026-12-25T18:00:00.000Z");
    expect(o.updatedAt.toISOString()).toBe("2026-12-22T11:58:00.000Z");
  });

  it("orders legs home-first regardless of API order and maps leg fields", () => {
    const o = mapOpportunity(apiOpp(), 330, NOW)!;
    expect(o.legs.map((l) => l.outcome)).toEqual(["home", "away"]);
    expect(o.legs[0]).toEqual({ outcome: "home", label: "Kansas City Chiefs", odds: 1.69, bookName: "BetMGM" });
  });

  it("does not mutate the input legs array", () => {
    const input = apiOpp();
    mapOpportunity(input, 330, NOW);
    expect(input.legs[0].outcome_key).toBe("away");
  });

  it("returns null for unsupported sports, missing start time, or fewer than 2 legs", () => {
    expect(mapOpportunity(apiOpp({ sport_key: "golf_masters" }), 330, NOW)).toBeNull();
    expect(mapOpportunity(apiOpp({ commence_time: null }), 330, NOW)).toBeNull();
    expect(mapOpportunity(apiOpp({ legs: [] }), 330, NOW)).toBeNull();
    expect(mapOpportunity(apiOpp({ legs: [apiOpp().legs[0]] }), 330, NOW)).toBeNull();
  });

  it.each([
    ["basketball_nba", "nba"],
    ["americanfootball_ncaaf", "ncaaf"],
    ["baseball_mlb", "mlb"],
    ["icehockey_nhl", "nhl"],
    ["soccer_epl", "soccer"],
  ])("maps sport key %s to %s", (key, sport) => {
    expect(mapOpportunity(apiOpp({ sport_key: key }), 330, NOW)!.sport).toBe(sport);
  });

  it("sets isFresh from the supplied window", () => {
    // updated 120s before NOW
    expect(mapOpportunity(apiOpp(), 330, NOW)!.isFresh).toBe(true);
    expect(mapOpportunity(apiOpp(), 60, NOW)!.isFresh).toBe(false);
  });
});

describe("withFreshness", () => {
  it("recomputes freshness as time passes and keeps identity when unchanged", () => {
    const o = mapOpportunity(apiOpp(), 330, NOW)!;
    expect(o.isFresh).toBe(true);

    const later = NOW + 400_000; // 520s after the update
    const stale = withFreshness(o, 330, later);
    expect(stale.isFresh).toBe(false);
    expect(stale).not.toBe(o);

    expect(withFreshness(o, 330, NOW)).toBe(o); // no change -> same object, no re-render churn
  });

  it("respects a different window", () => {
    const o = mapOpportunity(apiOpp(), 330, NOW)!;
    expect(withFreshness(o, 30, NOW).isFresh).toBe(false); // 120s old, 30s window
  });
});

describe("source handling", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("maps source, defaulting to live for older backends", () => {
    expect(mapOpportunity(apiOpp({ source: "demo" }), 330, NOW)!.source).toBe("demo");
    expect(mapOpportunity(apiOpp({ source: "live" }), 330, NOW)!.source).toBe("live");
    expect(mapOpportunity(apiOpp(), 330, NOW)!.source).toBe("live");
    expect(mapOpportunity(apiOpp({ source: "weird" }), 330, NOW)!.source).toBe("live");
  });

  it("requests the chosen source from the API", async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: async () => [] });
    vi.stubGlobal("fetch", fetchMock);
    await fetchOpportunities("demo");
    expect(fetchMock.mock.calls[0][0]).toContain("source=demo");
    await fetchOpportunities("live");
    expect(fetchMock.mock.calls[1][0]).toContain("source=live");
  });

  it("reads live feed health from /meta, with safe defaults for older backends", async () => {
    const meta = (extra: object) =>
      vi.fn().mockResolvedValue({ ok: true, json: async () => ({ poll_interval_seconds: 300, fresh_window_seconds: 330, ...extra }) });
    vi.stubGlobal("fetch", meta({ live: { paused: true, last_updated: "2026-12-22T11:58:00" } }));
    const m = await fetchMeta();
    expect(m.live.paused).toBe(true);
    expect(m.live.lastUpdated?.toISOString()).toBe("2026-12-22T11:58:00.000Z");
    vi.stubGlobal("fetch", meta({}));
    expect((await fetchMeta()).live).toEqual({ paused: false, lastUpdated: null });
  });
});
