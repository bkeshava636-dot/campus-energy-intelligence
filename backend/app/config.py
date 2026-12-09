from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "sqlite:///./campus_energy.db"
    campus_latitude: float = 28.5459  # IIIT Delhi / New Delhi default
    campus_longitude: float = 77.2732
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
