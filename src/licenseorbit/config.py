"""Configuration for LicenseOrbit."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment settings for LicenseOrbit SaaS governance."""

    model_config = SettingsConfigDict(env_prefix="LICENSEORBIT_", env_file=".env", extra="ignore")

    db_path: str = "data/licenseorbit.db"
    api_key: str = "dev-licenseorbit-key-change-me"
    host: str = "127.0.0.1"
    port: int = 8000
    dormancy_days_threshold: int = 45


def get_settings() -> Settings:
    """Return configured Settings instance."""
    return Settings()
