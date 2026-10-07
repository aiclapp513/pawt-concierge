from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./pawt.db"
    # Websites allowed to call the API from a browser. A JSON list in the env var.
    cors_origins: list[str] = ["http://localhost:3000"]
    # Supabase project that issues sign-in tokens, e.g. https://abcd1234.supabase.co
    supabase_url: str = "https://fiexjbjzdsuexhnpxkqp.supabase.co"
    # Location new clients join until address-based assignment exists.
    default_location_id: str = "00000000-0000-4000-8000-000000000001"
    # Google Maps Platform key with Places API (New) turned on. When set, address
    # suggestions come from Google; when empty, from OpenStreetMap. Keep it out of git.
    google_maps_api_key: str = ""


settings = Settings()
