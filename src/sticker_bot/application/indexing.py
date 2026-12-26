import logging
from collections.abc import Callable
from datetime import datetime, timedelta, timezone

from ..domain.errors import GatewayUnavailable, UnsupportedPack
from ..domain.models import AddResult, PackName
from .ports import Blocklist, PackReader, PackWriter, RateLimiter, StickerGateway

log = logging.getLogger(__name__)

REFRESH_AFTER = timedelta(days=1)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class IndexingService:
    """The only way packs enter the index."""

    def __init__(
        self,
        reader: PackReader,
        writer: PackWriter,
        blocklist: Blocklist,
        gateway: StickerGateway,
        limiter: RateLimiter,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._reader = reader
        self._writer = writer
        self._blocklist = blocklist
        self._gateway = gateway
        self._limiter = limiter
        self._clock = clock

    async def add(
        self, name: PackName, user_id: int | None = None, refresh: bool = True
    ) -> AddResult:
        """Index a pack. A user_id of None is exempt from the rate limit."""
        if await self._blocklist.is_blocked(name):
            return AddResult.BLOCKED
        checked = await self._reader.last_checked(name)
        if checked is not None:
            if not refresh or self._clock() - checked < REFRESH_AFTER:
                return AddResult.ALREADY_KNOWN
            return await self._refresh(name)
        if user_id is not None and not self._limiter.try_acquire(user_id):
            return AddResult.RATE_LIMITED
        try:
            pack = await self._gateway.fetch(name)
        except UnsupportedPack:
            return AddResult.UNSUPPORTED
        except GatewayUnavailable:
            log.warning("Telegram unavailable while adding %s", name.value)
            return AddResult.UNAVAILABLE
        if pack is None:
            return AddResult.NOT_FOUND
        if await self._writer.add(pack):
            return AddResult.ADDED
        # Someone else stored or blocked it while we were fetching.
        if await self._blocklist.is_blocked(name):
            return AddResult.BLOCKED
        return AddResult.ALREADY_KNOWN

    async def _refresh(self, name: PackName) -> AddResult:
        try:
            pack = await self._gateway.fetch(name)
        except (UnsupportedPack, GatewayUnavailable):
            return AddResult.ALREADY_KNOWN
        if pack is None:
            await self._writer.remove(name)
            return AddResult.NOT_FOUND
        await self._writer.update(pack)
        return AddResult.ALREADY_KNOWN
