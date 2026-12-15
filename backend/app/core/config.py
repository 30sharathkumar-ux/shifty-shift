"""Application configuration settings for ShiftShield backend."""

from functools import lru_cache
import secrets
import re
from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID

from cryptography.fernet import Fernet
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed environment settings with safe local defaults."""

    app_env: Literal["development", "test", "staging", "production"] = "development"
    demo_enabled: bool | None = None
    cors_origins: list[str] | None = None
    requests_per_minute: int = Field(default=240, gt=0)
    login_requests_per_minute: int = Field(default=20, gt=0)
    app_name: str = "ShiftShield API"
    api_prefix: str = "/api/v1"
    database_url: str = Field(default="sqlite:///./shiftshield_dev.db", repr=False)
    redis_url: str = Field(default="redis://localhost:6379/0", repr=False)
    auth_secret_key: str = Field(default="", repr=False)
    auth_token_ttl_seconds: int = Field(default=86400, gt=0, le=86400)
    auth0_issuer: str = Field(default="", max_length=264)
    auth0_audience: str = Field(default="", max_length=256)
    payout_provider_mode: str = "mock"
    default_currency: str = "INR"
    llm_provider: str = "deterministic_fallback"
    gemini_api_key: str | None = Field(default=None, repr=False)
    openai_api_key: str | None = Field(default=None, repr=False)
    speech_provider: str = "unconfigured"
    sarvam_api_key: str | None = Field(default=None, repr=False)
    gmail_enabled: bool = False
    gmail_provider_approved: bool = False
    gmail_worker_id: UUID | None = None
    gmail_test_account: str = Field(default="", repr=False)
    gmail_sender: str = ""
    gmail_label_id: str = ""
    gmail_client_id: str = ""
    gmail_client_secret: str = Field(default="", repr=False)
    gmail_redirect_uri: str = ""
    gmail_token_key: str = Field(default="", repr=False)

    def gmail_allowed(self, worker_id: UUID) -> bool:
        return self.gmail_enabled and self.gmail_provider_approved and self.gmail_worker_id == worker_id

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    @property
    def local(self) -> bool:
        return self.app_env in {"development", "test"}

    @model_validator(mode="after")
    def validate_environment(self) -> "Settings":
        if self.demo_enabled is None:
            self.demo_enabled = self.local
        if self.cors_origins is None:
            self.cors_origins = (
                ["http://localhost:8081", "http://127.0.0.1:8081"] if self.local else []
            )
        if self.gmail_enabled:
            redirect = urlsplit(self.gmail_redirect_uri)
            if (
                not self.gmail_provider_approved or self.app_env != "staging" or self.demo_enabled
                or not self.gmail_worker_id or not self.gmail_client_id or not self.gmail_client_secret
                or not re.fullmatch(r"[A-Za-z0-9._+%-]+@gmail\.com", self.gmail_test_account, re.I)
                or not re.fullmatch(r"[A-Za-z0-9._+%-]+@[A-Za-z0-9.-]+", self.gmail_sender)
                or not re.fullmatch(r"Label_[A-Za-z0-9_-]{1,80}", self.gmail_label_id)
                or redirect.scheme != "https" or not redirect.hostname
                or redirect.username is not None or redirect.query or redirect.fragment
                or redirect.path != self.api_prefix + "/connections/gmail/callback"
            ):
                raise ValueError("Gmail requires provider approval and a dedicated staging fixture account")
            try:
                Fernet(self.gmail_token_key.encode("ascii"))
            except (ValueError, UnicodeError):
                raise ValueError("Gmail requires a dedicated Fernet key") from None
        for origin in self.cors_origins:
            url = urlsplit(origin)
            if (
                url.scheme not in ({"https", "http"} if self.local else {"https"})
                or not url.hostname or url.username is not None or "*" in origin
                or origin != f"{url.scheme}://{url.netloc}" or not origin.isascii()
                or any(c.isspace() for c in origin)
            ):
                raise ValueError("CORS_ORIGINS must contain exact allowed origins")

        if self.local:
            if len(self.auth_secret_key.strip()) < 32 or self.auth_secret_key.startswith("dev-only-"):
                self.auth_secret_key = secrets.token_urlsafe(48)
            return self
        if self.demo_enabled:
            raise ValueError("Demo login is restricted to local environments")
        secret = self.auth_secret_key.strip()
        if len(secret) < 32 or len(set(secret)) < 8 or secret.startswith("dev-only-"):
            raise ValueError("Set a dedicated high-entropy AUTH_SECRET_KEY of at least 32 characters")
        issuer = urlsplit(self.auth0_issuer)
        if (
            issuer.scheme != "https" or not issuer.hostname or not issuer.hostname.isascii()
            or any(c.isspace() or c in "*\\" for c in issuer.hostname)
            or self.auth0_issuer != f"https://{issuer.hostname}/"
            or not self.auth0_audience.strip()
        ):
            raise ValueError("Set AUTH0_ISSUER to the HTTPS tenant root and AUTH0_AUDIENCE to the API ID")
        return self


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
