from enum import StrEnum
from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Environment(StrEnum):
    DEVELOPMENT = "development"
    TESTING = "testing"
    PRODUCTION = "production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="forbid",
    )

    # Application
    app_name: str = "JobTracker"
    app_version: str = "0.1.0"
    environment: Environment = Environment.DEVELOPMENT
    debug: bool = False
    log_level: str = "INFO"
    log_max_bytes: int = Field(default=5 * 1024 * 1024, gt=0)
    log_backup_count: int = Field(default=3, ge=1)

    # Backend
    backend_host: str = "127.0.0.1"
    backend_port: int = Field(default=8000, ge=1, le=65535)
    api_prefix: str = "/api/v1"

    # Frontend
    frontend_host: str = "127.0.0.1"
    frontend_port: int = Field(default=5006, ge=1, le=65535)

    # API client
    api_request_timeout: float = Field(default=10.0, gt=0)

    # Security
    secret_key: SecretStr = Field(min_length=32)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=30, gt=0)
    refresh_token_expire_days: int = Field(default=7, gt=0)

    # Application launcher
    startup_timeout: float = Field(default=30.0, gt=0)
    shutdown_timeout: float = Field(default=10.0, gt=0)

    @property
    def database_path(self) -> Path:
        return PROJECT_ROOT / "data" / "databases" / f"{self.environment.value}.db"

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.database_path.as_posix()}"

    @property
    def backend_url(self) -> str:
        return f"http://{self.backend_host}:{self.backend_port}"

    @property
    def frontend_url(self) -> str:
        return f"http://{self.frontend_host}:{self.frontend_port}"

    @property
    def api_url(self) -> str:
        return f"{self.backend_url}{self.api_prefix}"

    @property
    def playground_enabled(self) -> bool:
        return self.environment != Environment.PRODUCTION

    @property
    def test_endpoints_enabled(self) -> bool:
        return self.environment == Environment.TESTING

    @property
    def log_directory(self) -> Path:
        return PROJECT_ROOT / "logs" / self.environment.value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
