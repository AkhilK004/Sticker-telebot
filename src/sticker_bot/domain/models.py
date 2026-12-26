"""Core types. No Telegram or database code belongs here."""

import re
import unicodedata
from dataclasses import dataclass
from enum import Enum, auto

from .errors import InvalidPackName

_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,63}")
_LINK = re.compile(
    r"(?:https?://)?(?:t|telegram)\.me/addstickers/([A-Za-z0-9_]+)", re.IGNORECASE
)


@dataclass(frozen=True, eq=False)
class PackName:
    """A sticker set name. Telegram ignores case in names, so equality does too."""

    value: str

    def __post_init__(self) -> None:
        if not _NAME.fullmatch(self.value):
            raise InvalidPackName(self.value)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, PackName):
            return NotImplemented
        return self.value.lower() == other.value.lower()

    def __hash__(self) -> int:
        return hash(self.value.lower())

    @property
    def link(self) -> str:
        return f"https://t.me/addstickers/{self.value}"


@dataclass(frozen=True)
class StickerPack:
    name: PackName
    title: str
    emojis: frozenset[str]
    tags: frozenset[str] = frozenset()


MAX_TAGS = 10


class TagResult(Enum):
    TAGGED = auto()
    NOT_INDEXED = auto()
    RATE_LIMITED = auto()


@dataclass(frozen=True)
class Page:
    items: tuple[StickerPack, ...]
    number: int
    has_next: bool


class AddResult(Enum):
    ADDED = auto()
    ALREADY_KNOWN = auto()
    BLOCKED = auto()
    NOT_FOUND = auto()
    UNSUPPORTED = auto()
    RATE_LIMITED = auto()
    UNAVAILABLE = auto()


def normalize(text: str) -> str:
    """Make text comparable: ignore case and the emoji variation selector."""
    return text.casefold().replace("\ufe0f", "")


def names_in_links(text: str) -> list[PackName]:
    """Pack names from add-sticker links, in order, without repeats."""
    names: dict[PackName, None] = {}
    for raw in _LINK.findall(text):
        try:
            names[PackName(raw)] = None
        except InvalidPackName:
            continue
    return list(names)


def parse_name(text: str) -> PackName:
    """Accept either a link or a bare pack name."""
    found = names_in_links(text)
    return found[0] if found else PackName(text.strip())


def parse_tags(words: list[str]) -> tuple[str, ...]:
    """Valid tags of 2 to 30 letters or digits, without "#" or repeats."""
    tags: dict[str, None] = {}
    for word in " ".join(words).replace(",", " ").split():
        tag = normalize(word.lstrip("#"))
        # Category M covers vowel signs in scripts such as Devanagari.
        if 2 <= len(tag) <= 30 and all(
            c.isalnum() or unicodedata.category(c).startswith("M") for c in tag
        ):
            tags[tag] = None
    return tuple(tags)
