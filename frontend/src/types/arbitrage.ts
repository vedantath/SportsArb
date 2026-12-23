export type Sport = 'nba' | 'nfl' | 'ncaaf' | 'mlb' | 'nhl' | 'soccer';

/** "live" = real odds from the provider, "demo" = simulated fixtures. */
export type Source = 'live' | 'demo';

export interface Book {
  id: string;
  name: string;
  key: string;
}

export interface Outcome {
  name: string;
  label: string;
  odds: number;
  bookId: string;
  bookName: string;
}

export interface OpportunityLeg {
  outcome: string;     // e.g. "home" / "away" or "Over 220.5"
  label: string;       // display label (team name, line label, etc.)
  odds: number;        // decimal odds (recommended for math)
  bookName: string;    // "DraftKings"
  stake?: number;      // computed stake for this leg (optional)
  payout?: number;     // computed payout for this leg (optional)
}

export interface Opportunity {
  id: string;
  sport: Sport;
  homeTeam: string;
  awayTeam: string;
  commenceTime: Date;
  marketType: string;  // e.g. "h2h"
  roi: number;         // percent, e.g. 1.48 means 1.48%
  legs: OpportunityLeg[];
  updatedAt: Date;
  isFresh: boolean;
  source: Source;
}

export interface StakeCalculation {
  totalStake: number;
  legs: {
    outcome: string;
    bookName: string;
    odds: number;
    stake: number;
    payout: number;
  }[];
  guaranteedProfit: number;
  roi: number; // percent
}
