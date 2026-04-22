import os
from pydantic_settings import BaseSettings, SettingsConfigDict
from dotenv import load_dotenv

# Pre-load dotenv if .env exists
load_dotenv()


class Settings(BaseSettings):
    db_connection: str = os.getenv("DB_CONNECTION", "postgresql://user:password@localhost/dbname")
    google_places_api_key: str = os.getenv("GOOGLE_PLACES_API_KEY", "")
    google_places_timeout_seconds: int = int(os.getenv("GOOGLE_PLACES_TIMEOUT_SECONDS", "20"))
    google_application_credentials: str = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
    llm_batch_size: int = int(os.getenv("LLM_BATCH_SIZE", "20"))
    llm_timeout_seconds: int = int(os.getenv("LLM_TIMEOUT_SECONDS", "60"))
    llm_max_retries: int = int(os.getenv("LLM_MAX_RETRIES", "3"))

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


settings = Settings()
