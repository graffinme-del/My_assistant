"""Representation chat must not wipe a folder or delete the wrong document.

Pre-fix, handle_delete_documents_chat treated «все документы» plus «в этой
папке» (or «текущ» / «открыт», or a case number) as delete-every-file.
«для представительства» is a PDF-text hint, so «удали документы для
представительства» deleted every file whose name or text contained that
word. «по законному представительству» is a two-word hint and did the same.
parse_document_ids_for_delete_command read «1-е представительство» as
document id 1.

A folder titled «Представительство» is not this guard. «без
представительства» is not this guard. «представитель», «представительница»,
«уполномоченный представитель», and «доверенный представитель» are not
this guard. «представительственный» and «представительствовать» are not
this guard.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from app.calendar_representation import (
    DELETE_REFUSED_REPLY,
    MOVE_REFUSED_REPLY,
    looks_like_representation_scoped_document_request,
    mask_representation_ordinals,
    representation_blocks_bulk_document_mutation,
)


def _parse_ids_like_main(text: str) -> list[int]:
    raw = text or ""
    ids = [int(x) for x in re.findall(r"\[(\d+)\]", raw)]
    ids.extend(int(x) for x in re.findall(r"(?i)\bdoc[.:]?\s*(\d+)\b", raw))
    if ids:
        return sorted(set(ids))
    safe = mask_representation_ordinals(raw)
    m = re.search(
        r"(?:документы?|файлы?)(?:\s+(?:с\s+)?id|\s+№|\s+#)?\s*[:.]?\s*([\d\s,;и]+)",
        safe,
        flags=re.IGNORECASE,
    )
    if m:
        return sorted({int(x) for x in re.findall(r"\d+", m.group(1))})
    m2 = re.search(r"(?:документ|файл)\s*(?:№|#)?\s*(\d+)\b", safe, flags=re.IGNORECASE)
    if m2:
        return [int(m2.group(1))]
    return []


def _pre_fix_parse_ids(text: str) -> list[int]:
    raw = text or ""
    ids = [int(x) for x in re.findall(r"\[(\d+)\]", raw)]
    ids.extend(int(x) for x in re.findall(r"(?i)\bdoc[.:]?\s*(\d+)\b", raw))
    if ids:
        return sorted(set(ids))
    m = re.search(
        r"(?:документы?|файлы?)(?:\s+(?:с\s+)?id|\s+№|\s+#)?\s*[:.]?\s*([\d\s,;и]+)",
        text or "",
        flags=re.IGNORECASE,
    )
    if m:
        return sorted({int(x) for x in re.findall(r"\d+", m.group(1))})
    m2 = re.search(r"(?:документ|файл)\s*(?:№|#)?\s*(\d+)\b", text or "", flags=re.IGNORECASE)
    if m2:
        return [int(m2.group(1))]
    return []


def _wants_all(text: str) -> bool:
    low = (text or "").lower()
    return any(
        w in low
        for w in (
            "все документ",
            "все файлы",
            "всех документ",
            "всех файлов",
            "каждый документ",
            "каждый файл",
        )
    )


def _pre_fix_selects_active_folder(text: str) -> bool:
    """Current main treats these substrings as the open folder once wants_all is true."""
    low = (text or "").lower()
    return _wants_all(text) and any(
        p in low for p in ("этой папк", "текущ", "открыт", "в этой", "из этой", "это дело")
    )


def _pre_fix_dlya_hint(text: str) -> str | None:
    """Tail of «для <phrase>». One word is enough and is searched across PDFs."""
    m = re.search(
        r"(?:для|по\s+фио)\s+([А-Яа-яЁёA-Za-z][А-Яа-яЁёA-Za-z'\-]*(?:\s+[А-Яа-яЁёA-Za-z][А-Яа-яЁёA-Za-z'\-]*){0,6})",
        text or "",
        flags=re.IGNORECASE,
    )
    if not m:
        return None
    return m.group(1).strip()


def _pre_fix_pdf_hint(text: str) -> str | None:
    """Tail of «по <phrase>» that needs at least two words."""
    m2 = re.search(
        r"(?<![а-яё])по\s+(?!делу\b)([А-Яа-яЁё][А-Яа-яЁё'\-]*(?:\s+[А-Яа-яЁё][А-Яа-яЁё'\-]*){1,6})"
        r"(?:\s*[!?.…]*)?(?:\s*$|\n)",
        text or "",
        flags=re.IGNORECASE,
    )
    if not m2:
        return None
    return m2.group(1).strip()


class RepresentationFolderWipeTest(unittest.TestCase):
    def test_pre_fix_folder_phrase_selects_active_case(self) -> None:
        samples = (
            "удали все документы за представительство в этой папке",
            "удали все документы по представительству в этой папке",
            "удали все документы о представительстве в этой папке",
            "удали все документы об представительстве в этой папке",
            "удали все документы для представительства в этой папке",
            "удали все документы за выдачу представительства в этой папке",
            "удали все документы за отзыв представительства в этой папке",
            "удали все документы за отмену представительства в этой папке",
            "удали все документы за назначение представительства в этой папке",
            "удали все документы за полномочия представительства в этой папке",
            "удали все документы за прекращение полномочий представительства в этой папке",
            "удали все документы за сумму представительства в этой папке",
            "удали все документы за размер представительства в этой папке",
            "удали все документы за оценку представительства в этой папке",
            "удали все документы за расчет представительства в этой папке",
            "удали все документы за расчёт представительства в этой папке",
            "удали все документы за открытие представительства",
            "удали все документы за текущего представительства",
            "удали все документы за открытого представительства",
            "удали все документы за текущее представительство",
            "удали все документы за открытое представительство",
            "удали все файлы за представительство в этой папке",
            "удали все документы из представительств в этой папке",
            "удали все документы за законного представительства в этой папке",
            "удали все документы за законное представительство в этой папке",
        )
        for sample in samples:
            self.assertTrue(_pre_fix_selects_active_folder(sample), sample)
            self.assertTrue(_wants_all(sample), sample)
            self.assertTrue(representation_blocks_bulk_document_mutation(sample), sample)

        numbered = "удали все документы дела А40-12345/2025 за представительство"
        self.assertTrue(_wants_all(numbered), numbered)
        self.assertRegex(numbered, r"А40-12345/2025")
        self.assertTrue(representation_blocks_bulk_document_mutation(numbered), numbered)

        hinted = "удали документы для представительства"
        self.assertEqual(_pre_fix_dlya_hint(hinted), "представительства")
        self.assertGreaterEqual(len("представительства"), 3)
        self.assertIsNone(_pre_fix_pdf_hint(hinted))
        self.assertTrue(representation_blocks_bulk_document_mutation(hinted), hinted)
        hinted_po = "удали документы по законному представительству"
        self.assertEqual(_pre_fix_pdf_hint(hinted_po), "законному представительству")
        self.assertTrue(representation_blocks_bulk_document_mutation(hinted_po), hinted_po)
        one_word_po = "удали документы по представительству"
        self.assertIsNone(_pre_fix_pdf_hint(one_word_po))
        self.assertTrue(representation_blocks_bulk_document_mutation(one_word_po), one_word_po)
        person = "удали документы для представителя"
        self.assertEqual(_pre_fix_dlya_hint(person), "представителя")
        self.assertFalse(representation_blocks_bulk_document_mutation(person), person)
        female_dlya = "удали документы для представительницы"
        self.assertEqual(_pre_fix_dlya_hint(female_dlya), "представительницы")
        self.assertFalse(representation_blocks_bulk_document_mutation(female_dlya), female_dlya)
        authorized = "удали документы для уполномоченного представителя"
        self.assertEqual(_pre_fix_dlya_hint(authorized), "уполномоченного представителя")
        self.assertFalse(representation_blocks_bulk_document_mutation(authorized), authorized)
        trusted = "удали документы для доверенного представителя"
        self.assertEqual(_pre_fix_dlya_hint(trusted), "доверенного представителя")
        self.assertFalse(representation_blocks_bulk_document_mutation(trusted), trusted)

    def test_ordinal_is_not_a_document_id(self) -> None:
        samples = (
            ("удали документы 1-е представительство", [1]),
            ("удали документы 1-ое представительство", [1]),
            ("удали документы 1 представительство", [1]),
            ("удали документы 1-ого представительства", [1]),
            ("удали документы 1-го представительства", [1]),
            ("удали документы 2-му представительству", [2]),
            ("удали документы 2-ому представительству", [2]),
            ("удали документы 1-ым представительством", [1]),
            ("удали документы 1-им представительством", [1]),
            ("удали документы 1-ом представительстве", [1]),
            ("удали документы 2-ое представительство", [2]),
        )
        for text, expected in samples:
            self.assertEqual(_pre_fix_parse_ids(text), expected, text)
            self.assertEqual(_parse_ids_like_main(text), [], text)
            self.assertTrue(representation_blocks_bulk_document_mutation(text), text)
        self.assertEqual(_pre_fix_parse_ids("удали документы 100 представительств"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительств"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 100 убытков"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 убытков"), [100])
        self.assertEqual(
            _pre_fix_parse_ids("удали документы 12,5% представительства"),
            [5, 12],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 12,5% представительства"), [])
        self.assertEqual(
            _pre_fix_parse_ids("удали документы 12.5% представительства"),
            [12],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 12.5% представительства"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 214-е представительство"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214-е представительство"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 214-ого представительства"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214-ого представительства"), [])
        self.assertEqual(_parse_ids_like_main("удали документ 214 за представительство"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214 287"), [214, 287])
        self.assertEqual(
            _parse_ids_like_main("удали документы 214 287 за представительство"),
            [214, 287],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 214-й представитель"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 1-й представитель"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 1-я представительница"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 214-й доверенный представитель"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представителей"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительниц"), [100])

    def test_move_all_with_scope_is_blocked(self) -> None:
        phrases = (
            "перенеси все документы дела А40-12345/2025 за представительство в папку Архив",
            "перенеси все документы дела А40-12345/2025 по представительству в папку Архив",
            "перенеси все документы дела А40-12345/2025 для представительства в папку Архив",
            "перенеси все документы дела А40-12345/2025 за назначение представительства в папку Архив",
            "перенеси документ 1-е представительство в дело Архив",
            "перемести документ 100 представительств в дело Архив",
        )
        for text in phrases:
            self.assertTrue(representation_blocks_bulk_document_mutation(text), text)
        kept = "перенеси документ 214 за представительство в дело Архив"
        kept_ids = [
            int(x)
            for x in re.findall(
                r"(?:документ|файл)\s+(\d+)",
                mask_representation_ordinals(kept),
                flags=re.IGNORECASE,
            )
        ]
        self.assertEqual(kept_ids, [214])
        amount = "перенеси все документы дела А40-12345/2025 за 100 представительств в папку Архив"
        masked = mask_representation_ordinals(amount)
        self.assertIn("12345", masked)
        self.assertIn("2025", masked)
        self.assertNotIn("100", masked)
        other = mask_representation_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 убытков в папку Архив"
        )
        self.assertIn("100", other)
        person = mask_representation_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представителей в папку Архив"
        )
        self.assertIn("100", person)
        female = mask_representation_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительниц в папку Архив"
        )
        self.assertIn("100", female)

    def test_explicit_id_still_allowed(self) -> None:
        self.assertFalse(
            representation_blocks_bulk_document_mutation(
                "удали документ 214 за представительство",
                explicit_document_ids=[214],
            )
        )
        self.assertEqual(_parse_ids_like_main("удали документ 214 за представительство"), [214])
        self.assertEqual(_parse_ids_like_main("удали документ 18 для представительства"), [18])
        self.assertEqual(
            _parse_ids_like_main("удали документы [12] [18] за представительство"),
            [12, 18],
        )
        self.assertEqual(_parse_ids_like_main("удали документ 214"), [214])
        self.assertEqual(_parse_ids_like_main("doc: 214 за представительство"), [214])
        self.assertIn("представительств", DELETE_REFUSED_REPLY)
        self.assertIn("для представительства", DELETE_REFUSED_REPLY)
        self.assertIn("1-е представительство", DELETE_REFUSED_REPLY)
        self.assertIn("представительств", MOVE_REFUSED_REPLY)
        self.assertNotIn("уполномочен", DELETE_REFUSED_REPLY)
        self.assertNotIn("уполномочен", MOVE_REFUSED_REPLY)
        self.assertNotIn("доверител", DELETE_REFUSED_REPLY)
        self.assertNotIn("управляющ", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительниц", DELETE_REFUSED_REPLY)
        self.assertNotIn("представителя", DELETE_REFUSED_REPLY)
        self.assertNotIn("представителя", MOVE_REFUSED_REPLY)

    def test_plain_folder_commands_are_not_scoped(self) -> None:
        for text in (
            "удали все документы в этой папке",
            "удали все документы из этой папки",
            "удали все документы в текущей папке",
            "удали все документы в открытой папке",
            "удали все документы это дело",
            "удали все документы дела А40-12345/2025",
            "удали все документы в папке Представительство",
            "удали все документы в папке «Представительство»",
            "удали все документы в папке «ПРЕДСТАВИТЕЛЬСТВО»",
            "удали все документы по делу Представительство",
            "удали все документы по делу «Представительство»",
            "удали все документы по делу «Назначение представительства»",
            "удали все документы в папке «Отзыв представительства»",
            "удали все документы без представительства в этой папке",
            "удали все документы за представителя в этой папке",
            "удали все документы за представительницу в этой папке",
            "удали все документы за уполномоченного представителя в этой папке",
            "удали все документы за доверенного представителя в этой папке",
            "удали все документы за представительный отчет в этой папке",
            "удали все документы за представительствовать в этой папке",
            "удали все документы за представительственный орган в этой папке",
            "перенеси все документы в папку Архив",
            "перенеси все документы в папку Представительство",
            "собери все документы в папку Представительство",
            "удали документ 214",
            "удали документы для представителя",
            "удали документы для представительницы",
            "удали документы для уполномоченного представителя",
            "удали документы для доверенного представителя",
            "перенеси документ 214 в дело Архив",
        ):
            self.assertFalse(looks_like_representation_scoped_document_request(text), text)
            self.assertFalse(representation_blocks_bulk_document_mutation(text), text)

    def test_inflected_forms_are_scoped(self) -> None:
        phrases = (
            "за представительство",
            "за представительства",
            "по представительству",
            "о представительстве",
            "об представительстве",
            "с представительством",
            "из представительств",
            "за «представительство»",
            "за Представительство",
            "за ПРЕДСТАВИТЕЛЬСТВО",
            "за представительствами",
            "за представительствам",
            "об представительствах",
            "за выдачу представительства",
            "по выдаче представительства",
            "за отзыв представительства",
            "за отмену представительства",
            "за назначение представительства",
            "за полномочия представительства",
            "за прекращение полномочий представительства",
            "за передачу представительства",
            "за договор представительства",
            "за сумму представительства",
            "за размер представительства",
            "за оценку представительства",
            "за расчет представительства",
            "за расчёт представительства",
            "за открытие представительства",
            "за текущего представительства",
            "за открытого представительства",
            "за текущее представительство",
            "за открытое представительство",
            "за моего представительства",
            "за моё представительство",
            "за первое представительство",
            "за первый представительство",
            "за все представительства",
            "за всех представительств",
            "за не представительство",
            "во время представительства",
            "во время выдачи представительства",
            "на представительство",
            "документы представительства",
            "файлы представительств",
            "за законного представительства",
            "за законное представительство",
        )
        for text in phrases:
            self.assertTrue(
                looks_like_representation_scoped_document_request(
                    f"удали все документы {text} в этой папке"
                ),
                text,
            )

    def test_main_wires_the_guard_before_the_wipe(self) -> None:
        source = (Path(__file__).resolve().parent / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn(
            '"этой папк", "текущ", "открыт", "в этой", "из этой", "это дело"',
            source,
        )
        self.assertIn("representation_blocks_bulk_document_mutation", source)
        self.assertIn("mask_representation_ordinals", source)
        self.assertIn("DELETE_REFUSED_REPLY", source)
        self.assertIn("MOVE_REFUSED_REPLY", source)
        delete_fn = source.split("def handle_delete_documents_chat", 1)[1].split("\ndef ", 1)[0]
        self.assertLess(
            delete_fn.index("representation_blocks_bulk_document_mutation"),
            delete_fn.index("wants_all = any"),
        )
        self.assertLess(
            delete_fn.index("representation_blocks_bulk_document_mutation"),
            delete_fn.index("_extract_delete_target_phrases"),
        )
        wipe = delete_fn.split("wants_all = any", 1)[1]
        self.assertIn("delete_documents_hard", wipe)
        parse_fn = source.split("def parse_document_ids_for_delete_command", 1)[1].split(
            "\ndef ", 1
        )[0]
        self.assertLess(
            parse_fn.index("mask_representation_ordinals"),
            parse_fn.index("re.search"),
        )
        move_fn = source.split("def move_documents_by_chat_command", 1)[1].split("\ndef ", 1)[0]
        self.assertIn("mask_representation_ordinals", move_fn)
        bulk = source.split("if looks_like_move_all_from_active_case_to_folder(text):", 1)[1]
        self.assertLess(
            bulk.index("representation_blocks_bulk_document_mutation"),
            bulk.index("execute_move_all_documents_to_case_folder"),
        )


if __name__ == "__main__":
    unittest.main()
