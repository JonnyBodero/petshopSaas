from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuração da aplicação carregada exclusivamente do ambiente."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    database_url: str = Field(
        default="postgresql+psycopg://petshop:petshop@localhost:5432/petshop",
        description="URL SQLAlchemy sincrona do PostgreSQL principal.",
    )
    test_database_url: str | None = Field(default=None)
    jwt_secret: str = Field(min_length=32)
    jwt_ttl_minutes: int = Field(default=60, gt=0)
    appointment_min_lead_minutes: int = Field(default=0, ge=0)

    @field_validator("jwt_secret")
    @classmethod
    def validate_jwt_secret_bytes(cls, value: str) -> str:
        if len(value.encode("utf-8")) < 32:
            raise ValueError("JWT_SECRET deve ter pelo menos 32 bytes.")
        return value

    @field_validator("database_url", "test_database_url")
    @classmethod
    def validate_database_url(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("URL do banco de dados não pode ser vazia.")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
