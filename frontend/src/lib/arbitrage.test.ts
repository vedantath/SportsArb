import { describe, expect, it } from "vitest";
import { calculateROI, calculateStakes, formatAgo, formatAmericanOdds, getRoiTier, getTimeUntil, isArbitrage } from "@/lib/arbitrage";
import type { Opportunity } from "@/types/arbitrage";

function opp(odds: number[]): Opportunity {
  return {
    id: "x",
    sport: "nfl",
    homeTeam: "H",
    awayTeam: "A",
    commenceTime: new Date(),
    marketType: "h2h",
    roi: 0,
    updatedAt: new Date(),
    isFresh: true,
    source: "live",
    legs: odds.map((o, i) => ({ outcome: i ? "away" : "home", label: `L${i}`, odds: o, bookName: `B${i}` })),
  };
}

describe("arbitrage math", () => {
  it("detects arbs and ROI", () => {
    expect(isArbitrage([2.1, 2.1])).toBe(true);
    expect(isArbitrage([1.91, 1.91])).toBe(false);
    expect(calculateROI([2.1, 2.1])).toBeCloseTo(5, 6);
  });

  it("splits a bankroll so payouts match and the total is exact", () => {
    const calc = calculateStakes(opp([1.69, 2.54]), 100);
    expect(calc.totalStake).toBe(100);
    expect(calc.legs.reduce((s, l) => s + l.stake, 0)).toBeCloseTo(100, 2);
    expect(Math.abs(calc.legs[0].payout - calc.legs[1].payout)).toBeLessThanOrEqual(0.02);
    expect(calc.guaranteedProfit).toBeGreaterThan(0);
  });

  it("matches the backend's hand-checked example", () => {
    const calc = calculateStakes(opp([1.69, 2.54]), 100);
    expect(calc.legs[0].stake).toBeCloseTo(60.05, 1);
    expect(calc.guaranteedProfit).toBeCloseTo(1.47, 1);
  });

  it("returns an empty calculation for invalid bankrolls or too few legs", () => {
    expect(calculateStakes(opp([2, 2]), 0).legs).toEqual([]);
    expect(calculateStakes(opp([2, 2]), NaN).legs).toEqual([]);
    expect(calculateStakes(opp([2]), 100).legs).toEqual([]);
  });

  it("reports a loss (negative profit) for a non-arb instead of hiding it", () => {
    expect(calculateStakes(opp([1.91, 1.91]), 100).guaranteedProfit).toBeLessThan(0);
  });
});

describe("formatting", () => {
  it.each([
    [2.1, "+110"],
    [2.0, "+100"],
    [1.91, "-110"],
    [1.5, "-200"],
    [1, "—"],
    [NaN, "—"],
  ])("formats decimal %s as %s", (dec, american) => {
    expect(formatAmericanOdds(dec)).toBe(american);
  });

  it("buckets ROI tiers", () => {
    expect(getRoiTier(2)).toBe("high");
    expect(getRoiTier(1)).toBe("medium");
    expect(getRoiTier(0.2)).toBe("low");
  });

  it("formats time until kickoff relative to a given now", () => {
    const now = Date.parse("2026-12-22T12:00:00Z");
    expect(getTimeUntil(new Date(now - 1), now)).toBe("In progress");
    expect(getTimeUntil(new Date(now + 45 * 60_000), now)).toBe("45m");
    expect(getTimeUntil(new Date(now + 125 * 60_000), now)).toBe("2h 5m");
    expect(getTimeUntil(new Date(now + (26 * 60) * 60_000), now)).toBe("1d 2h");
  });
});

describe("formatAgo", () => {
  it("formats elapsed time coarsely", () => {
    expect(formatAgo(-5000)).toBe("just now");
    expect(formatAgo(59_000)).toBe("just now");
    expect(formatAgo(60_000)).toBe("1m ago");
    expect(formatAgo(59 * 60_000)).toBe("59m ago");
    expect(formatAgo(60 * 60_000)).toBe("1h ago");
    expect(formatAgo(23 * 3_600_000)).toBe("23h ago");
    expect(formatAgo(48 * 3_600_000)).toBe("2d ago");
  });
});
