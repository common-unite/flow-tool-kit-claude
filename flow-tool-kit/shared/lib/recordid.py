"""A Salesforce record Id's two spellings: 15 characters where capitals count, and 18 with three more that say which of them are capitals.
Python 3 standard library only."""
from __future__ import annotations

ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ012345"


def ending(record_id: str) -> str:
    """The three characters that make an 18-character Id of these first 15."""
    return "".join(ALPHABET[sum(1 << i for i, c in enumerate(str(record_id)[at:at + 5]) if "A" <= c <= "Z")] for at in (0, 5, 10))


def to_18(record_id: str) -> str:
    return str(record_id)[:15] + ending(record_id)
