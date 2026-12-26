import asyncio
from datetime import datetime, timezone

import aiosqlite

from ...domain.matching import rank
from ...domain.models import MAX_TAGS, PackName, StickerPack, normalize


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _columns(pack: StickerPack) -> tuple[str, str, str, str]:
    emojis = " ".join(sorted(pack.emojis))
    title_text = normalize(f"{pack.title} {pack.name.value}")
    return pack.title, emojis, title_text, f"{title_text} {normalize(emojis)}"


class SqlitePackRepository:
    """Implements PackReader, PackWriter, PackSearcher and TagStore."""

    def __init__(self, db: aiosqlite.Connection) -> None:
        self._db = db

    async def last_checked(self, name: PackName) -> datetime | None:
        async with self._db.execute(
            "SELECT checked_at FROM packs WHERE name = ?", (name.value,)
        ) as cursor:
            row = await cursor.fetchone()
        return datetime.fromisoformat(row[0]) if row else None

    async def add(self, pack: StickerPack) -> bool:
        now = _now()
        async with self._db.execute(
            "INSERT OR IGNORE INTO packs "
            "(name, title, emojis, title_text, search_text, added_at, checked_at) "
            "SELECT ?, ?, ?, ?, ?, ?, ? "
            "WHERE NOT EXISTS (SELECT 1 FROM blocked WHERE name = ?)",
            (pack.name.value, *_columns(pack), now, now, pack.name.value),
        ) as cursor:
            return cursor.rowcount == 1

    async def update(self, pack: StickerPack) -> None:
        await self._db.execute(
            "UPDATE packs SET title = ?, emojis = ?, title_text = ?, "
            "search_text = ?, checked_at = ? WHERE name = ?",
            (*_columns(pack), _now(), pack.name.value),
        )

    async def remove(self, name: PackName) -> bool:
        await self._db.execute("DELETE FROM tags WHERE pack = ?", (name.value,))
        async with self._db.execute(
            "DELETE FROM packs WHERE name = ?", (name.value,)
        ) as cursor:
            return cursor.rowcount == 1

    async def search(
        self, terms: tuple[str, ...], offset: int, limit: int
    ) -> list[StickerPack]:
        # Typo matching needs every pack in Python. Fine up to about 10,000 packs.
        async with self._db.execute(
            "SELECT name, title, emojis, "
            "(SELECT group_concat(tag, ' ') FROM tags WHERE pack = packs.name) "
            "FROM packs ORDER BY added_at DESC, name"
        ) as cursor:
            rows = await cursor.fetchall()

        def ranked() -> list[StickerPack]:
            packs = (
                StickerPack(
                    PackName(name),
                    title,
                    frozenset(emojis.split()),
                    frozenset((tags or "").split()),
                )
                for name, title, emojis, tags in rows
            )
            return rank(packs, terms)[offset : offset + limit]

        return await asyncio.to_thread(ranked)

    async def tags_of(self, name: PackName) -> frozenset[str]:
        async with self._db.execute(
            "SELECT tag FROM tags WHERE pack = ?", (name.value,)
        ) as cursor:
            return frozenset(row[0] for row in await cursor.fetchall())

    async def add_tag(self, name: PackName, tag: str) -> bool:
        # One statement, so concurrent requests cannot pass the limit.
        async with self._db.execute(
            "INSERT OR IGNORE INTO tags (pack, tag) SELECT ?, ? "
            "WHERE EXISTS (SELECT 1 FROM packs WHERE name = ?) "
            "AND (SELECT COUNT(*) FROM tags WHERE pack = ?) < ?",
            (name.value, tag, name.value, name.value, MAX_TAGS),
        ) as cursor:
            return cursor.rowcount == 1

    async def remove_tag(self, name: PackName, tag: str) -> bool:
        async with self._db.execute(
            "DELETE FROM tags WHERE pack = ? AND tag = ?", (name.value, tag)
        ) as cursor:
            return cursor.rowcount == 1

    async def latest(self, offset: int, limit: int) -> list[StickerPack]:
        async with self._db.execute(
            "SELECT name, title FROM packs ORDER BY added_at DESC, name "
            "LIMIT ? OFFSET ?",
            (limit, offset),
        ) as cursor:
            rows = await cursor.fetchall()
        return [
            StickerPack(PackName(name), title, frozenset()) for name, title in rows
        ]
