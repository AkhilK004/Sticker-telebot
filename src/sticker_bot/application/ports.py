"""Interfaces the services depend on. Infrastructure implements them."""

from datetime import datetime
from typing import Protocol

from ..domain.models import PackName, StickerPack


class PackReader(Protocol):
    async def last_checked(self, name: PackName) -> datetime | None:
        """When the pack was last confirmed with Telegram. None if not stored."""


class PackWriter(Protocol):
    async def add(self, pack: StickerPack) -> bool:
        """Store a new pack. False if it is already stored or is blocked."""

    async def update(self, pack: StickerPack) -> None:
        """Refresh a stored pack. Does nothing if it is not stored."""

    async def remove(self, name: PackName) -> bool: ...


class TagStore(Protocol):
    async def tags_of(self, name: PackName) -> frozenset[str]: ...

    async def add_tag(self, name: PackName, tag: str) -> bool:
        """False if the pack is not stored, is full, or already has the tag."""

    async def remove_tag(self, name: PackName, tag: str) -> bool: ...


class PackSearcher(Protocol):
    async def latest(self, offset: int, limit: int) -> list[StickerPack]:
        """Every stored pack, newest first."""

    async def search(
        self, terms: tuple[str, ...], offset: int, limit: int
    ) -> list[StickerPack]:
        """Packs matching every normalized term, best first."""


class Blocklist(Protocol):
    async def is_blocked(self, name: PackName) -> bool: ...

    async def block(self, name: PackName) -> None: ...

    async def unblock(self, name: PackName) -> bool: ...


class StickerGateway(Protocol):
    async def fetch(self, name: PackName) -> StickerPack | None:
        """None if there is no such pack.

        Raises UnsupportedPack or GatewayUnavailable.
        """


class RateLimiter(Protocol):
    def try_acquire(self, user_id: int) -> bool: ...
