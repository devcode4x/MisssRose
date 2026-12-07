from __future__ import annotations

import logging
import os
import sys

import structlog
from redis.asyncio import Redis
from vekgram import Client, idle
from vekgram.handlers import (
    CallbackQueryHandler,
    ChatJoinRequestHandler,
    ChatMemberUpdatedHandler,
    MessageHandler,
    MessageReactionHandler,
)

from rosex.config import get_settings
from rosex.database import Database
from rosex.dispatcher import Dispatcher
from rosex.modules import register_all_commands
from rosex.services.captcha import CaptchaTimeoutWorker
from rosex.services.cleaning import CleanMessageWorker
from rosex.telegram.registry import CommandRegistry
from rosex.web.server import WebServer


def configure_logging(level: str) -> None:
    logging.basicConfig(
        level=level,
        stream=sys.stdout,
        format="%(message)s",
    )

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            getattr(logging, level, logging.INFO)
        ),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


async def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    logger = structlog.get_logger("rosex")

    settings.session_directory.mkdir(parents=True, exist_ok=True)

    database = Database(settings.database_url)
    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    await redis.ping()

    registry = CommandRegistry()
    register_all_commands(registry)

    dispatcher = Dispatcher(
        registry=registry,
        session_factory=database.session_factory,
        settings=settings,
        redis=redis,
    )

    client = Client(
        settings.session_name,
        api_id=settings.telegram_api_id,
        api_hash=settings.telegram_api_hash,
        bot_token=settings.telegram_bot_token,
        workdir=str(settings.session_directory),
    )

    client.add_handler(MessageHandler(dispatcher.on_message))
    client.add_handler(CallbackQueryHandler(dispatcher.on_callback_query))
    client.add_handler(ChatMemberUpdatedHandler(dispatcher.on_chat_member_updated))
    client.add_handler(ChatJoinRequestHandler(dispatcher.on_chat_join_request))
    client.add_handler(MessageReactionHandler(dispatcher.on_message_reaction))

    captcha_worker: CaptchaTimeoutWorker | None = None
    clean_worker: CleanMessageWorker | None = None
    web_server: WebServer | None = None

    try:
        web_server = WebServer(
            client=client,
            redis=redis,
            session_factory=database.session_factory,
            settings=settings,
            database=database,
            host="0.0.0.0",
            port=int(os.getenv("PORT", "10000")),
        )
        web_server.start()

        await client.start()

        dispatcher.bot_user = await client.get_me()
        dispatcher.bot_username = dispatcher.bot_user.username
        dispatcher.build_menu_router()

        captcha_worker = CaptchaTimeoutWorker(
            client=client,
            redis=redis,
            session_factory=database.session_factory,
        )
        captcha_worker.start()

        clean_worker = CleanMessageWorker(
            client=client,
            redis=redis,
            session_factory=database.session_factory,
        )
        clean_worker.start()

        logger.info(
            "rose_x_started",
            bot_id=dispatcher.bot_user.id,
            username=dispatcher.bot_username,
            command_count=len(registry.canonical_commands()),
            disableable=len(registry.disableable_commands()),
            prefixes=settings.default_prefixes,
            web_port=int(os.getenv("PORT", "10000")),
        )

        await idle()

    finally:
        try:
            if clean_worker is not None:
                await clean_worker.stop()

            if captcha_worker is not None:
                await captcha_worker.stop()

            if web_server is not None:
                await web_server.stop()

            try:
                await client.stop()
            except Exception:
                logger.exception("telegram_client_stop_failed")

        finally:
            await redis.aclose()
            await database.dispose()
            logger.info("rose_x_stopped")
