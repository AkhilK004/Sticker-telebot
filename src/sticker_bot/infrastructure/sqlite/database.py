from pathlib import Path

import aiosqlite

# Append new scripts. Never edit a released one.
MIGRATIONS = (
    """
    CREATE TABLE packs (
        name        TEXT PRIMARY KEY COLLATE NOCASE,
        title       TEXT NOT NULL,
        emojis      TEXT NOT NULL,
        title_text  TEXT NOT NULL,
        search_text TEXT NOT NULL,
        added_at    TEXT NOT NULL,
        checked_at  TEXT NOT NULL
    );
    CREATE TABLE blocked (
        name       TEXT PRIMARY KEY COLLATE NOCASE,
        blocked_at TEXT NOT NULL
    );
    """,
    """
    CREATE TABLE tags (
        pack TEXT NOT NULL COLLATE NOCASE,
        tag  TEXT NOT NULL,
        PRIMARY KEY (pack, tag)
    );
    """,
)


async def open_database(path: str) -> aiosqlite.Connection:
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = await aiosqlite.connect(path, isolation_level=None)  # autocommit
    async with db.execute("PRAGMA user_version") as cursor:
        (version,) = await cursor.fetchone()
    for number, script in enumerate(MIGRATIONS[version:], start=version + 1):
        await db.executescript(f"BEGIN; {script} PRAGMA user_version = {number}; COMMIT;")
    return db
