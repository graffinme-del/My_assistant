"""Refuse destructive chat when the user is prohibiting or declining the action.

Heuristics match infinitives such as «удалить» / «перенести» as commands, so
«удалить документ 214 не надо» hard-deletes the file and
«не надо было удалить все документы в этой папке» wipes the open case.
"""

from __future__ import annotations

import re

_RU_VERB = (
    r"(?:удал|убр|убер|стер|сотр|очист|перенес|перемест|перемещ|перенос|"
    r"объедин|соедин|собер|разлож|почист|слей|смерж)"
)

_PAST_OBLIGATION = re.compile(
    r"(?:"
    r"(?<![а-яёa-z])не\s+(?:надо|нужно|следует|стоит)\s+было\s+"
    + _RU_VERB
    + r"|"
    r"(?<![а-яёa-z])не\s+(?:следовало|стоило)\s+"
    + _RU_VERB
    + r"|"
    r"(?<![а-яёa-z])нельзя\s+было\s+"
    + _RU_VERB
    + r")",
    flags=re.IGNORECASE,
)

_PROHIBITION = re.compile(
    r"(?<![а-яёa-z])(?:запрещено|запрещается|запрещаю)\s+(?:[а-яё]+\s+){0,4}"
    + _RU_VERB,
    flags=re.IGNORECASE,
)

_EXPLICIT_REFUSAL = re.compile(
    r"(?:"
    r"(?<![а-яёa-z])(?:я\s+|мы\s+)?отказыва(?:юсь|емся)\s+"
    + _RU_VERB
    + r"|"
    r"\bi\s+refuse\s+to\s+(?:delete|remove|erase|move|merge)\b"
    r")",
    flags=re.IGNORECASE,
)

_TRAILING_REFUSAL = re.compile(
    r"(?<![а-яёa-z])не\s+(?:надо|нужно|стоит|следует)"
    r"(?:\s*,?\s*(?:пожалуйста|спасибо))?"
    r"\s*[.!?…]*\s*$",
    flags=re.IGNORECASE,
)

_RELATIVE_TRAILING = re.compile(
    r"(?:котор\w*|что|чего|кого)\s+не\s+(?:надо|нужно|стоит|следует)"
    r"(?:\s+\S+){0,4}\s*[.!?…]*\s*$",
    flags=re.IGNORECASE,
)

_DESTRUCTIVE_VERB = re.compile(_RU_VERB + r"|\b(?:delete|remove|erase|move|merge)\b", flags=re.IGNORECASE)


def looks_like_refused_destructive_chat(text: str) -> bool:
    """True when the user is refusing, prohibiting, or regretting a destructive action."""
    raw = (text or "").replace("ё", "е").replace("Ё", "Е").strip()
    if not raw:
        return False
    if _PAST_OBLIGATION.search(raw) or _PROHIBITION.search(raw) or _EXPLICIT_REFUSAL.search(raw):
        return True
    if not _DESTRUCTIVE_VERB.search(raw):
        return False
    if _RELATIVE_TRAILING.search(raw):
        return False
    return bool(_TRAILING_REFUSAL.search(raw))
