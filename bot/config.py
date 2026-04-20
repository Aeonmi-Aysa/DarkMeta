from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
BOT_DIR = BASE_DIR / "bot"
DOCS_DIR = BASE_DIR / "docs"
LOGS_DIR = BASE_DIR / "logs"
DATA_DIR = BASE_DIR
PROMPT_DIR = BOT_DIR / "prompt_assets"
PROMPT_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)


@dataclass(slots=True)
class Settings:
    telegram_bot_token: str
    openai_api_key: str
    openai_model: str
    telegram_admin_id: int | None
    health_host: str
    health_port: int
    log_level: str
    books_url: str
    music_url: str
    radio_url: str
    tiktok_url: str
    aeonmi_site_url: str
    darkmeta_site_url: str
    cashapp_handle: str
    btc_lightning_invoice: str
    commissions_db_path: Path
    memory_db_path: Path
    cheat_sheet_path: Path
    system_prompt_path: Path


def _get_admin_id(raw: str | None) -> int | None:
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError:
        return None


def load_settings() -> Settings:
    telegram_bot_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    openai_api_key = os.getenv("OPENAI_API_KEY", "").strip()
    openai_model = os.getenv("OPENAI_MODEL", "gpt-4.1-mini").strip() or "gpt-4.1-mini"

    return Settings(
        telegram_bot_token=telegram_bot_token,
        openai_api_key=openai_api_key,
        openai_model=openai_model,
        telegram_admin_id=_get_admin_id(os.getenv("TELEGRAM_ADMIN_ID")),
        health_host=os.getenv("HEALTH_HOST", "0.0.0.0").strip() or "0.0.0.0",
        health_port=int(os.getenv("HEALTH_PORT", "8080")),
        log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
        books_url=os.getenv("BOOKS_URL", "https://www.amazon.com/stores/author/B0F81SVYX4/about").strip(),
        music_url=os.getenv("MUSIC_URL", "https://suno.com/@darkmeta").strip(),
        radio_url=os.getenv("RADIO_URL", "https://suno.com/@darkmeta").strip(),
        tiktok_url=os.getenv("TIKTOK_URL", "https://www.tiktok.com/@darkmeta.ai").strip(),
        aeonmi_site_url=os.getenv("AEONMI_SITE_URL", "https://aeonmi.ai").strip(),
        darkmeta_site_url=os.getenv("DARKMETA_SITE_URL", "https://darkmeta.ai").strip(),
        cashapp_handle=os.getenv("CASHAPP_HANDLE", "$Aeonmi").strip(),
        btc_lightning_invoice=os.getenv("BTC_LIGHTNING_INVOICE", "").strip(),
        commissions_db_path=DATA_DIR / "commissions.db",
        memory_db_path=DATA_DIR / "memory.db",
        cheat_sheet_path=PROMPT_DIR / "aeonmi_cheat_sheet.md",
        system_prompt_path=PROMPT_DIR / "system_prompt.txt",
    )
