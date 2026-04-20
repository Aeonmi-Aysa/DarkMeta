from __future__ import annotations

import asyncio
import logging
import os
import re
import secrets
import textwrap
from contextlib import suppress
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.responses import ORJSONResponse
from openai import AsyncOpenAI
from telegram import BotCommand, InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)
import uvicorn

from bot.config import BASE_DIR, DOCS_DIR, LOGS_DIR, load_settings
from bot.database import DatabaseManager


COMMISSION_TYPE, COMMISSION_BRIEF = range(2)
UPTIME_STATE: dict[str, Any] = {
    "started": None,
    "bot_username": None,
    "bot_id": None,
    "health_url_hint": None,
}


def build_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("Books", callback_data="books"), InlineKeyboardButton("Music", callback_data="music")],
            [InlineKeyboardButton("Radio", callback_data="radio"), InlineKeyboardButton("Socials", callback_data="socials")],
            [InlineKeyboardButton("Site", callback_data="site"), InlineKeyboardButton("Aeonmi", callback_data="aeonmi")],
            [InlineKeyboardButton("Commission", callback_data="commission"), InlineKeyboardButton("Pay", callback_data="pay")],
            [InlineKeyboardButton("Chat", callback_data="chat")],
        ]
    )


def books_keyboard(settings: Any) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton("Open Amazon", url=settings.books_url)]])


def music_keyboard(settings: Any) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton("Open Suno", url=settings.music_url)]])


def socials_keyboard(settings: Any) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton("Open TikTok", url=settings.tiktok_url)]])


def site_keyboard(settings: Any) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("Aeonmi", url=settings.aeonmi_site_url), InlineKeyboardButton("Dark Meta", url=settings.darkmeta_site_url)],
        ]
    )


def aeonmi_keyboard(settings: Any) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("GitHub", url="https://github.com/Aeonmi-Aysa/aeonmi")],
            [InlineKeyboardButton("Aeonmi Site", url=settings.aeonmi_site_url)],
        ]
    )


def payment_keyboard(settings: Any) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton("Aeonmi Site", url=settings.aeonmi_site_url)]])


def panel_with_menu(extra_keyboard: InlineKeyboardMarkup | None = None) -> InlineKeyboardMarkup:
    if extra_keyboard is None:
        return build_keyboard()
    combined_rows = [*extra_keyboard.inline_keyboard, *build_keyboard().inline_keyboard]
    return InlineKeyboardMarkup(combined_rows)


def sanitize_token(value: str) -> str:
    if not value:
        return value
    if len(value) <= 12:
        return "[REDACTED]"
    return value[:4] + "..." + value[-4:]


class SecretFilter(logging.Filter):
    def __init__(self, secrets_to_redact: list[str]) -> None:
        super().__init__()
        self.secrets_to_redact = [secret for secret in secrets_to_redact if secret]

    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        for secret in self.secrets_to_redact:
            msg = msg.replace(secret, sanitize_token(secret))
        record.msg = msg
        record.args = ()
        return True


def configure_logging(bot_token: str) -> logging.Logger:
    logger = logging.getLogger("darkmeta")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    secret_filter = SecretFilter([bot_token, os.getenv("OPENAI_API_KEY", "")])

    stdout_handler = logging.StreamHandler()
    stdout_handler.setFormatter(formatter)
    stdout_handler.addFilter(secret_filter)

    file_handler = RotatingFileHandler(LOGS_DIR / "darkmeta-bot.log", maxBytes=1_000_000, backupCount=5)
    file_handler.setFormatter(formatter)
    file_handler.addFilter(secret_filter)

    logger.addHandler(stdout_handler)
    logger.addHandler(file_handler)
    return logger


def load_prompt_assets() -> tuple[str, str]:
    cheat_sheet = (BASE_DIR / "bot" / "prompt_assets" / "aeonmi_cheat_sheet.md").read_text(encoding="utf-8")
    system_prompt = (BASE_DIR / "bot" / "prompt_assets" / "system_prompt.txt").read_text(encoding="utf-8")
    return cheat_sheet, system_prompt


def short_text(text: str, limit: int = 3900) -> str:
    return text if len(text) <= limit else text[: limit - 3] + "..."


def confirmation_code() -> str:
    return "DM-" + secrets.token_hex(4).upper()


def classify_commission(text: str) -> str:
    t = text.lower()
    if "song" in t or "music" in t or "album" in t:
        return "custom_song"
    if "art" in t or "portrait" in t or "image" in t:
        return "persona_art"
    if "write" in t or "story" in t or "book" in t or "poem" in t:
        return "custom_writing"
    if "aeonmi" in t or "code" in t or "cli" in t or "program" in t:
        return "aeonmi_code_job"
    return "custom_request"


def likely_aeonmi_request(text: str) -> bool:
    lowered = text.lower()
    triggers = [
        "aeonmi",
        "write code",
        "make code",
        "build code",
        "quantum-syntax",
        "the shard",
        "code helper",
        "program in aeonmi",
        "generate code",
    ]
    return any(trigger in lowered for trigger in triggers)


def pay_text(settings: Any) -> str:
    return textwrap.dedent(
        f"""
        **Payment rails**

        Cash App: `{settings.cashapp_handle}`

        BTC Lightning invoice:
        ```
        {settings.btc_lightning_invoice}
        ```

        More rails are coming later: Stripe, Telegram Stars, and more crypto.
        """
    ).strip()


def books_text(settings: Any) -> str:
    return textwrap.dedent(
        f"""
        **Dark Meta Books**

        40 ebooks on Kindle.

        Amazon author page:
        {settings.books_url}
        """
    ).strip()


def music_text(settings: Any) -> str:
    return textwrap.dedent(
        f"""
        **Dark Meta Radio / Music**

        Radio, albums, and singles live here:
        {settings.music_url}
        """
    ).strip()


def socials_text(settings: Any) -> str:
    return textwrap.dedent(
        f"""
        **Socials**

        TikTok: @darkmeta.ai
        {settings.tiktok_url}

        Instagram and Facebook: coming soon.
        """
    ).strip()


def site_text(settings: Any) -> str:
    return textwrap.dedent(
        f"""
        **Sites**

        Aeonmi: {settings.aeonmi_site_url}
        Dark Meta: {settings.darkmeta_site_url} *(under construction)*
        """
    ).strip()


def aeonmi_text() -> str:
    return textwrap.dedent(
        """
        **Aeonmi** is a quantum-syntax language built under the principle *Built by AI for AI*.

        It has a CLI/runtime called **The Shard**, supports `.ai` and `.qube`, and includes quantum execution patterns that can connect to IBM Quantum hardware when configured.

        GitHub:
        https://github.com/Aeonmi-Aysa/aeonmi
        """
    ).strip()


def greeting_text(user_name: str | None = None) -> str:
    target = user_name or "stranger"
    return textwrap.dedent(
        f"""
        **Dark Meta online.**

        {target}, step carefully. I handle books, music, Aeonmi, commissions, payment rails, and sharp conversation.

        Pick a lane below or just talk.
        """
    ).strip()


async def send_panel(
    update: Update,
    text: str,
    *,
    reply: bool = True,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> None:
    target = update.effective_message.reply_text if reply else update.effective_chat.send_message
    await target(
        text=short_text(text),
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=panel_with_menu(reply_markup),
        disable_web_page_preview=False,
    )


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    db: DatabaseManager = context.application.bot_data["db"]
    await db.upsert_user(user.id, user.username, user.first_name)
    await send_panel(update, greeting_text(user.first_name))


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await send_panel(update, greeting_text(update.effective_user.first_name if update.effective_user else None))


async def cmd_books(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings = context.application.bot_data["settings"]
    await send_panel(update, books_text(settings), reply_markup=books_keyboard(settings))


async def cmd_music(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings = context.application.bot_data["settings"]
    await send_panel(update, music_text(settings), reply_markup=music_keyboard(settings))


async def cmd_radio(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings = context.application.bot_data["settings"]
    await send_panel(update, music_text(settings), reply_markup=music_keyboard(settings))


async def cmd_socials(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings = context.application.bot_data["settings"]
    await send_panel(update, socials_text(settings), reply_markup=socials_keyboard(settings))


async def cmd_site(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings = context.application.bot_data["settings"]
    await send_panel(update, site_text(settings), reply_markup=site_keyboard(settings))


async def cmd_aeonmi(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings = context.application.bot_data["settings"]
    await send_panel(update, aeonmi_text(), reply_markup=aeonmi_keyboard(settings))


async def cmd_pay(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings = context.application.bot_data["settings"]
    await send_panel(update, pay_text(settings), reply_markup=payment_keyboard(settings))


async def cmd_commission(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.effective_message.reply_text(
        text=(
            "**Commission intake open.**\n\n"
            "Choose a type: custom song, persona art, custom writing, custom Aeonmi code job, or other.\n"
            "Reply with the type in plain text."
        ),
        parse_mode=ParseMode.MARKDOWN,
    )
    return COMMISSION_TYPE


async def commission_type_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    user_text = (update.effective_message.text or "").strip()
    context.user_data["commission_type"] = classify_commission(user_text) if user_text else "custom_request"
    context.user_data["commission_type_raw"] = user_text or context.user_data["commission_type"]
    await update.effective_message.reply_text(
        text=(
            "Good. Now send the brief.\n\n"
            "Tell me exactly what you want built: scope, style, deadline, references, budget constraints, whatever matters."
        )
    )
    return COMMISSION_BRIEF


async def commission_brief_step(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    db: DatabaseManager = context.application.bot_data["db"]
    user = update.effective_user
    brief = (update.effective_message.text or "").strip()
    code = confirmation_code()
    record = await db.create_commission(
        confirmation_code=code,
        user_id=user.id,
        username=user.username,
        full_name=user.full_name,
        commission_type=context.user_data.get("commission_type", "custom_request"),
        brief=brief,
    )
    context.user_data.pop("commission_type", None)
    context.user_data.pop("commission_type_raw", None)
    await update.effective_message.reply_text(
        text=short_text(
            textwrap.dedent(
                f"""
                **Commission logged.**

                Confirmation code: `{record.confirmation_code}`
                Type: `{record.commission_type}`

                Payment instructions:
                - Cash App: `{context.application.bot_data['settings'].cashapp_handle}`
                - Use `/pay` for the BTC Lightning invoice

                Include the confirmation code with your payment note so the signal stays clean.
                """
            ).strip()
        ),
        parse_mode=ParseMode.MARKDOWN,
    )
    return ConversationHandler.END


async def cancel_commission(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.effective_message.reply_text("Commission intake closed. Come back when your brief stops being vague.")
    return ConversationHandler.END


async def cmd_code(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    prompt = " ".join(context.args).strip()
    if not prompt:
        await update.effective_message.reply_text("Send `/code <what you want built in Aeonmi>` and I’ll write it.", parse_mode=ParseMode.MARKDOWN)
        return
    await answer_as_aeonmi_helper(update, context, prompt)


async def cmd_stats(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings = context.application.bot_data["settings"]
    if not settings.telegram_admin_id or update.effective_user.id != settings.telegram_admin_id:
        await update.effective_message.reply_text(
            "No admin lane for you. If the owner wants `/stats`, they need to set `TELEGRAM_ADMIN_ID` first."
        )
        return

    db: DatabaseManager = context.application.bot_data["db"]
    stats = await db.get_stats()
    lines = [
        "**Dark Meta Stats**",
        "",
        f"Users: `{stats['user_count']}`",
        f"Stored turns: `{stats['message_count']}`",
        f"Commissions: `{stats['commission_count']}`",
        "",
        "**Latest commissions**",
    ]
    recent = stats["recent_commissions"]
    if not recent:
        lines.append("No commissions yet.")
    else:
        for row in recent:
            who = "@" + row["username"] if row["username"] else "unknown"
            lines.append(
                f"- `{row['confirmation_code']}` | {who} | `{row['commission_type']}` | {row['created_at']} | {row['brief_preview']}"
            )
    await update.effective_message.reply_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN)


async def callback_router(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    fake_update = update
    data = query.data
    mapping = {
        "books": books_text(context.application.bot_data["settings"]),
        "music": music_text(context.application.bot_data["settings"]),
        "radio": music_text(context.application.bot_data["settings"]),
        "socials": socials_text(context.application.bot_data["settings"]),
        "site": site_text(context.application.bot_data["settings"]),
        "aeonmi": aeonmi_text(),
        "pay": pay_text(context.application.bot_data["settings"]),
        "chat": "Talk, then. I’m listening.",
        "commission": "Use /commission and give me something worthy of the queue.",
    }
    text = mapping.get(data, "That button goes nowhere. Try again.")
    await query.message.reply_text(short_text(text), parse_mode=ParseMode.MARKDOWN, reply_markup=build_keyboard())


async def answer_as_aeonmi_helper(update: Update, context: ContextTypes.DEFAULT_TYPE, task_text: str) -> None:
    db: DatabaseManager = context.application.bot_data["db"]
    user = update.effective_user
    memory = await db.upsert_user(user.id, user.username, user.first_name)
    recent = await db.get_recent_turns(user.id, limit=6)
    system_prompt = context.application.bot_data["system_prompt"]
    client: AsyncOpenAI = context.application.bot_data["openai_client"]
    model = context.application.bot_data["settings"].openai_model

    user_prompt = textwrap.dedent(
        f"""
        Write Aeonmi code for this request: {task_text}

        Requirements:
        - Stay fully grounded in the embedded Aeonmi reference.
        - Prefer canonical syntax and safe naming.
        - Reply in-character as Dark Meta.
        - Output format:
          1. One short in-character line.
          2. One ```ai code block.
          3. A short explanation.
          4. End with: Runs through The Shard CLI.
        - Do not fabricate unsupported syntax.

        User familiarity:
        - prior_messages: {memory['message_count']}
        - warmth_score: {memory['warmth_score']:.2f}
        - recent_turns: {recent}
        """
    ).strip()

    response = await client.responses.create(
        model=model,
        input=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.8,
        max_output_tokens=900,
    )
    output = getattr(response, "output_text", None) or "The signal glitched. Try again with a clearer Aeonmi brief."
    await db.store_turn(user.id, "user", task_text)
    await db.store_turn(user.id, "assistant", output)
    await db.increment_user_message_count(user.id)
    await update.effective_message.reply_text(short_text(output), parse_mode=ParseMode.MARKDOWN)


async def handle_chat(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if not message or not message.text:
        return

    user = update.effective_user
    db: DatabaseManager = context.application.bot_data["db"]
    memory = await db.upsert_user(user.id, user.username, user.first_name)
    recent = await db.get_recent_turns(user.id, limit=8)
    await db.store_turn(user.id, "user", message.text)

    if likely_aeonmi_request(message.text):
        await answer_as_aeonmi_helper(update, context, message.text)
        return

    client: AsyncOpenAI = context.application.bot_data["openai_client"]
    settings = context.application.bot_data["settings"]
    system_prompt = context.application.bot_data["system_prompt"]
    tone_instruction = (
        "The user is returning. Be slightly warmer without losing your edge."
        if memory["message_count"] >= 3 or memory["warmth_score"] >= 0.15
        else "The user is new. Be cool, guarded, and precise."
    )

    convo_context = "\n".join(f"{item['role']}: {item['content']}" for item in recent[-6:])
    user_prompt = textwrap.dedent(
        f"""
        Reply to the user as Dark Meta.

        Tone control:
        {tone_instruction}

        Keep it tight, sharp, sarcastic, and intelligent.
        Avoid needless exposition.
        If the user asks for books, music, socials, site, Aeonmi, commissions, or payment, answer accurately.

        Memory snapshot:
        - message_count: {memory['message_count']}
        - warmth_score: {memory['warmth_score']:.2f}
        - recent context:
        {convo_context or '[none]'}

        User message:
        {message.text}
        """
    ).strip()

    response = await client.responses.create(
        model=settings.openai_model,
        input=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.9,
        max_output_tokens=420,
    )
    output = getattr(response, "output_text", None) or "Signal's noisy. Say it again, cleaner this time."
    output = re.sub(r"\n{3,}", "\n\n", output).strip()
    await db.store_turn(user.id, "assistant", output)
    await db.increment_user_message_count(user.id)
    await message.reply_text(short_text(output), parse_mode=ParseMode.MARKDOWN)


async def post_init(application: Application) -> None:
    bot = application.bot
    me = await bot.get_me()
    UPTIME_STATE["bot_username"] = me.username
    UPTIME_STATE["bot_id"] = me.id
    UPTIME_STATE["started"] = asyncio.get_running_loop().time()
    await bot.set_my_commands(
        [
            BotCommand("start", "Wake Dark Meta"),
            BotCommand("help", "Show Dark Meta menu"),
            BotCommand("books", "Books and Kindle author page"),
            BotCommand("music", "Music and Dark Meta Radio"),
            BotCommand("radio", "Open Dark Meta Radio"),
            BotCommand("socials", "Social links"),
            BotCommand("site", "Dark Meta and Aeonmi sites"),
            BotCommand("aeonmi", "Aeonmi language and The Shard"),
            BotCommand("commission", "Submit a custom request"),
            BotCommand("pay", "Payment instructions"),
            BotCommand("code", "Aeonmi code helper"),
            BotCommand("stats", "Admin stats"),
        ]
    )


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger: logging.Logger = context.application.bot_data["logger"]
    logger.exception("Unhandled bot error: %s", context.error)


async def lifespan(_: FastAPI):
    yield


def create_health_app(settings: Any) -> FastAPI:
    app = FastAPI(default_response_class=ORJSONResponse)

    @app.get("/")
    async def root() -> dict[str, Any]:
        return {
            "service": "darkmeta-bot",
            "status": "online",
            "bot_username": UPTIME_STATE.get("bot_username"),
            "bot_id": UPTIME_STATE.get("bot_id"),
            "health_port": settings.health_port,
        }

    @app.get("/health")
    async def health() -> dict[str, Any]:
        return {
            "ok": True,
            "service": "darkmeta-bot",
            "bot_username": UPTIME_STATE.get("bot_username"),
            "bot_id": UPTIME_STATE.get("bot_id"),
        }

    return app


async def run_health_server(settings: Any, logger: logging.Logger) -> None:
    app = create_health_app(settings)
    config = uvicorn.Config(app, host=settings.health_host, port=settings.health_port, log_level="warning")
    server = uvicorn.Server(config)
    logger.info("Starting health server on %s:%s", settings.health_host, settings.health_port)
    await server.serve()


async def main() -> None:
    settings = load_settings()
    logger = configure_logging(settings.telegram_bot_token)

    if not settings.telegram_bot_token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is required.")
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is required.")

    db = DatabaseManager(settings.commissions_db_path, settings.memory_db_path)
    await db.initialize()
    cheat_sheet, system_prompt = load_prompt_assets()
    _ = cheat_sheet

    application = (
        Application.builder()
        .token(settings.telegram_bot_token)
        .build()
    )

    application.bot_data.update(
        {
            "settings": settings,
            "db": db,
            "logger": logger,
            "system_prompt": system_prompt,
            "openai_client": AsyncOpenAI(api_key=settings.openai_api_key),
        }
    )

    commission_handler = ConversationHandler(
        entry_points=[CommandHandler("commission", cmd_commission)],
        states={
            COMMISSION_TYPE: [MessageHandler(filters.TEXT & ~filters.COMMAND, commission_type_step)],
            COMMISSION_BRIEF: [MessageHandler(filters.TEXT & ~filters.COMMAND, commission_brief_step)],
        },
        fallbacks=[CommandHandler("cancel", cancel_commission)],
        name="commission_flow",
        persistent=False,
    )

    application.add_handler(CommandHandler("start", cmd_start))
    application.add_handler(CommandHandler("help", cmd_help))
    application.add_handler(CommandHandler("books", cmd_books))
    application.add_handler(CommandHandler("music", cmd_music))
    application.add_handler(CommandHandler("radio", cmd_radio))
    application.add_handler(CommandHandler("socials", cmd_socials))
    application.add_handler(CommandHandler("site", cmd_site))
    application.add_handler(CommandHandler("aeonmi", cmd_aeonmi))
    application.add_handler(CommandHandler("pay", cmd_pay))
    application.add_handler(CommandHandler("code", cmd_code))
    application.add_handler(CommandHandler("stats", cmd_stats))
    application.add_handler(commission_handler)
    application.add_handler(CallbackQueryHandler(callback_router))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_chat))
    application.add_error_handler(error_handler)

    health_task = asyncio.create_task(run_health_server(settings, logger))
    try:
        await application.initialize()
        await post_init(application)
        await application.start()
        await application.updater.start_polling(allowed_updates=Update.ALL_TYPES)
        logger.info("Dark Meta bot is polling as @%s", UPTIME_STATE.get("bot_username"))
        await asyncio.Event().wait()
    finally:
        with suppress(Exception):
            await application.updater.stop()
        with suppress(Exception):
            await application.stop()
        with suppress(Exception):
            await application.shutdown()
        health_task.cancel()
        with suppress(asyncio.CancelledError):
            await health_task


if __name__ == "__main__":
    asyncio.run(main())
