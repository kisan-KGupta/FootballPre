"""
Football Prediction Platform — Application Configuration
Loads all settings from environment variables with sensible defaults.
"""

from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # ── Application ──
    APP_NAME: str = "Football Prediction Platform"
    APP_ENV: str = "development"
    DEBUG: bool = True
    SECRET_KEY: str = "dev-secret-key-change-in-production"
    API_V1_PREFIX: str = "/api/v1"

    # ── Database ──
    DATABASE_URL: str = "postgresql://prediction_user:prediction_pass@db:5432/football_prediction"

    # ── Redis ──
    REDIS_URL: str = "redis://redis:6379/0"

    # ── External APIs ──
    API_FOOTBALL_KEY: str = ""
    API_FOOTBALL_HOST: str = "v3.football.api-sports.io"
    API_FOOTBALL_BASE_URL: str = "https://v3.football.api-sports.io"

    # ── ML ──
    MODEL_DIR: str = "app/ml/saved_models"
    RETRAIN_INTERVAL_HOURS: int = 24

    # ── CORS ──
    CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
