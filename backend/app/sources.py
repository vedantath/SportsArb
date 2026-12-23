"""Where opportunity data comes from. Stored on Event.provider."""
from __future__ import annotations

LIVE_PROVIDER = "odds_api"
DEMO_PROVIDER = "demo"

# API-facing source name -> Event.provider
PROVIDER_FOR_SOURCE = {"live": LIVE_PROVIDER, "demo": DEMO_PROVIDER}


def source_for_provider(provider: str | None) -> str:
    return "demo" if provider == DEMO_PROVIDER else "live"
