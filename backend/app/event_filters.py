from __future__ import annotations
from collections import Counter
from typing import Any, Hashable, Iterable, Set


def find_conditional_event_ids(events: Iterable[Any]) -> Set[Hashable]:
    """Return ids of events that look like conditional (hypothetical) matchups.

    Sportsbooks post odds for every *possible* playoff pairing (e.g. all four
    semifinal combinations before the quarterfinals are played). Those events
    share one kickoff time and reuse the same teams across several events.
    A real team can't play two games at the same instant, so any event
    containing a team that appears in 2+ events with the same sport and
    commence_time is flagged.

    `events` need `id`, `sport_key`, `commence_time`, `home_team`, `away_team`.
    """
    groups: dict[tuple, list[Any]] = {}
    for ev in events:
        groups.setdefault((ev.sport_key, ev.commence_time), []).append(ev)

    flagged: Set[Hashable] = set()
    for group in groups.values():
        if len(group) < 2:
            continue
        counts = Counter(t for ev in group for t in {ev.home_team, ev.away_team})
        for ev in group:
            if counts[ev.home_team] > 1 or counts[ev.away_team] > 1:
                flagged.add(ev.id)
    return flagged
