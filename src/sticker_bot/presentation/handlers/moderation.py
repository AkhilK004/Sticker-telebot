from telegram import Update
from telegram.ext import ContextTypes

from ...application.moderation import ModerationService
from ...domain.errors import InvalidPackName
from ...domain.models import PackName, parse_name
from .. import views


class ModerationHandlers:
    def __init__(self, moderation: ModerationService, owner_id: int) -> None:
        self._moderation = moderation
        self._owner_id = owner_id

    async def remove(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if name := await self._target(update, context, "remove"):
            removed = await self._moderation.remove(name)
            await self._reply(update, name, "removed" if removed else "not in the index")

    async def block(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if name := await self._target(update, context, "block"):
            await self._moderation.block(name)
            await self._reply(update, name, "blocked")

    async def unblock(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if name := await self._target(update, context, "unblock"):
            lifted = await self._moderation.unblock(name)
            await self._reply(update, name, "unblocked" if lifted else "was not blocked")

    async def _target(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE, command: str
    ) -> PackName | None:
        """The pack to act on, or None after telling the user why not."""
        message = update.effective_message
        if update.effective_user.id != self._owner_id:
            await message.reply_text(views.OWNER_ONLY)
            return None
        try:
            if len(context.args) == 1:
                return parse_name(context.args[0])
        except InvalidPackName:
            pass
        await message.reply_text(f"Usage: /{command} <pack name or link>")
        return None

    async def _reply(self, update: Update, name: PackName, outcome: str) -> None:
        await update.effective_message.reply_text(f"{name.value}: {outcome}")
