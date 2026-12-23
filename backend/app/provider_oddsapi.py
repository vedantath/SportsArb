from __future__ import annotations
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
import httpx

from .settings import settings
from .odds_normalize import ensure_decimal

# NOTE: This connector matches the common "Odds API v4-style" JSON structure:
# - events endpoint returns objects with id, commence_time, home_team, away_team
# - odds endpoint returns bookmakers -> markets -> outcomes with 'price'
# Adjust parsing if your provider differs.

def _parse_dt(s: str) -> datetime:
    # Odds API often uses ISO8601 like "2025-12-17T01:00:00Z"
    return datetime.fromisoformat(s.replace("Z", "+00:00")).replace(tzinfo=None)

class OddsProvider:
    def __init__(self) -> None:
        self.base = settings.ODDS_API_BASE_URL.rstrip("/")
        self.key = settings.ODDS_API_KEY
        # Last quota figure the provider reported (None until a response carries it)
        self.remaining: Optional[int] = None

    def _record_quota(self, headers: Any) -> None:
        raw = headers.get("x-requests-remaining")
        try:
            self.remaining = int(raw) if raw is not None else self.remaining
        except (TypeError, ValueError):
            pass

    async def probe_quota(self) -> Optional[int]:
        """Remaining requests, via the provider's /sports endpoint, which costs nothing."""
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.get(f"{self.base}/sports/", params={"apiKey": self.key})
            r.raise_for_status()
            self._record_quota(r.headers)
        return self.remaining

    async def fetch_odds_for_sport(self, sport_key: str) -> List[Dict[str, Any]]:
        """Returns list of event+bookmakers+markets payloads."""
        url = f"{self.base}/sports/{sport_key}/odds"
        params = {
            "apiKey": self.key,
            "regions": settings.REGIONS,
            "markets": settings.MARKETS,
            # Prefer decimals if supported by provider
            "oddsFormat": "decimal",
            "dateFormat": "iso",
        }
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.get(url, params=params)
            r.raise_for_status()
            self._record_quota(r.headers)

            # Log API usage from response headers
            print(
                f"[OddsAPI] cost={r.headers.get('x-requests-last')}, "
                f"used={r.headers.get('x-requests-used')}, "
                f"remaining={r.headers.get('x-requests-remaining')}"
            )
            
            return r.json()

    @staticmethod
    def normalize_payload(sport_key: str, raw: Dict[str, Any]) -> Dict[str, Any]:
        """Normalize one event payload into a canonical dict."""
        event_id = raw.get("id")
        commence_time = raw.get("commence_time")
        home_team = raw.get("home_team")
        away_team = raw.get("away_team")
        if not (event_id and commence_time and home_team and away_team):
            raise ValueError("Missing required event fields in provider payload")

        event = {
            "provider": "odds_api",
            "provider_event_id": str(event_id),
            "sport_key": sport_key,
            "commence_time": _parse_dt(str(commence_time)),
            "home_team": str(home_team),
            "away_team": str(away_team),
        }

        books: List[Dict[str, Any]] = []
        for bm in raw.get("bookmakers", []) or []:
            book_key = bm.get("key")
            title = bm.get("title") or book_key
            last_update = bm.get("last_update")

            markets: List[Dict[str, Any]] = []
            for m in bm.get("markets", []) or []:
                market_key = m.get("key")
                # MVP: h2h only (moneyline). For spreads/totals later: also parse 'point'
                if not market_key:
                    continue

                outcomes: List[Dict[str, Any]] = []
                for o in m.get("outcomes", []) or []:
                    name = o.get("name")
                    price = o.get("price")
                    if name is None or price is None:
                        continue

                    dec = ensure_decimal(price)
                    if dec <= 1.0:
                        continue  # invalid price (0, negative, <= evens-minus-one); would break 1/odds math

                    # For MVP moneyline, create stable outcome_key: home/away/draw
                    lname = str(name).strip()
                    if lname == event["home_team"]:
                        outcome_key = "home"
                    elif lname == event["away_team"]:
                        outcome_key = "away"
                    else:
                        # possible draw or other naming
                        outcome_key = lname.lower()

                    outcomes.append({
                        "outcome_key": outcome_key,
                        "label": lname,
                        "odds_decimal": dec,
                    })

                if outcomes:
                    markets.append({
                        "market_key": str(market_key),
                        "line": None,
                        "outcomes": outcomes,
                        "market_last_update": _parse_dt(last_update) if last_update else datetime.utcnow(),
                    })

            if book_key and markets:
                books.append({
                    "book_key": str(book_key),
                    "title": str(title),
                    "markets": markets,
                })

        return {"event": event, "books": books}
