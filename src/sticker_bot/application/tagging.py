from ..domain.models import PackName, TagResult
from .ports import PackReader, RateLimiter, TagStore


class TaggingService:
    def __init__(self, reader: PackReader, tags: TagStore, limiter: RateLimiter) -> None:
        self._reader = reader
        self._tags = tags
        self._limiter = limiter

    async def tag(
        self, name: PackName, tags: tuple[str, ...], user_id: int
    ) -> tuple[TagResult, frozenset[str]]:
        """Add tags and return every tag the pack then has."""
        if await self._reader.last_checked(name) is None:
            return TagResult.NOT_INDEXED, frozenset()
        if not self._limiter.try_acquire(user_id):
            return TagResult.RATE_LIMITED, frozenset()
        for tag in tags:
            await self._tags.add_tag(name, tag)
        return TagResult.TAGGED, await self._tags.tags_of(name)

    async def untag(self, name: PackName, tags: tuple[str, ...]) -> frozenset[str]:
        """Remove tags and return the ones left."""
        for tag in tags:
            await self._tags.remove_tag(name, tag)
        return await self._tags.tags_of(name)
