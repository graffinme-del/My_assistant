"""Detect imperative/infinitive delete verbs used as chat commands.

Substring checks such as ``\"удали\" in text`` also match future, hortative, and
past forms (``удалим``, ``удалишь``, ``удалили``) and English past tense
``deleted``. Those are not commands, but the chat delete and duplicate-cleanup
paths hard-delete files when they match.
"""

from __future__ import annotations

import re

# Command forms only. Do not add conjugated non-imperatives (удалим, удалит, удалили).
_RU_DELETE_COMMAND = re.compile(
    r"\b(?:удали|удалите|удалить|убери|уберите|убрать|стереть)\b",
    flags=re.IGNORECASE,
)
_EN_DELETE_COMMAND = re.compile(
    r"\b(?:delete|deletes|remove|removes|erase)\b",
    flags=re.IGNORECASE,
)
_RU_CLEANUP_EXECUTE = re.compile(
    r"\b(?:удали|удалите|удалить|убери|уберите|убрать|почисти|почистите)\b",
    flags=re.IGNORECASE,
)


def has_document_delete_command_verb(text: str) -> bool:
    """True when the message uses a delete command verb, not a conjugated narrative form."""
    raw = text or ""
    return bool(_RU_DELETE_COMMAND.search(raw) or _EN_DELETE_COMMAND.search(raw))


def has_duplicate_cleanup_execute_verb(text: str) -> bool:
    """True when duplicate-cleanup phrasing is an execute command, not a preview."""
    raw = text or ""
    if _RU_CLEANUP_EXECUTE.search(raw):
        return True
    lowered = raw.lower()
    return "выполни удаление" in lowered or "да, удали" in lowered
