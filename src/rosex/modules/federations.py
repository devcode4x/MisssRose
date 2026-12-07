from __future__ import annotations

import json
from typing import Any

from vekgram.enums import ButtonStyle
from vekgram.types import InlineKeyboardButton, InlineKeyboardMarkup

from rosex.repositories_remaining import FederationRepository
from rosex.services.federations import (
    enforce_fedban_for_user,
    export_fed_bans_csv,
    export_fed_bans_jsonl,
    notify_fed_action,
    parse_fban_import,
)
from rosex.services.moderation import display_name
from rosex.telegram.callbacks import encode_callback
from rosex.telegram.permissions import is_owner
from rosex.telegram.registry import AdminRight, CommandRegistry
from rosex.telegram.targets import TargetError, resolve_target

_SOURCE = "https://missrose.org/docs/federations"


def _repo(context: Any) -> FederationRepository:
    return FederationRepository(context.session)


async def _require_group_owner(context: Any) -> bool:
    member = await context.client.get_chat_member(context.chat_id, context.actor.id)
    if not is_owner(getattr(member, "status", None)):
        await context.reply("Only the group owner can use this federation command.")
        return False
    return True


async def _owned_fed(context: Any):
    fed = await _repo(context).get_owned(context.actor.id)
    if fed is None:
        await context.reply("You do not own a federation.")
    return fed


async def _current_fed(context: Any):
    if context.is_private_message:
        return await _owned_fed(context)

    record = await _repo(context).chat_fed(context.chat_id)
    if record is None:
        await context.reply("This chat is not joined to a federation.")
        return None

    return await _repo(context).get(record.fed_id)


def register_federation_commands(registry: CommandRegistry) -> None:
    @registry.command("newfed", private_only=True, summary="Create a federation.", source="https://missrose.org/docs/federations/creating")
    async def newfed(context: Any) -> None:
        name = context.parsed.arguments.strip()
        if not name:
            await context.reply("Provide a federation name.")
            return
        try:
            fed = await _repo(context).create(context.actor.id, name)
        except ValueError as error:
            await context.reply(str(error))
            return
        await context.reply(f"Federation created.\nName: {fed.name}\nFed ID: {fed.fed_id}")

    @registry.command("renamefed", private_only=True, summary="Rename your federation.", source="https://missrose.org/docs/federations/creating")
    async def renamefed(context: Any) -> None:
        fed = await _owned_fed(context)
        if fed is None:
            return
        name = context.parsed.arguments.strip()
        if not name:
            await context.reply("Provide the new federation name.")
            return
        fed.name = name[:64]
        await context.reply(f"Federation renamed to {fed.name}.")

    @registry.command("delfed", private_only=True, summary="Delete your federation.", source="https://missrose.org/docs/federations/creating")
    async def delfed(context: Any) -> None:
        if context.parsed.arguments.strip().casefold() != "confirm":
            await context.reply("This will delete your federation and all its bans.\nSend /delfed confirm to continue.")
            return
        removed = await _repo(context).delete_owned(context.actor.id)
        await context.reply("Federation deleted." if removed else "You do not own a federation.")

    @registry.command("joinfed", required_right=AdminRight.OWNER, group_only=True, summary="Join this chat to a federation.", source="https://missrose.org/docs/federations/joining")
    async def joinfed(context: Any) -> None:
        if not await _require_group_owner(context):
            return
        fed_id = context.parsed.arguments.strip()
        if not fed_id:
            await context.reply("Provide the federation ID.")
            return
        try:
            await _repo(context).join_chat(fed_id, context.chat_id, context.chat_title)
        except ValueError as error:
            await context.reply(str(error))
            return
        await context.reply(f"This chat has joined federation {fed_id}.")

    @registry.command("leavefed", required_right=AdminRight.OWNER, group_only=True, summary="Leave the current federation.", source="https://missrose.org/docs/federations/joining")
    async def leavefed(context: Any) -> None:
        if not await _require_group_owner(context):
            return
        removed = await _repo(context).leave_chat(context.chat_id)
        await context.reply("This chat has left its federation." if removed else "This chat is not in a federation.")

    @registry.command("quietfed", required_right=AdminRight.OWNER, group_only=True, summary="Toggle federation-ban notifications in this chat.", source="https://missrose.org/docs/federations/joining")
    async def quietfed(context: Any) -> None:
        record = await _repo(context).chat_fed(context.chat_id)
        if record is None:
            await context.reply("This chat is not in a federation.")
            return
        value = context.parsed.arguments.strip().casefold()
        if value == "on":
            record.quiet = True
        elif value == "off":
            record.quiet = False
        else:
            await context.reply(f"Quiet federation notifications are currently {'on' if record.quiet else 'off'}.")
            return
        await context.reply(f"Quiet federation notifications are now {'on' if record.quiet else 'off'}.")

    @registry.command("fban", summary="Federation-ban a user.", source="https://missrose.org/docs/federations/fedbans")
    async def fban(context: Any) -> None:
        fed = await _current_fed(context)
        if fed is None:
            return
        if not await _repo(context).is_admin(fed.fed_id, context.actor.id):
            await context.reply("You are not an admin of this federation.")
            return
        try:
            target = await resolve_target(context.client, context.message, context.parsed.arguments)
        except TargetError as error:
            await context.reply(str(error))
            return
        reason = target.remaining_arguments or None
        if fed.reason_required and not reason:
            await context.reply("This federation requires reasons for fbans.")
            return

        await _repo(context).ban(
            fed_id=fed.fed_id,
            user_id=target.user.id,
            banned_by=context.actor.id,
            reason=reason,
            first_name=getattr(target.user, "first_name", None),
            last_name=getattr(target.user, "last_name", None),
            username=getattr(target.user, "username", None),
        )

        seen_chat_ids = await _repo(context).seen_chats_for_user(
            fed.fed_id, target.user.id
        )
        for chat_id in seen_chat_ids:
            try:
                await context.client.ban_chat_member(chat_id, target.user.id)
            except Exception:
                continue

        await notify_fed_action(
            context,
            fed,
            f"{display_name(context.actor)} fbanned {display_name(target.user)} in {fed.name}.\nReason: {reason or 'No reason'}",
        )
        await context.reply(f"{display_name(target.user)} has been federation-banned.")

    @registry.command("unfban", summary="Remove a federation ban.", source="https://missrose.org/docs/federations/fedbans")
    async def unfban(context: Any) -> None:
        fed = await _current_fed(context)
        if fed is None:
            return
        if not await _repo(context).is_admin(fed.fed_id, context.actor.id):
            await context.reply("You are not an admin of this federation.")
            return
        try:
            target = await resolve_target(context.client, context.message, context.parsed.arguments)
        except TargetError as error:
            await context.reply(str(error))
            return
        removed = await _repo(context).unban(fed.fed_id, target.user.id)
        await context.reply("Federation ban removed." if removed else "That user was not banned in this federation.")

    @registry.command("fedinfo", summary="Show federation information.", source="https://missrose.org/docs/federations/fedinfo")
    async def fedinfo(context: Any) -> None:
        fed_id = context.parsed.arguments.strip()
        fed = await _repo(context).get(fed_id) if fed_id else await _owned_fed(context)
        if fed is None:
            return
        chats = await _repo(context).fed_chats(fed.fed_id)
        bans = await _repo(context).bans_for_fed(fed.fed_id)
        await context.reply(
            f"Federation: {fed.name}\n"
            f"Fed ID: {fed.fed_id}\n"
            f"Owner: {fed.owner_id}\n"
            f"Chats: {len(chats)}\n"
            f"Bans: {len(bans)}"
        )

    @registry.command("fedadmins", summary="Show federation administrators.", source="https://missrose.org/docs/federations/fedinfo")
    async def fedadmins(context: Any) -> None:
        fed_id = context.parsed.arguments.strip()
        fed = await _repo(context).get(fed_id) if fed_id else await _owned_fed(context)
        if fed is None:
            return
        admins = await _repo(context).admins(fed.fed_id)
        lines = [f"Admins for {fed.name}:", f"- Owner: {fed.owner_id}"]
        lines.extend(f"- {admin.user_id}" for admin in admins)
        await context.reply("\n".join(lines))

    @registry.command("chatfed", group_only=True, summary="Show this chat's federation.", source="https://missrose.org/docs/federations/fedinfo")
    async def chatfed(context: Any) -> None:
        record = await _repo(context).chat_fed(context.chat_id)
        if record is None:
            await context.reply("This chat is not joined to a federation.")
            return
        fed = await _repo(context).get(record.fed_id)
        await context.reply(f"This chat belongs to {fed.name if fed else record.fed_id}.\nFed ID: {record.fed_id}")

    @registry.command("myfeds", private_only=True, summary="Show federations you administer.", source="https://missrose.org/docs/federations/fedinfo")
    async def myfeds(context: Any) -> None:
        feds = await _repo(context).all_feds_for_user(context.actor.id)
        if not feds:
            await context.reply("You do not own or administer any federations.")
            return
        await context.reply("Your federations:\n" + "\n".join(f"- {fed.name} ({fed.fed_id})" for fed in feds))

    @registry.command("fedpromote", summary="Promote a federation admin.", source="https://missrose.org/docs/federations/managing")
    async def fedpromote(context: Any) -> None:
        fed = await _owned_fed(context)
        if fed is None:
            return
        if fed.owner_id != context.actor.id:
            await context.reply("Only the federation owner can manage federation admins.")
            return
        try:
            target = await resolve_target(context.client, context.message, context.parsed.arguments)
        except TargetError as error:
            await context.reply(str(error))
            return
        changed = await _repo(context).promote_admin(fed.fed_id, target.user.id, context.actor.id)
        await context.reply("Federation admin promoted." if changed else "That user is already a federation admin.")

    @registry.command("feddemote", summary="Demote a federation admin.", source="https://missrose.org/docs/federations/managing")
    async def feddemote(context: Any) -> None:
        fed = await _owned_fed(context)
        if fed is None:
            return
        if fed.owner_id != context.actor.id:
            await context.reply("Only the federation owner can manage federation admins.")
            return
        try:
            target = await resolve_target(context.client, context.message, context.parsed.arguments)
        except TargetError as error:
            await context.reply(str(error))
            return
        changed = await _repo(context).demote_admin(fed.fed_id, target.user.id)
        await context.reply("Federation admin demoted." if changed else "That user was not a federation admin.")

    @registry.command("feddemoteme", private_only=True, summary="Demote yourself from a federation.", source="https://missrose.org/docs/federations/managing")
    async def feddemoteme(context: Any) -> None:
        fed_id = context.parsed.arguments.strip()
        if not fed_id:
            await context.reply("Provide a federation ID.")
            return
        changed = await _repo(context).demote_admin(fed_id, context.actor.id)
        await context.reply("You have been demoted from that federation." if changed else "You were not an admin in that federation.")

    @registry.command("fedreason", private_only=True, summary="Require reasons for federation bans.", source="https://missrose.org/docs/federations/managing")
    async def fedreason(context: Any) -> None:
        fed = await _owned_fed(context)
        if fed is None:
            return
        value = context.parsed.arguments.strip().casefold()
        if value == "on":
            fed.reason_required = True
        elif value == "off":
            fed.reason_required = False
        else:
            await context.reply(f"Fed reasons are currently {'on' if fed.reason_required else 'off'}.")
            return
        await context.reply(f"Fed reasons are now {'on' if fed.reason_required else 'off'}.")

    @registry.command("fednotif", private_only=True, summary="Toggle federation-owner notifications.", source="https://missrose.org/docs/federations/managing")
    async def fednotif(context: Any) -> None:
        fed = await _owned_fed(context)
        if fed is None:
            return
        value = context.parsed.arguments.strip().casefold()
        if value == "on":
            fed.notifications = True
        elif value == "off":
            fed.notifications = False
        else:
            await context.reply(f"Federation notifications are currently {'on' if fed.notifications else 'off'}.")
            return
        await context.reply(f"Federation notifications are now {'on' if fed.notifications else 'off'}.")

    @registry.command("setfedlog", summary="Set federation log destination.", source="https://missrose.org/docs/federations/managing")
    async def setfedlog(context: Any) -> None:
        fed_id = context.parsed.arguments.strip()
        fed = await _repo(context).get(fed_id) if fed_id else await _owned_fed(context)
        if fed is None:
            return
        if fed.owner_id != context.actor.id:
            await context.reply("Only the federation owner can set the federation log.")
            return

        chat_type = str(getattr(context.message_chat, "type", "")).casefold()
        if "channel" in chat_type and fed_id:
            keyboard = InlineKeyboardMarkup(
                [[
                    InlineKeyboardButton(
                        "Confirm federation log",
                        callback_data=encode_callback(
                            context.settings.telegram_bot_token,
                            "fedlogok",
                            fed.fed_id,
                            str(context.message_chat.id),
                        ),
                        style=ButtonStyle.SUCCESS,
                    )
                ]]
            )
            await context.reply(
                "Confirm that you want to use this channel as the federation log.",
                reply_markup=keyboard,
            )
            return

        fed.log_chat_id = context.message_chat.id
        fed.log_chat_title = getattr(context.message_chat, "title", None)
        await context.reply("Federation logging is now enabled here.")

    @registry.command("unsetfedlog", private_only=True, summary="Unset federation logging.", source="https://missrose.org/docs/federations/managing")
    async def unsetfedlog(context: Any) -> None:
        fed = await _owned_fed(context)
        if fed is None:
            return
        fed.log_chat_id = None
        fed.log_chat_title = None
        await context.reply("Federation logging is now disabled.")

    @registry.command("fbanlist", private_only=True, summary="Export federation ban list.", source="https://missrose.org/docs/federations/managing")
    async def fbanlist(context: Any) -> None:
        from rosex.services.rate_limits import (
            RateLimitExceeded, check_rate_limit, format_retry_after,
        )
        try:
            await check_rate_limit(
                context.session, bucket="fbanlist", identity=context.actor.id, seconds=1800
            )
        except RateLimitExceeded as error:
            await context.reply(
                "Federation ban-list exports are rate-limited. Try again in "
                f"{format_retry_after(error.retry_after)}."
            )
            return
        fed = await _owned_fed(context)
        if fed is None:
            return
        fmt = context.parsed.arguments.strip().casefold() or "csv"
        bans = await _repo(context).bans_for_fed(fed.fed_id)
        if fmt == "json":
            file = export_fed_bans_jsonl(bans)
        elif fmt == "minicsv":
            file = export_fed_bans_csv(bans, mini=True)
        else:
            file = export_fed_bans_csv(bans)
        await context.client.send_document(context.message_chat.id, file, caption=f"Federation ban list for {fed.name}")

    @registry.command("importfbans", private_only=True, summary="Import federation bans from CSV or JSONL.", source="https://missrose.org/docs/federations/managing")
    async def importfbans(context: Any) -> None:
        from rosex.services.rate_limits import (
            RateLimitExceeded, check_rate_limit, format_retry_after,
        )
        try:
            await check_rate_limit(
                context.session, bucket="importfbans", identity=context.actor.id, seconds=1800
            )
        except RateLimitExceeded as error:
            await context.reply(
                "Federation ban-list imports are rate-limited. Try again in "
                f"{format_retry_after(error.retry_after)}."
            )
            return
        fed = await _owned_fed(context)
        if fed is None:
            return
        replied = getattr(context.message, "reply_to_message", None)
        document = getattr(replied, "document", None) if replied else None
        if document is None:
            await context.reply("Reply to a CSV or JSONL document.")
            return
        downloaded = await context.client.download_media(replied, in_memory=True)
        data = bytes(downloaded.getbuffer())
        if len(data) > 2_000_000:
            await context.reply("The federation ban-list file is too large.")
            return
        try:
            rows = parse_fban_import(data, getattr(downloaded, "name", "fbanlist.csv"))
        except (ValueError, KeyError, UnicodeDecodeError, json.JSONDecodeError) as error:
            await context.reply(f"Import failed: invalid ban-list data ({error}).")
            return

        seen_ids: set[int] = set()
        for row in rows:
            user_id = int(row["user_id"])
            if user_id <= 0:
                await context.reply("Import failed: user IDs must be positive integers.")
                return
            if user_id in seen_ids:
                await context.reply(f"Import failed: duplicate user ID {user_id}.")
                return
            seen_ids.add(user_id)

        for row in rows:
            await _repo(context).ban(
                fed_id=fed.fed_id,
                user_id=int(row["user_id"]),
                banned_by=context.actor.id,
                reason=row.get("reason") or None,
                first_name=row.get("first_name") or None,
                last_name=row.get("last_name") or None,
                username=row.get("user_name") or None,
            )
        await context.reply(f"Imported {len(rows)} federation bans.")

    @registry.command("subfed", private_only=True, summary="Subscribe to another federation.", source="https://missrose.org/docs/federations/managing")
    async def subfed(context: Any) -> None:
        fed = await _owned_fed(context)
        if fed is None:
            return
        target = context.parsed.arguments.strip()
        try:
            changed = await _repo(context).subscribe(fed.fed_id, target)
        except ValueError as error:
            await context.reply(str(error))
            return
        await context.reply("Federation subscribed." if changed else "Already subscribed to that federation.")

    @registry.command("unsubfed", private_only=True, summary="Unsubscribe from a federation.", source="https://missrose.org/docs/federations/managing")
    async def unsubfed(context: Any) -> None:
        fed = await _owned_fed(context)
        if fed is None:
            return
        target = context.parsed.arguments.strip()
        changed = await _repo(context).unsubscribe(fed.fed_id, target)
        await context.reply("Federation unsubscribed." if changed else "That subscription did not exist.")

    @registry.command("fedsubs", private_only=True, summary="Show federation subscriptions.", source="https://missrose.org/docs/federations/managing")
    async def fedsubs(context: Any) -> None:
        fed = await _owned_fed(context)
        if fed is None:
            return
        subs = await _repo(context).subscriptions(fed.fed_id)
        await context.reply("\n".join(f"- {sub.subscribed_fed_id}" for sub in subs) or "No federation subscriptions.")

    @registry.command("fedstat", summary="Show federation bans for a user.", source="https://missrose.org/docs/federations/user-commands")
    async def fedstat(context: Any) -> None:
        try:
            target = await resolve_target(context.client, context.message, context.parsed.arguments, required=False)
        except TargetError:
            target = None
        user = target.user if target else context.actor
        bans = await _repo(context).feds_banning_user_with_names(user.id)
        if not bans:
            await context.reply(f"{display_name(user)} has no known federation bans.")
            return
        await context.reply("Federation bans:\n" + "\n".join(f"- {(fed.name if fed else ban.fed_id)} ({ban.fed_id})" for ban, fed in bans))

    @registry.command("fbanstat", summary="Show federation-ban reason and date.", source="https://missrose.org/docs/federations/user-commands")
    async def fbanstat(context: Any) -> None:
        fed_id = context.parsed.arguments.strip()
        if not fed_id:
            await context.reply("Provide a federation ID.")
            return
        ban = await _repo(context).ban_for_user(fed_id, context.actor.id)
        if ban is None:
            await context.reply("You are not banned in that federation.")
            return
        await context.reply(
            f"Federation ban in {fed_id}\n"
            f"Date: {ban.created_at}\n"
            f"Reason: {ban.reason or 'No reason given'}"
        )


async def handle_fedban_passive(context: Any) -> bool:
    if context.actor is None:
        return False
    return await enforce_fedban_for_user(context, context.actor)
