"""Application configuration loaded from environment variables."""

from functools import lru_cache
import logging
import secrets
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)

_ephemeral_session_secret: str | None = None


class Settings(BaseSettings):
    """Typed runtime settings resolved strictly from environment variables."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    env: str = Field(default="development", alias="ENV")
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openai_chat_model: str = Field(default="gpt-4o-mini", alias="OPENAI_CHAT_MODEL")
    openai_embedding_model: str = Field(default="text-embedding-3-small", alias="OPENAI_EMBEDDING_MODEL")
    database_url: str = Field(default="", alias="DATABASE_URL")
    frontend_origin: str = Field(default="http://localhost:3000", alias="FRONTEND_ORIGIN")
    session_secret: str = Field(default="", alias="SESSION_SECRET")
    session_ttl_hours: int = Field(default=24, alias="SESSION_TTL_HOURS")
    max_upload_bytes: int = Field(default=10 * 1024 * 1024, alias="MAX_UPLOAD_BYTES")
    langfuse_public_key: str = Field(default="", alias="LANGFUSE_PUBLIC_KEY")
    langfuse_secret_key: str = Field(default="", alias="LANGFUSE_SECRET_KEY")
    langfuse_host: str = Field(default="https://cloud.langfuse.com", alias="LANGFUSE_HOST")

    @property
    def is_production(self) -> bool:
        return self.env.lower() == "production"

    def get_session_secret(self) -> str:
        """Return configured session secret; fail closed in production if missing."""
        global _ephemeral_session_secret
        if self.session_secret:
            return self.session_secret
        if self.is_production:
            raise RuntimeError("SESSION_SECRET must be set in production")
        if _ephemeral_session_secret is None:
            logger.warning(
                "SESSION_SECRET not set; generating ephemeral secret for development. "
                "Sessions will not persist across restarts or multiple instances."
            )
            _ephemeral_session_secret = secrets.token_hex(32)
        return _ephemeral_session_secret


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
