"""In-memory ports. The repository contract tests run against these too."""

from dataclasses import replace
from datetime import datetime, timezone

from sticker_bot.domain.matching import rank
from sticker_bot.domain.models import MAX_TAGS, PackName, StickerPack


def pack(name: str, title: str | None = None, emojis: str = "") -> StickerPack:
    return StickerPack(PackName(name), title or name, frozenset(emojis.split()))


class MemoryStore:
    """Packs and blocklist together."""

    def __init__(self) -> None:
        self.packs: dict[PackName, tuple[StickerPack, datetime, int]] = {}
        self.blocked: set[PackName] = set()
        self.tags: dict[PackName, set[str]] = {}
        self._order = 0

    async def last_checked(self, name):
        entry = self.packs.get(name)
        return entry[1] if entry else None

    async def add(self, new):
        if new.name in self.packs or new.name in self.blocked:
            return False
        self._order += 1
        self.packs[new.name] = (new, datetime.now(timezone.utc), self._order)
        return True

    async def update(self, new):
        if new.name in self.packs:
            order = self.packs[new.name][2]
            self.packs[new.name] = (new, datetime.now(timezone.utc), order)

    async def remove(self, name):
        self.tags.pop(name, None)
        return self.packs.pop(name, None) is not None

    async def latest(self, offset, limit):
        newest = sorted(self.packs.values(), key=lambda entry: -entry[2])
        return [entry[0] for entry in newest][offset : offset + limit]

    async def search(self, terms, offset, limit):
        newest = sorted(self.packs.values(), key=lambda entry: -entry[2])
        found = [
            replace(e[0], tags=frozenset(self.tags.get(e[0].name, ()))) for e in newest
        ]
        return rank(found, terms)[offset : offset + limit]

    async def tags_of(self, name):
        return frozenset(self.tags.get(name, ()))

    async def add_tag(self, name, tag):
        current = self.tags.get(name, set())
        if name not in self.packs or tag in current or len(current) >= MAX_TAGS:
            return False
        self.tags.setdefault(name, set()).add(tag)
        return True

    async def remove_tag(self, name, tag):
        if tag not in self.tags.get(name, set()):
            return False
        self.tags[name].remove(tag)
        return True

    async def is_blocked(self, name):
        return name in self.blocked

    async def block(self, name):
        self.blocked.add(name)

    async def unblock(self, name):
        if name not in self.blocked:
            return False
        self.blocked.remove(name)
        return True


class FakeGateway:
    def __init__(self, *packs: StickerPack) -> None:
        self.packs = {p.name: p for p in packs}
        self.error: Exception | None = None
        self.calls = 0

    async def fetch(self, name):
        self.calls += 1
        if self.error:
            raise self.error
        return self.packs.get(name)
