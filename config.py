from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    app_name: str = "Tweet Sentiment Analyzer"
    debug: bool = False
    cors_origins: str = "*"
    
    # Twitter/X API v2 Bearer Token
    twitter_bearer_token: str = ""
    
    # Redis (optional - falls back to in-memory if not provided)
    redis_url: str = ""
    
    # Cache TTL in seconds (default: 5 minutes)
    cache_ttl_seconds: int = 300
    
    # Rate limit: max requests per minute per IP
    rate_limit_requests: int = 10
    rate_limit_window_seconds: int = 60
    
    # Mock mode for demo without real API keys
    mock_mode: bool = True
    
    class Config:
        env_file = ".env"
        extra = "ignore"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
