from dataclasses import dataclass

from rosex.telegram.permissions import (
    cached_entry_has_right,
    is_administrator,
    is_owner,
    member_has_right,
    privileges_to_dict,
)
from rosex.telegram.registry import AdminRight


@dataclass
class Privileges:
    can_change_info: bool = False
    can_delete_messages: bool = False
    can_restrict_members: bool = False
    can_promote_members: bool = False
    can_pin_messages: bool = False
    can_manage_topics: bool = False


@dataclass
class Member:
    status: str
    privileges: Privileges | None = None


def test_owner_has_every_right() -> None:
    member = Member(status="ChatMemberStatus.OWNER")

    assert member_has_right(member, AdminRight.RESTRICT_MEMBERS)
    assert member_has_right(member, AdminRight.OWNER)
    assert is_owner(member.status)


def test_administrator_respects_individual_rights() -> None:
    member = Member(
        status="ChatMemberStatus.ADMINISTRATOR",
        privileges=Privileges(can_delete_messages=True),
    )

    assert member_has_right(member, AdminRight.DELETE_MESSAGES)
    assert not member_has_right(member, AdminRight.RESTRICT_MEMBERS)
    assert not member_has_right(member, AdminRight.OWNER)
    assert is_administrator(member.status)


def test_member_has_no_admin_rights() -> None:
    member = Member(status="ChatMemberStatus.MEMBER")

    assert not member_has_right(member, AdminRight.DELETE_MESSAGES)
    assert member_has_right(member, AdminRight.NONE)
    assert not is_administrator(member.status)


def test_cached_entry_matches_live_check() -> None:
    entry = {
        "status": "ChatMemberStatus.ADMINISTRATOR",
        "privileges": privileges_to_dict(
            Privileges(can_restrict_members=True)
        ),
    }

    assert cached_entry_has_right(entry, AdminRight.RESTRICT_MEMBERS)
    assert not cached_entry_has_right(entry, AdminRight.CHANGE_INFO)
    assert not cached_entry_has_right(None, AdminRight.CHANGE_INFO)
