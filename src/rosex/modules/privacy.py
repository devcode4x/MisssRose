from __future__ import annotations

import io
import json
from typing import Any

from sqlalchemy import select
from vekgram.enums import ButtonStyle
from vekgram.types import InlineKeyboardButton, InlineKeyboardMarkup

from rosex.models import ModerationAction, ObservedUser
from rosex.models_captcha import CaptchaCompletion
from rosex.models_remaining import FederationAdmin, FederationBan
from rosex.repositories_remaining import PrivacyRepository
from rosex.telegram.callbacks import encode_callback
from rosex.telegram.registry import CommandRegistry

_SOURCE = "https://missrose.org/docs/privacy"


async def privacy_export(context: Any) -> io.BytesIO:
    user = await context.session.get(ObservedUser, context.actor.id)

    actions = await context.session.execute(
        select(ModerationAction).where(
            (ModerationAction.actor_id == context.actor.id)
            | (ModerationAction.target_id == context.actor.id)
        )
    )
    fedbans = await context.session.execute(
        select(FederationBan).where(FederationBan.user_id == context.actor.id)
    )
    fedadmins = await context.session.execute(
        select(FederationAdmin).where(FederationAdmin.user_id == context.actor.id)
    )
    captchas = await context.session.execute(
        select(CaptchaCompletion).where(CaptchaCompletion.user_id == context.actor.id)
    )

    data = {
        "user_id": context.actor.id,
        "observed_user": {
            "username": getattr(user, "username", None),
            "first_name": getattr(user, "first_name", None),
            "last_name": getattr(user, "last_name", None),
            "is_bot": getattr(user, "is_bot", None),
        } if user else None,
        "moderation_actions": [
            {
                "chat_id": item.chat_id,
                "action": item.action,
                "actor_id": item.actor_id,
                "target_id": item.target_id,
                "reason": item.reason,
                "created_at": item.created_at.isoformat(),
            }
            for item in actions.scalars().all()
        ],
        "federation_bans": [
            {
                "fed_id": item.fed_id,
                "reason": item.reason,
                "created_at": item.created_at.isoformat(),
            }
            for item in fedbans.scalars().all()
        ],
        "federation_admin_roles": [
            {"fed_id": item.fed_id, "created_at": item.created_at.isoformat()}
            for item in fedadmins.scalars().all()
        ],
        "captcha_completions": [
            {"chat_id": item.chat_id, "completed_at": item.completed_at.isoformat()}
            for item in captchas.scalars().all()
        ],
    }

    buffer = io.BytesIO(json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))
    buffer.name = "rosex-privacy-export.json"
    return buffer


async def privacy_delete(context: Any) -> None:
    user = await context.session.get(ObservedUser, context.actor.id)
    if user:
        user.username = None
        user.first_name = "Deleted user"
        user.last_name = None

    fedbans = await context.session.execute(
        select(FederationBan).where(FederationBan.user_id == context.actor.id)
    )
    for ban in fedbans.scalars().all():
        ban.username = None
        ban.first_name = "Deleted user"
        ban.last_name = None

    await PrivacyRepository(context.session).request(context.actor.id, "delete")


def privacy_keyboard(secret: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    "Export my data",
                    callback_data=encode_callback(secret, "privexport"),
                    style=ButtonStyle.PRIMARY,
                )
            ],
            [
                InlineKeyboardButton(
                    "Delete personal data",
                    callback_data=encode_callback(secret, "privdel"),
                    style=ButtonStyle.DANGER,
                )
            ],
        ]
    )


def confirm_delete_keyboard(secret: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[
            InlineKeyboardButton(
                "Confirm deletion",
                callback_data=encode_callback(secret, "privdelok"),
                style=ButtonStyle.DANGER,
            )
        ]]
    )


def register_privacy_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "privacy",
        private_only=True,
        summary="Open privacy controls.",
        source=_SOURCE,
    )
    async def privacy_command(context: Any) -> None:
        await context.reply(
            "ROSE X privacy controls:\n\n"
            "You can export the data linked to your account, or request deletion/anonymisation.\n"
            "Moderation evidence, group audit logs and federation bans may retain user IDs where needed for safety and audit integrity.",
            reply_markup=privacy_keyboard(context.settings.telegram_bot_token),
        )
