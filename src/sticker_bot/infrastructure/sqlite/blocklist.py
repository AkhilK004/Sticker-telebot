from datetime import datetime, timezone

import aiosqlite

from ...domain.models import PackName


class SqliteBlocklist:
    def __init__(self, db: aiosqlite.Connection) -> None:
        self._db = db

    async def is_blocked(self, name: PackName) -> bool:
        async with self._db.execute(
            "SELECT 1 FROM blocked WHERE name = ?", (name.value,)
        ) as cursor:
            return await cursor.fetchone() is not None

    async def block(self, name: PackName) -> None:
        await self._db.execute(
            "INSERT OR IGNORE INTO blocked (name, blocked_at) VALUES (?, ?)",
            (name.value, datetime.now(timezone.utc).isoformat()),
        )

    async def unblock(self, name: PackName) -> bool:
        async with self._db.execute(
            "DELETE FROM blocked WHERE name = ?", (name.value,)
        ) as cursor:
            return cursor.rowcount == 1
