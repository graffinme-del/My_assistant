"""Parse document ids from a delete command.

«удали документ 214» and «удали документы 214 и 287» are ids.
«удали документы 12,5%», «100 представительских» and «214-й …» are an amount
or an ordinal, not an id. Treating them as ids deletes the wrong files.
"""

from __future__ import annotations

import re

_BRACKET_ID = re.compile(r"\[(\d+)\]")
_DOC_PREFIX_ID = re.compile(r"\bdoc[.:]?\s*(\d+)\b", re.IGNORECASE)
_ID_LIST = re.compile(
    r"(?:документы?|файлы?)(?:\s+(?:с\s+)?id|\s+№|\s+#)?\s*[:.]?\s*([\d\s,;и]+)",
    re.IGNORECASE,
)
_SINGLE_ID = re.compile(
    r"(?:документ|файл)\s*(?:№|#)?\s*(\d+)\b",
    re.IGNORECASE,
)
_DECIMAL_CHUNK = re.compile(r"\d+,\d+")
_FOLDER_TAIL = re.compile(r"(?:и\s+)?папк", re.IGNORECASE)
_WORD = re.compile(r"[a-zа-яё]+", re.IGNORECASE)
_POLITE = frozenset({"пожалуйста", "плиз", "please", "спасибо"})
_ORDINAL_WORD = frozenset(
    {"й", "ый", "ий", "го", "ого", "ое", "ее", "ом", "ем", "ых", "их", "ым", "им", "ой", "ая", "ую"}
)


_QUOTED_PHRASE = re.compile(r'"([^"]+)"|«([^»]+)»')


def keep_explicit_delete_hints(text: str, hints: list[str]) -> list[str]:
    """Drop an unquoted one-word hint.

    «удали документы для представительского» otherwise ILIKE-matches that word
    in every folder and hard-deletes the hits. A quoted phrase or two or more
    words stays, including «по Вартанов Эмиль».
    """
    quoted = set()
    for a, b in _QUOTED_PHRASE.findall(text or ""):
        v = (a or b).strip().lower().replace("ё", "е")
        if v:
            quoted.add(v)
    kept: list[str] = []
    for hint in hints:
        raw = (hint or "").strip()
        if not raw:
            continue
        words = re.findall(r"[a-zа-яё]{3,}", raw, flags=re.IGNORECASE)
        if len(words) >= 2 or raw.lower().replace("ё", "е") in quoted:
            kept.append(hint)
    return kept


def parse_document_ids_for_delete_command(text: str) -> list[int]:
    raw = text or ""
    ids = [int(x) for x in _BRACKET_ID.findall(raw)]
    ids.extend(int(x) for x in _DOC_PREFIX_ID.findall(raw))
    if ids:
        return sorted(set(ids))

    listed = _ID_LIST.search(raw)
    if listed and _id_chunk_is_explicit_list(listed.group(1), raw[listed.end() :]):
        return sorted({int(x) for x in re.findall(r"\d+", listed.group(1))})

    single = _SINGLE_ID.search(raw)
    if single and not _tail_blocks_single_id(raw[single.end() :]):
        return [int(single.group(1))]
    return []


def _id_chunk_is_explicit_list(chunk: str, remainder: str) -> bool:
    compact = (chunk or "").strip()
    if not re.search(r"\d", compact):
        return False
    if _DECIMAL_CHUNK.fullmatch(compact):
        return False
    if _tail_blocks_single_id(remainder):
        return False
    return _list_tail_has_no_extra_words(remainder)


def _normalized_tail(remainder: str) -> str:
    return re.sub(r"^[\s.!?…:]+", "", (remainder or "").lstrip())


def _tail_blocks_single_id(remainder: str) -> bool:
    """Ordinal suffix, percent, or decimal fraction after the number."""
    rest = (remainder or "").lstrip()
    if rest.startswith("-") or rest.startswith("%"):
        return True
    if re.match(r"^,\d", rest):
        return True
    words = _WORD.findall(_normalized_tail(rest))
    return bool(words) and words[0].lower().replace("ё", "е") in _ORDINAL_WORD


def _list_tail_has_no_extra_words(remainder: str) -> bool:
    """A list of ids may end the command, name the containing folder, or add politeness.

    A following noun («100 представительских», «12 пени») is a quantity, not an id list.
    """
    rest = _normalized_tail(remainder)
    if not rest:
        return True
    if rest.startswith("-") or rest.startswith("%"):
        return False
    if _FOLDER_TAIL.match(rest):
        return True
    words = [w.lower().replace("ё", "е") for w in _WORD.findall(rest)]
    return bool(words) and all(w in _POLITE for w in words)
