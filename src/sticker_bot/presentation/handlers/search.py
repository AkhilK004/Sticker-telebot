from telegram import LinkPreviewOptions, Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from ...application.search import SearchService
from .. import views

REMEMBERED_SEARCHES = 20
_NO_PREVIEW = LinkPreviewOptions(is_disabled=True)


class SearchHandlers:
    def __init__(self, search: SearchService) -> None:
        self._search = search

    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        await update.effective_message.reply_text(views.HELP)

    async def query(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.effective_message
        text, keyboard = views.results_page(await self._search.search(message.text))
        sent = await message.reply_text(
            text,
            parse_mode=ParseMode.HTML,
            reply_markup=keyboard,
            link_preview_options=_NO_PREVIEW,
        )
        if keyboard:
            # Held in memory only: queries are never written to disk.
            queries = context.user_data.setdefault("queries", {})
            queries[sent.message_id] = message.text
            while len(queries) > REMEMBERED_SEARCHES:
                del queries[next(iter(queries))]

    async def next_page(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        button = update.callback_query
        query = context.user_data.get("queries", {}).get(button.message.message_id)
        if query is None:
            await button.answer(views.EXPIRED, show_alert=True)
            return
        await button.answer()
        number = int(button.data.split(":")[1])
        text, keyboard = views.results_page(await self._search.search(query, number))
        await button.edit_message_text(
            text,
            parse_mode=ParseMode.HTML,
            reply_markup=keyboard,
            link_preview_options=_NO_PREVIEW,
        )

    async def browse(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        text, keyboard = views.results_page(
            await self._search.browse(), "all", views.EMPTY_INDEX
        )
        await update.effective_message.reply_text(
            text,
            parse_mode=ParseMode.HTML,
            reply_markup=keyboard,
            link_preview_options=_NO_PREVIEW,
        )

    async def next_browse(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        # The page number is in the button, so this still works after a restart.
        button = update.callback_query
        await button.answer()
        number = int(button.data.split(":")[1])
        text, keyboard = views.results_page(
            await self._search.browse(number), "all", views.EMPTY_INDEX
        )
        await button.edit_message_text(
            text,
            parse_mode=ParseMode.HTML,
            reply_markup=keyboard,
            link_preview_options=_NO_PREVIEW,
        )
