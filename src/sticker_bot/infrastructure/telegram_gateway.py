import asyncio
from collections.abc import Awaitable, Callable
from datetime import timedelta

from telegram import Bot
from telegram.constants import StickerType
from telegram.error import BadRequest, NetworkError, RetryAfter

from ..application.ports import StickerGateway
from ..domain.errors import GatewayUnavailable, UnsupportedPack
from ..domain.models import PackName, StickerPack


class TelegramStickerGateway:
    def __init__(self, bot: Bot) -> None:
        self._bot = bot

    async def fetch(self, name: PackName) -> StickerPack | None:
        try:
            found = await self._bot.get_sticker_set(name.value)
        except RetryAfter as error:
            wait = error.retry_after
            if isinstance(wait, timedelta):
                wait = wait.total_seconds()
            raise GatewayUnavailable(str(error), retry_after=wait) from error
        except BadRequest as error:
            # BadRequest is a NetworkError subclass, so it must be caught first.
            # Only this message proves the pack is gone.
            if "stickerset_invalid" in str(error).lower().replace(" ", "_"):
                return None
            raise GatewayUnavailable(str(error)) from error
        except NetworkError as error:
            raise GatewayUnavailable(str(error)) from error
        if found.sticker_type == StickerType.CUSTOM_EMOJI:
            raise UnsupportedPack(name.value)
        return StickerPack(
            name=PackName(found.name),
            title=found.title,
            emojis=frozenset(s.emoji for s in found.stickers if s.emoji),
        )


class RetryingGateway:
    """Decorator: waits and retries when Telegram asks us to slow down."""

    def __init__(
        self,
        inner: StickerGateway,
        attempts: int = 3,
        max_wait: float = 60,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._inner = inner
        self._attempts = attempts
        self._max_wait = max_wait
        self._sleep = sleep

    async def fetch(self, name: PackName) -> StickerPack | None:
        for attempt in range(1, self._attempts + 1):
            try:
                return await self._inner.fetch(name)
            except GatewayUnavailable as error:
                wait = error.retry_after
                if wait is None or wait > self._max_wait or attempt == self._attempts:
                    raise
                await self._sleep(wait)
        raise AssertionError("attempts must be at least 1")
