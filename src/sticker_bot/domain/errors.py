class StickerBotError(Exception):
    pass


class InvalidPackName(StickerBotError):
    pass


class UnsupportedPack(StickerBotError):
    """The pack exists but is a kind the bot does not index."""


class GatewayUnavailable(StickerBotError):
    """Telegram could not answer. The pack may still exist."""

    def __init__(self, message: str = "", retry_after: float | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after
