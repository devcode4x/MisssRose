from __future__ import annotations

import hashlib
import io
import json
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, MetaData, Table, delete, insert, select

EXPORT_VERSION = 3

# Every module maps to the persistent per-chat tables that actually exist in
# this project. Some settings share chat_settings; deduplication is automatic.
SUPPORTED_MODULES: dict[str, tuple[str, ...]] = {
    "settings": ("chat_settings",),
    "rules": ("chat_settings",),
    "greetings": ("chat_settings",),
    "languages": ("chat_settings",),
    "reports": ("chat_settings",),
    "pins": ("chat_settings",),
    "connections": ("connections",),
    "approvals": ("approvals",),
    "warnings": ("warnings", "chat_settings"),
    "disabling": ("disabled_commands", "chat_settings"),
    "logging": ("log_channels",),
    "purges": ("purge_markers",),
    "notes": ("notes",),
    "filters": ("filters",),
    "locks": ("lock_settings", "lock_allowlist"),
    "blocklists": ("blocklist_settings", "blocklist_entries"),
    "antiflood": ("antiflood_settings",),
    "antiraid": ("antiraid_settings",),
    "captcha": ("captcha_settings", "captcha_completions"),
    "cleaning": ("cleaning_settings", "clean_message_jobs"),
    "topics": ("topic_settings",),
    "privacy": ("privacy_requests",),
}

SENSITIVE_TABLES = frozenset(
    {
        "moderation_actions",
        "observed_users",
        "registered_chats",
        "federations",
        "federation_admins",
        "federation_chats",
        "federation_bans",
        "federation_subscriptions",
        "federation_seen_members",
        "bot_command_reviews",
        "translation_cache",
        "rate_limit_events",
    }
)


def selected_tables(modules: set[str] | None) -> set[str]:
    selected = set(SUPPORTED_MODULES) if not modules else {m.casefold() for m in modules}
    unknown = selected - set(SUPPORTED_MODULES)
    if unknown:
        raise ValueError(f"Unsupported module(s): {', '.join(sorted(unknown))}")
    return {table for module in selected for table in SUPPORTED_MODULES[module]}


def _checksum(data: dict[str, Any]) -> str:
    clone = dict(data)
    clone.pop("checksum", None)
    encoded = json.dumps(
        clone, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def export_file(data: dict[str, Any]) -> io.BytesIO:
    encoded = json.dumps(data, ensure_ascii=False, indent=2, default=str).encode("utf-8")
    buffer = io.BytesIO(encoded)
    buffer.name = "rosex-export.json"
    return buffer


async def _metadata(session: Any) -> MetaData:
    metadata = MetaData()
    async with session.bind.begin() as connection:
        await connection.run_sync(metadata.reflect)
    return metadata


async def export_chat(
    session: Any, chat_id: int, modules: set[str] | None = None
) -> dict[str, Any]:
    metadata = await _metadata(session)
    selected = {m.casefold() for m in modules} if modules else set(SUPPORTED_MODULES)
    table_names = selected_tables(selected)
    output: dict[str, Any] = {
        "version": EXPORT_VERSION,
        "chat_id": chat_id,
        "modules": sorted(selected),
        "tables": {},
    }

    for table_name in sorted(table_names):
        if table_name in SENSITIVE_TABLES:
            continue
        table = metadata.tables.get(table_name)
        if table is None or "chat_id" not in table.c:
            continue
        result = await session.execute(select(table).where(table.c.chat_id == chat_id))
        output["tables"][table_name] = [
            _serialise_row(dict(row._mapping)) for row in result
        ]

    output["checksum"] = _checksum(output)
    return output


def validate_export(payload: dict[str, Any]) -> None:
    if not isinstance(payload, dict) or payload.get("version") != EXPORT_VERSION:
        raise ValueError("Unsupported export version.")
    checksum = payload.get("checksum")
    if checksum and checksum != _checksum(payload):
        raise ValueError("Export checksum does not match.")
    if not isinstance(payload.get("tables"), dict):
        raise ValueError("Invalid export file: tables must be an object.")
    modules = payload.get("modules", [])
    if not isinstance(modules, list) or not all(isinstance(item, str) for item in modules):
        raise ValueError("Invalid export file: modules must be a list of names.")
    unknown = set(modules) - set(SUPPORTED_MODULES)
    if unknown:
        raise ValueError(f"Unsupported module(s): {', '.join(sorted(unknown))}")


async def reset_chat_modules(
    session: Any, chat_id: int, modules: set[str] | None = None
) -> list[str]:
    metadata = await _metadata(session)
    table_names = selected_tables(modules)
    reset: list[str] = []
    for table_name in sorted(table_names):
        table = metadata.tables.get(table_name)
        if table is None or "chat_id" not in table.c or table_name in SENSITIVE_TABLES:
            continue
        await session.execute(delete(table).where(table.c.chat_id == chat_id))
        reset.append(table_name)
    await session.flush()
    return reset


async def import_chat(
    session: Any,
    chat_id: int,
    payload: dict[str, Any],
    modules: set[str] | None = None,
) -> list[str]:
    validate_export(payload)
    metadata = await _metadata(session)
    selected = {m.casefold() for m in modules} if modules else set(payload.get("modules", []))
    if not selected:
        selected = set(SUPPORTED_MODULES)
    selected_set = selected_tables(selected)
    tables_payload = payload["tables"]

    # Validate all payload rows and table names before mutating existing chat data.
    prepared: dict[str, list[dict[str, Any]]] = {}
    for table_name, rows in tables_payload.items():
        if table_name not in selected_set or table_name in SENSITIVE_TABLES:
            continue
        table = metadata.tables.get(table_name)
        if table is None or "chat_id" not in table.c:
            continue
        if not isinstance(rows, list):
            raise ValueError(f"Invalid rows for {table_name}.")
        clean_rows: list[dict[str, Any]] = []
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError(f"Invalid row in {table_name}.")
            unknown = set(row) - set(table.c.keys())
            if unknown:
                raise ValueError(
                    f"Unknown field(s) in {table_name}: {', '.join(sorted(unknown))}"
                )
            clean = {
                key: _deserialise_value(table.c[key], value)
                for key, value in row.items()
                if not _is_autoincrement_id(table, key)
            }
            clean["chat_id"] = chat_id
            clean_rows.append(clean)
        prepared[table_name] = clean_rows

    await reset_chat_modules(session, chat_id, selected)
    imported: list[str] = []
    for table_name, rows in prepared.items():
        table = metadata.tables[table_name]
        if rows:
            await session.execute(insert(table), rows)
        imported.append(table_name)
    await session.flush()
    return imported


def _serialise_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        key: value.isoformat() if hasattr(value, "isoformat") else value
        for key, value in row.items()
    }


def _is_autoincrement_id(table: Table, key: str) -> bool:
    column = table.c[key]
    return key == "id" and bool(column.primary_key) and column.autoincrement is not False


def _deserialise_value(column: Any, value: Any) -> Any:
    if value is None:
        return None
    if isinstance(column.type, DateTime) and isinstance(value, str):
        try:
            return datetime.fromisoformat(value)
        except ValueError as error:
            raise ValueError(f"Invalid datetime for {column.table.name}.{column.name}.") from error
    return value
