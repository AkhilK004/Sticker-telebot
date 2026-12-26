# Sticker Pack Search Bot

A Telegram bot that searches its own shared index of sticker packs.
Requirements and design: [docs/PRD.md](docs/PRD.md).

## Run (PowerShell)

1. Create a bot with @BotFather and get your numeric user ID (for example from @userinfobot).
2. Install:

       python -m venv .venv
       .venv\Scripts\python -m pip install -e ".[dev]"

3. Copy `.env.example` to `.env` and set `BOT_TOKEN` and `OWNER_ID`. Never commit `.env`.
4. Optionally add pack links to `data/seed.txt`.
5. Start from the project folder:

       .venv\Scripts\python -m sticker_bot

## Use

- Send words or emojis to search. Small typos and words like `laugh` work.
- `/all` lists every pack.
- Send a sticker or a `t.me/addstickers` link to add a pack.
- `/tag <pack name or link> <words>` labels a pack. `/untag` (owner only) removes labels.
- Owner only: `/remove`, `/block`, `/unblock`, each followed by a pack name or link.

## Test

    .venv\Scripts\python -m pytest
