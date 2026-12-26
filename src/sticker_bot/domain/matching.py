"""How well a pack answers a query. Pure functions, shared by every store."""

import re
from collections.abc import Iterable
from functools import lru_cache

from rapidfuzz.distance import OSA

from .emoji_words import EMOJI_WORDS
from .models import StickerPack, normalize
from .synonyms import SYNONYMS

IN_TITLE, BY_SYNONYM, BY_EMOJI, BY_TYPO = 4, 3, 2, 1
MIN_TYPO_LENGTH = 4  # shorter words are too close to each other
LONG_WORD = 8  # long words may have two mistakes

_CAMEL = re.compile(r"(?<=[a-z])(?=[A-Z])")
_WORD = re.compile(r"[^\W_]+")


@lru_cache(maxsize=20_000)
def _texts(title: str, name: str, tags: frozenset[str]) -> tuple[str, frozenset[str]]:
    """The searchable title and tag text, and its separate words."""
    source = " ".join([title, name, *sorted(tags)])
    split = normalize(_CAMEL.sub(" ", source))
    return normalize(source), frozenset(_WORD.findall(split)) | tags


def _score(term: str, text: str, words: frozenset[str], emojis: str) -> int:
    if term in text:
        return IN_TITLE
    related = SYNONYMS.get(term, frozenset())
    # Whole words only, so that "pup" does not match "puppet".
    if any(word in words or f"{word}s" in words for word in related):
        return BY_SYNONYM
    meant = "".join(EMOJI_WORDS.get(word, "") for word in (term, *related))
    if term in emojis or any(emoji in emojis for emoji in meant):
        return BY_EMOJI
    if len(term) >= MIN_TYPO_LENGTH:
        allowed = 2 if len(term) >= LONG_WORD else 1
        if any(OSA.distance(term, w, score_cutoff=allowed) <= allowed for w in words):
            return BY_TYPO
    return 0


def rank(packs: Iterable[StickerPack], terms: tuple[str, ...]) -> list[StickerPack]:
    """Packs matching any term: most terms first, then the strongest matches.

    The sort is stable, so ties keep the order the packs arrived in.
    """
    scored = []
    for pack in packs:
        text, words = _texts(pack.title, pack.name.value, pack.tags)
        emojis = normalize(" ".join(pack.emojis))
        scores = [s for t in terms if (s := _score(t, text, words, emojis))]
        if scores:
            scored.append(((len(scores), sum(scores)), pack))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [pack for _, pack in scored]
