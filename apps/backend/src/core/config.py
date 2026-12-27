from functools import lru_cache
from typing import Literal

from pydantic import BaseModel, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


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
    )

    app_env: str = "development"
    database_host: str = "db"
    database_port: int = 5432
    database_name: str
    database_user: str
    database_password: SecretStr

    @field_validator("database_password")
    @classmethod
    def reject_blank_database_password(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("database password must not be blank")
        return value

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


@lru_cache
def get_settings() -> Settings:
    return Settings.model_validate({})
