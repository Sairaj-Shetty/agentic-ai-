from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    research_mode: str = "corpus"
    database_url: str = "sqlite:///data/research.db"
    checkpoint_path: str = "data/checkpoints.db"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    tavily_api_key: str = ""
    api_key: str = ""
    api_base_url: str = "http://localhost:8000"
    max_iterations: int = Field(3, ge=1, le=5)
    max_sources: int = Field(8, ge=1, le=20)
    max_queries: int = Field(3, ge=1, le=5)
    requests_per_minute: int = Field(30, ge=1)

    def validate_mode(self):
        if self.research_mode not in {"corpus", "live"}:
            raise ValueError("RESEARCH_MODE must be corpus or live")
        if self.research_mode == "live" and not (self.openai_api_key and self.tavily_api_key):
            raise ValueError("Live mode requires OPENAI_API_KEY and TAVILY_API_KEY")


@lru_cache
def settings():
    return Settings()
