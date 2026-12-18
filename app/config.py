"""Settings read from environment variables (or a local .env file).

Secrets such as the YouTube API key live only on the server, never in the app.
"""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/.env, wherever the server is started from.
ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, env_file_encoding="utf-8", extra="ignore")

    youtube_api_key: str = ""
    lrclib_base_url: str = "https://lrclib.net"
    youtube_api_base_url: str = "https://www.googleapis.com/youtube/v3"
    # Comma-separated origins allowed to call the API from a browser ("*" during development).
    cors_origins: str = "*"
    http_timeout_seconds: float = 8.0

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
