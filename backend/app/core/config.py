from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from pydantic import BaseModel, Field, field_validator, model_validator

ROOT_DIR = Path(__file__).resolve().parents[3]
CONFIG_DIR = ROOT_DIR / "config"
DATA_DIR = ROOT_DIR / "data"


class Settings(BaseModel):
    app_name: str = "Ulcers Shield"
    environment: str = Field(
        default_factory=lambda: os.getenv("ULCS_ENV", "development")
    )
    database_url: str = Field(
        default_factory=lambda: os.getenv(
            "ULCS_DATABASE_URL", f"sqlite:///{DATA_DIR / 'sqlite' / 'ulcers_shield.db'}"
        )
    )
    jwt_secret: str = Field(
        default_factory=lambda: os.getenv(
            "ULCS_JWT_SECRET", "change-this-with-ULCS_JWT_SECRET"
        )
    )
    jwt_expiration_minutes: int = 60
    simulation_enabled: bool = Field(
        default_factory=lambda: (
            os.getenv("ULCS_SIMULATION_ENABLED", "true").lower() == "true"
        )
    )
    seed_admin: bool = Field(
        default_factory=lambda: os.getenv("ULCS_SEED_ADMIN", "false").lower() == "true"
    )
    admin_email: str = Field(
        default_factory=lambda: os.getenv(
            "ULCS_ADMIN_EMAIL", "admin@ulcersshield.local"
        )
    )
    admin_password: str = Field(
        default_factory=lambda: os.getenv("ULCS_ADMIN_PASSWORD", "")
    )
    cors_origins: list[str] = Field(
        default_factory=lambda: json.loads(
            os.getenv(
                "ULCS_CORS_ORIGINS", '["http://localhost:5173","http://127.0.0.1:5173"]'
            )
        )
    )

    @field_validator("cors_origins")
    @classmethod
    def explicit_origins(cls, origins):
        for origin in origins:
            parsed = urlsplit(origin)
            if (
                parsed.scheme not in ("http", "https")
                or not parsed.netloc
                or parsed.username
                or parsed.password
                or parsed.path
                or parsed.query
                or parsed.fragment
                or "*" in origin
            ):
                raise ValueError(
                    "CORS requires explicit HTTP(S) origins without credentials, paths or wildcards"
                )
        return origins

    @model_validator(mode="after")
    def production_configuration(self):
        if self.environment.lower() == "production":
            if len(self.jwt_secret) < 32 or any(
                word in self.jwt_secret.lower()
                for word in ("replace", "change-this", "example")
            ):
                raise ValueError(
                    "Production requires a private random ULCS_JWT_SECRET of at least 32 characters"
                )
            if not self.cors_origins or any(
                not origin.startswith("https://") for origin in self.cors_origins
            ):
                raise ValueError(
                    "Production requires explicitly configured HTTPS CORS origins"
                )
            if self.seed_admin:
                raise ValueError(
                    "Disable automatic admin seeding in production; provision credentials separately"
                )
        return self


def load_json_config(name: str) -> dict[str, Any]:
    path = CONFIG_DIR / name
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8-sig"))


@lru_cache
def get_settings() -> Settings:
    DATA_DIR.joinpath("sqlite").mkdir(parents=True, exist_ok=True)
    return Settings()


@lru_cache
def get_thresholds() -> dict[str, Any]:
    return load_json_config("thresholds.json")


@lru_cache
def get_device_config() -> dict[str, Any]:
    return load_json_config("device_config.json")
