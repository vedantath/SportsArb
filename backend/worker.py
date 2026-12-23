from __future__ import annotations
import asyncio
import threading
from datetime import datetime, timedelta, timezone
from sqlmodel import Session, select

from app.db import engine, init_db
from app.settings import settings
from app.provider_oddsapi import OddsProvider
from app import crud
from app.models import Market, Outcome, OddsLatest, Event, Opportunity, OpportunityLeg
from app.arb_math import inverse_sum, arb_roi_percent
from app.event_filters import find_conditional_event_ids
from app.sources import LIVE_PROVIDER

#not timezone aware yet
def utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)

def _is_fresh(dt: datetime, max_age_seconds: int) -> bool:
    return (utcnow_naive() - dt).total_seconds() <= max_age_seconds

async def ingest_once(provider: OddsProvider) -> bool:
    """Fetch and store odds for every configured sport. True if at least one sport succeeded."""
    fetched_any = False
    sport_keys = [s.strip() for s in settings.SPORT_KEYS.split(",") if s.strip()]
    for sport_key in sport_keys:
        try:
            raw_events = await provider.fetch_odds_for_sport(sport_key)
        except Exception as e:
            # httpx errors embed the request URL, which contains the apiKey query param
            msg = str(e).replace(settings.ODDS_API_KEY, "***") if settings.ODDS_API_KEY else str(e)
            print(f"[ingest] fetch failed sport={sport_key}: {type(e).__name__}: {msg}")
            continue

        fetched_any = True
        with Session(engine) as session:
            for raw in raw_events:
                try:
                    norm = provider.normalize_payload(sport_key, raw)
                except Exception as e:
                    print(f"[ingest] normalize error: {e}")
                    continue

                ev = crud.upsert_event(session, norm["event"])

                for book in norm["books"]:
                    b = crud.upsert_book(session, book_key=book["book_key"], title=book["title"])

                    for m in book["markets"]:
                        market = crud.upsert_market(session, event_id=ev.id, market_key=m["market_key"], line=m.get("line"))

                        for o in m["outcomes"]:
                            out = crud.upsert_outcome(session, market_id=market.id, outcome_key=o["outcome_key"], label=o["label"])
                            crud.upsert_latest_odds(
                                session,
                                outcome_id=out.id,
                                book_id=b.id,
                                odds_decimal=o["odds_decimal"],
                                last_update=m.get("market_last_update") or utcnow_naive(),
                            )

        print(f"[ingest] sport={sport_key} events={len(raw_events)}")

        if provider.remaining is not None and provider.remaining < settings.QUOTA_FLOOR:
            print(f"[ingest] quota low ({provider.remaining} < {settings.QUOTA_FLOOR}); skipping remaining sports")
            break
    return fetched_any


def quota_is_low(remaining: int | None, floor: int) -> bool:
    """Unknown quota counts as OK: never block polling on missing information."""
    return remaining is not None and remaining < floor


def record_feed_state(remaining: int | None, paused: bool, success: bool) -> None:
    with Session(engine) as session:
        crud.set_feed_state(session, "live", quota_remaining=remaining, paused=paused, success=success)


async def live_cycle(provider: OddsProvider) -> None:
    """One live poll, guarded by the quota floor. Quota is read with a free call first."""
    def scrub(e: Exception) -> str:
        return str(e).replace(settings.ODDS_API_KEY, "***") if settings.ODDS_API_KEY else str(e)

    try:
        await provider.probe_quota()
    except Exception as e:
        print(f"[quota] probe failed: {type(e).__name__}: {scrub(e)}")  # keep last known value

    floor = settings.QUOTA_FLOOR
    if quota_is_low(provider.remaining, floor):
        print(f"[quota] live polling paused: {provider.remaining} requests left (floor {floor})")
        record_feed_state(provider.remaining, paused=True, success=False)
    else:
        ok = await ingest_once(provider)
        record_feed_state(provider.remaining, paused=quota_is_low(provider.remaining, floor), success=ok)

    # Always recompute: while paused this retires arbs whose quotes have gone stale.
    compute_arbs_once(LIVE_PROVIDER)
        
        
def _delete_opportunity_for_market(session: Session, market_id):
    opp = session.exec(select(Opportunity).where(Opportunity.market_id == market_id)).first()
    if not opp:
        return

    # 1) delete legs first and COMMIT (forces FK-safe ordering)
    legs = session.exec(
        select(OpportunityLeg).where(OpportunityLeg.opportunity_id == opp.id)
    ).all()

    for leg in legs:
        session.delete(leg)

    session.commit()

    # 2) now delete the opportunity and COMMIT
    session.delete(opp)
    session.commit()



        

def compute_arbs_once(provider: str | None = None) -> None:
    """Recompute opportunities. `provider` limits work to one feed's markets (None = all)."""
    max_age = settings.effective_quote_age_seconds
    min_roi = settings.MIN_ROI_PERCENT

    with Session(engine) as session:
        stmt = select(Market).where(Market.market_key == "h2h")
        if provider:
            stmt = stmt.join(Event, Event.id == Market.event_id).where(Event.provider == provider)
        markets = session.exec(stmt).all()

        conditional_ids: set = set()
        if settings.SKIP_CONDITIONAL_EVENTS:
            upcoming = session.exec(select(Event).where(Event.commence_time > utcnow_naive())).all()
            conditional_ids = find_conditional_event_ids(upcoming)
            if conditional_ids:
                print(f"[arbs] skipping {len(conditional_ids)} conditional events (same teams, same kickoff)")

        for market in markets:
            # 1) Skip started games (and remove stale opps)
            event = session.get(Event, market.event_id)
            if event and event.commence_time <= utcnow_naive():
                _delete_opportunity_for_market(session, market.id)
                continue

            # 1b) Skip conditional matchups that aren't real scheduled games
            if market.event_id in conditional_ids:
                _delete_opportunity_for_market(session, market.id)
                continue

            outcomes = session.exec(select(Outcome).where(Outcome.market_id == market.id)).all()
            if not outcomes:
                _delete_opportunity_for_market(session, market.id)
                continue

            by_key = {o.outcome_key: o for o in outcomes}
            if "home" not in by_key or "away" not in by_key:
                _delete_opportunity_for_market(session, market.id)
                continue

            legs = []
            best_odds = {}
            best_quotes = {}

            # 2) Pick best fresh odds for home/away
            for outcome_key in ["home", "away"]:
                o = by_key[outcome_key]
                quotes = session.exec(select(OddsLatest).where(OddsLatest.outcome_id == o.id)).all()
                quotes = [q for q in quotes if _is_fresh(q.updated_at, max_age)]

                if not quotes:
                    _delete_opportunity_for_market(session, market.id)
                    best_odds = {}
                    break

                best = max(quotes, key=lambda q: q.odds_decimal)
                best_odds[outcome_key] = best.odds_decimal
                best_quotes[outcome_key] = best
                legs.append((o.id, best.book_id, best.odds_decimal))

            if not best_odds:
                continue

            # 3) Extra safety: timestamps close (otherwise delete)
            home_quote = best_quotes.get("home")
            away_quote = best_quotes.get("away")
            if not home_quote or not away_quote:
                _delete_opportunity_for_market(session, market.id)
                continue

            time_diff = abs((home_quote.updated_at - away_quote.updated_at).total_seconds())
            if time_diff > settings.MAX_QUOTE_SKEW_SECONDS:
                _delete_opportunity_for_market(session, market.id)
                continue

            # 4) Arb check
            s = inverse_sum(list(best_odds.values()))
            if s >= 1.0:
                _delete_opportunity_for_market(session, market.id)
                continue

            roi = arb_roi_percent(list(best_odds.values()))
            if roi < min_roi:
                _delete_opportunity_for_market(session, market.id)
                continue

            # 5) Store current arb
            crud.upsert_opportunity(session, market_id=market.id, roi_percent=roi, sum_inverse=s, legs=legs)


def run_loop(provider: OddsProvider, stop: threading.Event | None = None) -> None:
    """Poll until `stop` is set (forever if None). Safe to run in a background thread."""
    stop = stop or threading.Event()
    while not stop.is_set():
        try:
            asyncio.run(live_cycle(provider))
        except Exception as e:
            msg = str(e).replace(settings.ODDS_API_KEY, "***") if settings.ODDS_API_KEY else str(e)
            print("[worker] loop error:", msg)
        stop.wait(settings.POLL_INTERVAL_SECONDS)  # returns early on shutdown


def main():
    init_db()

    if not settings.ODDS_API_KEY:
        print("ERROR: ODDS_API_KEY is empty. Set it in backend/.env")
        return
    provider = OddsProvider()

    if settings.MAX_QUOTE_AGE_SECONDS < settings.POLL_INTERVAL_SECONDS + 30:
        print(
            f"[worker] WARNING: MAX_QUOTE_AGE_SECONDS={settings.MAX_QUOTE_AGE_SECONDS} is shorter than "
            f"POLL_INTERVAL_SECONDS+30={settings.POLL_INTERVAL_SECONDS + 30}; using effective window "
            f"{settings.effective_quote_age_seconds}s"
        )
    print("[worker] starting... poll=", settings.POLL_INTERVAL_SECONDS, "s")
    run_loop(provider)


if __name__ == "__main__":
    main()
