from telegram import Update
from telegram.ext import ContextTypes

from ...application.tagging import TaggingService
from ...domain.errors import InvalidPackName
from ...domain.models import PackName, parse_name, parse_tags
from .. import views


class TagHandlers:
    def __init__(self, tagging: TaggingService, owner_id: int) -> None:
        self._tagging = tagging
        self._owner_id = owner_id

    async def tag(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if parsed := await self._parse(update, context, "tag"):
            name, tags = parsed
            user_id = update.effective_user.id
            result, current = await self._tagging.tag(name, tags, user_id)
            await update.effective_message.reply_text(
                views.tag_report(name, result, current)
            )

    async def untag(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if update.effective_user.id != self._owner_id:
            await update.effective_message.reply_text(views.OWNER_ONLY)
            return
        if parsed := await self._parse(update, context, "untag"):
            name, tags = parsed
            left = await self._tagging.untag(name, tags)
            await update.effective_message.reply_text(views.tag_list(name, left))

    async def _parse(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE, command: str
    ) -> tuple[PackName, tuple[str, ...]] | None:
        try:
            if context.args and (tags := parse_tags(context.args[1:])):
                return parse_name(context.args[0]), tags
        except InvalidPackName:
            pass
        await update.effective_message.reply_text(
            f"Usage: /{command} <pack name or link> <words>"
        )
        return None
