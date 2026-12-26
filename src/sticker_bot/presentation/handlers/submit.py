from telegram import Message, Update
from telegram.constants import MessageEntityType
from telegram.ext import ContextTypes

from ...application.indexing import IndexingService
from ...domain.errors import InvalidPackName
from ...domain.models import PackName, names_in_links
from .. import views

MAX_LINKS = 10


def linked_names(message: Message) -> list[PackName]:
    """Pack links in the visible text and behind hyperlinked words."""
    hidden = [
        entity.url
        for entity in message.entities
        if entity.type == MessageEntityType.TEXT_LINK
    ]
    return names_in_links(" ".join([message.text or "", *hidden]))


class SubmitHandlers:
    def __init__(self, indexing: IndexingService) -> None:
        self._indexing = indexing

    async def sticker(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        set_name = update.effective_message.sticker.set_name
        try:
            names = [PackName(set_name)] if set_name else []
        except InvalidPackName:
            names = []
        if not names:
            await update.effective_message.reply_text(views.NO_SET)
            return
        await self._add(update, names)

    async def links(self, update: Update, names: list[PackName]) -> None:
        await self._add(update, names[:MAX_LINKS])

    async def _add(self, update: Update, names: list[PackName]) -> None:
        user_id = update.effective_user.id
        results = [(name, await self._indexing.add(name, user_id)) for name in names]
        await update.effective_message.reply_text(views.add_report(results))
