from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: Literal["local", "staging", "production"] = "production"
    app_name: str = "Healthcare Management System with AI Triage"
    api_v1_prefix: str = "/api/v1"
    clinic_timezone: str = "Africa/Addis_Ababa"

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/healthcare_triage"
    direct_database_url: str = (
        "postgresql+psycopg://postgres:postgres@localhost:5432/healthcare_triage"
    )

    cors_origins: str = "http://localhost:3000"

    auth_mode: Literal["local_dev", "supabase"] = "supabase"
    local_dev_jwt_secret: str = ""
    supabase_url: str = ""
    supabase_jwks_url: str = ""
    supabase_jwt_issuer: str = ""
    supabase_jwt_audience: str = "authenticated"

    llm_mode: Literal["mock", "gemini"] = "mock"
    gemini_api_key: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def resolved_supabase_issuer(self) -> str:
        if self.supabase_jwt_issuer:
            return self.supabase_jwt_issuer
        if self.supabase_url:
            return f"{self.supabase_url.rstrip('/')}/auth/v1"
        return ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
