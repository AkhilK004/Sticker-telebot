import logging
from collections import Counter
from collections.abc import Iterable

from ..domain.models import names_in_links
from .indexing import IndexingService

log = logging.getLogger(__name__)


async def import_lines(indexing: IndexingService, lines: Iterable[str]) -> Counter:
    """Index one link per line. Blank lines and # comments are ignored."""
    results: Counter = Counter()
    for number, line in enumerate(lines, start=1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        names = names_in_links(line)
        if not names:
            log.warning("Seed line %d skipped: no sticker pack link", number)
            continue
        for name in names:
            try:
                result = await indexing.add(name, refresh=False)
            except Exception:
                log.exception("Seed line %d failed", number)
                continue
            results[result] += 1
    return results
