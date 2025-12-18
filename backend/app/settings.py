from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@localhost:5432/arb"

    ODDS_API_BASE_URL: str = "https://api.the-odds-api.com/v4"
    ODDS_API_KEY: str = ""

    SPORT_KEYS: str = "basketball_nba,americanfootball_nfl,americanfootball_ncaaf"
    MARKETS: str = "h2h"
    REGIONS: str = "us"

    POLL_INTERVAL_SECONDS: int = 30
    MAX_QUOTE_AGE_SECONDS: int = 45
    MIN_ROI_PERCENT: float = 0.5

settings = Settings()
