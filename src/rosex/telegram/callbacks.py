from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass

SEPARATOR = ":"
SIGNATURE_LENGTH = 10


class CallbackError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class CallbackPayload:
    action: str
    arguments: tuple[str, ...]


def _signature(secret: str, body: str) -> str:
    digest = hmac.new(
        secret.encode("utf-8"),
        body.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return digest[:SIGNATURE_LENGTH]


def encode_callback(
    secret: str,
    action: str,
    *arguments: str | int,
) -> str:
    parts = [action, *(str(argument) for argument in arguments)]

    for part in parts:
        if SEPARATOR in part:
            raise CallbackError(
                "Callback arguments cannot contain the separator character."
            )

    body = SEPARATOR.join(parts)
    payload = f"{body}{SEPARATOR}{_signature(secret, body)}"

    if len(payload.encode("utf-8")) > 64:
        raise CallbackError(
            "Callback payload exceeds Telegram's 64-byte limit."
        )

    return payload


def decode_callback(secret: str, payload: str) -> CallbackPayload:
    if not payload:
        raise CallbackError("Empty callback payload.")

    parts = payload.split(SEPARATOR)

    if len(parts) < 2:
        raise CallbackError("Malformed callback payload.")

    signature = parts[-1]
    body = SEPARATOR.join(parts[:-1])

    if not hmac.compare_digest(signature, _signature(secret, body)):
        raise CallbackError("This button is no longer valid.")

    return CallbackPayload(
        action=parts[0],
        arguments=tuple(parts[1:-1]),
    )
