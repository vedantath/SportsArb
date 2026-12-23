import type { Opportunity, StakeCalculation } from "@/types/arbitrage";

export function calculateArbitrageSum(odds: number[]): number {
  return odds.reduce((acc, o) => acc + 1 / o, 0);
}

export function isArbitrage(odds: number[]): boolean {
  return calculateArbitrageSum(odds) < 1;
}

export function calculateROI(odds: number[]): number {
  const s = calculateArbitrageSum(odds);
  return (1 / s - 1) * 100;
}

function round2(n: number): number {
  return Math.round(n * 100) / 100;
}

/**
 * Distribute bankroll across legs to equalize payout.
 * Assumes decimal odds.
 */
export function calculateStakes(opportunity: Opportunity, bankroll: number): StakeCalculation {
  if (!Number.isFinite(bankroll) || bankroll <= 0) {
    return { totalStake: 0, legs: [], guaranteedProfit: 0, roi: 0 };
  }

  const legs = opportunity.legs;
  if (!legs || legs.length < 2) {
    return { totalStake: bankroll, legs: [], guaranteedProfit: 0, roi: 0 };
  }

  const odds = legs.map((l) => l.odds);
  const inv = odds.map((o) => 1 / o);
  const s = inv.reduce((a, b) => a + b, 0);

  // Raw stake split
  const rawStakes = inv.map((p) => (bankroll * p) / s);

  // Round to cents, then adjust last leg to ensure total matches bankroll
  const stakesRounded = rawStakes.map(round2);
  const diff = round2(bankroll - stakesRounded.reduce((a, b) => a + b, 0));
  stakesRounded[stakesRounded.length - 1] = round2(stakesRounded[stakesRounded.length - 1] + diff);

  const calcLegs = legs.map((l, i) => {
    const stake = stakesRounded[i];
    const payout = round2(stake * l.odds);
    return {
      outcome: l.outcome,
      bookName: l.bookName,
      odds: l.odds,
      stake,
      payout,
    };
  });

  const guaranteedPayout = Math.min(...calcLegs.map((x) => x.payout));
  const guaranteedProfit = round2(guaranteedPayout - bankroll);
  const roi = bankroll > 0 ? round2((guaranteedProfit / bankroll) * 100) : 0;

  return {
    totalStake: round2(bankroll),
    legs: calcLegs,
    guaranteedProfit,
    roi,
  };
}

export function formatAmericanOdds(decimal: number): string {
  // Decimal → American (approx). Example: 2.10 => +110, 1.91 => -110
  if (!Number.isFinite(decimal) || decimal <= 1) return "—";
  if (decimal >= 2) return `+${Math.round((decimal - 1) * 100)}`;
  return `${Math.round(-100 / (decimal - 1))}`;
}

export function getRoiTier(roi: number): "high" | "medium" | "low" {
  if (roi >= 2.0) return "high";
  if (roi >= 0.5) return "medium";
  return "low";
}

export function getTimeUntil(date: Date, now: number = Date.now()): string {
  const ms = date.getTime() - now;
  if (ms <= 0) return "In progress";

  const totalMinutes = Math.floor(ms / 60000);
  const days = Math.floor(totalMinutes / (60 * 24));
  const hours = Math.floor((totalMinutes % (60 * 24)) / 60);
  const minutes = totalMinutes % 60;

  if (days > 0) return `${days}d ${hours}h`;
  if (hours > 0) return `${hours}h ${minutes}m`;
  return `${minutes}m`;
}

/** "just now", "4m ago", "3h ago", "2d ago" for an elapsed time in ms. */
export function formatAgo(ms: number): string {
  const s = Math.max(0, Math.floor(ms / 1000));
  if (s < 60) return "just now";
  const m = Math.floor(s / 60);
  if (m < 60) return `${m}m ago`;
  const h = Math.floor(m / 60);
  if (h < 24) return `${h}h ago`;
  return `${Math.floor(h / 24)}d ago`;
}
