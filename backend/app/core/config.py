"""Application configuration loaded from environment variables (.env)."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Typed application settings backed by backend/.env."""

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "AI Healthcare Management Platform"
    app_env: str = "development"
    debug: bool = True
    api_prefix: str = "/api"

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Database
    database_url: str = (
        "mysql+pymysql://healthcare_user:healthcare_dev_pass_change_me@127.0.0.1:3306/healthcare_db"
    )

    # Security / JWT
    jwt_secret_key: str = "CHANGE_ME_TO_A_LONG_RANDOM_SECRET_KEY"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60

    # Seed Admin (synthetic demo credentials)
    seed_admin_email: str = "admin@healthcare.demo"
    seed_admin_password: str = "ChangeMeAdmin!123"
    seed_admin_name: str = "System Administrator"

    # LLM Provider
    llm_provider: str = "mock"
    llm_model: str = ""
    llm_api_key: str = ""
    llm_base_url: str = ""

    # MCP
    mcp_server_name: str = "healthcare-mcp-server"
    mcp_transport: str = "stdio"

    # ML Model Paths
    no_show_model_path: str = "ml/models/no_show_rf.joblib"
    patient_risk_model_path: str = "ml/models/patient_risk_rf.joblib"

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
