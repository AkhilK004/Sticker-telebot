from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from telegram.error import BadRequest, RetryAfter, TimedOut

from sticker_bot.domain.errors import GatewayUnavailable, UnsupportedPack
from sticker_bot.domain.models import PackName, Page
from sticker_bot.infrastructure.telegram_gateway import (
    RetryingGateway,
    TelegramStickerGateway,
)
from sticker_bot.presentation import views
from sticker_bot.presentation.handlers.moderation import ModerationHandlers

from ..fakes import FakeGateway, pack

NAME = PackName("CuteCats")


def gateway(**get_sticker_set):
    return TelegramStickerGateway(
        SimpleNamespace(get_sticker_set=AsyncMock(**get_sticker_set))
    )


async def test_gateway_maps_a_sticker_set():
    found = SimpleNamespace(
        name="CuteCats",
        title="Cats",
        sticker_type="regular",
        stickers=[SimpleNamespace(emoji="😂"), SimpleNamespace(emoji=None)],
    )
    result = await gateway(return_value=found).fetch(NAME)
    assert result == pack("CuteCats", "Cats", "😂")
    found.sticker_type = "custom_emoji"
    with pytest.raises(UnsupportedPack):
        await gateway(return_value=found).fetch(NAME)


async def test_gateway_only_reports_gone_for_invalid_set():
    error = BadRequest("Stickerset_invalid")
    assert await gateway(side_effect=error).fetch(NAME) is None
    for other in (BadRequest("Something else"), TimedOut()):
        with pytest.raises(GatewayUnavailable):
            await gateway(side_effect=other).fetch(NAME)


async def test_retry_waits_as_told_then_gives_up():
    waits = []

    async def sleep(seconds):
        waits.append(seconds)

    retrying = RetryingGateway(gateway(side_effect=RetryAfter(2)), sleep=sleep)
    with pytest.raises(GatewayUnavailable):
        await retrying.fetch(NAME)
    assert waits == [2, 2]
    assert await RetryingGateway(FakeGateway(), sleep=sleep).fetch(NAME) is None


@pytest.mark.parametrize("command", ["remove", "block", "unblock"])
async def test_non_owner_cannot_moderate(command):
    service = AsyncMock()
    update = SimpleNamespace(
        effective_user=SimpleNamespace(id=2),
        effective_message=SimpleNamespace(reply_text=AsyncMock()),
    )
    handlers = ModerationHandlers(service, owner_id=1)
    await getattr(handlers, command)(update, SimpleNamespace(args=["CuteCats"]))
    assert not service.method_calls
    update.effective_message.reply_text.assert_awaited_once_with(views.OWNER_ONLY)


def test_results_view_escapes_titles_and_offers_next():
    text, keyboard = views.results_page(Page((pack("a", "<b>"),), 0, True))
    assert "&lt;b&gt;" in text
    assert keyboard.inline_keyboard[0][0].callback_data == "page:1"
