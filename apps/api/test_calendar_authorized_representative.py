"""Authorized-representative chat must not wipe a folder or delete the wrong document.

Pre-fix, handle_delete_documents_chat treated «все документы» plus «в этой
папке» (or «текущ» / «открыт», or a case number) as delete-every-file.
«для уполномоченного представителя» is a PDF-text hint, so «удали документы для
уполномоченного представителя» deleted every file whose name or text contained
those words. «по уполномоченному представителю» is a two-word hint and did the
same. parse_document_ids_for_delete_command read «1-й уполномоченный
представитель» as document id 1.

A folder titled «Уполномоченный представитель» is not this guard. «без
уполномоченного представителя» is not this guard. Bare «представитель», bare
«уполномоченный», «уполномоченное лицо», «доверенный представитель»,
«доверенное лицо», «доверенность», «доверитель», «доверительное управление»,
«доверительный управляющий», and «представительница» are not this guard.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from app.calendar_authorized_representative import (
    DELETE_REFUSED_REPLY,
    MOVE_REFUSED_REPLY,
    authorized_representative_blocks_bulk_document_mutation,
    looks_like_authorized_representative_scoped_document_request,
    mask_authorized_representative_ordinals,
)


def _parse_ids_like_main(text: str) -> list[int]:
    raw = text or ""
    ids = [int(x) for x in re.findall(r"\[(\d+)\]", raw)]
    ids.extend(int(x) for x in re.findall(r"(?i)\bdoc[.:]?\s*(\d+)\b", raw))
    if ids:
        return sorted(set(ids))
    safe = mask_authorized_representative_ordinals(raw)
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


class AuthorizedRepresentativeFolderWipeTest(unittest.TestCase):
    def test_pre_fix_folder_phrase_selects_active_case(self) -> None:
        samples = (
            "удали все документы за уполномоченного представителя в этой папке",
            "удали все документы по уполномоченному представителю в этой папке",
            "удали все документы о уполномоченном представителе в этой папке",
            "удали все документы об уполномоченном представителе в этой папке",
            "удали все документы для уполномоченного представителя в этой папке",
            "удали все документы за выдачу уполномоченного представителя в этой папке",
            "удали все документы за отзыв уполномоченного представителя в этой папке",
            "удали все документы за отмену уполномоченного представителя в этой папке",
            "удали все документы за назначение уполномоченного представителя в этой папке",
            "удали все документы за полномочия уполномоченного представителя в этой папке",
            "удали все документы за прекращение полномочий уполномоченного представителя в этой папке",
            "удали все документы за сумму уполномоченного представителя в этой папке",
            "удали все документы за размер уполномоченного представителя в этой папке",
            "удали все документы за оценку уполномоченного представителя в этой папке",
            "удали все документы за расчет уполномоченного представителя в этой папке",
            "удали все документы за расчёт уполномоченного представителя в этой папке",
            "удали все документы за открытие уполномоченного представителя",
            "удали все документы за текущего уполномоченного представителя",
            "удали все документы за открытого уполномоченного представителя",
            "удали все документы за текущий уполномоченный представитель",
            "удали все документы за открытый уполномоченный представитель",
            "удали все файлы за уполномоченного представителя в этой папке",
            "удали все документы из уполномоченных представителей в этой папке",
        )
        for sample in samples:
            self.assertTrue(_pre_fix_selects_active_folder(sample), sample)
            self.assertTrue(_wants_all(sample), sample)
            self.assertTrue(authorized_representative_blocks_bulk_document_mutation(sample), sample)

        numbered = "удали все документы дела А40-12345/2025 за уполномоченного представителя"
        self.assertTrue(_wants_all(numbered), numbered)
        self.assertRegex(numbered, r"А40-12345/2025")
        self.assertTrue(authorized_representative_blocks_bulk_document_mutation(numbered), numbered)

        hinted = "удали документы для уполномоченного представителя"
        self.assertEqual(_pre_fix_dlya_hint(hinted), "уполномоченного представителя")
        self.assertGreaterEqual(len("уполномоченного"), 3)
        self.assertGreaterEqual(len("представителя"), 3)
        self.assertIsNone(_pre_fix_pdf_hint(hinted))
        self.assertTrue(authorized_representative_blocks_bulk_document_mutation(hinted), hinted)
        hinted_po = "удали документы по уполномоченному представителю"
        self.assertEqual(_pre_fix_pdf_hint(hinted_po), "уполномоченному представителю")
        self.assertTrue(authorized_representative_blocks_bulk_document_mutation(hinted_po), hinted_po)
        one_word_po = "удали документы по представителю"
        self.assertIsNone(_pre_fix_pdf_hint(one_word_po))
        self.assertFalse(authorized_representative_blocks_bulk_document_mutation(one_word_po), one_word_po)
        bare_dlya = "удали документы для представителя"
        self.assertEqual(_pre_fix_dlya_hint(bare_dlya), "представителя")
        self.assertFalse(authorized_representative_blocks_bulk_document_mutation(bare_dlya), bare_dlya)
        person = "удали документы для уполномоченного лица"
        self.assertEqual(_pre_fix_dlya_hint(person), "уполномоченного лица")
        self.assertFalse(authorized_representative_blocks_bulk_document_mutation(person), person)
        bare_adj = "удали документы для уполномоченного"
        self.assertEqual(_pre_fix_dlya_hint(bare_adj), "уполномоченного")
        self.assertFalse(authorized_representative_blocks_bulk_document_mutation(bare_adj), bare_adj)

    def test_ordinal_is_not_a_document_id(self) -> None:
        samples = (
            ("удали документы 1-й уполномоченный представитель", [1]),
            ("удали документы 1 уполномоченный представитель", [1]),
            ("удали документы 2-му уполномоченному представителю", [2]),
            ("удали документы 2-го уполномоченного представителя", [2]),
            ("удали документы 1-ого уполномоченного представителя", [1]),
        )
        for text, expected in samples:
            self.assertEqual(_pre_fix_parse_ids(text), expected, text)
            self.assertEqual(_parse_ids_like_main(text), [], text)
            self.assertTrue(authorized_representative_blocks_bulk_document_mutation(text), text)
        self.assertEqual(_pre_fix_parse_ids("удали документы 100 уполномоченных представителей"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 уполномоченных представителей"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 100 убытков"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 убытков"), [100])
        self.assertEqual(
            _pre_fix_parse_ids("удали документы 12,5% уполномоченного представителя"),
            [5, 12],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 12,5% уполномоченного представителя"), [])
        self.assertEqual(
            _pre_fix_parse_ids("удали документы 12.5% уполномоченного представителя"),
            [12],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 12.5% уполномоченного представителя"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 214-й уполномоченный представитель"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214-й уполномоченный представитель"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 214-го уполномоченного представителя"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214-го уполномоченного представителя"), [])
        self.assertEqual(_parse_ids_like_main("удали документ 214 за уполномоченного представителя"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214 287"), [214, 287])
        self.assertEqual(
            _parse_ids_like_main("удали документы 214 287 за уполномоченного представителя"),
            [214, 287],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 214-е уполномоченное лицо"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 1-е уполномоченное лицо"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 214-й доверительный управляющий"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 1-й доверительный управляющий"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 214-й доверенный представитель"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 1-я представительница"), [1])

    def test_move_all_with_scope_is_blocked(self) -> None:
        phrases = (
            "перенеси все документы дела А40-12345/2025 за уполномоченного представителя в папку Архив",
            "перенеси все документы дела А40-12345/2025 по уполномоченному представителю в папку Архив",
            "перенеси все документы дела А40-12345/2025 для уполномоченного представителя в папку Архив",
            "перенеси все документы дела А40-12345/2025 за назначение уполномоченного представителя в папку Архив",
            "перенеси документ 1-й уполномоченный представитель в дело Архив",
            "перемести документ 100 уполномоченных представителей в дело Архив",
        )
        for text in phrases:
            self.assertTrue(authorized_representative_blocks_bulk_document_mutation(text), text)
        kept = "перенеси документ 214 за уполномоченного представителя в дело Архив"
        kept_ids = [
            int(x)
            for x in re.findall(
                r"(?:документ|файл)\s+(\d+)",
                mask_authorized_representative_ordinals(kept),
                flags=re.IGNORECASE,
            )
        ]
        self.assertEqual(kept_ids, [214])
        amount = "перенеси все документы дела А40-12345/2025 за 100 уполномоченных представителей в папку Архив"
        masked = mask_authorized_representative_ordinals(amount)
        self.assertIn("12345", masked)
        self.assertIn("2025", masked)
        self.assertNotIn("100", masked)
        other = mask_authorized_representative_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 убытков в папку Архив"
        )
        self.assertIn("100", other)
        person = mask_authorized_representative_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 уполномоченных лиц в папку Архив"
        )
        self.assertIn("100", person)
        trusted = mask_authorized_representative_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 доверенных представителей в папку Архив"
        )
        self.assertIn("100", trusted)
        manager = mask_authorized_representative_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 доверительных управляющих в папку Архив"
        )
        self.assertIn("100", manager)

    def test_explicit_id_still_allowed(self) -> None:
        self.assertFalse(
            authorized_representative_blocks_bulk_document_mutation(
                "удали документ 214 за уполномоченного представителя",
                explicit_document_ids=[214],
            )
        )
        self.assertEqual(_parse_ids_like_main("удали документ 214 за уполномоченного представителя"), [214])
        self.assertEqual(_parse_ids_like_main("удали документ 18 для уполномоченного представителя"), [18])
        self.assertEqual(
            _parse_ids_like_main("удали документы [12] [18] за уполномоченного представителя"),
            [12, 18],
        )
        self.assertEqual(_parse_ids_like_main("удали документ 214"), [214])
        self.assertEqual(_parse_ids_like_main("doc: 214 за уполномоченного представителя"), [214])
        self.assertIn("уполномоченный представитель", DELETE_REFUSED_REPLY)
        self.assertIn("для уполномоченного представителя", DELETE_REFUSED_REPLY)
        self.assertIn("1-й уполномоченный представитель", DELETE_REFUSED_REPLY)
        self.assertIn("уполномоченный представитель", MOVE_REFUSED_REPLY)
        self.assertNotIn("лицо", DELETE_REFUSED_REPLY)
        self.assertNotIn("лицо", MOVE_REFUSED_REPLY)
        self.assertNotIn("доверен", DELETE_REFUSED_REPLY)
        self.assertNotIn("доверител", DELETE_REFUSED_REPLY)
        self.assertNotIn("управляющ", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительниц", DELETE_REFUSED_REPLY)

    def test_plain_folder_commands_are_not_scoped(self) -> None:
        for text in (
            "удали все документы в этой папке",
            "удали все документы из этой папки",
            "удали все документы в текущей папке",
            "удали все документы в открытой папке",
            "удали все документы это дело",
            "удали все документы дела А40-12345/2025",
            "удали все документы в папке Уполномоченный представитель",
            "удали все документы в папке «Уполномоченный представитель»",
            "удали все документы в папке «УПОЛНОМОЧЕННЫЙ ПРЕДСТАВИТЕЛЬ»",
            "удали все документы по делу Уполномоченный представитель",
            "удали все документы по делу «Уполномоченный представитель»",
            "удали все документы по делу «Назначение уполномоченного представителя»",
            "удали все документы в папке «Отзыв уполномоченного представителя»",
            "удали все документы без уполномоченного представителя в этой папке",
            "удали все документы за представителя в этой папке",
            "удали все документы за уполномоченного в этой папке",
            "удали все документы за уполномоченное лицо в этой папке",
            "удали все документы за уполномоченных лиц в этой папке",
            "удали все документы за доверенного представителя в этой папке",
            "удали все документы за доверенное лицо в этой папке",
            "удали все документы за доверенность в этой папке",
            "удали все документы за доверителя в этой папке",
            "удали все документы за доверительное управление в этой папке",
            "удали все документы за доверительного управляющего в этой папке",
            "удали все документы за уполномоченную представительницу в этой папке",
            "удали все документы за неуполномоченного представителя в этой папке",
            "удали все документы за уполномоченное представительство в этой папке",
            "перенеси все документы в папку Архив",
            "перенеси все документы в папку Уполномоченный представитель",
            "собери все документы в папку Уполномоченный представитель",
            "удали документ 214",
            "удали документы по представителю",
            "удали документы для представителя",
            "удали документы для уполномоченного",
            "удали документы для уполномоченного лица",
            "удали документы по уполномоченному лицу",
        ):
            self.assertFalse(looks_like_authorized_representative_scoped_document_request(text), text)
            self.assertFalse(authorized_representative_blocks_bulk_document_mutation(text), text)

    def test_inflected_forms_are_scoped(self) -> None:
        phrases = (
            "за уполномоченного представителя",
            "за уполномоченный представитель",
            "по уполномоченному представителю",
            "о уполномоченном представителе",
            "об уполномоченном представителе",
            "с уполномоченным представителем",
            "из уполномоченных представителей",
            "за «уполномоченного представителя»",
            "за Уполномоченного представителя",
            "за УПОЛНОМОЧЕННОГО ПРЕДСТАВИТЕЛЯ",
            "за уполномоченные представители",
            "за уполномоченными представителями",
            "за уполномоченных представителей",
            "за уполномоченным представителям",
            "об уполномоченных представителях",
            "за выдачу уполномоченного представителя",
            "по выдаче уполномоченного представителя",
            "за отзыв уполномоченного представителя",
            "за отмену уполномоченного представителя",
            "за назначение уполномоченного представителя",
            "за полномочия уполномоченного представителя",
            "за прекращение полномочий уполномоченного представителя",
            "за передачу уполномоченного представителя",
            "за договор уполномоченного представителя",
            "за сумму уполномоченного представителя",
            "за размер уполномоченного представителя",
            "за оценку уполномоченного представителя",
            "за расчет уполномоченного представителя",
            "за расчёт уполномоченного представителя",
            "за открытие уполномоченного представителя",
            "за текущего уполномоченного представителя",
            "за открытого уполномоченного представителя",
            "за текущий уполномоченный представитель",
            "за открытый уполномоченный представитель",
            "за моего уполномоченного представителя",
            "за моё уполномоченного представителя",
            "за первого уполномоченного представителя",
            "за первый уполномоченный представитель",
            "за все уполномоченные представители",
            "за всех уполномоченных представителей",
            "за не уполномоченного представителя",
            "во время уполномоченного представителя",
            "во время выдачи уполномоченного представителя",
            "на уполномоченного представителя",
            "документы уполномоченного представителя",
            "файлы уполномоченных представителей",
        )
        for text in phrases:
            self.assertTrue(
                looks_like_authorized_representative_scoped_document_request(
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
        self.assertIn("authorized_representative_blocks_bulk_document_mutation", source)
        self.assertIn("mask_authorized_representative_ordinals", source)
        self.assertIn("DELETE_REFUSED_REPLY", source)
        self.assertIn("MOVE_REFUSED_REPLY", source)
        delete_fn = source.split("def handle_delete_documents_chat", 1)[1].split("\ndef ", 1)[0]
        self.assertLess(
            delete_fn.index("authorized_representative_blocks_bulk_document_mutation"),
            delete_fn.index("wants_all = any"),
        )
        self.assertLess(
            delete_fn.index("authorized_representative_blocks_bulk_document_mutation"),
            delete_fn.index("_extract_delete_target_phrases"),
        )
        wipe = delete_fn.split("wants_all = any", 1)[1]
        self.assertIn("delete_documents_hard", wipe)
        parse_fn = source.split("def parse_document_ids_for_delete_command", 1)[1].split(
            "\ndef ", 1
        )[0]
        self.assertLess(
            parse_fn.index("mask_authorized_representative_ordinals"),
            parse_fn.index("re.search"),
        )
        move_fn = source.split("def move_documents_by_chat_command", 1)[1].split("\ndef ", 1)[0]
        self.assertIn("mask_authorized_representative_ordinals", move_fn)
        bulk = source.split("if looks_like_move_all_from_active_case_to_folder(text):", 1)[1]
        self.assertLess(
            bulk.index("authorized_representative_blocks_bulk_document_mutation"),
            bulk.index("execute_move_all_documents_to_case_folder"),
        )


if __name__ == "__main__":
    unittest.main()
