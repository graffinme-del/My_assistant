"""Detect imperative/infinitive delete verbs, not past-tense narration.

Chat delete heuristics look for the substring «удали». That also matches
«удалил», «удалили», and «удалишь», so a status sentence such as
«я удалил документ 214» hard-deletes the file. English «deleted» has the
same problem.
"""

from __future__ import annotations

import re

_RU_DELETE_COMMAND = re.compile(
    r"(?<![а-яёa-z])(?:"
    r"удали(?:те|м)?|"
    r"удалить|"
    r"убери(?:те)?|"
    r"убрать|"
    r"стереть"
    r")(?![а-яёa-z])",
    flags=re.IGNORECASE,
)

_EN_DELETE_COMMAND = re.compile(
    r"\b(?:delete|remove|erase)\b",
    flags=re.IGNORECASE,
)

_NONCOMMAND_DELETE = re.compile(
    r"(?:"
    r"удалил(?:а|и|о)?|"
    r"удалишь|удалит|удалят|"
    r"удалён|удален(?:а|ы|о)?|"
    r"\b(?:deleted|deletes|removed|removes)\b"
    r")",
    flags=re.IGNORECASE,
)


def has_delete_command_verb(text: str) -> bool:
    """True when the message uses a delete command/infinitive, not past tense."""
    raw = text or ""
    return bool(_RU_DELETE_COMMAND.search(raw) or _EN_DELETE_COMMAND.search(raw))


def looks_like_noncommand_delete_narrative(text: str) -> bool:
    """True when the user is describing a deletion, not asking to perform one."""
    raw = (text or "").strip()
    if not raw:
        return False
    if has_delete_command_verb(raw):
        return False
    return bool(_NONCOMMAND_DELETE.search(raw))
