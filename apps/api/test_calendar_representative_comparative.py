"""Comparative «представительнее» must not wipe a folder or delete the wrong document.

Pre-fix, handle_delete_documents_chat treated «все документы» plus «в этой
папке» (or «текущ» / «открыт», or a case number) as delete-every-file.
«для представительнее» is a PDF-text hint, so «удали документы для
представительнее» deleted every file whose name or text contained that
word. «по более представительнее» is a two-word hint and did the same.
parse_document_ids_for_delete_command read «1-е представительнее» as
document id 1.

A folder titled «Представительнее» is not this guard. «без
представительнее» is not this guard. «представительность»,
«представительствование», «представительный», «представительственный»,
«представительствовать», «представительствующий», «представительство»,
«представительствованный», «представительнейший», «представитель», and
«представительница» are not this guard.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from app.calendar_representative_comparative import (
    DELETE_REFUSED_REPLY,
    MOVE_REFUSED_REPLY,
    looks_like_representative_comparative_scoped_document_request,
    mask_representative_comparative_ordinals,
    representative_comparative_blocks_bulk_document_mutation,
)


def _parse_ids_like_main(text: str) -> list[int]:
    raw = text or ""
    ids = [int(x) for x in re.findall(r"\[(\d+)\]", raw)]
    ids.extend(int(x) for x in re.findall(r"(?i)\bdoc[.:]?\s*(\d+)\b", raw))
    if ids:
        return sorted(set(ids))
    safe = mask_representative_comparative_ordinals(raw)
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


class RepresentativeComparativeFolderWipeTest(unittest.TestCase):
    def test_pre_fix_folder_phrase_selects_active_case(self) -> None:
        samples = (
            "удали все документы за представительнее в этой папке",
            "удали все документы по представительнее в этой папке",
            "удали все документы о представительнее в этой папке",
            "удали все документы об представительнее в этой папке",
            "удали все документы для представительнее в этой папке",
            "удали все документы за выдачу представительнее в этой папке",
            "удали все документы за отзыв представительнее в этой папке",
            "удали все документы за отмену представительнее в этой папке",
            "удали все документы за назначение представительнее в этой папке",
            "удали все документы за полномочия представительнее в этой папке",
            "удали все документы за прекращение полномочий представительнее в этой папке",
            "удали все документы за сумму представительнее в этой папке",
            "удали все документы за размер представительнее в этой папке",
            "удали все документы за оценку представительнее в этой папке",
            "удали все документы за расчет представительнее в этой папке",
            "удали все документы за расчёт представительнее в этой папке",
            "удали все документы за открытие представительнее",
            "удали все документы за текущее представительнее",
            "удали все документы за открытое представительнее",
            "удали все документы за текущей представительнее",
            "удали все документы за открытой представительнее",
            "удали все файлы за представительнее в этой папке",
            "удали все документы за представительней в этой папке",
            "удали все документы за попредставительнее в этой папке",
            "удали все документы за попредставительней в этой папке",
            "удали все документы за более представительнее в этой папке",
        )
        for sample in samples:
            self.assertTrue(_pre_fix_selects_active_folder(sample), sample)
            self.assertTrue(_wants_all(sample), sample)
            self.assertTrue(representative_comparative_blocks_bulk_document_mutation(sample), sample)

        numbered = "удали все документы дела А40-12345/2025 за представительнее"
        self.assertTrue(_wants_all(numbered), numbered)
        self.assertRegex(numbered, r"А40-12345/2025")
        self.assertTrue(representative_comparative_blocks_bulk_document_mutation(numbered), numbered)

        hinted = "удали документы для представительнее"
        self.assertEqual(_pre_fix_dlya_hint(hinted), "представительнее")
        self.assertGreaterEqual(len("представительнее"), 3)
        self.assertIsNone(_pre_fix_pdf_hint(hinted))
        self.assertTrue(representative_comparative_blocks_bulk_document_mutation(hinted), hinted)
        hinted_po = "удали документы по более представительнее"
        self.assertEqual(_pre_fix_pdf_hint(hinted_po), "более представительнее")
        self.assertTrue(representative_comparative_blocks_bulk_document_mutation(hinted_po), hinted_po)
        one_word_po = "удали документы по представительнее"
        self.assertIsNone(_pre_fix_pdf_hint(one_word_po))
        self.assertTrue(representative_comparative_blocks_bulk_document_mutation(one_word_po), one_word_po)
        noun = "удали документы для представительности"
        self.assertEqual(_pre_fix_dlya_hint(noun), "представительности")
        self.assertFalse(representative_comparative_blocks_bulk_document_mutation(noun), noun)
        verbal = "удали документы для представительствования"
        self.assertEqual(_pre_fix_dlya_hint(verbal), "представительствования")
        self.assertFalse(representative_comparative_blocks_bulk_document_mutation(verbal), verbal)
        short_adj = "удали документы для представительного"
        self.assertEqual(_pre_fix_dlya_hint(short_adj), "представительного")
        self.assertFalse(representative_comparative_blocks_bulk_document_mutation(short_adj), short_adj)
        long_adj = "удали документы для представительственного"
        self.assertEqual(_pre_fix_dlya_hint(long_adj), "представительственного")
        self.assertFalse(representative_comparative_blocks_bulk_document_mutation(long_adj), long_adj)
        verb = "удали документы для представительствовать"
        self.assertEqual(_pre_fix_dlya_hint(verb), "представительствовать")
        self.assertFalse(representative_comparative_blocks_bulk_document_mutation(verb), verb)
        participle = "удали документы для представительствующего"
        self.assertEqual(_pre_fix_dlya_hint(participle), "представительствующего")
        self.assertFalse(representative_comparative_blocks_bulk_document_mutation(participle), participle)
        passive = "удали документы для представительствованного"
        self.assertEqual(_pre_fix_dlya_hint(passive), "представительствованного")
        self.assertFalse(representative_comparative_blocks_bulk_document_mutation(passive), passive)
        superlative = "удали документы для представительнейшего"
        self.assertEqual(_pre_fix_dlya_hint(superlative), "представительнейшего")
        self.assertFalse(representative_comparative_blocks_bulk_document_mutation(superlative), superlative)
        prefixed = "удали документы для попредставительнее"
        self.assertEqual(_pre_fix_dlya_hint(prefixed), "попредставительнее")
        self.assertTrue(representative_comparative_blocks_bulk_document_mutation(prefixed), prefixed)
        alt = "удали документы для представительней"
        self.assertEqual(_pre_fix_dlya_hint(alt), "представительней")
        self.assertTrue(representative_comparative_blocks_bulk_document_mutation(alt), alt)

    def test_ordinal_is_not_a_document_id(self) -> None:
        samples = (
            ("удали документы 1-е представительнее", [1]),
            ("удали документы 1-ее представительнее", [1]),
            ("удали документы 1 представительнее", [1]),
            ("удали документы 1-я представительнее", [1]),
            ("удали документы 1-ую представительнее", [1]),
            ("удали документы 1-ой представительнее", [1]),
            ("удали документы 1-ей представительней", [1]),
            ("удали документы 1-ю представительнее", [1]),
            ("удали документы 2-ой представительнее", [2]),
            ("удали документы 1-ыми представительнее", [1]),
            ("удали документы 1-ими представительнее", [1]),
            ("удали документы 1-х представительнее", [1]),
            ("удали документы 1-ого представительнее", [1]),
            ("удали документы 1-го представительнее", [1]),
            ("удали документы 1-ом представительнее", [1]),
        )
        for text, expected in samples:
            self.assertEqual(_pre_fix_parse_ids(text), expected, text)
            self.assertEqual(_parse_ids_like_main(text), [], text)
            self.assertTrue(representative_comparative_blocks_bulk_document_mutation(text), text)
        self.assertEqual(_pre_fix_parse_ids("удали документы 100 представительнее"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительнее"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 100 убытков"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 убытков"), [100])
        self.assertEqual(_pre_fix_parse_ids("удали документы 12,5% представительнее"), [5, 12])
        self.assertEqual(_parse_ids_like_main("удали документы 12,5% представительнее"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 12.5% представительнее"), [12])
        self.assertEqual(_parse_ids_like_main("удали документы 12.5% представительнее"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 214-е представительнее"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214-е представительнее"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 214-ей представительней"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214-ей представительней"), [])
        self.assertEqual(_parse_ids_like_main("удали документ 214 за представительнее"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214 287"), [214, 287])
        self.assertEqual(
            _parse_ids_like_main("удали документы 214 287 за представительнее"),
            [214, 287],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 1-я представительность"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительностей"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 1-е представительствование"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительствований"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительных"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительственных"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительствовать"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 1-й представительный"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительствованных"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 1-й представительнейший"), [1])

    def test_move_all_with_scope_is_blocked(self) -> None:
        phrases = (
            "перенеси все документы дела А40-12345/2025 за представительнее в папку Архив",
            "перенеси все документы дела А40-12345/2025 по представительнее в папку Архив",
            "перенеси все документы дела А40-12345/2025 для представительнее в папку Архив",
            "перенеси все документы дела А40-12345/2025 за назначение представительнее в папку Архив",
            "перенеси документ 1-е представительнее в дело Архив",
            "перемести документ 100 представительнее в дело Архив",
        )
        for text in phrases:
            self.assertTrue(representative_comparative_blocks_bulk_document_mutation(text), text)
        kept = "перенеси документ 214 за представительнее в дело Архив"
        kept_ids = [
            int(x)
            for x in re.findall(
                r"(?:документ|файл)\s+(\d+)",
                mask_representative_comparative_ordinals(kept),
                flags=re.IGNORECASE,
            )
        ]
        self.assertEqual(kept_ids, [214])
        amount = "перенеси все документы дела А40-12345/2025 за 100 представительнее в папку Архив"
        masked = mask_representative_comparative_ordinals(amount)
        self.assertIn("12345", masked)
        self.assertIn("2025", masked)
        self.assertNotIn("100", masked)
        other = mask_representative_comparative_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 убытков в папку Архив"
        )
        self.assertIn("100", other)
        noun = mask_representative_comparative_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительностей в папку Архив"
        )
        self.assertIn("100", noun)
        verbal = mask_representative_comparative_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительствований в папку Архив"
        )
        self.assertIn("100", verbal)
        short_adj = mask_representative_comparative_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительных в папку Архив"
        )
        self.assertIn("100", short_adj)
        passive = mask_representative_comparative_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительствованных в папку Архив"
        )
        self.assertIn("100", passive)
        superlative = mask_representative_comparative_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительнейших в папку Архив"
        )
        self.assertIn("100", superlative)

    def test_explicit_id_still_allowed(self) -> None:
        self.assertFalse(
            representative_comparative_blocks_bulk_document_mutation(
                "удали документ 214 за представительнее",
                explicit_document_ids=[214],
            )
        )
        self.assertEqual(_parse_ids_like_main("удали документ 214 за представительнее"), [214])
        self.assertEqual(_parse_ids_like_main("удали документ 18 для представительнее"), [18])
        self.assertEqual(
            _parse_ids_like_main("удали документы [12] [18] за представительнее"),
            [12, 18],
        )
        self.assertEqual(_parse_ids_like_main("удали документ 214"), [214])
        self.assertEqual(_parse_ids_like_main("doc: 214 за представительнее"), [214])
        self.assertIn("представительнее", DELETE_REFUSED_REPLY)
        self.assertIn("для представительнее", DELETE_REFUSED_REPLY)
        self.assertIn("1-е представительнее", DELETE_REFUSED_REPLY)
        self.assertIn("представительнее", MOVE_REFUSED_REPLY)
        self.assertNotIn("уполномочен", DELETE_REFUSED_REPLY)
        self.assertNotIn("уполномочен", MOVE_REFUSED_REPLY)
        self.assertNotIn("доверител", DELETE_REFUSED_REPLY)
        self.assertNotIn("управляющ", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительниц", DELETE_REFUSED_REPLY)
        self.assertNotIn("представителя", DELETE_REFUSED_REPLY)
        self.assertNotIn("представителя", MOVE_REFUSED_REPLY)
        self.assertNotIn("представительный", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительственн", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительствовать", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительствующ", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительствован", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительность", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительнейш", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительству", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительствован", MOVE_REFUSED_REPLY)
        self.assertNotIn("представительность", MOVE_REFUSED_REPLY)
        self.assertNotIn("представительнейш", MOVE_REFUSED_REPLY)

    def test_plain_folder_commands_are_not_scoped(self) -> None:
        for text in (
            "удали все документы в этой папке",
            "удали все документы из этой папки",
            "удали все документы в текущей папке",
            "удали все документы в открытой папке",
            "удали все документы это дело",
            "удали все документы дела А40-12345/2025",
            "удали все документы в папке Представительнее",
            "удали все документы в папке «Представительнее»",
            "удали все документы в папке «ПРЕДСТАВИТЕЛЬНЕЕ»",
            "удали все документы по делу Представительнее",
            "удали все документы по делу «Представительнее»",
            "удали все документы по делу «Представительнее сторон»",
            "удали все документы в папке «Отзыв представительнее»",
            "удали все документы без представительнее в этой папке",
            "удали все документы за представительность в этой папке",
            "удали все документы за представительству в этой папке",
            "удали все документы за представительствование в этой папке",
            "удали все документы за представительный орган в этой папке",
            "удали все документы за представительственный орган в этой папке",
            "удали все документы за представительствовать в этой папке",
            "удали все документы за представительствующий орган в этой папке",
            "удали все документы за представительствованный в этой папке",
            "удали все документы за представительнейший в этой папке",
            "удали все документы за представительно в этой папке",
            "удали все документы за представителя в этой папке",
            "удали все документы за представительницу в этой папке",
            "удали все документы за уполномоченного представителя в этой папке",
            "перенеси все документы в папку Архив",
            "перенеси все документы в папку Представительнее",
            "собери все документы в папку Представительнее",
            "удали документ 214",
            "удали документы для представительности",
            "удали документы для представительствования",
            "удали документы для представительного",
            "удали документы для представительственного",
            "удали документы для представительствовать",
            "удали документы для представительствующего",
            "удали документы для представительствованного",
            "удали документы для представительнейшего",
            "перенеси документ 214 в дело Архив",
        ):
            self.assertFalse(looks_like_representative_comparative_scoped_document_request(text), text)
            self.assertFalse(representative_comparative_blocks_bulk_document_mutation(text), text)

    def test_inflected_forms_are_scoped(self) -> None:
        phrases = (
            "за представительнее",
            "за представительней",
            "по представительнее",
            "о представительнее",
            "об представительнее",
            "с представительнее",
            "из представительнее",
            "за «представительнее»",
            "за Представительнее",
            "за ПРЕДСТАВИТЕЛЬНЕЕ",
            "за попредставительнее",
            "за попредставительней",
            "за выдачу представительнее",
            "по выдаче представительнее",
            "за отзыв представительнее",
            "за отмену представительнее",
            "за назначение представительнее",
            "за полномочия представительнее",
            "за прекращение полномочий представительнее",
            "за передачу представительнее",
            "за договор представительнее",
            "за сумму представительнее",
            "за размер представительнее",
            "за оценку представительнее",
            "за расчет представительнее",
            "за расчёт представительнее",
            "за открытие представительнее",
            "за текущее представительнее",
            "за открытое представительнее",
            "за текущей представительнее",
            "за открытой представительнее",
            "за моей представительнее",
            "за моё представительнее",
            "за первое представительнее",
            "за первой представительнее",
            "за все представительнее",
            "за всех представительнее",
            "за не представительнее",
            "во время представительнее",
            "во время выдачи представительнее",
            "на представительнее",
            "документы представительнее",
            "файлы представительней",
            "за более представительнее",
            "за законное представительнее",
        )
        for text in phrases:
            self.assertTrue(
                looks_like_representative_comparative_scoped_document_request(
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
        self.assertIn("representative_comparative_blocks_bulk_document_mutation", source)
        self.assertIn("mask_representative_comparative_ordinals", source)
        self.assertIn("DELETE_REFUSED_REPLY", source)
        self.assertIn("MOVE_REFUSED_REPLY", source)
        delete_fn = source.split("def handle_delete_documents_chat", 1)[1].split("\ndef ", 1)[0]
        self.assertLess(
            delete_fn.index("representative_comparative_blocks_bulk_document_mutation"),
            delete_fn.index("wants_all = any"),
        )
        self.assertLess(
            delete_fn.index("representative_comparative_blocks_bulk_document_mutation"),
            delete_fn.index("_extract_delete_target_phrases"),
        )
        wipe = delete_fn.split("wants_all = any", 1)[1]
        self.assertIn("delete_documents_hard", wipe)
        parse_fn = source.split("def parse_document_ids_for_delete_command", 1)[1].split("\ndef ", 1)[0]
        self.assertLess(
            parse_fn.index("mask_representative_comparative_ordinals"),
            parse_fn.index("re.search"),
        )
        move_fn = source.split("def move_documents_by_chat_command", 1)[1].split("\ndef ", 1)[0]
        self.assertIn("mask_representative_comparative_ordinals", move_fn)
        bulk = source.split("if looks_like_move_all_from_active_case_to_folder(text):", 1)[1]
        self.assertLess(
            bulk.index("representative_comparative_blocks_bulk_document_mutation"),
            bulk.index("execute_move_all_documents_to_case_folder"),
        )


if __name__ == "__main__":
    unittest.main()
