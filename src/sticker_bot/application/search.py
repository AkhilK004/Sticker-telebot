from ..domain.models import Page, normalize
from .ports import PackSearcher

PAGE_SIZE = 5
MAX_QUERY_LENGTH = 100
MAX_TERMS = 5


class SearchService:
    def __init__(self, searcher: PackSearcher, page_size: int = PAGE_SIZE) -> None:
        self._searcher = searcher
        self._page_size = page_size

    async def search(self, query: str, page: int = 0) -> Page:
        terms = tuple(normalize(query[:MAX_QUERY_LENGTH]).split()[:MAX_TERMS])
        if not terms:
            return Page((), page, False)
        # Ask for one extra row to learn whether another page exists.
        found = await self._searcher.search(
            terms, page * self._page_size, self._page_size + 1
        )
        return Page(
            tuple(found[: self._page_size]), page, len(found) > self._page_size
        )
