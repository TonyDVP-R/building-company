"""Application configuration management via .env."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv, set_key

BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"


@dataclass
class DBConfig:
    """MySQL database connection parameters."""

    host: str = "localhost"
    port: int = 3306
    user: str = "root"
    password: str = ""
    database: str = "kut_construction"


def load_db_config() -> DBConfig:
    """Load database configuration from .env file and environment variables."""
    if ENV_PATH.exists():
        load_dotenv(dotenv_path=ENV_PATH, override=True)

    raw_port = os.getenv("DB_PORT", "3306").strip()
    try:
        port = int(raw_port)
    except ValueError:
        port = 3306

    return DBConfig(
        host=os.getenv("DB_HOST", "localhost").strip() or "localhost",
        port=port,
        user=os.getenv("DB_USER", "root").strip() or "root",
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "kut_construction").strip() or "kut_construction",
    )


def save_db_config(cfg: DBConfig) -> None:
    """Persist database configuration to .env file and current process env."""
    if not ENV_PATH.exists():
        ENV_PATH.write_text("", encoding="utf-8")

    env_str = str(ENV_PATH)
    set_key(env_str, "DB_HOST", cfg.host)
    set_key(env_str, "DB_PORT", str(cfg.port))
    set_key(env_str, "DB_USER", cfg.user)
    set_key(env_str, "DB_PASSWORD", cfg.password)
    set_key(env_str, "DB_NAME", cfg.database)

    os.environ["DB_HOST"] = cfg.host
    os.environ["DB_PORT"] = str(cfg.port)
    os.environ["DB_USER"] = cfg.user
    os.environ["DB_PASSWORD"] = cfg.password
    os.environ["DB_NAME"] = cfg.database


def load_ui_preferences() -> tuple[str, str]:
    """Load saved UI language ('ru'|'ky') and theme ('light'|'dark')."""
    if ENV_PATH.exists():
        load_dotenv(dotenv_path=ENV_PATH, override=True)
    lang = os.getenv("APP_LANG", "ru").strip().lower()
    if lang not in ("ru", "ky"):
        lang = "ru"
    theme = os.getenv("APP_THEME", "light").strip().lower()
    if theme not in ("light", "dark"):
        theme = "light"
    return lang, theme


def save_ui_preferences(lang: str, theme: str) -> None:
    """Save UI language and theme preferences to .env."""
    if not ENV_PATH.exists():
        ENV_PATH.write_text("", encoding="utf-8")
    env_str = str(ENV_PATH)
    set_key(env_str, "APP_LANG", lang)
    set_key(env_str, "APP_THEME", theme)
    os.environ["APP_LANG"] = lang
    os.environ["APP_THEME"] = theme
