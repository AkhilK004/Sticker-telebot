from ..domain.models import PackName
from .ports import Blocklist, PackWriter


class ModerationService:
    def __init__(self, writer: PackWriter, blocklist: Blocklist) -> None:
        self._writer = writer
        self._blocklist = blocklist

    async def remove(self, name: PackName) -> bool:
        return await self._writer.remove(name)

    async def block(self, name: PackName) -> None:
        # Block first, so the pack cannot be re-added in between.
        await self._blocklist.block(name)
        await self._writer.remove(name)

    async def unblock(self, name: PackName) -> bool:
        return await self._blocklist.unblock(name)
