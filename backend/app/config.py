from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./pawt.db"
    # Websites allowed to call the API from a browser. Comma-separated in the env var.
    cors_origins: list[str] = ["http://localhost:3000"]


settings = Settings()
