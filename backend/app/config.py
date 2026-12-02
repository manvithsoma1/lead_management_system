from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables (Gemini-only)."""

    gemini_api_key: str = ""
    gemini_api: str = ""
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    gemini_model: str = "gemini-3.5-flash-lite"
    database_url: str = "sqlite:///./ev_sales.db"
    finance_default_interest_rate: float = 9.5
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Bolna AI + Exotel Outbound Calling
    bolna_api_key: str = ""
    bolna_agent_id: str = ""
    bolna_webhook_secret: str = ""
    exotel_api_key: str = ""
    exotel_api_token: str = ""
    exotel_account_sid: str = ""
    exotel_phone_number: str = ""
    exotel_outbound_app_id: str = ""
    public_webhook_url: str = ""
    demo_allowed_phone_number: str = ""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def active_api_key(self) -> str:
        return (self.gemini_api_key or self.gemini_api or "").strip()

    @property
    def active_base_url(self) -> str:
        return (self.gemini_base_url or "https://generativelanguage.googleapis.com/v1beta/openai/").strip()

    @property
    def active_model(self) -> str:
        return (self.gemini_model or "gemini-3.5-flash-lite").strip()

    @property
    def llm_enabled(self) -> bool:
        return bool(self.active_api_key)

    @property
    def live_calling_enabled(self) -> bool:
        return bool(
            self.bolna_api_key.strip()
            and self.bolna_agent_id.strip()
            and self.exotel_api_key.strip()
            and self.exotel_api_token.strip()
            and self.exotel_account_sid.strip()
            and self.demo_allowed_phone_number.strip()
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
