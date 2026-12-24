"""Refuse destructive chat when the user is deliberating, hesitating, or only describing intent.

Heuristics match infinitives such as «удалить» as commands, so advice questions
(«стоит удалить документ 214»), hesitation («боюсь удалить документ 214»),
past intention («хотел удалить документ 214»), and purpose clauses
(«чтобы удалить документ 214») hard-delete the file.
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

_DELIBERATIVE = re.compile(
    r"(?:"
    r"(?<![а-яёa-z])стоит\s+(?:ли\s+)?" + _RU_VERB
    + r"|"
    r"(?<![а-яёa-z])(?:боюсь|страшно|опасно|рано)\s+" + _RU_VERB
    + r"|"
    r"(?<![а-яёa-z])не\s+решаюсь\s+" + _RU_VERB
    + r"|"
    r"(?<![а-яёa-z])сомнева(?:юсь|емся)\s+" + _RU_VERB
    + r"|"
    r"(?<![а-яёa-z])не\s+уверен\w*(?:\s+\S+){0,6}\s+" + _RU_VERB
    + r"|"
    r"(?<![а-яёa-z])не\s+рекоменду(?:ется|ю|ем)\s+" + _RU_VERB
    + r"|"
    r"(?<![а-яёa-z])не\s+советую\s+" + _RU_VERB
    + r"|"
    r"(?<![а-яёa-z])хотел(?:а|и|о)?\s+" + _RU_VERB
    + r"|"
    r"(?<![а-яёa-z])чтобы\s+" + _RU_VERB
    + r"|"
    r"\b(?:i\s+)?wanted\s+to\s+" + _EN_VERB + r"\b"
    r"|"
    r"\bafraid\s+to\s+" + _EN_VERB + r"\b"
    r"|"
    r"\bshould\s+we\s+" + _EN_VERB + r"\b"
    r")",
    flags=re.IGNORECASE,
)

_EXAMPLE_PREFIX = re.compile(
    r"^\s*(?:пример|например|инструкция)\b",
    flags=re.IGNORECASE,
)


def looks_like_deliberative_or_hesitant_destructive_chat(text: str) -> bool:
    """True when the user is asking, hesitating, or citing an example, not commanding."""
    raw = (text or "").replace("ё", "е").replace("Ё", "Е").strip()
    if not raw:
        return False
    if not _DESTRUCTIVE_VERB.search(raw):
        return False
    if _DELIBERATIVE.search(raw):
        return True
    return bool(_EXAMPLE_PREFIX.search(raw))
