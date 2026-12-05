"""Representative chat must not wipe a folder or delete the wrong document.

Pre-fix, handle_delete_documents_chat treated «все документы» plus «в этой
папке» (or «текущ» / «открыт», or a case number) as delete-every-file.
«для представителя» is a PDF-text hint, so «удали документы для
представителя» deleted every file whose name or text contained that word.
«по законному представителю» is a two-word hint and did the same.
parse_document_ids_for_delete_command read «1-й представитель» as document
id 1.

A folder titled «Представитель» is not this guard. «без представителя»
is not this guard. «представительница», «представительство»,
«уполномоченный представитель», and «доверенный представитель» are not
this guard.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from app.calendar_representative import (
    DELETE_REFUSED_REPLY,
    MOVE_REFUSED_REPLY,
    looks_like_representative_scoped_document_request,
    mask_representative_ordinals,
    representative_blocks_bulk_document_mutation,
)


def _parse_ids_like_main(text: str) -> list[int]:
    raw = text or ""
    ids = [int(x) for x in re.findall(r"\[(\d+)\]", raw)]
    ids.extend(int(x) for x in re.findall(r"(?i)\bdoc[.:]?\s*(\d+)\b", raw))
    if ids:
        return sorted(set(ids))
    safe = mask_representative_ordinals(raw)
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


class RepresentativeFolderWipeTest(unittest.TestCase):
    def test_pre_fix_folder_phrase_selects_active_case(self) -> None:
        samples = (
            "удали все документы за представителя в этой папке",
            "удали все документы по представителю в этой папке",
            "удали все документы о представителе в этой папке",
            "удали все документы об представителе в этой папке",
            "удали все документы для представителя в этой папке",
            "удали все документы за выдачу представителя в этой папке",
            "удали все документы за отзыв представителя в этой папке",
            "удали все документы за отмену представителя в этой папке",
            "удали все документы за назначение представителя в этой папке",
            "удали все документы за полномочия представителя в этой папке",
            "удали все документы за прекращение полномочий представителя в этой папке",
            "удали все документы за сумму представителя в этой папке",
            "удали все документы за размер представителя в этой папке",
            "удали все документы за оценку представителя в этой папке",
            "удали все документы за расчет представителя в этой папке",
            "удали все документы за расчёт представителя в этой папке",
            "удали все документы за открытие представителя",
            "удали все документы за текущего представителя",
            "удали все документы за открытого представителя",
            "удали все документы за текущий представитель",
            "удали все документы за открытый представитель",
            "удали все файлы за представителя в этой папке",
            "удали все документы из представителей в этой папке",
            "удали все документы за законного представителя в этой папке",
            "удали все документы за законный представитель в этой папке",
        )
        for sample in samples:
            self.assertTrue(_pre_fix_selects_active_folder(sample), sample)
            self.assertTrue(_wants_all(sample), sample)
            self.assertTrue(representative_blocks_bulk_document_mutation(sample), sample)

        numbered = "удали все документы дела А40-12345/2025 за представителя"
        self.assertTrue(_wants_all(numbered), numbered)
        self.assertRegex(numbered, r"А40-12345/2025")
        self.assertTrue(representative_blocks_bulk_document_mutation(numbered), numbered)

        hinted = "удали документы для представителя"
        self.assertEqual(_pre_fix_dlya_hint(hinted), "представителя")
        self.assertGreaterEqual(len("представителя"), 3)
        self.assertIsNone(_pre_fix_pdf_hint(hinted))
        self.assertTrue(representative_blocks_bulk_document_mutation(hinted), hinted)
        hinted_po = "удали документы по законному представителю"
        self.assertEqual(_pre_fix_pdf_hint(hinted_po), "законному представителю")
        self.assertTrue(representative_blocks_bulk_document_mutation(hinted_po), hinted_po)
        one_word_po = "удали документы по представителю"
        self.assertIsNone(_pre_fix_pdf_hint(one_word_po))
        self.assertTrue(representative_blocks_bulk_document_mutation(one_word_po), one_word_po)
        female_dlya = "удали документы для представительницы"
        self.assertEqual(_pre_fix_dlya_hint(female_dlya), "представительницы")
        self.assertFalse(representative_blocks_bulk_document_mutation(female_dlya), female_dlya)
        office = "удали документы для представительства"
        self.assertEqual(_pre_fix_dlya_hint(office), "представительства")
        self.assertFalse(representative_blocks_bulk_document_mutation(office), office)
        authorized = "удали документы для уполномоченного представителя"
        self.assertEqual(_pre_fix_dlya_hint(authorized), "уполномоченного представителя")
        self.assertFalse(representative_blocks_bulk_document_mutation(authorized), authorized)
        trusted = "удали документы для доверенного представителя"
        self.assertEqual(_pre_fix_dlya_hint(trusted), "доверенного представителя")
        self.assertFalse(representative_blocks_bulk_document_mutation(trusted), trusted)

    def test_ordinal_is_not_a_document_id(self) -> None:
        samples = (
            ("удали документы 1-й представитель", [1]),
            ("удали документы 1 представитель", [1]),
            ("удали документы 1-ого представителя", [1]),
            ("удали документы 1-го представителя", [1]),
            ("удали документы 2-му представителю", [2]),
            ("удали документы 2-ому представителю", [2]),
            ("удали документы 1-ым представителем", [1]),
            ("удали документы 1-им представителем", [1]),
            ("удали документы 1-ом представителе", [1]),
            ("удали документы 2-ой представителя", [2]),
        )
        for text, expected in samples:
            self.assertEqual(_pre_fix_parse_ids(text), expected, text)
            self.assertEqual(_parse_ids_like_main(text), [], text)
            self.assertTrue(representative_blocks_bulk_document_mutation(text), text)
        self.assertEqual(_pre_fix_parse_ids("удали документы 100 представителей"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представителей"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 100 убытков"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 убытков"), [100])
        self.assertEqual(
            _pre_fix_parse_ids("удали документы 12,5% представителя"),
            [5, 12],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 12,5% представителя"), [])
        self.assertEqual(
            _pre_fix_parse_ids("удали документы 12.5% представителя"),
            [12],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 12.5% представителя"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 214-й представитель"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214-й представитель"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 214-ого представителя"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214-ого представителя"), [])
        self.assertEqual(_parse_ids_like_main("удали документ 214 за представителя"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214 287"), [214, 287])
        self.assertEqual(
            _parse_ids_like_main("удали документы 214 287 за представителя"),
            [214, 287],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 214-й уполномоченный представитель"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 1-й уполномоченный представитель"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 1-я представительница"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 214-й доверенный представитель"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительниц"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительств"), [100])

    def test_move_all_with_scope_is_blocked(self) -> None:
        phrases = (
            "перенеси все документы дела А40-12345/2025 за представителя в папку Архив",
            "перенеси все документы дела А40-12345/2025 по представителю в папку Архив",
            "перенеси все документы дела А40-12345/2025 для представителя в папку Архив",
            "перенеси все документы дела А40-12345/2025 за назначение представителя в папку Архив",
            "перенеси документ 1-й представитель в дело Архив",
            "перемести документ 100 представителей в дело Архив",
        )
        for text in phrases:
            self.assertTrue(representative_blocks_bulk_document_mutation(text), text)
        kept = "перенеси документ 214 за представителя в дело Архив"
        kept_ids = [
            int(x)
            for x in re.findall(
                r"(?:документ|файл)\s+(\d+)",
                mask_representative_ordinals(kept),
                flags=re.IGNORECASE,
            )
        ]
        self.assertEqual(kept_ids, [214])
        amount = "перенеси все документы дела А40-12345/2025 за 100 представителей в папку Архив"
        masked = mask_representative_ordinals(amount)
        self.assertIn("12345", masked)
        self.assertIn("2025", masked)
        self.assertNotIn("100", masked)
        other = mask_representative_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 убытков в папку Архив"
        )
        self.assertIn("100", other)
        female = mask_representative_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительниц в папку Архив"
        )
        self.assertIn("100", female)
        authorized = mask_representative_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 уполномоченных представителей в папку Архив"
        )
        self.assertIn("100", authorized)
        trusted = mask_representative_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 доверенных представителей в папку Архив"
        )
        self.assertIn("100", trusted)

    def test_explicit_id_still_allowed(self) -> None:
        self.assertFalse(
            representative_blocks_bulk_document_mutation(
                "удали документ 214 за представителя",
                explicit_document_ids=[214],
            )
        )
        self.assertEqual(_parse_ids_like_main("удали документ 214 за представителя"), [214])
        self.assertEqual(_parse_ids_like_main("удали документ 18 для представителя"), [18])
        self.assertEqual(
            _parse_ids_like_main("удали документы [12] [18] за представителя"),
            [12, 18],
        )
        self.assertEqual(_parse_ids_like_main("удали документ 214"), [214])
        self.assertEqual(_parse_ids_like_main("doc: 214 за представителя"), [214])
        self.assertIn("представител", DELETE_REFUSED_REPLY)
        self.assertIn("для представителя", DELETE_REFUSED_REPLY)
        self.assertIn("1-й представитель", DELETE_REFUSED_REPLY)
        self.assertIn("представител", MOVE_REFUSED_REPLY)
        self.assertNotIn("уполномочен", DELETE_REFUSED_REPLY)
        self.assertNotIn("уполномочен", MOVE_REFUSED_REPLY)
        self.assertNotIn("доверител", DELETE_REFUSED_REPLY)
        self.assertNotIn("управляющ", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительниц", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительств", DELETE_REFUSED_REPLY)

    def test_plain_folder_commands_are_not_scoped(self) -> None:
        for text in (
            "удали все документы в этой папке",
            "удали все документы из этой папки",
            "удали все документы в текущей папке",
            "удали все документы в открытой папке",
            "удали все документы это дело",
            "удали все документы дела А40-12345/2025",
            "удали все документы в папке Представитель",
            "удали все документы в папке «Представитель»",
            "удали все документы в папке «ПРЕДСТАВИТЕЛЬ»",
            "удали все документы по делу Представитель",
            "удали все документы по делу «Представитель»",
            "удали все документы по делу «Назначение представителя»",
            "удали все документы в папке «Отзыв представителя»",
            "удали все документы без представителя в этой папке",
            "удали все документы за представительницу в этой папке",
            "удали все документы за уполномоченного представителя в этой папке",
            "удали все документы за доверенного представителя в этой папке",
            "удали все документы за представительство в этой папке",
            "удали все документы за уполномоченное лицо в этой папке",
            "удали все документы за доверительного управляющего в этой папке",
            "удали все документы за представительный отчет в этой папке",
            "перенеси все документы в папку Архив",
            "перенеси все документы в папку Представитель",
            "собери все документы в папку Представитель",
            "удали документ 214",
            "удали документы для представительницы",
            "удали документы для представительства",
            "удали документы для уполномоченного представителя",
            "удали документы для доверенного представителя",
            "перенеси документ 214 в дело Архив",
        ):
            self.assertFalse(looks_like_representative_scoped_document_request(text), text)
            self.assertFalse(representative_blocks_bulk_document_mutation(text), text)

    def test_inflected_forms_are_scoped(self) -> None:
        phrases = (
            "за представителя",
            "за представитель",
            "по представителю",
            "о представителе",
            "об представителе",
            "с представителем",
            "из представителей",
            "за «представителя»",
            "за Представителя",
            "за ПРЕДСТАВИТЕЛЯ",
            "за представителей",
            "за представителями",
            "за представителям",
            "об представителях",
            "за выдачу представителя",
            "по выдаче представителя",
            "за отзыв представителя",
            "за отмену представителя",
            "за назначение представителя",
            "за полномочия представителя",
            "за прекращение полномочий представителя",
            "за передачу представителя",
            "за договор представителя",
            "за сумму представителя",
            "за размер представителя",
            "за оценку представителя",
            "за расчет представителя",
            "за расчёт представителя",
            "за открытие представителя",
            "за текущего представителя",
            "за открытого представителя",
            "за текущий представитель",
            "за открытый представитель",
            "за моего представителя",
            "за моё представителя",
            "за первого представителя",
            "за первый представитель",
            "за все представители",
            "за всех представителей",
            "за не представителя",
            "во время представителя",
            "во время выдачи представителя",
            "на представителя",
            "документы представителя",
            "файлы представителей",
            "за законного представителя",
            "за законный представитель",
        )
        for text in phrases:
            self.assertTrue(
                looks_like_representative_scoped_document_request(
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
        self.assertIn("representative_blocks_bulk_document_mutation", source)
        self.assertIn("mask_representative_ordinals", source)
        self.assertIn("DELETE_REFUSED_REPLY", source)
        self.assertIn("MOVE_REFUSED_REPLY", source)
        delete_fn = source.split("def handle_delete_documents_chat", 1)[1].split("\ndef ", 1)[0]
        self.assertLess(
            delete_fn.index("representative_blocks_bulk_document_mutation"),
            delete_fn.index("wants_all = any"),
        )
        self.assertLess(
            delete_fn.index("representative_blocks_bulk_document_mutation"),
            delete_fn.index("_extract_delete_target_phrases"),
        )
        wipe = delete_fn.split("wants_all = any", 1)[1]
        self.assertIn("delete_documents_hard", wipe)
        parse_fn = source.split("def parse_document_ids_for_delete_command", 1)[1].split(
            "\ndef ", 1
        )[0]
        self.assertLess(
            parse_fn.index("mask_representative_ordinals"),
            parse_fn.index("re.search"),
        )
        move_fn = source.split("def move_documents_by_chat_command", 1)[1].split("\ndef ", 1)[0]
        self.assertIn("mask_representative_ordinals", move_fn)
        bulk = source.split("if looks_like_move_all_from_active_case_to_folder(text):", 1)[1]
        self.assertLess(
            bulk.index("representative_blocks_bulk_document_mutation"),
            bulk.index("execute_move_all_documents_to_case_folder"),
        )


if __name__ == "__main__":
    unittest.main()
