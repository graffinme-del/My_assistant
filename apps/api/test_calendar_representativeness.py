"""Representativeness chat must not wipe a folder or delete the wrong document.

Pre-fix, handle_delete_documents_chat treated «все документы» plus «в этой
папке» (or «текущ» / «открыт», or a case number) as delete-every-file.
«для представительности» is a PDF-text hint, so «удали документы для
представительности» deleted every file whose name or text contained that
word. «по законной представительности» is a two-word hint and did the same.
parse_document_ids_for_delete_command read «1-я представительность» as
document id 1.

A folder titled «Представительность» is not this guard. «без
представительности» is not this guard. «представительство» (including bare
dative «представительству»), «представительствование», «представительный»,
«представительственный», «представительствовать», «представительствующий»,
«представительнее», «представительствованный», «представитель», and
«представительница» are not this guard.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from app.calendar_representativeness import (
    DELETE_REFUSED_REPLY,
    MOVE_REFUSED_REPLY,
    looks_like_representativeness_scoped_document_request,
    mask_representativeness_ordinals,
    representativeness_blocks_bulk_document_mutation,
)


def _parse_ids_like_main(text: str) -> list[int]:
    raw = text or ""
    ids = [int(x) for x in re.findall(r"\[(\d+)\]", raw)]
    ids.extend(int(x) for x in re.findall(r"(?i)\bdoc[.:]?\s*(\d+)\b", raw))
    if ids:
        return sorted(set(ids))
    safe = mask_representativeness_ordinals(raw)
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


class RepresentativenessFolderWipeTest(unittest.TestCase):
    def test_pre_fix_folder_phrase_selects_active_case(self) -> None:
        samples = (
            "удали все документы за представительность в этой папке",
            "удали все документы по представительности в этой папке",
            "удали все документы о представительности в этой папке",
            "удали все документы об представительности в этой папке",
            "удали все документы для представительности в этой папке",
            "удали все документы за выдачу представительности в этой папке",
            "удали все документы за отзыв представительности в этой папке",
            "удали все документы за отмену представительности в этой папке",
            "удали все документы за назначение представительности в этой папке",
            "удали все документы за полномочия представительности в этой папке",
            "удали все документы за прекращение полномочий представительности в этой папке",
            "удали все документы за сумму представительности в этой папке",
            "удали все документы за размер представительности в этой папке",
            "удали все документы за оценку представительности в этой папке",
            "удали все документы за расчет представительности в этой папке",
            "удали все документы за расчёт представительности в этой папке",
            "удали все документы за открытие представительности",
            "удали все документы за текущую представительность",
            "удали все документы за открытую представительность",
            "удали все документы за текущей представительности",
            "удали все документы за открытой представительности",
            "удали все файлы за представительность в этой папке",
            "удали все документы из представительностей в этой папке",
            "удали все документы за законную представительность в этой папке",
            "удали все документы за законной представительности в этой папке",
        )
        for sample in samples:
            self.assertTrue(_pre_fix_selects_active_folder(sample), sample)
            self.assertTrue(_wants_all(sample), sample)
            self.assertTrue(representativeness_blocks_bulk_document_mutation(sample), sample)

        numbered = "удали все документы дела А40-12345/2025 за представительность"
        self.assertTrue(_wants_all(numbered), numbered)
        self.assertRegex(numbered, r"А40-12345/2025")
        self.assertTrue(representativeness_blocks_bulk_document_mutation(numbered), numbered)

        hinted = "удали документы для представительности"
        self.assertEqual(_pre_fix_dlya_hint(hinted), "представительности")
        self.assertGreaterEqual(len("представительности"), 3)
        self.assertIsNone(_pre_fix_pdf_hint(hinted))
        self.assertTrue(representativeness_blocks_bulk_document_mutation(hinted), hinted)
        hinted_po = "удали документы по законной представительности"
        self.assertEqual(_pre_fix_pdf_hint(hinted_po), "законной представительности")
        self.assertTrue(representativeness_blocks_bulk_document_mutation(hinted_po), hinted_po)
        one_word_po = "удали документы по представительности"
        self.assertIsNone(_pre_fix_pdf_hint(one_word_po))
        self.assertTrue(representativeness_blocks_bulk_document_mutation(one_word_po), one_word_po)
        noun = "удали документы для представительства"
        self.assertEqual(_pre_fix_dlya_hint(noun), "представительства")
        self.assertFalse(representativeness_blocks_bulk_document_mutation(noun), noun)
        dative = "удали документы для представительству"
        self.assertEqual(_pre_fix_dlya_hint(dative), "представительству")
        self.assertFalse(representativeness_blocks_bulk_document_mutation(dative), dative)
        verbal = "удали документы для представительствования"
        self.assertEqual(_pre_fix_dlya_hint(verbal), "представительствования")
        self.assertFalse(representativeness_blocks_bulk_document_mutation(verbal), verbal)
        short_adj = "удали документы для представительного"
        self.assertEqual(_pre_fix_dlya_hint(short_adj), "представительного")
        self.assertFalse(representativeness_blocks_bulk_document_mutation(short_adj), short_adj)
        long_adj = "удали документы для представительственного"
        self.assertEqual(_pre_fix_dlya_hint(long_adj), "представительственного")
        self.assertFalse(representativeness_blocks_bulk_document_mutation(long_adj), long_adj)
        verb = "удали документы для представительствовать"
        self.assertEqual(_pre_fix_dlya_hint(verb), "представительствовать")
        self.assertFalse(representativeness_blocks_bulk_document_mutation(verb), verb)
        participle = "удали документы для представительствующего"
        self.assertEqual(_pre_fix_dlya_hint(participle), "представительствующего")
        self.assertFalse(representativeness_blocks_bulk_document_mutation(participle), participle)
        comparative = "удали документы для представительнее"
        self.assertEqual(_pre_fix_dlya_hint(comparative), "представительнее")
        self.assertFalse(representativeness_blocks_bulk_document_mutation(comparative), comparative)
        passive = "удали документы для представительствованного"
        self.assertEqual(_pre_fix_dlya_hint(passive), "представительствованного")
        self.assertFalse(representativeness_blocks_bulk_document_mutation(passive), passive)
        person = "удали документы для представителя"
        self.assertEqual(_pre_fix_dlya_hint(person), "представителя")
        self.assertFalse(representativeness_blocks_bulk_document_mutation(person), person)

    def test_ordinal_is_not_a_document_id(self) -> None:
        samples = (
            ("удали документы 1-я представительность", [1]),
            ("удали документы 1-ую представительность", [1]),
            ("удали документы 1 представительность", [1]),
            ("удали документы 1-ой представительности", [1]),
            ("удали документы 1-ей представительности", [1]),
            ("удали документы 1-ю представительность", [1]),
            ("удали документы 2-ой представительности", [2]),
            ("удали документы 1-ыми представительностями", [1]),
            ("удали документы 1-ими представительностями", [1]),
            ("удали документы 1-е представительности", [1]),
            ("удали документы 1-х представительностей", [1]),
            ("удали документы 1-ого представительности", [1]),
            ("удали документы 1-го представительности", [1]),
            ("удали документы 1-ом представительности", [1]),
        )
        for text, expected in samples:
            self.assertEqual(_pre_fix_parse_ids(text), expected, text)
            self.assertEqual(_parse_ids_like_main(text), [], text)
            self.assertTrue(representativeness_blocks_bulk_document_mutation(text), text)
        self.assertEqual(_pre_fix_parse_ids("удали документы 100 представительностей"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительностей"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 100 убытков"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 убытков"), [100])
        self.assertEqual(_pre_fix_parse_ids("удали документы 12,5% представительности"), [5, 12])
        self.assertEqual(_parse_ids_like_main("удали документы 12,5% представительности"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 12.5% представительности"), [12])
        self.assertEqual(_parse_ids_like_main("удали документы 12.5% представительности"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 214-я представительность"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214-я представительность"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 214-ой представительности"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214-ой представительности"), [])
        self.assertEqual(_parse_ids_like_main("удали документ 214 за представительность"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214 287"), [214, 287])
        self.assertEqual(
            _parse_ids_like_main("удали документы 214 287 за представительность"),
            [214, 287],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 1-е представительство"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительств"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 1-е представительствование"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительствований"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительных"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительственных"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительствовать"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 1-й представительный"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 1-й представительствующий"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 1-й представитель"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительнее"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительствованных"), [100])

    def test_move_all_with_scope_is_blocked(self) -> None:
        phrases = (
            "перенеси все документы дела А40-12345/2025 за представительность в папку Архив",
            "перенеси все документы дела А40-12345/2025 по представительности в папку Архив",
            "перенеси все документы дела А40-12345/2025 для представительности в папку Архив",
            "перенеси все документы дела А40-12345/2025 за назначение представительности в папку Архив",
            "перенеси документ 1-я представительность в дело Архив",
            "перемести документ 100 представительностей в дело Архив",
        )
        for text in phrases:
            self.assertTrue(representativeness_blocks_bulk_document_mutation(text), text)
        kept = "перенеси документ 214 за представительность в дело Архив"
        kept_ids = [
            int(x)
            for x in re.findall(
                r"(?:документ|файл)\s+(\d+)",
                mask_representativeness_ordinals(kept),
                flags=re.IGNORECASE,
            )
        ]
        self.assertEqual(kept_ids, [214])
        amount = "перенеси все документы дела А40-12345/2025 за 100 представительностей в папку Архив"
        masked = mask_representativeness_ordinals(amount)
        self.assertIn("12345", masked)
        self.assertIn("2025", masked)
        self.assertNotIn("100", masked)
        other = mask_representativeness_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 убытков в папку Архив"
        )
        self.assertIn("100", other)
        noun = mask_representativeness_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительств в папку Архив"
        )
        self.assertIn("100", noun)
        verbal = mask_representativeness_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительствований в папку Архив"
        )
        self.assertIn("100", verbal)
        short_adj = mask_representativeness_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительных в папку Архив"
        )
        self.assertIn("100", short_adj)
        verb = mask_representativeness_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительствовать в папку Архив"
        )
        self.assertIn("100", verb)
        comparative = mask_representativeness_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительнее в папку Архив"
        )
        self.assertIn("100", comparative)
        passive = mask_representativeness_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительствованных в папку Архив"
        )
        self.assertIn("100", passive)

    def test_explicit_id_still_allowed(self) -> None:
        self.assertFalse(
            representativeness_blocks_bulk_document_mutation(
                "удали документ 214 за представительность",
                explicit_document_ids=[214],
            )
        )
        self.assertEqual(_parse_ids_like_main("удали документ 214 за представительность"), [214])
        self.assertEqual(_parse_ids_like_main("удали документ 18 для представительности"), [18])
        self.assertEqual(
            _parse_ids_like_main("удали документы [12] [18] за представительность"),
            [12, 18],
        )
        self.assertEqual(_parse_ids_like_main("удали документ 214"), [214])
        self.assertEqual(_parse_ids_like_main("doc: 214 за представительность"), [214])
        self.assertIn("представительност", DELETE_REFUSED_REPLY)
        self.assertIn("для представительности", DELETE_REFUSED_REPLY)
        self.assertIn("1-я представительность", DELETE_REFUSED_REPLY)
        self.assertIn("представительност", MOVE_REFUSED_REPLY)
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
        self.assertNotIn("представительнее", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительству", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительствован", MOVE_REFUSED_REPLY)
        self.assertNotIn("представительнее", MOVE_REFUSED_REPLY)

    def test_plain_folder_commands_are_not_scoped(self) -> None:
        for text in (
            "удали все документы в этой папке",
            "удали все документы из этой папки",
            "удали все документы в текущей папке",
            "удали все документы в открытой папке",
            "удали все документы это дело",
            "удали все документы дела А40-12345/2025",
            "удали все документы в папке Представительность",
            "удали все документы в папке «Представительность»",
            "удали все документы в папке «ПРЕДСТАВИТЕЛЬНОСТЬ»",
            "удали все документы по делу Представительность",
            "удали все документы по делу «Представительность»",
            "удали все документы по делу «Представительность сторон»",
            "удали все документы в папке «Отзыв представительности»",
            "удали все документы без представительности в этой папке",
            "удали все документы за представительство в этой папке",
            "удали все документы за представительству в этой папке",
            "удали все документы за представительствование в этой папке",
            "удали все документы за представительный орган в этой папке",
            "удали все документы за представительственный орган в этой папке",
            "удали все документы за представительствовать в этой папке",
            "удали все документы за представительствующий орган в этой папке",
            "удали все документы за представительнее в этой папке",
            "удали все документы за представительствованный в этой папке",
            "удали все документы за представительно в этой папке",
            "удали все документы за представителя в этой папке",
            "удали все документы за представительницу в этой папке",
            "удали все документы за уполномоченного представителя в этой папке",
            "удали все документы за доверенного представителя в этой папке",
            "перенеси все документы в папку Архив",
            "перенеси все документы в папку Представительность",
            "собери все документы в папку Представительность",
            "удали документ 214",
            "удали документы для представительства",
            "удали документы для представительствования",
            "удали документы для представительного",
            "удали документы для представительственного",
            "удали документы для представительствовать",
            "удали документы для представительствующего",
            "удали документы для представительнее",
            "удали документы для представительствованного",
            "перенеси документ 214 в дело Архив",
        ):
            self.assertFalse(looks_like_representativeness_scoped_document_request(text), text)
            self.assertFalse(representativeness_blocks_bulk_document_mutation(text), text)

    def test_inflected_forms_are_scoped(self) -> None:
        phrases = (
            "за представительность",
            "за представительности",
            "по представительности",
            "о представительности",
            "об представительности",
            "с представительностью",
            "из представительностей",
            "за «представительность»",
            "за Представительность",
            "за ПРЕДСТАВИТЕЛЬНОСТЬ",
            "за представительностями",
            "за представительностям",
            "за представительностях",
            "за выдачу представительности",
            "по выдаче представительности",
            "за отзыв представительности",
            "за отмену представительности",
            "за назначение представительности",
            "за полномочия представительности",
            "за прекращение полномочий представительности",
            "за передачу представительности",
            "за договор представительности",
            "за сумму представительности",
            "за размер представительности",
            "за оценку представительности",
            "за расчет представительности",
            "за расчёт представительности",
            "за открытие представительности",
            "за текущую представительность",
            "за открытую представительность",
            "за текущей представительности",
            "за открытой представительности",
            "за моей представительности",
            "за мою представительность",
            "за моё представительность",
            "за первую представительность",
            "за первой представительности",
            "за все представительности",
            "за всех представительностей",
            "за не представительность",
            "во время представительности",
            "во время выдачи представительности",
            "на представительность",
            "документы представительности",
            "файлы представительностей",
            "за законную представительность",
            "за законной представительности",
        )
        for text in phrases:
            self.assertTrue(
                looks_like_representativeness_scoped_document_request(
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
        self.assertIn("representativeness_blocks_bulk_document_mutation", source)
        self.assertIn("mask_representativeness_ordinals", source)
        self.assertIn("DELETE_REFUSED_REPLY", source)
        self.assertIn("MOVE_REFUSED_REPLY", source)
        delete_fn = source.split("def handle_delete_documents_chat", 1)[1].split("\ndef ", 1)[0]
        self.assertLess(
            delete_fn.index("representativeness_blocks_bulk_document_mutation"),
            delete_fn.index("wants_all = any"),
        )
        self.assertLess(
            delete_fn.index("representativeness_blocks_bulk_document_mutation"),
            delete_fn.index("_extract_delete_target_phrases"),
        )
        wipe = delete_fn.split("wants_all = any", 1)[1]
        self.assertIn("delete_documents_hard", wipe)
        parse_fn = source.split("def parse_document_ids_for_delete_command", 1)[1].split("\ndef ", 1)[0]
        self.assertLess(
            parse_fn.index("mask_representativeness_ordinals"),
            parse_fn.index("re.search"),
        )
        move_fn = source.split("def move_documents_by_chat_command", 1)[1].split("\ndef ", 1)[0]
        self.assertIn("mask_representativeness_ordinals", move_fn)
        bulk = source.split("if looks_like_move_all_from_active_case_to_folder(text):", 1)[1]
        self.assertLess(
            bulk.index("representativeness_blocks_bulk_document_mutation"),
            bulk.index("execute_move_all_documents_to_case_folder"),
        )


if __name__ == "__main__":
    unittest.main()
