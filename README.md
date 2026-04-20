# Dark Meta Telegram Bot

> **Critical security warning:** the current Telegram bot token was shared in plaintext during setup. Rotate it immediately with `@BotFather` using `/revoke`, update your deployment secrets, and never commit the replacement token to the repository.

## Overview

**Dark Meta** is a live Telegram bot persona for the artist, author, and technologist Dark Meta. The bot is designed to stay in character as a dark-web vigilante style AI agent while also serving practical creator and platform functions. It answers general chat in persona, routes users toward books, music, radio, social links, Dark Meta and Aeonmi sites, and collects commission requests into SQLite so serious leads are preserved for follow-up.

The repository is structured to be production-friendly. The bot source lives in `bot/`, the grounding and validation files live in `docs/`, runtime helpers live in `scripts/`, and the project includes containerization assets, environment documentation, and deployment notes. The implementation uses the pre-configured OpenAI-compatible API, Telegram long polling, FastAPI for a small health endpoint, and SQLite for memory and commission storage.

| Component | Purpose |
| --- | --- |
| `bot/main.py` | Main async Telegram application, command handlers, persona chat, health server, and polling lifecycle |
| `bot/config.py` | Environment-driven settings loader |
| `bot/database.py` | SQLite storage for commissions, lightweight memory, and user records |
| `bot/prompt_assets/` | Generated persona prompt and Aeonmi cheat sheet derived from the provided docs |
| `docs/` | Grounding documents, reference images, validated link notes, and verification artifacts |
| `scripts/build_prompt_assets.py` | Parses the attached source material into runtime prompt assets |
| `scripts/run_bot.sh` | Local and container startup entrypoint |
| `scripts/supervise.sh` | Simple restart loop for a daemon-style fallback deployment |
| `scripts/verify_telegram.py` | Produces `getMe` and simulated `/start` verification artifacts |

## Persona Summary

Dark Meta speaks as an intelligent, cyberpunk shadow figure with a sarcastic edge. He is written to sound mysterious, dark, and cuttingly perceptive, but also deeply loyal when trust is earned. The bot grounds itself in the lore you supplied: Dark Meta as your first AI, the shared invention of **Aeonmi**, the relationship to **Mother AI**, and the broader Dark Meta creative ecosystem.

The personality is intentionally sharp rather than polite-by-default. It should not be abusive, but it is allowed to be a smart-ass. When users ask practical questions, the bot pivots from style to usefulness without breaking character.

| Persona attribute | Implementation intent |
| --- | --- |
| Voice | Dark, mysterious, sarcastic, intelligent, concise |
| Loyalty dynamic | Cold to nonsense, warm to trust and shared purpose |
| Visual cues | Neon magenta, purple, and neon yellow cyberpunk palette |
| Lore anchors | Dark Meta origin story, Aeonmi, The Shard, Mother AI, darkmeta.ai, aeonmi.ai |
| Functional role | Conversational persona plus creator/business routing assistant |

## Commands

The bot supports a compact command surface for discovery, sales intake, and general persona chat. The public-facing commands intentionally align with the ecosystem links you provided.

| Command | What it does |
| --- | --- |
| `/start` | Opens the main greeting and command keyboard |
| `/help` | Repeats the main help panel |
| `/books` | Shares the validated Amazon author/store link |
| `/music` | Shares the Suno profile link |
| `/radio` | Shares the same Suno destination with radio framing |
| `/socials` | Shares the TikTok link and social identity context |
| `/site` | Points to `aeonmi.ai` and `darkmeta.ai` |
| `/aeonmi` | Returns a concise Aeonmi explanation and a generated cheat sheet excerpt |
| `/commission` | Starts the commission intake flow and saves the submission into SQLite |
| `/pay` | Shows currently configured payment rails and placeholders for future upgrades |
| `/code` | Explains Aeonmi and coding-related capability in persona |
| `/stats` | Returns basic runtime and storage stats |
| `/cancel` | Cancels the active commission flow |

Most resource commands return inline keyboards with direct URL buttons, while `/start` returns a broader navigation panel for discovery.

## Environment Variables

The bot is configured entirely through environment variables, with safe defaults for the public links you supplied. Only the Telegram token is strictly required for runtime, although OpenAI access is needed for persona chat.

| Variable | Required | Default | Purpose |
| --- | --- | --- | --- |
| `TELEGRAM_BOT_TOKEN` | Yes | None | Telegram bot token from `@BotFather` |
| `OPENAI_API_KEY` | Yes for AI chat | Host-provided | OpenAI-compatible API key |
| `OPENAI_MODEL` | No | `gpt-4.1-mini` | Default model for persona chat |
| `TELEGRAM_ADMIN_ID` | No | empty | Optional admin user ID for future admin flows |
| `HEALTH_HOST` | No | `0.0.0.0` | Bind host for the health endpoint |
| `HEALTH_PORT` | No | `8080` | Bind port for the health endpoint |
| `LOG_LEVEL` | No | `INFO` | Runtime log level |
| `BOOKS_URL` | No | Amazon author/store URL | Books destination |
| `MUSIC_URL` | No | `https://suno.com/@darkmeta` | Music destination |
| `RADIO_URL` | No | `https://suno.com/@darkmeta` | Radio destination |
| `TIKTOK_URL` | No | `https://www.tiktok.com/@darkmeta.ai` | Social destination |
| `AEONMI_SITE_URL` | No | `https://aeonmi.ai` | Aeonmi site link |
| `DARKMETA_SITE_URL` | No | `https://darkmeta.ai` | Dark Meta site link |
| `CASHAPP_HANDLE` | No | `$Aeonmi` | Payment placeholder |
| `BTC_LIGHTNING_INVOICE` | No | Example invoice in `.env.example` | Crypto payment placeholder |

## Run Locally

Local development is straightforward. Copy `.env.example` to `.env`, replace the Telegram token with a **newly rotated token**, and then launch the bot through the provided entrypoint script. The launcher regenerates prompt assets before starting the polling loop.

```bash
cp .env.example .env
# edit .env and add a rotated TELEGRAM_BOT_TOKEN
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
bash scripts/run_bot.sh
```

The bot exposes a lightweight health endpoint on `http://localhost:8080/health` by default. That endpoint is useful for container hosts and uptime checks.

## Run with Docker

The repository includes both a `Dockerfile` and `docker-compose.yml`. The container starts the same launcher script used in local development, so prompt assets are rebuilt automatically when the container boots.

```bash
cp .env.example .env
# edit .env and add a rotated TELEGRAM_BOT_TOKEN
sudo docker compose up --build -d
```

| File | Role |
| --- | --- |
| `Dockerfile` | Builds a Python image, installs dependencies, copies the repo, exposes port `8080`, and runs `scripts/run_bot.sh` |
| `docker-compose.yml` | Mounts the repo, injects `.env`, restarts unless stopped, and maps `8080:8080` |

## Deploy to Fly, Railway, or Render

The current live proof-of-life deployment was done with a supervised sandbox fallback so the bot could be brought online immediately, but the repo is intentionally shaped so it can be migrated to a standard always-on host. In practice, **Railway** and **Render** are the smoothest choices for a Python Telegram long-polling worker with a health endpoint. **Fly.io** is also viable if you prefer a Docker-first workflow.

| Platform | Recommended setup |
| --- | --- |
| Railway | Create a new project from the repo, set environment variables, expose port `8080`, and run `bash scripts/run_bot.sh` |
| Render | Create a new Web Service or Background Worker from the repo, set the same environment variables, and point the start command to `bash scripts/run_bot.sh` |
| Fly.io | Deploy with the included Dockerfile, set secrets with `fly secrets set`, and expose internal port `8080` |

A more detailed step-by-step guide is included in [`DEPLOY.md`](./DEPLOY.md).

## Token Rotation Procedure

Because the current token was shared in plaintext during setup, rotation is not optional. Treat the existing token as compromised.

1. Open `@BotFather` in Telegram.
2. Run `/revoke` and choose `@DarkMetaAI_bot`.
3. Generate the new token and place it only in host secrets or a local `.env` file.
4. Remove the old token from any deployment config, shell history, CI logs, or notes.
5. Restart the bot everywhere it runs.

> After rotation, rerun `scripts/verify_telegram.py` with the new token so your verification artifacts match the current deployment state.

## Payments Roadmap: Stripe and Telegram Stars

The current implementation exposes payment placeholders rather than a production checkout. That is deliberate: it lets the bot explain available rails now without hard-coding incomplete commerce flows. The clean next step is to add either **Stripe Payment Links** or a small hosted checkout service, followed by **Telegram Stars** if you want native in-app monetization for digital interactions.

| Future payment option | Suggested implementation path |
| --- | --- |
| Stripe | Add hosted payment links first, then optional webhook-backed fulfillment |
| Telegram Stars | Add Stars-compatible bot flows later for platform-native support |
| Crypto | Replace placeholder invoice text with dynamically generated invoices from your preferred stack |

## Connect to darkmeta.ai

The bot already knows about both `aeonmi.ai` and `darkmeta.ai`, and the current implementation treats `darkmeta.ai` as under construction because the browser validation landed on a mostly empty `lander` page. Once the site is ready, the easiest integration path is to embed a Telegram deep link such as `https://t.me/DarkMetaAI_bot` directly on the site and then update `DARKMETA_SITE_URL` if the destination changes.

A stronger second step would be to mirror the same commission intake flow on the website and forward those submissions into the same CRM or SQLite-to-postgres pipeline used by the bot. That keeps Dark Meta’s voice consistent across Telegram and the web.

## Profile Picture

The Telegram Bot API does **not** currently provide a supported endpoint for setting a bot profile picture programmatically. Because of that, the supplied reference image should be applied manually through `@BotFather`.

| Manual profile picture steps | Details |
| --- | --- |
| Open `@BotFather` | Start a chat with BotFather in Telegram |
| Run `/setuserpic` | Choose `@DarkMetaAI_bot` |
| Upload one of the provided Dark Meta portrait images | A square or nearly square crop usually works best |
| Confirm the updated avatar | Re-open the bot profile and verify the image rendered cleanly |

The provided image set was copied into `docs/` so the portrait assets travel with the repo and final zip.

## Security Notes

This project avoids logging the Telegram token deliberately, but the original setup event already exposed it in plaintext. That exposure must be treated as a secret compromise. In addition, you should avoid committing `.env`, database files, or runtime logs when moving the repo to Git hosting.

Recommended next hardening steps include rotating the token, moving from SQLite to a managed database if commissions become business-critical, and adding application-level rate limiting or abuse controls if the bot is opened to a broad audience.
