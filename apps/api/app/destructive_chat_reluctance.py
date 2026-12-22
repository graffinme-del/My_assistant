"""Refuse destructive chat when the user is declining or only hypothesizing.

Heuristics match infinitives such as «удалить» / «перенести» as commands, so
«не хочу удалить документ 214» hard-deletes the file and
«не хочу перенести все документы дела … в папку …» immediately moves every file.
"""

from __future__ import annotations

import re

_RU_VERB = (
    r"(?:удал|убр|убер|стер|сотр|очист|перенес|перемест|перемещ|"
    r"объедин|соедин|собер|разлож|почист)"
)

_RELUCTANT = re.compile(
    r"(?:"
    r"(?<![а-яёa-z])(?:я\s+|мы\s+)?не\s+"
    r"(?:хочу|хотим|буду|будем|собираюсь|собираемся)\s+"
    + _RU_VERB
    + r"|"
    r"(?<![а-яёa-z])лучше\s+не\s+"
    + _RU_VERB
    + r"|"
    r"\b(?:i\s+)?(?:don't|do not|dont)\s+want\s+to\s+"
    r"(?:delete|remove|erase|move|merge)\b"
    r"|"
    r"\bi(?:'m| am) not going to (?:delete|remove|erase|move|merge)\b"
    r")",
    flags=re.IGNORECASE,
)

_HYPOTHETICAL = re.compile(
    r"(?:"
    r"(?<![а-яёa-z])если\s+(?:я\s+|мы\s+)?"
    + _RU_VERB
    + r"|"
    r"\bif\s+(?:i|we)\s+(?:delete|remove|erase|move|merge)\b"
    r")",
    flags=re.IGNORECASE,
)


def looks_like_reluctant_or_hypothetical_destructive_chat(text: str) -> bool:
    """True when the user is refusing or only discussing a destructive action."""
    raw = (text or "").replace("ё", "е").replace("Ё", "Е").strip()
    if not raw:
        return False
    return bool(_RELUCTANT.search(raw) or _HYPOTHETICAL.search(raw))
