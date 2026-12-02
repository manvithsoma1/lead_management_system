from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    gemini_api_key: str = ""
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
    def _is_gemini_key_in_openai_slot(self) -> bool:
        k = self.openai_api_key.strip()
        return k.startswith("AQ.") or k.startswith("AIza")

    @property
    def active_api_key(self) -> str:
        return (self.openai_api_key or self.gemini_api_key or "").strip()

    @property
    def active_base_url(self) -> str:
        if self.openai_api_key.strip():
            if self._is_gemini_key_in_openai_slot and "api.openai.com" in self.openai_base_url:
                return self.gemini_base_url.strip()
            return self.openai_base_url.strip()
        return (self.gemini_base_url or self.openai_base_url).strip()

    @property
    def active_model(self) -> str:
        if self.openai_api_key.strip():
            if self._is_gemini_key_in_openai_slot and self.openai_model == "gpt-4o-mini":
                return (self.gemini_model or "gemini-3.5-flash-lite").strip()
            return (self.openai_model or "gpt-4o-mini").strip()
        if self.gemini_api_key.strip():
            return (self.gemini_model or "gemini-3.5-flash-lite").strip()
        return (self.openai_model or self.gemini_model or "gemini-3.5-flash-lite").strip()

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
