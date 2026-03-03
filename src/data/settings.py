"""Configuration management for the application."""
from typing import Optional
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    """Application settings managed through environment variables."""
    
    # Dremio Connection Settings
    DREMIO_USERNAME: str = Field(..., description="Dremio username")
    DREMIO_PASSWORD: str = Field(..., description="Dremio password")
    DREMIO_HTTP_ENDPOINT: str = Field(..., description="Dremio HTTP endpoint")
    DREMIO_GRPC_ENDPOINT: str = Field(..., description="Dremio GRPC endpoint")
    
    # Data Update Settings
    UPDATE_INTERVAL: int = Field(default=300, description="Data update interval in seconds")
    
    # Logging Settings
    LOG_LEVEL: str = Field(default="INFO", description="Logging level")

    model_config = SettingsConfigDict(
        env_file='.env',
        env_file_encoding='utf-8',
        case_sensitive=True,
        extra='ignore'
    )


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance.
    
    Returns:
        Settings instance with environment variables loaded
    """
    return Settings()
