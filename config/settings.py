"""Pydantic settings for LearnGuard inference & decision-support runtime."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Runtime configuration loaded from environment variables and `.env`."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        protected_namespaces=(),
    )

    app_env: Literal["development", "staging", "production"] = "development"
    log_level: str = "INFO"

    llm_provider: Literal["openai", "gemini"] = "openai"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    llm_timeout_seconds: float = Field(default=20.0, ge=1.0)
    llm_max_retries: int = Field(default=1, ge=0)

    prompt_version: str = "advisor-brief-v1"
    model_version: str = "kaggle-lgb-v1"

    database_url: str = "sqlite:///./data/learn_guard.db"

    model_path: Path = PROJECT_ROOT / "models" / "lgb_model.pkl"
    feature_names_path: Path = PROJECT_ROOT / "models" / "feature_names.json"
    preprocessor_path: Path = PROJECT_ROOT / "models" / "preprocessor.pkl"

    risk_threshold: float = Field(default=0.65, ge=0.0, le=1.0)
    vle_date_cutoff: int = Field(default=27, description="Inclusive max VLE date (FR-01/FR-02).")

    @computed_field  # type: ignore[prop-decorator]
    @property
    def has_llm_credentials(self) -> bool:
        """Return True when the selected provider has a non-empty API key."""
        if self.llm_provider == "openai":
            return bool(self.openai_api_key.strip())
        return bool(self.gemini_api_key.strip())

    def resolved_model_path(self) -> Path:
        """Absolute path to the LightGBM artifact."""
        return self._resolve_path(self.model_path)

    def resolved_feature_names_path(self) -> Path:
        """Absolute path to the training feature-order JSON."""
        return self._resolve_path(self.feature_names_path)

    def resolved_preprocessor_path(self) -> Path:
        """Absolute path to the optional scaler/encoder pipeline."""
        return self._resolve_path(self.preprocessor_path)

    def sqlite_database_path(self) -> Path | None:
        """Filesystem path for SQLite URLs; None for other dialects."""
        url = self.database_url
        prefix = "sqlite:///"
        if not url.startswith(prefix):
            return None
        raw = url[len(prefix) :]
        if raw.startswith("./"):
            return (PROJECT_ROOT / raw[2:]).resolve()
        return Path(raw).resolve()

    @staticmethod
    def _resolve_path(path: Path) -> Path:
        if path.is_absolute():
            return path
        return (PROJECT_ROOT / path).resolve()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a process-wide cached Settings instance."""
    return Settings()
