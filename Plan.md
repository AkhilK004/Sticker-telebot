Project: Telegram Sticker Pack Search Bot

1. Project Overview

Build a Telegram bot that accepts a search query from a user and returns matching sticker packs, each with a link to add it (https://t.me/addstickers/<set_name>).

2. Primary Objectives

The MVP should:

Accept a text search from the user.

Return matching sticker packs with their title and add link.

Tell the user clearly when nothing matches.

Keep a persistent database of known sticker packs.

Avoid storing the same pack twice.

3. Constraints

The Telegram Bot API has no method for searching all sticker packs. A bot can only look up a pack whose exact name it already knows (getStickerSet).

The bot therefore searches its own index. Packs enter the index when:

A user sends the bot a sticker from the pack.

A user sends the bot a t.me/addstickers link.

The owner imports a list of pack names.

Search results are limited to the indexed packs, so the index must be seeded before launch.

Use only the official Bot API. Do not scrape Telegram.
