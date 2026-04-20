from __future__ import annotations

import aiosqlite
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


UTC = timezone.utc


@dataclass(slots=True)
class CommissionRecord:
    confirmation_code: str
    user_id: int
    username: str | None
    full_name: str
    commission_type: str
    brief: str
    created_at: str


class DatabaseManager:
    def __init__(self, commissions_db_path: Path, memory_db_path: Path) -> None:
        self.commissions_db_path = commissions_db_path
        self.memory_db_path = memory_db_path

    async def initialize(self) -> None:
        await self._init_commissions_db()
        await self._init_memory_db()

    async def _init_commissions_db(self) -> None:
        async with aiosqlite.connect(self.commissions_db_path) as db:
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS commissions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    confirmation_code TEXT UNIQUE NOT NULL,
                    user_id INTEGER NOT NULL,
                    username TEXT,
                    full_name TEXT NOT NULL,
                    commission_type TEXT NOT NULL,
                    brief TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            await db.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_commissions_created_at
                ON commissions(created_at DESC)
                """
            )
            await db.commit()

    async def _init_memory_db(self) -> None:
        async with aiosqlite.connect(self.memory_db_path) as db:
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS user_memory (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    first_name TEXT,
                    message_count INTEGER NOT NULL DEFAULT 0,
                    warmth_score REAL NOT NULL DEFAULT 0.0,
                    last_seen_at TEXT,
                    notes TEXT DEFAULT ''
                )
                """
            )
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS conversation_turns (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            await db.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_conversation_turns_user_id_created_at
                ON conversation_turns(user_id, created_at DESC)
                """
            )
            await db.commit()

    async def upsert_user(self, user_id: int, username: str | None, first_name: str | None) -> dict[str, Any]:
        now = datetime.now(tz=UTC).isoformat()
        async with aiosqlite.connect(self.memory_db_path) as db:
            await db.execute(
                """
                INSERT INTO user_memory (user_id, username, first_name, message_count, warmth_score, last_seen_at)
                VALUES (?, ?, ?, 0, 0.0, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    username=excluded.username,
                    first_name=excluded.first_name,
                    last_seen_at=excluded.last_seen_at
                """,
                (user_id, username, first_name, now),
            )
            await db.commit()
            cursor = await db.execute(
                "SELECT user_id, username, first_name, message_count, warmth_score, last_seen_at, notes FROM user_memory WHERE user_id = ?",
                (user_id,),
            )
            row = await cursor.fetchone()
        return {
            "user_id": row[0],
            "username": row[1],
            "first_name": row[2],
            "message_count": row[3],
            "warmth_score": row[4],
            "last_seen_at": row[5],
            "notes": row[6] or "",
        }

    async def increment_user_message_count(self, user_id: int, delta: int = 1) -> dict[str, Any]:
        async with aiosqlite.connect(self.memory_db_path) as db:
            await db.execute(
                """
                UPDATE user_memory
                SET message_count = message_count + ?,
                    warmth_score = MIN(1.0, warmth_score + ?)
                WHERE user_id = ?
                """,
                (delta, 0.05 * delta, user_id),
            )
            await db.commit()
            cursor = await db.execute(
                "SELECT user_id, username, first_name, message_count, warmth_score, last_seen_at, notes FROM user_memory WHERE user_id = ?",
                (user_id,),
            )
            row = await cursor.fetchone()
        return {
            "user_id": row[0],
            "username": row[1],
            "first_name": row[2],
            "message_count": row[3],
            "warmth_score": row[4],
            "last_seen_at": row[5],
            "notes": row[6] or "",
        }

    async def store_turn(self, user_id: int, role: str, content: str) -> None:
        async with aiosqlite.connect(self.memory_db_path) as db:
            await db.execute(
                "INSERT INTO conversation_turns (user_id, role, content, created_at) VALUES (?, ?, ?, ?)",
                (user_id, role, content[:6000], datetime.now(tz=UTC).isoformat()),
            )
            await db.commit()

    async def get_recent_turns(self, user_id: int, limit: int = 8) -> list[dict[str, str]]:
        async with aiosqlite.connect(self.memory_db_path) as db:
            cursor = await db.execute(
                "SELECT role, content FROM conversation_turns WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
                (user_id, limit),
            )
            rows = await cursor.fetchall()
        rows.reverse()
        return [{"role": role, "content": content} for role, content in rows]

    async def create_commission(
        self,
        confirmation_code: str,
        user_id: int,
        username: str | None,
        full_name: str,
        commission_type: str,
        brief: str,
    ) -> CommissionRecord:
        created_at = datetime.now(tz=UTC).isoformat()
        async with aiosqlite.connect(self.commissions_db_path) as db:
            await db.execute(
                """
                INSERT INTO commissions (confirmation_code, user_id, username, full_name, commission_type, brief, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (confirmation_code, user_id, username, full_name, commission_type, brief[:12000], created_at),
            )
            await db.commit()
        return CommissionRecord(
            confirmation_code=confirmation_code,
            user_id=user_id,
            username=username,
            full_name=full_name,
            commission_type=commission_type,
            brief=brief,
            created_at=created_at,
        )

    async def get_stats(self) -> dict[str, Any]:
        async with aiosqlite.connect(self.memory_db_path) as mem_db, aiosqlite.connect(self.commissions_db_path) as com_db:
            user_count = (await (await mem_db.execute("SELECT COUNT(*) FROM user_memory")).fetchone())[0]
            message_count = (await (await mem_db.execute("SELECT COUNT(*) FROM conversation_turns")).fetchone())[0]
            commission_count = (await (await com_db.execute("SELECT COUNT(*) FROM commissions")).fetchone())[0]
            recent_cursor = await com_db.execute(
                """
                SELECT confirmation_code, username, commission_type, created_at, substr(brief, 1, 160)
                FROM commissions
                ORDER BY created_at DESC
                LIMIT 5
                """
            )
            recent = await recent_cursor.fetchall()
        return {
            "user_count": user_count,
            "message_count": message_count,
            "commission_count": commission_count,
            "recent_commissions": [
                {
                    "confirmation_code": row[0],
                    "username": row[1],
                    "commission_type": row[2],
                    "created_at": row[3],
                    "brief_preview": row[4],
                }
                for row in recent
            ],
        }
