from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    admin_dsn: str = "postgresql://admin:admin@localhost:5433/olist"
    ro_dsn: str = "postgresql://agent_ro:agent_ro@localhost:5433/olist"
    gemini_api_key: str = ""
    gemini_models: str = "gemini-3.5-flash,gemini-2.5-flash,gemini-2.5-flash-lite"
    cost_threshold: float = 50000.0
    max_rows: int = 200
    max_repairs: int = 2

settings = Settings()