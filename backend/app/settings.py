from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@localhost:5432/arb"

    @field_validator("DATABASE_URL")
    @classmethod
    def _use_psycopg3_driver(cls, v: str) -> str:
        """Hosted Postgres (Neon, Render, Heroku) hands out postgres:// or postgresql:// URLs,
        which SQLAlchemy would route to the psycopg2 driver we don't install."""
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                return "postgresql+psycopg://" + v[len(prefix):]
        return v

    ODDS_API_BASE_URL: str = "https://api.the-odds-api.com/v4"
    ODDS_API_KEY: str = ""

    SPORT_KEYS: str = "basketball_nba,americanfootball_nfl,americanfootball_ncaaf"
    MARKETS: str = "h2h"
    REGIONS: str = "us"

    POLL_INTERVAL_SECONDS: int = 30
    MAX_QUOTE_AGE_SECONDS: int = 45
    # Max gap between the two best legs' last-seen times. A leg that missed a poll
    # (gap >= poll interval) is rejected when this is lower than POLL_INTERVAL_SECONDS.
    MAX_QUOTE_SKEW_SECONDS: int = 180
    MIN_ROI_PERCENT: float = 0.0  # storage floor; the UI slider does the user-facing filtering
    # Skip events whose teams appear in several events at the same kickoff
    # (conditional playoff pairings that aren't actually scheduled games).
    SKIP_CONDITIONAL_EVENTS: bool = True

    # Stop calling the paid odds endpoints when the provider reports fewer requests than this
    # left (checked with a free call), so the quota is never fully burned. Resumes on reset.
    QUOTA_FLOOR: int = 50

    # ---- Deployment ----
    # Browser origins allowed to call the API (comma-separated), e.g. https://your-app.vercel.app
    ALLOWED_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"
    # Also allow any http://localhost:<port> (Next falls back to 3001+). Turn off in production.
    ALLOW_LOCALHOST_ORIGINS: bool = True
    # Per-IP request budget for the public API; 0 disables. /health is exempt.
    RATE_LIMIT_PER_MINUTE: int = 120
    # Behind a reverse proxy (Render, Fly, ...) the client IP is in X-Forwarded-For. Only enable
    # this when such a proxy is actually in front, otherwise clients could spoof their IP.
    TRUST_PROXY_HEADERS: bool = False
    # Run the poller inside the API process (one free web service instead of web + worker).
    RUN_WORKER_IN_API: bool = False

    @property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    @property
    def effective_quote_age_seconds(self) -> int:
        """Quotes are only refreshed once per poll, so the freshness window
        must outlast the poll interval (plus a small buffer) or every quote
        goes stale between polls and all opportunities get deleted."""
        return max(self.MAX_QUOTE_AGE_SECONDS, self.POLL_INTERVAL_SECONDS + 30)

settings = Settings()
