"""Environment-driven runtime settings."""

from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", allow_inf_nan=False
    )

    openai_api_key: SecretStr | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-6.3-astra"
    log_level: str = "INFO"

    large_tx_multiplier: float = Field(3.0, gt=1, le=1000)
    high_freq_tx_per_day: float = Field(8.0, gt=0)
    high_freq_burst_window_seconds: int = Field(3600, ge=1)
    high_freq_burst_min_count: int = Field(6, ge=2)
    concentration_min_transfers: int = Field(4, ge=2)
    concentration_ratio: float = Field(0.8, gt=0.5, le=1)

    @property
    def api_key(self) -> str:
        return self.openai_api_key.get_secret_value().strip() if self.openai_api_key else ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
