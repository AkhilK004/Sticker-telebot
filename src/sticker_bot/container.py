"""Composition root: the only module that picks concrete classes."""

import asyncio
import logging
from pathlib import Path

import httpx
from telegram.ext import AIORateLimiter, Application, ApplicationBuilder, ContextTypes
from telegram.request import HTTPXRequest

from .application.indexing import IndexingService
from .application.moderation import ModerationService
from .application.search import SearchService
from .application.seeding import import_lines
from .application.tagging import TaggingService
from .config import Settings
from .infrastructure.rate_limit import ExemptingLimiter, SlidingWindowLimiter
from .infrastructure.sqlite.blocklist import SqliteBlocklist
from .infrastructure.sqlite.database import open_database
from .infrastructure.sqlite.pack_repository import SqlitePackRepository
from .infrastructure.telegram_gateway import RetryingGateway, TelegramStickerGateway
from .presentation import router
from .presentation.handlers.moderation import ModerationHandlers
from .presentation.handlers.search import SearchHandlers
from .presentation.handlers.submit import SubmitHandlers
from .presentation.handlers.tags import TagHandlers

log = logging.getLogger(__name__)

NEW_PACKS_PER_HOUR = 20
TAG_REQUESTS_PER_HOUR = 30
CONNECT_RETRIES = 4


def _request(pool_size: int) -> HTTPXRequest:
    # Retries only failed connections, so a message is never sent twice.
    transport = httpx.AsyncHTTPTransport(
        retries=CONNECT_RETRIES, limits=httpx.Limits(max_connections=pool_size)
    )
    return HTTPXRequest(
        connection_pool_size=pool_size, httpx_kwargs={"transport": transport}
    )


async def _log_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    # Do not log the update: it contains user messages and profiles.
    log.error("Request failed", exc_info=context.error)


async def _seed(indexing: IndexingService, path: Path) -> None:
    if not path.exists():
        return
    results = await import_lines(indexing, path.read_text("utf-8-sig").splitlines())
    log.info("Seed import: %s", {r.name: n for r, n in results.items()})


def build_application(settings: Settings) -> Application:
    async def start(app: Application) -> None:
        db = await open_database(settings.db_path)
        packs = SqlitePackRepository(db)
        blocklist = SqliteBlocklist(db)
        limiter = ExemptingLimiter(
            SlidingWindowLimiter(NEW_PACKS_PER_HOUR, 3600),
            frozenset({settings.owner_id}),
        )
        tag_limiter = ExemptingLimiter(
            SlidingWindowLimiter(TAG_REQUESTS_PER_HOUR, 3600),
            frozenset({settings.owner_id}),
        )
        indexing = IndexingService(
            packs,
            packs,
            blocklist,
            RetryingGateway(TelegramStickerGateway(app.bot)),
            limiter,
        )
        router.register(
            app,
            SearchHandlers(SearchService(packs)),
            SubmitHandlers(indexing),
            ModerationHandlers(ModerationService(packs, blocklist), settings.owner_id),
            TagHandlers(TaggingService(packs, packs, tag_limiter), settings.owner_id),
        )
        app.add_error_handler(_log_error)
        app.bot_data["db"] = db
        # In the background, so a long seed list does not delay the bot.
        app.bot_data["seed"] = asyncio.create_task(
            _seed(indexing, Path(settings.seed_path))
        )

    async def stop(app: Application) -> None:
        if seed := app.bot_data.get("seed"):
            seed.cancel()
            await asyncio.gather(seed, return_exceptions=True)
        if db := app.bot_data.get("db"):
            await db.close()

    return (
        ApplicationBuilder()
        .token(settings.bot_token)
        .request(_request(256))
        .get_updates_request(_request(1))
        .rate_limiter(AIORateLimiter())
        .concurrent_updates(True)
        .post_init(start)
        .post_shutdown(stop)
        .build()
    )
