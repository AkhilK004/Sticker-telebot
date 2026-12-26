"""The same behaviour is required from SQLite and the in-memory fake."""

import pytest

from sticker_bot.domain.models import PackName
from sticker_bot.infrastructure.sqlite.blocklist import SqliteBlocklist
from sticker_bot.infrastructure.sqlite.database import open_database
from sticker_bot.infrastructure.sqlite.pack_repository import SqlitePackRepository

from ..fakes import MemoryStore, pack


@pytest.fixture(params=["memory", "sqlite"])
async def stores(request, tmp_path):
    if request.param == "memory":
        store = MemoryStore()
        yield store, store
        return
    db = await open_database(str(tmp_path / "test.db"))
    yield SqlitePackRepository(db), SqliteBlocklist(db)
    await db.close()


async def names(packs, *terms):
    return [p.name.value for p in await packs.search(terms, 0, 10)]


async def test_add_update_remove(stores):
    packs, _ = stores
    assert await packs.add(pack("CuteCats"))
    assert not await packs.add(pack("cutecats"))
    assert await packs.last_checked(PackName("CUTECATS"))
    await packs.update(pack("CuteCats", "Renamed"))
    assert await names(packs, "renamed") == ["CuteCats"]
    assert await packs.remove(PackName("cutecats"))
    assert await packs.last_checked(PackName("CuteCats")) is None


async def test_search_matching_and_ranking(stores):
    packs, _ = stores
    await packs.add(pack("CuteCats", "Котики", "😂 ❤️"))
    await packs.add(pack("Dogs", "Dogs", "😂"))
    assert await names(packs, "cat") == ["CuteCats"]
    assert await names(packs, "котик") == ["CuteCats"]
    assert await names(packs, "❤") == ["CuteCats"]
    assert await names(packs, "😂") == ["Dogs", "CuteCats"]
    assert await names(packs, "cat", "😂") == ["CuteCats", "Dogs"]
    assert await names(packs, "_") == []
    assert await names(packs, "%") == []


async def test_title_match_ranks_above_emoji_match(stores):
    packs, _ = stores
    await packs.add(pack("Old", "fire 🔥"))
    await packs.add(pack("New", "other", "🔥"))
    assert await names(packs, "🔥") == ["Old", "New"]


async def test_blocked_pack_cannot_be_added(stores):
    packs, blocklist = stores
    await blocklist.block(PackName("CuteCats"))
    assert await blocklist.is_blocked(PackName("cutecats"))
    assert not await packs.add(pack("cutecats"))
    assert await blocklist.unblock(PackName("CUTECATS"))
    assert await packs.add(pack("cutecats"))


async def test_flexible_search(stores):
    packs, _ = stores
    await packs.add(pack("CuteCats"))
    await packs.add(pack("AngryBirds"))
    await packs.add(pack("Memes", "Memes", "😂"))
    assert await names(packs, "catt") == ["CuteCats"]
    assert await names(packs, "cuet") == ["CuteCats"]  # swapped letters
    assert await names(packs, "laugh") == ["Memes"]
    assert await names(packs, "angry", "cats") == ["AngryBirds", "CuteCats"]
    assert await names(packs, "dog") == []  # short words get no typo matching


async def test_tags(stores):
    packs, _ = stores
    name = PackName("CuteCats")
    assert not await packs.add_tag(name, "office")  # pack not stored
    await packs.add(pack("CuteCats"))
    assert await packs.add_tag(name, "office")
    assert not await packs.add_tag(PackName("cutecats"), "office")
    assert await names(packs, "office") == ["CuteCats"]
    assert await names(packs, "work") == ["CuteCats"]  # synonym of a tag
    for number in range(12):
        await packs.add_tag(name, f"tag{number}")
    assert len(await packs.tags_of(name)) == 10
    assert await packs.remove_tag(name, "office")
    await packs.remove(name)
    await packs.add(pack("CuteCats"))
    assert await packs.tags_of(name) == frozenset()


async def test_synonyms(stores):
    packs, _ = stores
    await packs.add(pack("CuteCats"))
    await packs.add(pack("Puppets"))
    await packs.add(pack("Faces", "Faces", "🐶"))
    assert await names(packs, "kitten") == ["CuteCats"]
    assert await names(packs, "puppy") == ["Faces"]  # not "Puppets" by synonym


async def test_latest_lists_everything_newest_first(stores):
    packs, _ = stores
    for name in ("First", "Second", "Third"):
        await packs.add(pack(name))
    assert [p.name.value for p in await packs.latest(0, 2)] == ["Third", "Second"]
    assert [p.name.value for p in await packs.latest(2, 2)] == ["First"]
