from datetime import datetime, timedelta, timezone

from sticker_bot.application.indexing import IndexingService
from sticker_bot.application.moderation import ModerationService
from sticker_bot.application.search import SearchService
from sticker_bot.application.seeding import import_lines
from sticker_bot.application.tagging import TaggingService
from sticker_bot.domain.errors import GatewayUnavailable, UnsupportedPack
from sticker_bot.domain.models import (
    AddResult,
    PackName,
    TagResult,
    names_in_links,
    parse_tags,
)
from sticker_bot.infrastructure.rate_limit import ExemptingLimiter, SlidingWindowLimiter

from ..fakes import FakeGateway, MemoryStore, pack

CATS = PackName("CuteCats")


def build(*packs, limit=20, exempt=(), clock=None):
    store, gateway = MemoryStore(), FakeGateway(*packs)
    limiter = ExemptingLimiter(SlidingWindowLimiter(limit, 3600), frozenset(exempt))
    extra = {"clock": clock} if clock else {}
    return store, gateway, IndexingService(store, store, store, gateway, limiter, **extra)


def later():
    return datetime.now(timezone.utc) + timedelta(days=2)


async def test_add_once_ignoring_case():
    store, gateway, indexing = build(pack("CuteCats"))
    assert await indexing.add(CATS) is AddResult.ADDED
    assert await indexing.add(PackName("cutecats")) is AddResult.ALREADY_KNOWN
    assert len(store.packs) == 1 and gateway.calls == 1


async def test_missing_unsupported_and_unavailable():
    _, gateway, indexing = build()
    assert await indexing.add(CATS) is AddResult.NOT_FOUND
    gateway.error = UnsupportedPack()
    assert await indexing.add(CATS) is AddResult.UNSUPPORTED
    gateway.error = GatewayUnavailable()
    assert await indexing.add(CATS) is AddResult.UNAVAILABLE


async def test_block_then_unblock():
    store, _, indexing = build(pack("CuteCats"))
    moderation = ModerationService(store, store)
    await indexing.add(CATS)
    await moderation.block(CATS)
    assert not store.packs
    assert await indexing.add(CATS) is AddResult.BLOCKED
    assert await moderation.unblock(CATS)
    assert await indexing.add(CATS) is AddResult.ADDED
    assert await moderation.remove(CATS)
    assert await indexing.add(CATS) is AddResult.ADDED


async def test_rate_limit_counts_new_lookups_only():
    _, _, indexing = build(pack("a"), pack("b"), pack("c"), limit=1, exempt={9})
    assert await indexing.add(PackName("a"), user_id=1) is AddResult.ADDED
    assert await indexing.add(PackName("a"), user_id=1) is AddResult.ALREADY_KNOWN
    assert await indexing.add(PackName("b"), user_id=1) is AddResult.RATE_LIMITED
    assert await indexing.add(PackName("b"), user_id=9) is AddResult.ADDED
    assert await indexing.add(PackName("c")) is AddResult.ADDED


async def test_stale_pack_is_refreshed():
    store, gateway, indexing = build(pack("CuteCats", "Old"), clock=later)
    await indexing.add(CATS)
    gateway.packs[CATS] = pack("CuteCats", "New")
    assert await indexing.add(CATS) is AddResult.ALREADY_KNOWN
    assert store.packs[CATS][0].title == "New"


async def test_refresh_deletes_only_when_pack_is_gone():
    store, gateway, indexing = build(pack("CuteCats"), clock=later)
    await indexing.add(CATS)
    gateway.error = GatewayUnavailable()
    assert await indexing.add(CATS) is AddResult.ALREADY_KNOWN
    assert CATS in store.packs
    gateway.error = None
    gateway.packs.clear()
    assert await indexing.add(CATS) is AddResult.NOT_FOUND
    assert not store.packs


async def test_search_pages():
    store = MemoryStore()
    for number in range(6):
        await store.add(pack(f"cat{number}"))
    search = SearchService(store)
    first, second = await search.search("CAT"), await search.search("cat", 1)
    assert (len(first.items), first.has_next) == (5, True)
    assert (len(second.items), second.has_next) == (1, False)
    assert not (await search.search("   ")).items


def test_link_parsing():
    text = "see https://t.me/addstickers/CuteCats and t.me/addstickers/cutecats"
    assert names_in_links(text) == [CATS]
    assert names_in_links("https://example.com/addstickers/x") == []


async def test_seed_import_skips_bad_lines_and_is_repeatable():
    store, gateway, indexing = build(pack("CuteCats"), limit=0, clock=later)
    lines = ["# comment", "", "nonsense", "https://t.me/addstickers/CuteCats"]
    assert await import_lines(indexing, lines) == {AddResult.ADDED: 1}
    assert await import_lines(indexing, lines) == {AddResult.ALREADY_KNOWN: 1}
    assert len(store.packs) == 1 and gateway.calls == 1


async def test_tagging_needs_an_indexed_pack_and_is_limited():
    store = MemoryStore()
    limiter = ExemptingLimiter(SlidingWindowLimiter(1, 3600), frozenset())
    tagging = TaggingService(store, store, limiter)
    assert (await tagging.tag(CATS, ("fun",), 1))[0] is TagResult.NOT_INDEXED
    await store.add(pack("CuteCats"))
    assert await tagging.tag(CATS, ("fun",), 1) == (TagResult.TAGGED, {"fun"})
    assert (await tagging.tag(CATS, ("more",), 1))[0] is TagResult.RATE_LIMITED
    assert await tagging.untag(CATS, ("fun",)) == frozenset()


def test_tag_parsing():
    assert parse_tags(["#Office,", "fun", "FUN", "x", "a<b", "बिल्ली"]) == (
        "office",
        "fun",
        "बिल्ली",
    )
