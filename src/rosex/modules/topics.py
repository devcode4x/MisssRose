from __future__ import annotations

from typing import Any

from rosex.repositories_remaining import TopicRepository
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/topics"


def _topic_id(context: Any) -> int | None:
    return getattr(context.message, "message_thread_id", None)


def register_topic_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "actiontopic",
        required_right=AdminRight.MANAGE_TOPICS,
        group_only=True,
        supports_connection=True,
        summary="Show the action topic.",
        source=_SOURCE,
    )
    async def action_topic(context: Any) -> None:
        settings = await TopicRepository(context.session).settings(context.chat_id)

        if settings.action_topic_id is None:
            await context.reply("No action topic is set. ROSE X will use the default topic.")
            return

        await context.reply(f"Current action topic ID: {settings.action_topic_id}")

    @registry.command(
        "setactiontopic",
        required_right=AdminRight.MANAGE_TOPICS,
        group_only=True,
        supports_connection=True,
        summary="Set the current forum topic as action topic.",
        source=_SOURCE,
    )
    async def set_action_topic(context: Any) -> None:
        topic_id = _topic_id(context)

        if topic_id is None:
            await context.reply("Use this command inside the topic you want to use.")
            return

        settings = await TopicRepository(context.session).settings(context.chat_id)
        settings.action_topic_id = topic_id

        await context.reply(f"Action topic set to topic ID {topic_id}.")

    @registry.command(
        "newtopic",
        required_right=AdminRight.MANAGE_TOPICS,
        group_only=True,
        supports_connection=True,
        summary="Create a new forum topic.",
        source=_SOURCE,
    )
    async def new_topic(context: Any) -> None:
        name = context.parsed.arguments.strip()

        if not name:
            await context.reply("Provide a topic name, for example: /newtopic games")
            return

        await context.client.create_forum_topic(
            chat_id=context.chat_id,
            title=name[:128],
        )
        await context.reply(f"Created topic: {name[:128]}")

    @registry.command(
        "renametopic",
        required_right=AdminRight.MANAGE_TOPICS,
        group_only=True,
        supports_connection=True,
        summary="Rename the current topic.",
        source=_SOURCE,
    )
    async def rename_topic(context: Any) -> None:
        topic_id = _topic_id(context)
        name = context.parsed.arguments.strip()

        if topic_id is None:
            await context.reply("Use this command inside the topic you want to rename.")
            return

        if not name:
            await context.reply("Provide the new topic name.")
            return

        await context.client.edit_forum_topic(
            chat_id=context.chat_id,
            topic_id=topic_id,
            title=name[:128],
        )
        await context.reply(f"Renamed this topic to: {name[:128]}")

    @registry.command(
        "closetopic",
        required_right=AdminRight.MANAGE_TOPICS,
        group_only=True,
        supports_connection=True,
        summary="Close the current topic.",
        source=_SOURCE,
    )
    async def close_topic(context: Any) -> None:
        topic_id = _topic_id(context)

        if topic_id is None:
            await context.reply("Use this command inside the topic to close.")
            return

        await context.client.close_forum_topic(context.chat_id, topic_id)

    @registry.command(
        "reopentopic",
        required_right=AdminRight.MANAGE_TOPICS,
        group_only=True,
        supports_connection=True,
        summary="Reopen the current topic.",
        source=_SOURCE,
    )
    async def reopen_topic(context: Any) -> None:
        topic_id = _topic_id(context)

        if topic_id is None:
            await context.reply("Use this command inside the topic to reopen.")
            return

        await context.client.reopen_forum_topic(context.chat_id, topic_id)
        await context.reply("This topic has been reopened.")

    @registry.command(
        "deletetopic",
        required_right=AdminRight.MANAGE_TOPICS,
        group_only=True,
        supports_connection=True,
        summary="Delete the current topic permanently.",
        source=_SOURCE,
    )
    async def delete_topic(context: Any) -> None:
        topic_id = _topic_id(context)

        if topic_id is None:
            await context.reply("Use this command inside the topic to delete.")
            return

        await context.client.delete_forum_topic(context.chat_id, topic_id)
