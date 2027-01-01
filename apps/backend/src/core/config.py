from functools import lru_cache
from typing import Literal

from cryptography.fernet import Fernet
from pydantic import (
    AnyHttpUrl,
    BaseModel,
    Field,
    SecretStr,
    TypeAdapter,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

_http_url = TypeAdapter(AnyHttpUrl)


class DatabaseSettings(BaseModel):
    host: str = Field(min_length=1)
    port: int = Field(default=5432, ge=1, le=65535)
    name: str = Field(min_length=1)
    user: str = Field(min_length=1)
    password: SecretStr = Field(min_length=1)
    connect_timeout_seconds: Literal[3] = 3

    @field_validator("host", "name", "user", "password")
    @classmethod
    def reject_blank_text(cls, value: object) -> object:
        if isinstance(value, SecretStr):
            text = value.get_secret_value()
        else:
            text = str(value)
        if not text.strip():
            raise ValueError("value must not be blank")
        return value

    @property
    def sqlalchemy_url(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.user,
            password=self.password.get_secret_value(),
            host=self.host,
            port=self.port,
            database=self.name,
        )


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        # Startup errors must not echo secret values.
        hide_input_in_errors=True,
    )

    app_env: Literal["development", "test", "production"] = "development"
    database_host: str = "db"
    database_port: int = 5432
    database_name: str
    database_user: str
    database_password: SecretStr
    oidc_client_id: str = "ai-career-agent-web"
    oidc_issuer_url: AnyHttpUrl = _http_url.validate_python(
        "http://localhost:8080/realms/ai-career-agent"
    )
    oidc_discovery_url: AnyHttpUrl = _http_url.validate_python(
        "http://keycloak:8080/realms/ai-career-agent/.well-known/openid-configuration"
    )
    oidc_redirect_uri: AnyHttpUrl = _http_url.validate_python(
        "http://localhost:8000/api/v1/auth/oidc/callback"
    )
    web_origin: AnyHttpUrl = _http_url.validate_python("http://localhost:3000")
    oidc_transaction_encryption_key: SecretStr
    auth_rate_limit_hmac_key: SecretStr

    @field_validator("database_password")
    @classmethod
    def reject_blank_database_password(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("database password must not be blank")
        return value

    @field_validator("oidc_client_id")
    @classmethod
    def reject_blank_oidc_client_id(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("OIDC client ID must not be blank")
        return value

    @field_validator("oidc_transaction_encryption_key")
    @classmethod
    def validate_oidc_encryption_key(cls, value: SecretStr) -> SecretStr:
        try:
            Fernet(value.get_secret_value().encode())
        except (TypeError, ValueError) as error:
            raise ValueError("OIDC transaction encryption key must be a Fernet key") from error
        return value

    @field_validator("auth_rate_limit_hmac_key")
    @classmethod
    def validate_rate_limit_key(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value().encode()) < 32:
            raise ValueError("auth rate-limit key must contain at least 32 bytes")
        return value

    @field_validator("oidc_issuer_url", "oidc_discovery_url", "oidc_redirect_uri")
    @classmethod
    def reject_url_query_and_fragment(cls, value: AnyHttpUrl) -> AnyHttpUrl:
        if value.query or value.fragment:
            raise ValueError("identity URLs must not contain a query or fragment")
        return value

    @field_validator("web_origin")
    @classmethod
    def validate_web_origin(cls, value: AnyHttpUrl) -> AnyHttpUrl:
        if value.path not in ("", "/") or value.query or value.fragment:
            raise ValueError("web origin must not contain a path, query or fragment")
        return value

    @model_validator(mode="after")
    def require_https_identity_urls_in_production(self) -> "Settings":
        urls = (
            self.oidc_issuer_url,
            self.oidc_discovery_url,
            self.oidc_redirect_uri,
            self.web_origin,
        )
        if self.app_env == "production" and any(url.scheme != "https" for url in urls):
            raise ValueError("identity and web URLs must use HTTPS in production")
        return self

    @property
    def database(self) -> DatabaseSettings:
        return DatabaseSettings(
            host=self.database_host,
            port=self.database_port,
            name=self.database_name,
            user=self.database_user,
            password=self.database_password,
            connect_timeout_seconds=3,
        )

    @property
    def secure_cookies(self) -> bool:
        return self.app_env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings.model_validate({})
