# PRD: Telegram Sticker Pack Search Bot

Status: approved. Source: `Plan.md` and the decisions agreed on 2026-12-26.

## 1. Problem

Telegram offers bots no way to search all sticker packs. This bot keeps its own shared index of packs and lets anyone search it.

## 2. Users

| Role | Can do |
|---|---|
| User (anyone) | Search, browse results, add packs to the index |
| Owner (one Telegram user ID) | Everything a user can, plus remove, block and unblock packs |

## 3. Scope

**In the MVP:** text and emoji search, synonyms, pack tags, paginated results, adding packs by sticker or link, seed file import, owner moderation.

**Not in the MVP:** inline mode, search across all of Telegram, approval queue, favourites, web dashboard, custom emoji packs.

## 4. Functional requirements

| ID | Requirement | Accepted when |
|---|---|---|
| F1 | Search by pack title, pack name or sticker emoji | `cat` and `😂` both return matching packs |
| F2 | A pack matching any query word is shown, packs matching more words first; matching ignores case and matches parts of words | `cat` finds `CuteCats` |
| F3 | Show 5 packs per page with title, add link and a next button | A query with 6 matches gives 2 pages |
| F3a | Tolerate one typo in words of 4 or more letters, two in words of 8 or more | `catt` finds `CuteCats` |
| F3b | Common words match their emojis | `laugh` finds packs with `😂` |
| F3c | Synonyms find each other | `kitten` finds `CuteCats` |
| F3d | Anyone can `/tag <pack> <words>` an indexed pack: 2 to 30 letters or digits per tag, 10 tags per pack, 30 requests per user per hour (owner exempt) | Tagged words find the pack |
| F3e | Only the owner can `/untag`; removing a pack deletes its tags | Others change nothing |
| F3f | `/all` lists every pack, newest first, 5 per page | The next button works after a restart |
| F4 | Say clearly when nothing matches | The reply explains how to add packs |
| F5 | Add the pack of any sticker sent to the bot | The pack is searchable immediately |
| F6 | Add packs from `t.me/addstickers/<name>` links, at most 10 per message | Each link gets added, known, blocked or not found |
| F7 | Never store a pack twice; names ignore case | Sending a pack twice leaves one record |
| F8 | Import `data/seed.txt` at startup, one link per line | Restarting does not duplicate packs; bad lines are logged and skipped |
| F9 | Owner `/remove <name or link>` deletes a pack | It leaves search results and can be added again |
| F10 | Owner `/block <name or link>` deletes and blocks a pack | Later submissions and imports are refused |
| F11 | Non-owners cannot moderate | `/remove`, `/block` and `/unblock` from others change nothing |
| F12 | Rank by words matched, then title, name or tag over synonym over emoji over typo, then newest | Paging is stable |
| F13 | The bot works only in private chats | Group messages are ignored |
| F14 | Owner `/unblock <name or link>` lifts a block | The pack can be added again |
| F15 | Resubmitting a known pack refreshes it, at most once a day | Title and emojis update; a pack Telegram no longer has is deleted; a temporary error changes nothing |
| F16 | An old next button after a restart says the search expired | No query is stored on disk |

## 5. Non-functional requirements

| ID | Requirement |
|---|---|
| N1 | Search answers in under 1 second with 10,000 packs |
| N2 | The bot token comes from the environment and never appears in logs or the repository |
| N3 | No message text or user profile is stored |
| N4 | Each user can trigger at most 20 new pack lookups per hour. The owner, the seed import and refreshes are exempt |
| N5 | Telegram rate limits are respected by waiting and retrying |
| N6 | A failure in one request does not stop the bot |
| N7 | The domain and application layers are testable without Telegram or a database |

## 6. Architecture

Layered, with ports and adapters. Dependencies point inward.

```
presentation (Telegram handlers) ──► application (services, ports) ──► domain (models)
                                              ▲
infrastructure (SQLite, Telegram API) ────────┘  implements the ports
```

`container.py` is the only place that knows which concrete classes are used.

## 7. Repository structure

```
ChibiChained/
├── docs/PRD.md
├── data/seed.txt
├── src/sticker_bot/
│   ├── __main__.py          entry point
│   ├── config.py            settings from the environment
│   ├── container.py         builds and wires all objects
│   ├── domain/
│   │   ├── models.py        StickerPack, PackName, Page, AddResult
│   │   ├── matching.py      search ranking
│   │   ├── emoji_words.py   word to emoji table
│   │   ├── synonyms.py      synonym groups
│   │   └── errors.py
│   ├── application/
│   │   ├── ports.py         interfaces
│   │   ├── indexing.py      IndexingService
│   │   ├── search.py        SearchService
│   │   ├── moderation.py    ModerationService
│   │   ├── tagging.py       TaggingService
│   │   └── seeding.py       seed file import
│   ├── infrastructure/
│   │   ├── sqlite/          database, pack repository, blocklist, migrations
│   │   ├── telegram_gateway.py
│   │   └── rate_limit.py
│   └── presentation/
│       ├── handlers/        search.py, submit.py, moderation.py, tags.py
│       ├── router.py        maps updates to handlers
│       └── views.py         message text and keyboards
├── tests/{unit,integration}/
├── .env.example
├── .gitignore
├── pyproject.toml
└── README.md
```

## 8. Low-level design

### Domain

```python
@dataclass(frozen=True)
class PackName:        # validated, compared without case
    value: str

@dataclass(frozen=True)
class StickerPack:
    name: PackName
    title: str
    emojis: frozenset[str]

class AddResult(Enum): ADDED, ALREADY_KNOWN, BLOCKED, NOT_FOUND, UNSUPPORTED, RATE_LIMITED, UNAVAILABLE

@dataclass(frozen=True)
class Page:
    items: tuple[StickerPack, ...]
    number: int
    has_next: bool
```

### Ports

All ports are async, so a network database can replace SQLite without changing callers.

```python
class PackReader(Protocol):
    async def last_checked(self, name: PackName) -> datetime | None: ...   # None: not stored

class PackWriter(Protocol):
    async def add(self, pack: StickerPack) -> bool: ...        # False: stored or blocked
    async def update(self, pack: StickerPack) -> None: ...
    async def remove(self, name: PackName) -> bool: ...

class PackSearcher(Protocol):
    async def search(self, terms: tuple[str, ...], offset: int, limit: int) -> list[StickerPack]: ...

class Blocklist(Protocol):
    async def is_blocked(self, name: PackName) -> bool: ...
    async def block(self, name: PackName) -> None: ...
    async def unblock(self, name: PackName) -> bool: ...

class StickerGateway(Protocol):
    # None: no such pack. Raises UnsupportedPack or GatewayUnavailable.
    async def fetch(self, name: PackName) -> StickerPack | None: ...

class RateLimiter(Protocol):
    def try_acquire(self, user_id: int) -> bool: ...
```

### Services

| Service | Method | Depends on |
|---|---|---|
| `IndexingService` | `add(name, user_id, refresh) -> AddResult` | `PackReader`, `PackWriter`, `Blocklist`, `StickerGateway`, `RateLimiter` |
| `SearchService` | `search(query, page) -> Page` | `PackSearcher` |
| `TaggingService` | `tag(name, tags, user_id)`, `untag(name, tags)` | `PackReader`, `TagStore`, `RateLimiter` |
| `ModerationService` | `remove(name)`, `block(name)`, `unblock(name)` | `PackWriter`, `Blocklist` |

Stickers, links and the seed file all go through `IndexingService.add`, so the rules live in one place.

### Flow: adding a pack

1. A handler extracts the pack name.
2. `IndexingService` returns early if the pack is blocked, recently checked, or the user is over the limit.
3. `StickerGateway` fetches the pack.
4. The repository saves it.
5. The view turns the `AddResult` into a reply.

### Database

```sql
packs(name TEXT PRIMARY KEY COLLATE NOCASE, title TEXT, emojis TEXT, title_text TEXT, search_text TEXT, added_at TEXT, checked_at TEXT)
blocked(name TEXT PRIMARY KEY COLLATE NOCASE, blocked_at TEXT)
tags(pack TEXT COLLATE NOCASE, tag TEXT, PRIMARY KEY (pack, tag))
```

Search loads all packs and ranks them in Python with `domain/matching.py`, using `rapidfuzz` for typos. This meets N1 at 10,000 packs. The `title_text` and `search_text` columns are not read at present.

## 9. SOLID

| Principle | How it applies |
|---|---|
| Single responsibility | Handlers translate Telegram events, services hold rules, repositories hold SQL, views hold text |
| Open/closed | A new way to add packs or a new database is a new class, not an edit to services |
| Liskov substitution | In-memory fakes and SQLite pass the same repository tests |
| Interface segregation | Reader, writer, searcher and blocklist are separate ports |
| Dependency inversion | Services depend on ports; `container.py` injects the adapters |

## 10. Design patterns

| Pattern | Where | Why |
|---|---|---|
| Repository | SQLite pack storage | Keeps SQL out of the rules |
| Adapter | `StickerGateway` | Keeps Telegram types out of the application |
| Decorator | Retry around the gateway | Adds rate limit handling without changing it |
| Dependency injection | `container.py` | Swappable parts and simple tests |

No other patterns are planned. Add one only when a second real case needs it.

## 11. Scaling path

| Trigger | Change | Touches |
|---|---|---|
| Search gets slow | PostgreSQL with `pg_trgm` | infrastructure, container |
| Bot needs to run 24/7 | Docker on a VPS | deployment only |
| Polling falls behind | Webhooks | entry point |
| Several bot instances | PostgreSQL, shared Redis for rate limits and result paging | infrastructure, container |
| Large imports | Background worker and queue calling `IndexingService` | new entry point |

## 12. Testing

- Unit: services with in-memory fakes, covering F1 to F16.
- Integration: SQLite repositories against a temporary database.
- Manual: one pass against a real test bot.

## 13. Milestones

1. Domain, ports, services and unit tests.
2. SQLite adapters and integration tests.
3. Telegram gateway, handlers and views.
4. Seed import, README and a live test.

## 14. Risks

| Risk | Mitigation |
|---|---|
| Empty index at launch makes search look broken | Seed file and a helpful no-result reply |
| Public submissions add unwanted packs | `/block`; approval queue later if needed |
| Pack titles are not descriptive | Emoji search; tags later |
| Index goes stale when packs are deleted | Owner `/remove`; periodic refresh later |

## 15. Needed from the owner

- A bot token from @BotFather.
- Your numeric Telegram user ID.
- Pack links for `data/seed.txt`.
