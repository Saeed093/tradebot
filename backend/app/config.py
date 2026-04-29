from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict,
    PydanticBaseSettingsSource,
)
from pathlib import Path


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
    qwen_model: str = "qwen2.5:3b-instruct"
    ollama_base_url: str = "http://127.0.0.1:11434"
    inference_backend: str = "ollama"
    max_upload_size_mb: int = 50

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
