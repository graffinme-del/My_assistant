"""Bulk folder delete/move ignores a «за …» limiter and applies to every file.

«Удали все документы за <тема> в этой папке» and
«Перенеси все документы дела А40-… за <тема> в папку …» resolve the folder
and then delete or move every document in it. The words after «за» are not a
date filter and not a filename search. Refuse that command.
"""

from __future__ import annotations

import re

_QUOTED = re.compile(r"«[^»]*»|\"[^\"]*\"|'[^']*'")

# Stop a folder title before a later «за …» limiter. An unquoted title that
# itself contains «за» must be written in quotes, otherwise the limiter is
# indistinguishable from the title and the safe action is to refuse.
_HINT_END = r"(?=\s+за\s+|\s*[.!?:,;\n\u2014\u2013]|\s*$)"
_FOLDER_HINT = re.compile(
    r"(?:в|во)\s+отдельн(?:ую|ой)\s+папк[уеиоа]\s+.+?" + _HINT_END
    + r"|(?:в|во)\s+нов(?:ую|ой)\s+папк[уеиоа]\s+.+?" + _HINT_END
    + r"|создай(?:те)?\s+папк[уеиоа]\s+.+?" + _HINT_END
    + r"|(?:в|во)\s+папк[еиу]\s+.+?" + _HINT_END
    + r"|\bв\s+дело\s+.+?" + _HINT_END
    + r"|\bк\s+делу\s+.+?" + _HINT_END
    + r"|\bпо\s+делу\s+.+?" + _HINT_END
    + r"|\bв\s+этой\s+папк[а-яё]*"
    + r"|\bиз\s+этой\s+папк[а-яё]*"
    + r"|\bв\s+этом\s+деле\b"
    + r"|\bв\s+открыт[а-яё]*\s+папк[а-яё]*"
    + r"|\bв\s+текущ[а-яё]*\s+папк[а-яё]*"
    + r"|\bэто\s+дело\b",
    re.IGNORECASE,
)
_CASE_NUMBER = re.compile(r"[АAаa]\d{1,4}-\d{1,7}/\d{2,4}", re.IGNORECASE)
_ZA_SCOPE = re.compile(
    r"(?<![а-яёa-z-])за\s+"
    r"(\d{1,6}|[а-яёa-z][а-яёa-z0-9-]{1,80})"
    r"((?:\s+(?:\d{1,6}|[а-яёa-z0-9-]{2,})){0,6})",
    re.IGNORECASE,
)


def looks_like_bulk_mutation_with_za_scope(text: str) -> bool:
    """Delete or move of documents that also names an unapplied «за …» scope."""
    if not leftover_za_scope(text):
        return False
    low = (text or "").lower().replace("ё", "е")
    has_action = any(
        k in low
        for k in (
            "удали",
            "удалить",
            "стереть",
            "убери",
            "убрать",
            "перенеси",
            "перенести",
            "перемести",
            "собери",
            "соберите",
        )
    )
    has_docs = any(k in low for k in ("документ", "файл", "pdf", "материал"))
    return has_action and has_docs


def leftover_za_scope(text: str) -> str | None:
    """Scope after «за» that bulk folder actions do not apply. None if absent."""
    raw = (text or "").replace("ё", "е").replace("Ё", "Е")
    masked = _QUOTED.sub(" ", raw)
    masked = _FOLDER_HINT.sub(" ", masked)
    masked = _CASE_NUMBER.sub(" ", masked)
    match = _ZA_SCOPE.search(masked)
    if not match:
        return None
    scope = " ".join(f"{match.group(1)}{match.group(2) or ''}".split()).strip()
    return scope or None


def bulk_za_scope_block_message(scope: str) -> str:
    shown = " ".join((scope or "").split())
    return (
        f"Уточнение «за {shown}» не отбирает файлы. "
        "Команда над всей папкой с таким уточнением остановлена, "
        "чтобы не стереть и не перенести каждый файл.\n"
        "Если нужно обработать всю папку, повторите команду без «за …». "
        "Иначе укажите номера: «удали документ 214»."
    )
