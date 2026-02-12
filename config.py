"""Configuration management for market-pulse-brief."""
import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # API Keys
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
    NEWS_API_KEY = os.getenv("NEWS_API_KEY")

    # Environment
    ENVIRONMENT = os.getenv("ENVIRONMENT", "development")

    # Reliability
    MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))
    REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "30"))
    RETRY_BACKOFF_BASE = float(os.getenv("RETRY_BACKOFF_BASE", "1.5"))

    # Models
    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-20241022")

    # Cost Control
    DAILY_BUDGET = float(os.getenv("DAILY_BUDGET", "5.00"))

    # Rate Limits (requests per minute)
    OPENAI_RPM = int(os.getenv("OPENAI_RPM", "500"))
    ANTHROPIC_RPM = int(os.getenv("ANTHROPIC_RPM", "50"))
    NEWS_API_RPM = int(os.getenv("NEWS_API_RPM", "100"))

    # News defaults
    DEFAULT_COUNTRY = os.getenv("DEFAULT_COUNTRY", "us")
    DEFAULT_CATEGORY = os.getenv("DEFAULT_CATEGORY", "technology")
    DEFAULT_QUERY = os.getenv("DEFAULT_QUERY", "AI OR OpenAI OR Anthropic")

    # Output + caching + concurrency
    OUTPUT_DIR = os.getenv("OUTPUT_DIR", "results")
    CACHE_DB_PATH = os.getenv("CACHE_DB_PATH", "cache.sqlite")
    CACHE_ENABLED = os.getenv("CACHE_ENABLED", "true").lower() == "true"
    MAX_CONCURRENT = int(os.getenv("MAX_CONCURRENT", "3"))

    @classmethod
    def validate(cls):
        required = [
            ("OPENAI_API_KEY", cls.OPENAI_API_KEY),
            ("ANTHROPIC_API_KEY", cls.ANTHROPIC_API_KEY),
            ("NEWS_API_KEY", cls.NEWS_API_KEY),
        ]
        missing = [name for name, value in required if not value]
        if missing:
            raise ValueError(f"Missing required configuration: {', '.join(missing)}")

        os.makedirs(cls.OUTPUT_DIR, exist_ok=True)
        print(f"✓ Configuration validated for {cls.ENVIRONMENT} environment")

if __name__ == "__main__":
    Config.validate()
