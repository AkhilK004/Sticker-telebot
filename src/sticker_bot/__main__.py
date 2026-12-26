import logging
import sys
from pathlib import Path

from dotenv import load_dotenv
from telegram import Update

# Some hosts run this file by its path, where relative imports cannot work.
if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sticker_bot.config import ConfigError, Settings
from sticker_bot.container import build_application


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    # httpx logs request URLs, and Telegram URLs contain the bot token.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    load_dotenv(".env")
    try:
        settings = Settings.from_env()
    except ConfigError as error:
        sys.exit(f"Configuration error: {error}")
    build_application(settings).run_polling(
        allowed_updates=[Update.MESSAGE, Update.CALLBACK_QUERY],
        # Keep trying if Telegram is unreachable at startup. A bad token still fails.
        bootstrap_retries=-1,
    )


if __name__ == "__main__":
    main()
