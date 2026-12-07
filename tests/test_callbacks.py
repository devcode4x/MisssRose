import pytest

from rosex.telegram.callbacks import (
    CallbackError,
    decode_callback,
    encode_callback,
)

SECRET = "1234567890:test-token"


def test_round_trip() -> None:
    payload = encode_callback(SECRET, "rmwarn", 4821)
    decoded = decode_callback(SECRET, payload)

    assert decoded.action == "rmwarn"
    assert decoded.arguments == ("4821",)


def test_rejects_tampered_payload() -> None:
    payload = encode_callback(SECRET, "rmwarn", 4821)
    tampered = payload.replace("4821", "4822")

    with pytest.raises(CallbackError):
        decode_callback(SECRET, tampered)


def test_rejects_other_secret() -> None:
    payload = encode_callback(SECRET, "rmwarn", 1)

    with pytest.raises(CallbackError):
        decode_callback("another-token", payload)


def test_payload_fits_telegram_limit() -> None:
    payload = encode_callback(SECRET, "rmwarn", 9_223_372_036_854_775_807)

    assert len(payload.encode("utf-8")) <= 64


def test_rejects_separator_in_arguments() -> None:
    with pytest.raises(CallbackError):
        encode_callback(SECRET, "rmwarn", "bad:value")
