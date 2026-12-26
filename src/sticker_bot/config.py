import os
from collections.abc import Mapping
from dataclasses import dataclass, field


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Settings:
    bot_token: str = field(repr=False)  # keep the token out of logs
    owner_id: int
    db_path: str
    seed_path: str

    @classmethod
    def from_env(cls, env: Mapping[str, str] = os.environ) -> "Settings":
        token = env.get("BOT_TOKEN", "").strip()
        owner = env.get("OWNER_ID", "").strip()
        if not token:
            raise ConfigError("BOT_TOKEN is not set")
        if not owner.isdigit():
            raise ConfigError("OWNER_ID must be your numeric Telegram user ID")
        return cls(
            bot_token=token,
            owner_id=int(owner),
            db_path=env.get("DB_PATH") or "data/stickers.db",
            seed_path=env.get("SEED_PATH") or "data/seed.txt",
        )
