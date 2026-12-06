from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CAREFLOW_", env_file=".env", extra="ignore")

    app_name: str = "CareFlow Agent"
    environment: str = "development"
    api_prefix: str = "/v1"
    database_url: str = "sqlite:///./var/careflow.db"
    auto_create_tables: bool = True
    seed_demo_data: bool = True
    demo_password: str = "CareflowDemo!2026"  # noqa: S105 - local synthetic demo only
    demo_tenant_id: str = "tenant-demo"

    jwt_secret_key: str = "change-this-local-development-secret"  # noqa: S105 - rejected in production
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 480

    cors_origins: str = "http://localhost:5173"
    rate_limit_requests: int = 120
    rate_limit_window_seconds: int = 60
    max_upload_bytes: int = 2 * 1024 * 1024
    object_store_path: Path = Path("./var/objects")

    llm_provider: str = "deterministic"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-3-5-haiku-latest"
    llm_timeout_seconds: float = 20.0
    input_cost_per_million: float = 0.15
    output_cost_per_million: float = 0.60

    metrics_enabled: bool = True
    workflow_max_steps: int = Field(default=12, ge=1, le=50)
    max_agent_revisions: int = Field(default=2, ge=0, le=5)
    extraction_review_threshold: float = Field(default=0.78, ge=0.0, le=1.0)

    @field_validator("environment")
    @classmethod
    def validate_environment(cls, value: str) -> str:
        allowed = {"development", "test", "staging", "production"}
        if value not in allowed:
            raise ValueError(f"environment must be one of {sorted(allowed)}")
        return value

    @field_validator("jwt_secret_key")
    @classmethod
    def validate_secret(cls, value: str) -> str:
        if len(value) < 24:
            raise ValueError("CAREFLOW_JWT_SECRET_KEY must be at least 24 characters")
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    def validate_production_posture(self) -> None:
        if self.is_production and self.jwt_secret_key == "change-this-local-development-secret":  # noqa: S105
            raise RuntimeError("A non-default CAREFLOW_JWT_SECRET_KEY is required in production")


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.object_store_path.mkdir(parents=True, exist_ok=True)
    return settings
