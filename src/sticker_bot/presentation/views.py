"""All user-facing text and keyboards."""

from html import escape

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from ..domain.models import AddResult, Page, PackName, TagResult

HELP = (
    "Send a word or an emoji to search sticker packs.\n"
    "Send me a sticker or a t.me/addstickers link to add its pack to the index.\n"
    "See every pack: /all\n"
    "Label a pack to make it easier to find: /tag <pack name or link> <words>"
)
NO_RESULTS = (
    "No packs found.\n"
    "Send me a sticker or a t.me/addstickers link to add a pack."
)
EXPIRED = "Search expired, send it again."
EMPTY_INDEX = "No packs yet. Send me a sticker to add one."
NO_SET = "That sticker does not belong to a pack."
OWNER_ONLY = "Only the owner can do that."

_ADD = {
    AddResult.ADDED: "added",
    AddResult.ALREADY_KNOWN: "already known",
    AddResult.BLOCKED: "blocked",
    AddResult.NOT_FOUND: "not found",
    AddResult.UNSUPPORTED: "unsupported (custom emoji pack)",
    AddResult.RATE_LIMITED: "not added: hourly limit reached",
    AddResult.UNAVAILABLE: "not added: Telegram did not answer, try later",
}


def add_report(results: list[tuple[PackName, AddResult]]) -> str:
    return "\n".join(f"{name.value}: {_ADD[result]}" for name, result in results)


def tag_list(name: PackName, tags: frozenset[str]) -> str:
    return f"{name.value} tags: {', '.join(sorted(tags)) or 'none'}"


def tag_report(name: PackName, result: TagResult, tags: frozenset[str]) -> str:
    if result is TagResult.NOT_INDEXED:
        return f"{name.value} is not in the index. Send me its link first."
    if result is TagResult.RATE_LIMITED:
        return "Hourly tagging limit reached, try later."
    return tag_list(name, tags)


def results_page(
    page: Page, button_data: str = "page", empty: str = NO_RESULTS
) -> tuple[str, InlineKeyboardMarkup | None]:
    """HTML text and an optional next button."""
    if not page.items:
        return empty, None
    text = "\n".join(
        f'• <a href="{pack.name.link}">{escape(pack.title)}</a>' for pack in page.items
    )
    if not page.has_next:
        return text, None
    button = InlineKeyboardButton("Next ▶", callback_data=f"{button_data}:{page.number + 1}")
    return text, InlineKeyboardMarkup([[button]])
