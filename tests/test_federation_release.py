from rosex.services.federations import export_fed_bans_jsonl, parse_fban_import


class Ban:
    fed_id = "fed"
    user_id = 123
    first_name = "Ada"
    last_name = "Lovelace"
    username = "ada"
    reason = "spam"


def test_jsonl_fban_export_and_import() -> None:
    file = export_fed_bans_jsonl([Ban()])
    rows = parse_fban_import(file.getvalue(), file.name)

    assert rows == [
        {
            "user_id": 123,
            "first_name": "Ada",
            "last_name": "Lovelace",
            "user_name": "ada",
            "reason": "spam",
        }
    ]
