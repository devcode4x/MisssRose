from rosex.services.import_export import EXPORT_VERSION, _checksum, validate_export


def test_export_checksum_validates() -> None:
    payload = {
        "version": EXPORT_VERSION,
        "chat_id": -100,
        "modules": ["settings"],
        "tables": {},
    }
    payload["checksum"] = _checksum(payload)
    validate_export(payload)


def test_export_checksum_rejects_tampering() -> None:
    payload = {
        "version": EXPORT_VERSION,
        "chat_id": -100,
        "modules": ["settings"],
        "tables": {},
    }
    payload["checksum"] = _checksum(payload)
    payload["chat_id"] = -200
    try:
        validate_export(payload)
    except ValueError as error:
        assert "checksum" in str(error)
    else:
        raise AssertionError("tampered export accepted")
