"""Superlative «представительнейший» must not wipe a folder or delete the wrong document.

Pre-fix, handle_delete_documents_chat treated «все документы» plus «в этой
папке» (or «текущ» / «открыт», or a case number) as delete-every-file.
«для представительнейшего» is a PDF-text hint, so «удали документы для
представительнейшего» deleted every file whose name or text contained
that word. «по более представительнейшего» is a two-word hint and did
the same. parse_document_ids_for_delete_command read «1-й
представительнейший» as document id 1.

A folder titled «Представительнейший» is not this guard. «без
представительнейшего» is not this guard. «представительнее»,
«представительней», «представительность», «представительствование»,
«представительный», «представительственный», «представительствовать»,
«представительствующий», «представительство», «представительствованный»,
«представитель», and «представительница» are not this guard.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from app.calendar_representative_superlative import (
    DELETE_REFUSED_REPLY,
    MOVE_REFUSED_REPLY,
    looks_like_representative_superlative_scoped_document_request,
    mask_representative_superlative_ordinals,
    representative_superlative_blocks_bulk_document_mutation,
)


def _parse_ids_like_main(text: str) -> list[int]:
    raw = text or ""
    ids = [int(x) for x in re.findall(r"\[(\d+)\]", raw)]
    ids.extend(int(x) for x in re.findall(r"(?i)\bdoc[.:]?\s*(\d+)\b", raw))
    if ids:
        return sorted(set(ids))
    safe = mask_representative_superlative_ordinals(raw)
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


class RepresentativeSuperlativeFolderWipeTest(unittest.TestCase):
    def test_pre_fix_folder_phrase_selects_active_case(self) -> None:
        samples = (
            "удали все документы за представительнейший в этой папке",
            "удали все документы по представительнейшему в этой папке",
            "удали все документы о представительнейшем в этой папке",
            "удали все документы об представительнейшем в этой папке",
            "удали все документы для представительнейшего в этой папке",
            "удали все документы за выдачу представительнейшего в этой папке",
            "удали все документы за отзыв представительнейшего в этой папке",
            "удали все документы за отмену представительнейшего в этой папке",
            "удали все документы за назначение представительнейшего в этой папке",
            "удали все документы за полномочия представительнейшего в этой папке",
            "удали все документы за прекращение полномочий представительнейшего в этой папке",
            "удали все документы за сумму представительнейшего в этой папке",
            "удали все документы за размер представительнейшего в этой папке",
            "удали все документы за оценку представительнейшего в этой папке",
            "удали все документы за расчет представительнейшего в этой папке",
            "удали все документы за расчёт представительнейшего в этой папке",
            "удали все документы за открытие представительнейшего",
            "удали все документы за текущее представительнейшее",
            "удали все документы за открытое представительнейшее",
            "удали все документы за текущей представительнейший",
            "удали все документы за открытой представительнейший",
            "удали все файлы за представительнейший в этой папке",
            "удали все документы за представительнейше в этой папке",
            "удали все документы за наипредставительнейший в этой папке",
            "удали все документы за наипредставительнейшего в этой папке",
            "удали все документы за более представительнейший в этой папке",
            "удали все документы за представительнейшый в этой папке",
        )
        for sample in samples:
            self.assertTrue(_pre_fix_selects_active_folder(sample), sample)
            self.assertTrue(_wants_all(sample), sample)
            self.assertTrue(representative_superlative_blocks_bulk_document_mutation(sample), sample)

        numbered = "удали все документы дела А40-12345/2025 за представительнейший"
        self.assertTrue(_wants_all(numbered), numbered)
        self.assertRegex(numbered, r"А40-12345/2025")
        self.assertTrue(representative_superlative_blocks_bulk_document_mutation(numbered), numbered)

        hinted = "удали документы для представительнейшего"
        self.assertEqual(_pre_fix_dlya_hint(hinted), "представительнейшего")
        self.assertGreaterEqual(len("представительнейшего"), 3)
        self.assertIsNone(_pre_fix_pdf_hint(hinted))
        self.assertTrue(representative_superlative_blocks_bulk_document_mutation(hinted), hinted)
        hinted_po = "удали документы по более представительнейшего"
        self.assertEqual(_pre_fix_pdf_hint(hinted_po), "более представительнейшего")
        self.assertTrue(representative_superlative_blocks_bulk_document_mutation(hinted_po), hinted_po)
        one_word_po = "удали документы по представительнейшему"
        self.assertIsNone(_pre_fix_pdf_hint(one_word_po))
        self.assertTrue(representative_superlative_blocks_bulk_document_mutation(one_word_po), one_word_po)
        prefixed = "удали документы для наипредставительнейшего"
        self.assertEqual(_pre_fix_dlya_hint(prefixed), "наипредставительнейшего")
        self.assertTrue(representative_superlative_blocks_bulk_document_mutation(prefixed), prefixed)
        adverb = "удали документы для представительнейше"
        self.assertEqual(_pre_fix_dlya_hint(adverb), "представительнейше")
        self.assertTrue(representative_superlative_blocks_bulk_document_mutation(adverb), adverb)

        comparative = "удали документы для представительнее"
        self.assertEqual(_pre_fix_dlya_hint(comparative), "представительнее")
        self.assertFalse(representative_superlative_blocks_bulk_document_mutation(comparative), comparative)
        comparative_short = "удали документы для представительней"
        self.assertEqual(_pre_fix_dlya_hint(comparative_short), "представительней")
        self.assertFalse(
            representative_superlative_blocks_bulk_document_mutation(comparative_short),
            comparative_short,
        )
        noun = "удали документы для представительности"
        self.assertEqual(_pre_fix_dlya_hint(noun), "представительности")
        self.assertFalse(representative_superlative_blocks_bulk_document_mutation(noun), noun)
        verbal = "удали документы для представительствования"
        self.assertEqual(_pre_fix_dlya_hint(verbal), "представительствования")
        self.assertFalse(representative_superlative_blocks_bulk_document_mutation(verbal), verbal)
        short_adj = "удали документы для представительного"
        self.assertEqual(_pre_fix_dlya_hint(short_adj), "представительного")
        self.assertFalse(representative_superlative_blocks_bulk_document_mutation(short_adj), short_adj)
        long_adj = "удали документы для представительственного"
        self.assertEqual(_pre_fix_dlya_hint(long_adj), "представительственного")
        self.assertFalse(representative_superlative_blocks_bulk_document_mutation(long_adj), long_adj)
        verb = "удали документы для представительствовать"
        self.assertEqual(_pre_fix_dlya_hint(verb), "представительствовать")
        self.assertFalse(representative_superlative_blocks_bulk_document_mutation(verb), verb)
        participle = "удали документы для представительствующего"
        self.assertEqual(_pre_fix_dlya_hint(participle), "представительствующего")
        self.assertFalse(representative_superlative_blocks_bulk_document_mutation(participle), participle)
        past = "удали документы для представительствованного"
        self.assertEqual(_pre_fix_dlya_hint(past), "представительствованного")
        self.assertFalse(representative_superlative_blocks_bulk_document_mutation(past), past)
        pertaining = "удали документы для представительского"
        self.assertEqual(_pre_fix_dlya_hint(pertaining), "представительского")
        self.assertFalse(representative_superlative_blocks_bulk_document_mutation(pertaining), pertaining)
        pertaining_adverb = "удали документы для представительски"
        self.assertEqual(_pre_fix_dlya_hint(pertaining_adverb), "представительски")
        self.assertFalse(
            representative_superlative_blocks_bulk_document_mutation(pertaining_adverb),
            pertaining_adverb,
        )

    def test_ordinal_is_not_a_document_id(self) -> None:
        samples = (
            ("удали документы 1-й представительнейший", [1]),
            ("удали документы 1-ый представительнейший", [1]),
            ("удали документы 1-ий представительнейший", [1]),
            ("удали документы 1 представительнейший", [1]),
            ("удали документы 1-я представительнейшая", [1]),
            ("удали документы 1-ая представительнейшая", [1]),
            ("удали документы 1-ую представительнейшую", [1]),
            ("удали документы 1-ой представительнейшей", [1]),
            ("удали документы 1-ей представительнейшей", [1]),
            ("удали документы 1-е представительнейшее", [1]),
            ("удали документы 1-ее представительнейшее", [1]),
            ("удали документы 1-ое представительнейшее", [1]),
            ("удали документы 1-ые представительнейшие", [1]),
            ("удали документы 1-ие представительнейшие", [1]),
            ("удали документы 1-ых представительнейших", [1]),
            ("удали документы 1-их представительнейших", [1]),
            ("удали документы 1-ого представительнейшего", [1]),
            ("удали документы 1-го представительнейшего", [1]),
            ("удали документы 1-ом представительнейшем", [1]),
            ("удали документы 1-ем представительнейшем", [1]),
            ("удали документы 1-ым представительнейшим", [1]),
            ("удали документы 1-им представительнейшим", [1]),
            ("удали документы 1-ою представительнейшею", [1]),
            ("удали документы 1-ею представительнейшею", [1]),
            ("удали документы 1-ыми представительнейшими", [1]),
            ("удали документы 1-ими представительнейшими", [1]),
        )
        for text, expected in samples:
            self.assertEqual(_pre_fix_parse_ids(text), expected, text)
            self.assertEqual(_parse_ids_like_main(text), [], text)
            self.assertTrue(representative_superlative_blocks_bulk_document_mutation(text), text)
        self.assertEqual(_pre_fix_parse_ids("удали документы 100 представительнейших"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительнейших"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 100 убытков"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 убытков"), [100])
        self.assertEqual(_pre_fix_parse_ids("удали документы 12,5% представительнейшего"), [5, 12])
        self.assertEqual(_parse_ids_like_main("удали документы 12,5% представительнейшего"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 12.5% представительнейшего"), [12])
        self.assertEqual(_parse_ids_like_main("удали документы 12.5% представительнейшего"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 214-й представительнейший"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214-й представительнейший"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 214-ого представительнейшего"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214-ого представительнейшего"), [])
        self.assertEqual(_parse_ids_like_main("удали документ 214 за представительнейший"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214 287"), [214, 287])
        self.assertEqual(
            _parse_ids_like_main("удали документы 214 287 за представительнейший"),
            [214, 287],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 1-е представительнее"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 1-й представительней"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительнее"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 1-я представительность"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительностей"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 1-е представительствование"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительствований"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительных"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительственных"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительствовать"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 1-й представительный"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 1-й представительствованный"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительствованных"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 1-й представительский"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительских"), [100])

    def test_move_all_with_scope_is_blocked(self) -> None:
        phrases = (
            "перенеси все документы дела А40-12345/2025 за представительнейший в папку Архив",
            "перенеси все документы дела А40-12345/2025 по представительнейшему в папку Архив",
            "перенеси все документы дела А40-12345/2025 для представительнейшего в папку Архив",
            "перенеси все документы дела А40-12345/2025 за назначение представительнейшего в папку Архив",
            "перенеси документ 1-й представительнейший в дело Архив",
            "перемести документ 100 представительнейших в дело Архив",
        )
        for text in phrases:
            self.assertTrue(representative_superlative_blocks_bulk_document_mutation(text), text)
        kept = "перенеси документ 214 за представительнейший в дело Архив"
        kept_ids = [
            int(x)
            for x in re.findall(
                r"(?:документ|файл)\s+(\d+)",
                mask_representative_superlative_ordinals(kept),
                flags=re.IGNORECASE,
            )
        ]
        self.assertEqual(kept_ids, [214])
        amount = "перенеси все документы дела А40-12345/2025 за 100 представительнейших в папку Архив"
        masked = mask_representative_superlative_ordinals(amount)
        self.assertIn("12345", masked)
        self.assertIn("2025", masked)
        self.assertNotIn("100", masked)
        other = mask_representative_superlative_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 убытков в папку Архив"
        )
        self.assertIn("100", other)
        comparative = mask_representative_superlative_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительнее в папку Архив"
        )
        self.assertIn("100", comparative)
        past = mask_representative_superlative_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительствованных в папку Архив"
        )
        self.assertIn("100", past)
        verbal = mask_representative_superlative_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительствований в папку Архив"
        )
        self.assertIn("100", verbal)
        pertaining = mask_representative_superlative_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительских в папку Архив"
        )
        self.assertIn("100", pertaining)

    def test_explicit_id_still_allowed(self) -> None:
        self.assertFalse(
            representative_superlative_blocks_bulk_document_mutation(
                "удали документ 214 за представительнейший",
                explicit_document_ids=[214],
            )
        )
        self.assertEqual(_parse_ids_like_main("удали документ 214 за представительнейший"), [214])
        self.assertEqual(_parse_ids_like_main("удали документ 18 для представительнейшего"), [18])
        self.assertEqual(
            _parse_ids_like_main("удали документы [12] [18] за представительнейший"),
            [12, 18],
        )
        self.assertEqual(_parse_ids_like_main("удали документ 214"), [214])
        self.assertEqual(_parse_ids_like_main("doc: 214 за представительнейший"), [214])
        self.assertIn("представительнейший", DELETE_REFUSED_REPLY)
        self.assertIn("для представительнейшего", DELETE_REFUSED_REPLY)
        self.assertIn("1-й представительнейший", DELETE_REFUSED_REPLY)
        self.assertIn("представительнейший", MOVE_REFUSED_REPLY)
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
        self.assertNotIn("представительствовани", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительству", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительствован", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительск", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительск", MOVE_REFUSED_REPLY)
        self.assertNotIn("представительнее", MOVE_REFUSED_REPLY)
        self.assertNotIn("представительствовани", MOVE_REFUSED_REPLY)
        self.assertNotIn("представительствован", MOVE_REFUSED_REPLY)

    def test_plain_folder_commands_are_not_scoped(self) -> None:
        for text in (
            "удали все документы в этой папке",
            "удали все документы из этой папки",
            "удали все документы в текущей папке",
            "удали все документы в открытой папке",
            "удали все документы это дело",
            "удали все документы дела А40-12345/2025",
            "удали все документы в папке Представительнейший",
            "удали все документы в папке «Представительнейший»",
            "удали все документы в папке «ПРЕДСТАВИТЕЛЬНЕЙШИЙ»",
            "удали все документы по делу Представительнейший",
            "удали все документы по делу «Представительнейший»",
            "удали все документы по делу «Представительнейший сторонами»",
            "удали все документы в папке «Отзыв представительнейшего»",
            "удали все документы без представительнейшего в этой папке",
            "удали все документы за представительнее в этой папке",
            "удали все документы за представительней в этой папке",
            "удали все документы за попредставительнее в этой папке",
            "удали все документы за представительность в этой папке",
            "удали все документы за представительству в этой папке",
            "удали все документы за представительствование в этой папке",
            "удали все документы за представительный орган в этой папке",
            "удали все документы за представительственный орган в этой папке",
            "удали все документы за представительствовать в этой папке",
            "удали все документы за представительствующий орган в этой папке",
            "удали все документы за представительствованный в этой папке",
            "удали все документы за представительствованно в этой папке",
            "удали все документы за представителя в этой папке",
            "удали все документы за представительницу в этой папке",
            "удали все документы за уполномоченного представителя в этой папке",
            "удали все документы за представительнейш в этой папке",
            "удали все документы за представительский в этой папке",
            "удали все документы за представительского в этой папке",
            "удали все документы за представительски в этой папке",
            "удали документы для представительского",
            "удали документы для представительски",
            "перенеси все документы в папку Архив",
            "перенеси все документы в папку Представительнейший",
            "собери все документы в папку Представительнейший",
            "удали документ 214",
            "удали документы для представительнее",
            "удали документы для представительней",
            "удали документы для представительности",
            "удали документы для представительствования",
            "удали документы для представительного",
            "удали документы для представительственного",
            "удали документы для представительствовать",
            "удали документы для представительствующего",
            "удали документы для представительствованного",
            "перенеси документ 214 в дело Архив",
        ):
            self.assertFalse(looks_like_representative_superlative_scoped_document_request(text), text)
            self.assertFalse(representative_superlative_blocks_bulk_document_mutation(text), text)

    def test_inflected_forms_are_scoped(self) -> None:
        phrases = (
            "за представительнейший",
            "за представительнейшего",
            "за представительнейшему",
            "за представительнейшим",
            "за представительнейшем",
            "за представительнейшая",
            "за представительнейшей",
            "за представительнейшую",
            "за представительнейшею",
            "за представительнейшее",
            "за представительнейшие",
            "за представительнейших",
            "за представительнейшими",
            "за представительнейше",
            "за представительнейшый",
            "за представительнейшого",
            "за наипредставительнейший",
            "за наипредставительнейшего",
            "за наипредставительнейшее",
            "за наипредставительнейше",
            "по представительнейшему",
            "о представительнейшем",
            "об представительнейшем",
            "с представительнейшим",
            "из представительнейших",
            "за «представительнейший»",
            "за Представительнейший",
            "за ПРЕДСТАВИТЕЛЬНЕЙШИЙ",
            "за выдачу представительнейшего",
            "по выдаче представительнейшего",
            "за отзыв представительнейшего",
            "за отмену представительнейшего",
            "за назначение представительнейшего",
            "за полномочия представительнейшего",
            "за прекращение полномочий представительнейшего",
            "за передачу представительнейшего",
            "за договор представительнейшего",
            "за сумму представительнейшего",
            "за размер представительнейшего",
            "за оценку представительнейшего",
            "за расчет представительнейшего",
            "за расчёт представительнейшего",
            "за открытие представительнейшего",
            "за текущее представительнейшее",
            "за открытое представительнейшее",
            "за текущей представительнейший",
            "за открытой представительнейший",
            "за моей представительнейший",
            "за моё представительнейшее",
            "за первое представительнейшее",
            "за первой представительнейший",
            "за все представительнейшие",
            "за всех представительнейших",
            "за не представительнейший",
            "во время представительнейшего",
            "во время выдачи представительнейшего",
            "на представительнейший",
            "документы представительнейший",
            "файлы представительнейшие",
            "за более представительнейший",
            "за законное представительнейшее",
        )
        for text in phrases:
            self.assertTrue(
                looks_like_representative_superlative_scoped_document_request(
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
        self.assertIn("representative_superlative_blocks_bulk_document_mutation", source)
        self.assertIn("mask_representative_superlative_ordinals", source)
        self.assertIn("DELETE_REFUSED_REPLY", source)
        self.assertIn("MOVE_REFUSED_REPLY", source)
        delete_fn = source.split("def handle_delete_documents_chat", 1)[1].split("\ndef ", 1)[0]
        self.assertLess(
            delete_fn.index("representative_superlative_blocks_bulk_document_mutation"),
            delete_fn.index("wants_all = any"),
        )
        self.assertLess(
            delete_fn.index("representative_superlative_blocks_bulk_document_mutation"),
            delete_fn.index("_extract_delete_target_phrases"),
        )
        wipe = delete_fn.split("wants_all = any", 1)[1]
        self.assertIn("delete_documents_hard", wipe)
        parse_fn = source.split("def parse_document_ids_for_delete_command", 1)[1].split("\ndef ", 1)[0]
        self.assertLess(
            parse_fn.index("mask_representative_superlative_ordinals"),
            parse_fn.index("re.search"),
        )
        move_fn = source.split("def move_documents_by_chat_command", 1)[1].split("\ndef ", 1)[0]
        self.assertIn("mask_representative_superlative_ordinals", move_fn)
        bulk = source.split("if looks_like_move_all_from_active_case_to_folder(text):", 1)[1]
        self.assertLess(
            bulk.index("representative_superlative_blocks_bulk_document_mutation"),
            bulk.index("execute_move_all_documents_to_case_folder"),
        )


if __name__ == "__main__":
    unittest.main()
