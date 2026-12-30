"""Decide whether an incoming upload is a true duplicate of a stored document.

Filename plus a 4000-character text prefix is not enough: `.doc` / audio / video
extracts are empty, and long court PDFs often share a caption. Distinct files
with the same name were skipped and never attached to the case.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

STORED_EXTRACTED_TEXT_LIMIT = 60000


def normalize_filename_key(filename: str) -> str:
    return re.sub(r"\s+", " ", (filename or "").strip().lower())


def normalize_extracted_text_key(extracted_text: str) -> str:
    return re.sub(r"\s+", " ", (extracted_text or "").strip().lower())[:STORED_EXTRACTED_TEXT_LIMIT]


def sha256_file(path: Path | None) -> str | None:
    if path is None or not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def documents_match_as_duplicate(
    *,
    existing_filename: str,
    existing_text: str,
    existing_sha256: str | None,
    incoming_filename: str,
    incoming_text: str,
    incoming_sha256: str | None,
) -> bool:
    if normalize_filename_key(existing_filename) != normalize_filename_key(incoming_filename):
        return False
    existing_key = normalize_extracted_text_key(existing_text)
    incoming_key = normalize_extracted_text_key(incoming_text)
    if existing_key or incoming_key:
        return bool(existing_key) and existing_key == incoming_key
    return bool(existing_sha256 and incoming_sha256 and existing_sha256 == incoming_sha256)
