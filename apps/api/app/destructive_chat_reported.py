"""Refuse destructive chat when the user is reporting, planning, or timing an action.

Heuristics match infinitives such as «удалить» / «перенести» as commands, so
«суд просит удалить документ 214» hard-deletes the file,
«когда удалить документ 214» does the same, and
«суд просит перенести все документы дела … в папку …» immediately moves every file.
"""

from __future__ import annotations

import re

_RU_VERB = (
    r"(?:удал|убр|убер|стер|сотр|очист|перенес|перемест|перемещ|перенос|"
    r"объедин|соедин|собер|разлож|почист|слей|смерж)"
)

_EN_VERB = r"(?:delete|remove|erase|move|merge)"

_DESTRUCTIVE_VERB = re.compile(
    _RU_VERB + r"|\b" + _EN_VERB + r"\b",
    flags=re.IGNORECASE,
)

_WHEN_QUESTION = re.compile(
    r"(?:"
    r"(?:^|[.!?]\s*)когда\s+(?:мне\s+|нам\s+)?(?:нужно\s+|надо\s+|можно\s+|следует\s+)?"
    + _RU_VERB
    + r"|"
    r"\bwhen\s+(?:should\s+(?:i|we)\s+|to\s+)?"
    + _EN_VERB
    + r"\b"
    r")",
    flags=re.IGNORECASE,
)

_TEMPORAL_CLAUSE = re.compile(
    r"(?:"
    r"(?<![а-яёa-z])(?:прежде\s+чем|перед\s+тем,?\s+как|до\s+того,?\s+как)\s+"
    + _RU_VERB
    + r"|"
    r"\bbefore\s+(?:i\s+|we\s+)?(?:deleting|delete|removing|remove|moving|move|merging|merge)\b"
    r")",
    flags=re.IGNORECASE,
)

_PLANNING = re.compile(
    r"(?:"
    r"(?<![а-яёa-z])(?:я\s+|мы\s+)?(?:планирую|планируем|собираюсь|собираемся|думаю|думаем)\s+"
    r"(?:\S+\s+){0,2}"
    + _RU_VERB
    + r"|"
    r"\b(?:i(?:'m| am)\s+)?(?:plan(?:ning)?|going)\s+to\s+"
    + _EN_VERB
    + r"\b"
    r")",
    flags=re.IGNORECASE,
)

_REPORTED = re.compile(
    r"(?:"
    r"(?<![а-яёa-z])(?:суд|судья|арбитраж\w*|истец|ответчик|оппонент)\s+"
    r"(?:просит|просят|требует|требуют|велел(?:а|и|о)?|сказал(?:а|и|о)?|указал(?:а|и|о)?)\s+"
    r"(?:\S+\s+){0,4}"
    + _RU_VERB
    + r"|"
    r"(?<!клиент )(?<![а-яёa-z])(?:просит|просят|требует|требуют|велел(?:а|и|о)?|сказано|написано)\s+"
    r"(?:\S+\s+){0,3}"
    + _RU_VERB
    + r"|"
    r"\b(?:the\s+)?(?:court|judge)\s+(?:asks?|asked|requires?|required|told)\s+"
    r"(?:us\s+|me\s+)?to\s+"
    + _EN_VERB
    + r"\b"
    r")",
    flags=re.IGNORECASE,
)


def looks_like_reported_or_planned_destructive_chat(text: str) -> bool:
    """True when the user is reporting, planning, or asking when to act, not commanding."""
    raw = (text or "").replace("ё", "е").replace("Ё", "Е").strip()
    if not raw:
        return False
    if not _DESTRUCTIVE_VERB.search(raw):
        return False
    return bool(
        _WHEN_QUESTION.search(raw)
        or _TEMPORAL_CLAUSE.search(raw)
        or _PLANNING.search(raw)
        or _REPORTED.search(raw)
    )
