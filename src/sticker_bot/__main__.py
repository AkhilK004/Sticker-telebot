import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from telegram import Update

# Some hosts run this file by its path, where relative imports cannot work.
if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sticker_bot.config import ConfigError, Settings
from sticker_bot.container import build_application


def _env_files() -> list[Path]:
    """.env in the working folder, then in the project folder."""
    project = Path(__file__).resolve().parents[2]
    return list(dict.fromkeys([Path.cwd() / ".env", project / ".env"]))


def _diagnosis(files: list[Path]) -> str:
    """What the bot can see. Names only, never values."""
    lines = [f"  {f}: {'found' if f.is_file() else 'missing'}" for f in files]
    names = sorted(n for n in os.environ if "TOKEN" in n.upper() or "OWNER" in n.upper())
    lines.append(f"  related environment variables: {', '.join(names) or 'none'}")
    return "\n".join(lines)


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    # httpx logs request URLs, and Telegram URLs contain the bot token.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    files = _env_files()
    for file in files:
        load_dotenv(file, encoding="utf-8-sig")  # tolerates a Windows BOM
    try:
        settings = Settings.from_env()
    except ConfigError as error:
        sys.exit(f"Configuration error: {error}\n{_diagnosis(files)}")
    build_application(settings).run_polling(
        allowed_updates=[Update.MESSAGE, Update.CALLBACK_QUERY],
        # Keep trying if Telegram is unreachable at startup. A bad token still fails.
        bootstrap_retries=-1,
    )


if __name__ == "__main__":
    main()
