from __future__ import annotations

from typing import Any

from vekgram.enums import ParseMode
from vekgram.types import LinkPreviewOptions, ReplyParameters

from rosex.services.formatting import RenderedContent, build_keyboard

MEDIA_SENDERS: dict[str, str] = {
    "photo": "send_photo",
    "video": "send_video",
    "animation": "send_animation",
    "document": "send_document",
    "sticker": "send_sticker",
    "voice": "send_voice",
    "audio": "send_audio",
}

CAPTIONLESS = frozenset()
REPLY_PARAMETER_SAFE = frozenset(
    {"photo", "video", "animation", "document", "sticker", "voice", "audio"}
)


def classify_media(message: Any) -> tuple[str | None, str | None]:
    for media_type in (
        "photo",
        "video",
        "animation",
        "document",
        "sticker",
        "voice",
        "audio",
    ):
        media = getattr(message, media_type, None)
        if media is not None:
            file_id = getattr(media, "file_id", None)
            if file_id:
                return media_type, file_id

    return None, None


def make_reply_parameters(message_id: int | None) -> ReplyParameters | None:
    if message_id is None:
        return None
    return ReplyParameters(message_id=message_id)


async def deliver(
    client: Any,
    chat_id: int,
    *,
    rendered: RenderedContent,
    media_type: str | None,
    media_id: str | None,
    secret: str,
    reply_to_message_id: int | None = None,
    message_thread_id: int | None = None,
    clean_context: Any | None = None,
    clean_type: str | None = None,
) -> Any:
    keyboard = build_keyboard(rendered.buttons, secret)
    flags = rendered.flags
    reply = make_reply_parameters(reply_to_message_id)

    if clean_context is not None and message_thread_id is None:
        message_thread_id = await clean_context.action_topic_id()

    if media_type and media_id:
        method_name = MEDIA_SENDERS.get(media_type)

        if method_name is not None:
            method = getattr(client, method_name)
            kwargs: dict[str, Any] = {
                "reply_markup": keyboard,
                "disable_notification": flags.nonotif,
                "protect_content": flags.protect,
            }

            if rendered.text:
                kwargs["caption"] = rendered.text
                kwargs["parse_mode"] = ParseMode.MARKDOWN

            if media_type in {"photo", "video", "animation"}:
                kwargs["has_spoiler"] = flags.mediaspoiler

            if reply is not None and media_type in REPLY_PARAMETER_SAFE:
                kwargs["reply_parameters"] = reply

            if message_thread_id is not None:
                kwargs["message_thread_id"] = message_thread_id

            sent = await method(chat_id, media_id, **kwargs)

            if clean_context is not None and clean_type is not None:
                from rosex.services.cleaning import schedule_bot_message_cleanup

                await schedule_bot_message_cleanup(clean_context, sent, clean_type)

            return sent

    common: dict[str, Any] = {
        "parse_mode": ParseMode.MARKDOWN,
        "reply_markup": keyboard,
        "disable_notification": flags.nonotif,
        "protect_content": flags.protect,
    }

    if reply is not None:
        common["reply_parameters"] = reply

    if message_thread_id is not None:
        common["message_thread_id"] = message_thread_id

    link_preview = None
    if not flags.preview:
        link_preview = LinkPreviewOptions(is_disabled=True)

    sent = await client.send_message(
        chat_id,
        rendered.text or "\u200b",
        link_preview_options=link_preview,
        **common,
    )

    if clean_context is not None and clean_type is not None:
        from rosex.services.cleaning import schedule_bot_message_cleanup

        await schedule_bot_message_cleanup(clean_context, sent, clean_type)

    return sent
