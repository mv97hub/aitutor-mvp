"""Blank child lines and unreadable tutor replies."""

from app.item_reply import SAY_THAT_AGAIN, reply_is_unreadable


def test_unreadable_replies_are_blank_or_dots() -> None:
    assert reply_is_unreadable("")
    assert reply_is_unreadable("   ")
    assert reply_is_unreadable("...")
    assert reply_is_unreadable("…")
    assert not reply_is_unreadable("The surprise one hurts more.")
    assert SAY_THAT_AGAIN == "Say that again?"
