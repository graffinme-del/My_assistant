"""Refuse chat mutations when the user negated the destructive verb.

«не удали документ 214» still contains «удали» and a document id, so the
delete heuristic hard-deletes the file. The same substring match wipes a
folder, moves every document, or merges cases after «не перенеси» /
«не объедини».
"""

from __future__ import annotations

import re

_NEGATED_DESTRUCTIVE = re.compile(
    r"(?:"
    r"(?<![а-яёa-z])не\s+(?:надо\s+|нужно\s+|следует\s+|стоит\s+)?"
    r"(?:"
    r"удал(?:и|яй|ите|ить|ять)|"
    r"убер(?:и|ите)|убир(?:ай|айте|ать)|"
    r"сотр(?:и|ите)|стереть|"
    r"очист(?:и|ите|ить)|"
    r"перенес(?:и|ите|ти)|перенос(?:и|ите|ить)|"
    r"перемест(?:и|ите|ить)|перемеща(?:й|йте|ть)|"
    r"объедин(?:и|ите|ить|яй|яйте|ять)|"
    r"соедин(?:и|ите|ить)|"
    r"слей|слейте|смержи|"
    r"подтверд(?:и|ите|ить)"
    r")"
    r"|"
    r"(?<![а-яёa-z])нельзя\s+"
    r"(?:удал(?:ить|ять)|убрать|переносить|перемещать|объединять)"
    r"|"
    r"\b(?:do\s+not|don't|dont|never)\s+(?:delete|remove|erase|move|merge)\b"
    r")",
    re.IGNORECASE,
)


def looks_like_negated_destructive_chat_command(text: str) -> bool:
    """True when the message tells the assistant not to delete, move, or merge."""
    raw = (text or "").replace("ё", "е").replace("Ё", "Е")
    return bool(_NEGATED_DESTRUCTIVE.search(raw))
