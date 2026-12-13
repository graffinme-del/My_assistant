"""Past passive «представительствованный» must not wipe a folder or delete the wrong document.

Pre-fix, handle_delete_documents_chat treated «все документы» plus «в этой
папке» (or «текущ» / «открыт», or a case number) as delete-every-file.
«для представительствованного» is a PDF-text hint, so «удали документы для
представительствованного» deleted every file whose name or text contained
that word. «по более представительствованного» is a two-word hint and did
the same. parse_document_ids_for_delete_command read «1-й
представительствованный» as document id 1.

A folder titled «Представительствованный» is not this guard. «без
представительствованного» is not this guard. «представительнее»,
«представительнейший», «представительность», «представительствование»,
«представительный», «представительственный», «представительствовать»,
«представительствующий», «представительство», «представитель», and
«представительница» are not this guard.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from app.calendar_representative_past_passive import (
    DELETE_REFUSED_REPLY,
    MOVE_REFUSED_REPLY,
    looks_like_representative_past_passive_scoped_document_request,
    mask_representative_past_passive_ordinals,
    representative_past_passive_blocks_bulk_document_mutation,
)


def _parse_ids_like_main(text: str) -> list[int]:
    raw = text or ""
    ids = [int(x) for x in re.findall(r"\[(\d+)\]", raw)]
    ids.extend(int(x) for x in re.findall(r"(?i)\bdoc[.:]?\s*(\d+)\b", raw))
    if ids:
        return sorted(set(ids))
    safe = mask_representative_past_passive_ordinals(raw)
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


class RepresentativePastPassiveFolderWipeTest(unittest.TestCase):
    def test_pre_fix_folder_phrase_selects_active_case(self) -> None:
        samples = (
            "удали все документы за представительствованный в этой папке",
            "удали все документы по представительствованному в этой папке",
            "удали все документы о представительствованном в этой папке",
            "удали все документы об представительствованном в этой папке",
            "удали все документы для представительствованного в этой папке",
            "удали все документы за выдачу представительствованного в этой папке",
            "удали все документы за отзыв представительствованного в этой папке",
            "удали все документы за отмену представительствованного в этой папке",
            "удали все документы за назначение представительствованного в этой папке",
            "удали все документы за полномочия представительствованного в этой папке",
            "удали все документы за прекращение полномочий представительствованного в этой папке",
            "удали все документы за сумму представительствованного в этой папке",
            "удали все документы за размер представительствованного в этой папке",
            "удали все документы за оценку представительствованного в этой папке",
            "удали все документы за расчет представительствованного в этой папке",
            "удали все документы за расчёт представительствованного в этой папке",
            "удали все документы за открытие представительствованного",
            "удали все документы за текущее представительствованное",
            "удали все документы за открытое представительствованное",
            "удали все документы за текущей представительствованный",
            "удали все документы за открытой представительствованный",
            "удали все файлы за представительствованный в этой папке",
            "удали все документы за представительствован в этой папке",
            "удали все документы за представительствована в этой папке",
            "удали все документы за представительствовано в этой папке",
            "удали все документы за представительствованы в этой папке",
            "удали все документы за представительствованно в этой папке",
            "удали все документы за более представительствованный в этой папке",
        )
        for sample in samples:
            self.assertTrue(_pre_fix_selects_active_folder(sample), sample)
            self.assertTrue(_wants_all(sample), sample)
            self.assertTrue(representative_past_passive_blocks_bulk_document_mutation(sample), sample)

        numbered = "удали все документы дела А40-12345/2025 за представительствованный"
        self.assertTrue(_wants_all(numbered), numbered)
        self.assertRegex(numbered, r"А40-12345/2025")
        self.assertTrue(representative_past_passive_blocks_bulk_document_mutation(numbered), numbered)

        hinted = "удали документы для представительствованного"
        self.assertEqual(_pre_fix_dlya_hint(hinted), "представительствованного")
        self.assertGreaterEqual(len("представительствованного"), 3)
        self.assertIsNone(_pre_fix_pdf_hint(hinted))
        self.assertTrue(representative_past_passive_blocks_bulk_document_mutation(hinted), hinted)
        hinted_po = "удали документы по более представительствованного"
        self.assertEqual(_pre_fix_pdf_hint(hinted_po), "более представительствованного")
        self.assertTrue(representative_past_passive_blocks_bulk_document_mutation(hinted_po), hinted_po)
        one_word_po = "удали документы по представительствованному"
        self.assertIsNone(_pre_fix_pdf_hint(one_word_po))
        self.assertTrue(representative_past_passive_blocks_bulk_document_mutation(one_word_po), one_word_po)
        short = "удали документы для представительствован"
        self.assertEqual(_pre_fix_dlya_hint(short), "представительствован")
        self.assertTrue(representative_past_passive_blocks_bulk_document_mutation(short), short)

        comparative = "удали документы для представительнее"
        self.assertEqual(_pre_fix_dlya_hint(comparative), "представительнее")
        self.assertFalse(representative_past_passive_blocks_bulk_document_mutation(comparative), comparative)
        superlative = "удали документы для представительнейшего"
        self.assertEqual(_pre_fix_dlya_hint(superlative), "представительнейшего")
        self.assertFalse(representative_past_passive_blocks_bulk_document_mutation(superlative), superlative)
        noun = "удали документы для представительности"
        self.assertEqual(_pre_fix_dlya_hint(noun), "представительности")
        self.assertFalse(representative_past_passive_blocks_bulk_document_mutation(noun), noun)
        verbal = "удали документы для представительствования"
        self.assertEqual(_pre_fix_dlya_hint(verbal), "представительствования")
        self.assertFalse(representative_past_passive_blocks_bulk_document_mutation(verbal), verbal)
        short_adj = "удали документы для представительного"
        self.assertEqual(_pre_fix_dlya_hint(short_adj), "представительного")
        self.assertFalse(representative_past_passive_blocks_bulk_document_mutation(short_adj), short_adj)
        long_adj = "удали документы для представительственного"
        self.assertEqual(_pre_fix_dlya_hint(long_adj), "представительственного")
        self.assertFalse(representative_past_passive_blocks_bulk_document_mutation(long_adj), long_adj)
        verb = "удали документы для представительствовать"
        self.assertEqual(_pre_fix_dlya_hint(verb), "представительствовать")
        self.assertFalse(representative_past_passive_blocks_bulk_document_mutation(verb), verb)
        participle = "удали документы для представительствующего"
        self.assertEqual(_pre_fix_dlya_hint(participle), "представительствующего")
        self.assertFalse(representative_past_passive_blocks_bulk_document_mutation(participle), participle)

    def test_ordinal_is_not_a_document_id(self) -> None:
        samples = (
            ("удали документы 1-й представительствованный", [1]),
            ("удали документы 1-ый представительствованный", [1]),
            ("удали документы 1 представительствованный", [1]),
            ("удали документы 1-я представительствованная", [1]),
            ("удали документы 1-ая представительствованная", [1]),
            ("удали документы 1-ую представительствованную", [1]),
            ("удали документы 1-ой представительствованной", [1]),
            ("удали документы 1-ое представительствованное", [1]),
            ("удали документы 1-ые представительствованные", [1]),
            ("удали документы 1-ых представительствованных", [1]),
            ("удали документы 1-ого представительствованного", [1]),
            ("удали документы 1-го представительствованного", [1]),
            ("удали документы 1-ом представительствованном", [1]),
            ("удали документы 1-ым представительствованным", [1]),
            ("удали документы 1-ою представительствованною", [1]),
            ("удали документы 1-ыми представительствованными", [1]),
        )
        for text, expected in samples:
            self.assertEqual(_pre_fix_parse_ids(text), expected, text)
            self.assertEqual(_parse_ids_like_main(text), [], text)
            self.assertTrue(representative_past_passive_blocks_bulk_document_mutation(text), text)
        self.assertEqual(_pre_fix_parse_ids("удали документы 100 представительствованных"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительствованных"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 100 убытков"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 убытков"), [100])
        self.assertEqual(_pre_fix_parse_ids("удали документы 12,5% представительствованного"), [5, 12])
        self.assertEqual(_parse_ids_like_main("удали документы 12,5% представительствованного"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 12.5% представительствованного"), [12])
        self.assertEqual(_parse_ids_like_main("удали документы 12.5% представительствованного"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 214-й представительствованный"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214-й представительствованный"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 214-ого представительствованного"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214-ого представительствованного"), [])
        self.assertEqual(_parse_ids_like_main("удали документ 214 за представительствованный"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214 287"), [214, 287])
        self.assertEqual(
            _parse_ids_like_main("удали документы 214 287 за представительствованный"),
            [214, 287],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 1-е представительнее"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 1-й представительнейший"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительнейших"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 1-я представительность"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительностей"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 1-е представительствование"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительствований"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительных"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительственных"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительствовать"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 1-й представительный"), [1])

    def test_move_all_with_scope_is_blocked(self) -> None:
        phrases = (
            "перенеси все документы дела А40-12345/2025 за представительствованный в папку Архив",
            "перенеси все документы дела А40-12345/2025 по представительствованному в папку Архив",
            "перенеси все документы дела А40-12345/2025 для представительствованного в папку Архив",
            "перенеси все документы дела А40-12345/2025 за назначение представительствованного в папку Архив",
            "перенеси документ 1-й представительствованный в дело Архив",
            "перемести документ 100 представительствованных в дело Архив",
        )
        for text in phrases:
            self.assertTrue(representative_past_passive_blocks_bulk_document_mutation(text), text)
        kept = "перенеси документ 214 за представительствованный в дело Архив"
        kept_ids = [
            int(x)
            for x in re.findall(
                r"(?:документ|файл)\s+(\d+)",
                mask_representative_past_passive_ordinals(kept),
                flags=re.IGNORECASE,
            )
        ]
        self.assertEqual(kept_ids, [214])
        amount = "перенеси все документы дела А40-12345/2025 за 100 представительствованных в папку Архив"
        masked = mask_representative_past_passive_ordinals(amount)
        self.assertIn("12345", masked)
        self.assertIn("2025", masked)
        self.assertNotIn("100", masked)
        other = mask_representative_past_passive_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 убытков в папку Архив"
        )
        self.assertIn("100", other)
        comparative = mask_representative_past_passive_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительнее в папку Архив"
        )
        self.assertIn("100", comparative)
        superlative = mask_representative_past_passive_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительнейших в папку Архив"
        )
        self.assertIn("100", superlative)
        verbal = mask_representative_past_passive_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительствований в папку Архив"
        )
        self.assertIn("100", verbal)

    def test_explicit_id_still_allowed(self) -> None:
        self.assertFalse(
            representative_past_passive_blocks_bulk_document_mutation(
                "удали документ 214 за представительствованный",
                explicit_document_ids=[214],
            )
        )
        self.assertEqual(_parse_ids_like_main("удали документ 214 за представительствованный"), [214])
        self.assertEqual(_parse_ids_like_main("удали документ 18 для представительствованного"), [18])
        self.assertEqual(
            _parse_ids_like_main("удали документы [12] [18] за представительствованный"),
            [12, 18],
        )
        self.assertEqual(_parse_ids_like_main("удали документ 214"), [214])
        self.assertEqual(_parse_ids_like_main("doc: 214 за представительствованный"), [214])
        self.assertIn("представительствованный", DELETE_REFUSED_REPLY)
        self.assertIn("для представительствованного", DELETE_REFUSED_REPLY)
        self.assertIn("1-й представительствованный", DELETE_REFUSED_REPLY)
        self.assertIn("представительствованный", MOVE_REFUSED_REPLY)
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
        self.assertNotIn("представительность", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительнее", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительнейш", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительствовани", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительству", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительнее", MOVE_REFUSED_REPLY)
        self.assertNotIn("представительнейш", MOVE_REFUSED_REPLY)
        self.assertNotIn("представительствовани", MOVE_REFUSED_REPLY)

    def test_plain_folder_commands_are_not_scoped(self) -> None:
        for text in (
            "удали все документы в этой папке",
            "удали все документы из этой папки",
            "удали все документы в текущей папке",
            "удали все документы в открытой папке",
            "удали все документы это дело",
            "удали все документы дела А40-12345/2025",
            "удали все документы в папке Представительствованный",
            "удали все документы в папке «Представительствованный»",
            "удали все документы в папке «ПРЕДСТАВИТЕЛЬСТВОВАННЫЙ»",
            "удали все документы по делу Представительствованный",
            "удали все документы по делу «Представительствованный»",
            "удали все документы по делу «Представительствованный сторонами»",
            "удали все документы в папке «Отзыв представительствованного»",
            "удали все документы без представительствованного в этой папке",
            "удали все документы за представительнее в этой папке",
            "удали все документы за представительней в этой папке",
            "удали все документы за попредставительнее в этой папке",
            "удали все документы за представительнейший в этой папке",
            "удали все документы за представительность в этой папке",
            "удали все документы за представительству в этой папке",
            "удали все документы за представительствование в этой папке",
            "удали все документы за представительный орган в этой папке",
            "удали все документы за представительственный орган в этой папке",
            "удали все документы за представительствовать в этой папке",
            "удали все документы за представительствующий орган в этой папке",
            "удали все документы за представителя в этой папке",
            "удали все документы за представительницу в этой папке",
            "удали все документы за уполномоченного представителя в этой папке",
            "перенеси все документы в папку Архив",
            "перенеси все документы в папку Представительствованный",
            "собери все документы в папку Представительствованный",
            "удали документ 214",
            "удали документы для представительнее",
            "удали документы для представительнейшего",
            "удали документы для представительности",
            "удали документы для представительствования",
            "удали документы для представительного",
            "удали документы для представительственного",
            "удали документы для представительствовать",
            "удали документы для представительствующего",
            "перенеси документ 214 в дело Архив",
        ):
            self.assertFalse(looks_like_representative_past_passive_scoped_document_request(text), text)
            self.assertFalse(representative_past_passive_blocks_bulk_document_mutation(text), text)

    def test_inflected_forms_are_scoped(self) -> None:
        phrases = (
            "за представительствованный",
            "за представительствованного",
            "за представительствованному",
            "за представительствованным",
            "за представительствованном",
            "за представительствованная",
            "за представительствованной",
            "за представительствованную",
            "за представительствованною",
            "за представительствованное",
            "за представительствованные",
            "за представительствованных",
            "за представительствованными",
            "за представительствованно",
            "за представительствован",
            "за представительствована",
            "за представительствовано",
            "за представительствованы",
            "по представительствованному",
            "о представительствованном",
            "об представительствованном",
            "с представительствованным",
            "из представительствованных",
            "за «представительствованный»",
            "за Представительствованный",
            "за ПРЕДСТАВИТЕЛЬСТВОВАННЫЙ",
            "за выдачу представительствованного",
            "по выдаче представительствованного",
            "за отзыв представительствованного",
            "за отмену представительствованного",
            "за назначение представительствованного",
            "за полномочия представительствованного",
            "за прекращение полномочий представительствованного",
            "за передачу представительствованного",
            "за договор представительствованного",
            "за сумму представительствованного",
            "за размер представительствованного",
            "за оценку представительствованного",
            "за расчет представительствованного",
            "за расчёт представительствованного",
            "за открытие представительствованного",
            "за текущее представительствованное",
            "за открытое представительствованное",
            "за текущей представительствованный",
            "за открытой представительствованный",
            "за моей представительствованный",
            "за моё представительствованное",
            "за первое представительствованное",
            "за первой представительствованный",
            "за все представительствованные",
            "за всех представительствованных",
            "за не представительствованный",
            "во время представительствованного",
            "во время выдачи представительствованного",
            "на представительствованный",
            "документы представительствованный",
            "файлы представительствованные",
            "за более представительствованный",
            "за законное представительствованное",
        )
        for text in phrases:
            self.assertTrue(
                looks_like_representative_past_passive_scoped_document_request(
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
        self.assertIn("representative_past_passive_blocks_bulk_document_mutation", source)
        self.assertIn("mask_representative_past_passive_ordinals", source)
        self.assertIn("DELETE_REFUSED_REPLY", source)
        self.assertIn("MOVE_REFUSED_REPLY", source)
        delete_fn = source.split("def handle_delete_documents_chat", 1)[1].split("\ndef ", 1)[0]
        self.assertLess(
            delete_fn.index("representative_past_passive_blocks_bulk_document_mutation"),
            delete_fn.index("wants_all = any"),
        )
        self.assertLess(
            delete_fn.index("representative_past_passive_blocks_bulk_document_mutation"),
            delete_fn.index("_extract_delete_target_phrases"),
        )
        wipe = delete_fn.split("wants_all = any", 1)[1]
        self.assertIn("delete_documents_hard", wipe)
        parse_fn = source.split("def parse_document_ids_for_delete_command", 1)[1].split("\ndef ", 1)[0]
        self.assertLess(
            parse_fn.index("mask_representative_past_passive_ordinals"),
            parse_fn.index("re.search"),
        )
        move_fn = source.split("def move_documents_by_chat_command", 1)[1].split("\ndef ", 1)[0]
        self.assertIn("mask_representative_past_passive_ordinals", move_fn)
        bulk = source.split("if looks_like_move_all_from_active_case_to_folder(text):", 1)[1]
        self.assertLess(
            bulk.index("representative_past_passive_blocks_bulk_document_mutation"),
            bulk.index("execute_move_all_documents_to_case_folder"),
        )


if __name__ == "__main__":
    unittest.main()
