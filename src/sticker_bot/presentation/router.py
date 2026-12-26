"""Maps Telegram updates to handlers. Private chats only."""

from telegram import Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from .handlers.moderation import ModerationHandlers
from .handlers.search import SearchHandlers
from .handlers.submit import SubmitHandlers, linked_names
from .handlers.tags import TagHandlers

_NEW_PRIVATE = filters.ChatType.PRIVATE & filters.UpdateType.MESSAGE


def register(
    app: Application,
    search: SearchHandlers,
    submit: SubmitHandlers,
    moderation: ModerationHandlers,
    tags: TagHandlers,
) -> None:
    async def text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if names := linked_names(update.effective_message):
            await submit.links(update, names)
        else:
            await search.query(update, context)

    commands = {
        "start": search.start,
        "help": search.start,
        "all": search.browse,
        "remove": moderation.remove,
        "block": moderation.block,
        "unblock": moderation.unblock,
        "tag": tags.tag,
        "untag": tags.untag,
    }
    for command, callback in commands.items():
        app.add_handler(CommandHandler(command, callback, filters=_NEW_PRIVATE))
    app.add_handler(MessageHandler(_NEW_PRIVATE & filters.Sticker.ALL, submit.sticker))
    app.add_handler(MessageHandler(_NEW_PRIVATE & filters.TEXT & ~filters.COMMAND, text))
    app.add_handler(CallbackQueryHandler(search.next_browse, pattern=r"^all:\d+$"))
    app.add_handler(CallbackQueryHandler(search.next_page, pattern=r"^page:\d+$"))
