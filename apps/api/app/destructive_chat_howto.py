"""Detect how-to / interrogative chat about destructive actions.

Chat heuristics match destructive verbs as substrings, so a question such as
«как удалить документ 214» is treated as the command and hard-deletes the file.
"""

from __future__ import annotations

import re

_INTERROGATIVE_PREFIX = re.compile(
    r"^\s*(?:"
    r"как\b|"
    r"каким\s+образом\b|"
    r"можно\s+ли\b|"
    r"нужно\s+ли\b|"
    r"надо\s+ли\b|"
    r"стоит\s+ли\b|"
    r"подскажи(?:те)?\b|"
    r"расскажи(?:те)?\b|"
    r"объясни(?:те)?\b|"
    r"что\s+будет[,]?\s+если\b|"
    r"что\s+произойд[её]т[,]?\s+если\b|"
    r"почему\b|"
    r"зачем\b|"
    r"how\s+(?:to|do|can|should)\b|"
    r"can\s+i\b|"
    r"should\s+i\b|"
    r"what\s+(?:happens|would\s+happen)\s+if\b"
    r")",
    flags=re.IGNORECASE,
)

_HOWTO_INLINE = re.compile(
    r"(?:"
    r"\bкак\s+(?:мне\s+)?(?:удалить|убрать|стереть|перенести|переместить|объединить)|"
    r"\bhow\s+to\s+(?:delete|remove|erase|move|merge)"
    r")",
    flags=re.IGNORECASE,
)

_DESTRUCTIVE_VERB = re.compile(
    r"(?:"
    r"удал|"
    r"убер|"
    r"убра|"
    r"стер|"
    r"сотр|"
    r"перенес|"
    r"перемест|"
    r"объедин|"
    r"соедин|"
    r"слей|"
    r"смерж|"
    r"собер|"
    r"отсортир|"
    r"разлож|"
    r"консолид|"
    r"очист|"
    r"почист|"
    r"\b(?:delete|remove|erase|move|merge)\b"
    r")",
    flags=re.IGNORECASE,
)


def looks_like_howto_or_question_destructive_chat(text: str) -> bool:
    """True when the user is asking about a destructive action, not requesting it."""
    raw = (text or "").strip()
    if not raw:
        return False
    if not _DESTRUCTIVE_VERB.search(raw):
        return False
    if _INTERROGATIVE_PREFIX.search(raw):
        return True
    if _HOWTO_INLINE.search(raw):
        return True
    return False
