from rosex.services.import_export import EXPORT_VERSION, SUPPORTED_MODULES, _checksum, validate_export


def test_export_version_is_current() -> None:
    assert EXPORT_VERSION == 3


def test_supported_modules_include_all_non_federation_group_modules() -> None:
    assert {
        "settings",
        "rules",
        "greetings",
        "notes",
        "filters",
        "locks",
        "blocklists",
        "antiflood",
        "antiraid",
        "captcha",
        "cleaning",
        "topics",
        "languages",
        "approvals",
        "warnings",
        "disabling",
        "logging",
        "purges",
    } <= set(SUPPORTED_MODULES)


def test_checksum_validation() -> None:
    payload = {
        "version": EXPORT_VERSION,
        "modules": ["settings"],
        "chat_id": -100,
        "tables": {},
    }
    payload["checksum"] = _checksum(payload)

    validate_export(payload)


def test_checksum_rejects_tampering() -> None:
    payload = {
        "version": EXPORT_VERSION,
        "modules": ["settings"],
        "chat_id": -100,
        "tables": {},
    }
    payload["checksum"] = _checksum(payload)
    payload["chat_id"] = -200

    try:
        validate_export(payload)
    except ValueError as error:
        assert "checksum" in str(error)
    else:
        raise AssertionError("tampered export was accepted")
