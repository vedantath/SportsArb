import type { Opportunity } from "@/types/arbitrage";

const now = Date.now();

export const mockOpportunities: Opportunity[] = [
  {
    id: "mock-1",
    sport: "nfl",
    homeTeam: "Kansas City Chiefs",
    awayTeam: "Tennessee Titans",
    commenceTime: new Date(now + 1000 * 60 * 60 * 24 * 3),
    marketType: "h2h",
    roi: 1.48,
    legs: [
      { outcome: "home", label: "Chiefs", odds: 1.69, bookName: "BetMGM" },
      { outcome: "away", label: "Titans", odds: 2.54, bookName: "Bovada" },
    ],
    updatedAt: new Date(now - 1000 * 25),
    isFresh: true,
    source: 'demo',
  },
  {
    id: "mock-2",
    sport: "nba",
    homeTeam: "Los Angeles Lakers",
    awayTeam: "Golden State Warriors",
    commenceTime: new Date(now + 1000 * 60 * 60 * 5),
    marketType: "h2h",
    roi: 0.62,
    legs: [
      { outcome: "home", label: "Lakers", odds: 2.05, bookName: "DraftKings" },
      { outcome: "away", label: "Warriors", odds: 2.02, bookName: "FanDuel" },
    ],
    updatedAt: new Date(now - 1000 * 80),
    isFresh: true,
    source: 'demo',
  },
  {
    id: "mock-3",
    sport: "ncaaf",
    homeTeam: "Mississippi State Bulldogs",
    awayTeam: "Wake Forest Demon Deacons",
    commenceTime: new Date(now + 1000 * 60 * 60 * 24 * 14),
    marketType: "h2h",
    roi: 0.54,
    legs: [
      { outcome: "home", label: "Mississippi State", odds: 1.62, bookName: "BetMGM" },
      { outcome: "away", label: "Wake Forest", odds: 2.65, bookName: "Bovada" },
    ],
    updatedAt: new Date(now - 1000 * 400),
    isFresh: false,
    source: 'demo',
  },
];
