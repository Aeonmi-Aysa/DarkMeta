from __future__ import annotations

import asyncio
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

import httpx

from bot.config import load_settings
from bot.database import DatabaseManager
from bot.main import cmd_start


VERIFY_DIR = BASE_DIR / "docs" / "verification"
VERIFY_DIR.mkdir(parents=True, exist_ok=True)


@dataclass
class FakeUser:
    id: int
    username: str | None
    first_name: str
    full_name: str


class FakeMessage:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    async def reply_text(self, *args, **kwargs):
        self.calls.append({"args": args, "kwargs": kwargs})
        return True


@dataclass
class FakeUpdate:
    effective_user: FakeUser
    effective_message: FakeMessage
    effective_chat: object


async def simulate_start() -> dict:
    settings = load_settings()
    db = DatabaseManager(settings.commissions_db_path, settings.memory_db_path)
    await db.initialize()

    user = FakeUser(id=999001, username="darkmeta_test", first_name="Test", full_name="Test Runner")
    message = FakeMessage()
    update = FakeUpdate(effective_user=user, effective_message=message, effective_chat=SimpleNamespace())
    context = SimpleNamespace(application=SimpleNamespace(bot_data={"db": db, "settings": settings}))

    await cmd_start(update, context)

    first = message.calls[0]
    markup = first["kwargs"].get("reply_markup")
    buttons = []
    if markup is not None:
        for row in markup.inline_keyboard:
            buttons.append([button.text for button in row])

    return {
        "text": first["kwargs"].get("text"),
        "parse_mode": str(first["kwargs"].get("parse_mode")),
        "buttons": buttons,
    }


async def main() -> None:
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.get(f"https://api.telegram.org/bot{token}/getMe")
        response.raise_for_status()
        getme_json = response.json()

    start_json = await simulate_start()

    (VERIFY_DIR / "getMe.json").write_text(json.dumps(getme_json, indent=2) + "\n", encoding="utf-8")
    (VERIFY_DIR / "start_simulation.json").write_text(json.dumps(start_json, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({
        "getMe_path": str(VERIFY_DIR / "getMe.json"),
        "start_simulation_path": str(VERIFY_DIR / "start_simulation.json"),
    }, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
