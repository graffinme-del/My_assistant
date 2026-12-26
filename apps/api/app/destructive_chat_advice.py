"""Refuse destructive chat when the user is advising, regretting, or quoting an instruction.

Heuristics match infinitives such as «удалить» / «перенести» as commands, so
«надо было удалить документ 214» hard-deletes the file,
«рекомендую удалить документ 214» does the same, and
«определение суда: удалить документ 214» treats pasted ruling text as a command.
"""

from __future__ import annotations

import re

_RU_VERB = (
    r"(?:удал|убр|убер|стер|сотр|очист|перенес|перемест|перемещ|перенос|"
    r"объедин|соедин|собер|разлож|почист|слей|смерж)"
)

_EN_VERB = r"(?:delete|remove|erase|move|merge)"

_EN_VERB_ANY = r"(?:delete|deleted|remove|removed|erase|erased|move|moved|merge|merged)"

_DESTRUCTIVE_VERB = re.compile(
    _RU_VERB + r"|\b" + _EN_VERB_ANY + r"\b",
    flags=re.IGNORECASE,
)

_PAST_OBLIGATION = re.compile(
    r"(?:"
    r"(?<![а-яёa-z])(?:надо|нужно|необходимо)\s+было\s+"
    + _RU_VERB
    + r"|"
    r"(?<![а-яёa-z])(?:следовало|стоило|пришлось)\s+"
    + _RU_VERB
    + r"|"
    r"(?<![а-яёa-z])(?:забыл(?:а|и)?|не\s+успел(?:а|и)?)\s+"
    + _RU_VERB
    + r"|"
    r"\b(?:should|ought\s+to|had)\s+have\s+"
    + _EN_VERB_ANY
    + r"\b"
    r")",
    flags=re.IGNORECASE,
)

_ADVICE = re.compile(
    r"(?:"
    r"(?<![а-яёa-z])(?:рекомендую|рекомендуем|советую|советуем)\s+"
    r"(?:\S+\s+){0,2}"
    + _RU_VERB
    + r"|"
    r"(?<![а-яёa-z])(?:юрист|адвокат)\s+(?:советует|рекомендует)\s+"
    r"(?:\S+\s+){0,2}"
    + _RU_VERB
    + r"|"
    r"\b(?:i\s+)?recommend(?:s|ed)?\s+(?:to\s+)?"
    + _EN_VERB
    + r"\b"
    r")",
    flags=re.IGNORECASE,
)

_QUOTED_OR_PASTED = re.compile(
    r"(?:"
    r"(?<![а-яёa-z])(?:он|она|они)\s+сказал(?:а|и|о)?\s+"
    r"(?:\S+\s+){0,3}"
    + _RU_VERB
    + r"|"
    r"(?<![а-яёa-z])(?:написал(?:а|и|о)?|пишут|пишет)\s+"
    r"(?:\S+\s+){0,3}"
    + _RU_VERB
    + r"|"
    r"(?<![а-яёa-z])(?:определени\w*|постановлени\w*|решени\w*)\s*(?:суда)?\s*[:\-]?\s*"
    r"(?:\S+\s+){0,4}"
    + _RU_VERB
    + r"|"
    r"\b(?:he|she|they)\s+said\s+(?:to\s+)?"
    + _EN_VERB
    + r"\b"
    r")",
    flags=re.IGNORECASE,
)

_HYPOTHETICAL = re.compile(
    r"(?:"
    r"(?<![а-яёa-z])(?:допустим|предположим)\s*[,]?\s+"
    r"(?:\S+\s+){0,3}"
    + _RU_VERB
    + r"|"
    r"\b(?:suppose|assuming)\s+(?:we\s+|i\s+)?"
    + _EN_VERB
    + r"\b"
    r")",
    flags=re.IGNORECASE,
)


def looks_like_advice_or_quoted_destructive_chat(text: str) -> bool:
    """True when the user is advising, regretting, quoting, or hypothesizing, not commanding."""
    raw = (text or "").replace("ё", "е").replace("Ё", "Е").strip()
    if not raw:
        return False
    if not _DESTRUCTIVE_VERB.search(raw):
        return False
    return bool(
        _PAST_OBLIGATION.search(raw)
        or _ADVICE.search(raw)
        or _QUOTED_OR_PASTED.search(raw)
        or _HYPOTHETICAL.search(raw)
    )
