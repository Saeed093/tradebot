from pathlib import Path
from typing import Literal

from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict,
    PydanticBaseSettingsSource,
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parents[2] / ".env"),
        extra="ignore",
        case_sensitive=False,
    )

    database_url: str = "postgresql+asyncpg://trader:trading_bot_dev_2024@localhost:5432/trading_bot"
    db_password: str | None = None
    secret_key: str = "change-me-in-production"
    upload_dir: str = "./data/raw"
    model_dir: str = "./ml/checkpoints"
    prompt_dir: str = "./data/prompt"
    qwen_model: str = "qwen2.5vl:3b"
    ollama_base_url: str = "http://127.0.0.1:11434"
    inference_backend: str = "ollama"
    ollama_timeout_sec: int = 120
    max_upload_size_mb: int = 50

    # Market ingest: use RSS feeds for news (often works when HTML pages return 403).
    # Set MARKET_SKIP_NCCPL / MARKET_SKIP_GLOBAL_QUOTES to skip sources that block bots or require auth.
    # MARKET_USE_CLOUDSCRAPER: route scraper HTTP through cloudscraper (sync in thread pool) for Cloudflare / bot walls.
    market_news_mode: Literal["html", "rss"] = "html"
    market_skip_nccpl: bool = False
    market_skip_global_quotes: bool = False
    market_use_cloudscraper: bool = False

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        # Prefer the project .env over shell-level env vars so stale values
        # (e.g. old DATABASE_URL) don't keep breaking local setup.
        return (
            init_settings,
            dotenv_settings,
            env_settings,
            file_secret_settings,
        )

    @property
    def upload_path(self) -> Path:
        p = Path(self.upload_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p

settings = Settings()
