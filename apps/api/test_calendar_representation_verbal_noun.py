"""Verbal-noun chat must not wipe a folder or delete the wrong document.

Pre-fix, handle_delete_documents_chat treated «все документы» plus «в этой
папке» (or «текущ» / «открыт», or a case number) as delete-every-file.
«для представительствования» is a PDF-text hint, so «удали документы для
представительствования» deleted every file whose name or text contained
that word. «по законному представительствованию» is a two-word hint and
did the same. parse_document_ids_for_delete_command read «1-е
представительствование» as document id 1.

A folder titled «Представительствование» is not this guard. «без
представительствования» is not this guard. «представительство» (including
bare dative «представительству»), «представительный»,
«представительственный», «представительствовать»,
«представительствующий», «представительность», «представительнее»,
«представитель», and «представительница» are not this guard.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from app.calendar_representation_verbal_noun import (
    DELETE_REFUSED_REPLY,
    MOVE_REFUSED_REPLY,
    looks_like_representation_verbal_noun_scoped_document_request,
    mask_representation_verbal_noun_ordinals,
    representation_verbal_noun_blocks_bulk_document_mutation,
)


def _parse_ids_like_main(text: str) -> list[int]:
    raw = text or ""
    ids = [int(x) for x in re.findall(r"\[(\d+)\]", raw)]
    ids.extend(int(x) for x in re.findall(r"(?i)\bdoc[.:]?\s*(\d+)\b", raw))
    if ids:
        return sorted(set(ids))
    safe = mask_representation_verbal_noun_ordinals(raw)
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


class RepresentationVerbalNounFolderWipeTest(unittest.TestCase):
    def test_pre_fix_folder_phrase_selects_active_case(self) -> None:
        samples = (
            "удали все документы за представительствование в этой папке",
            "удали все документы по представительствованию в этой папке",
            "удали все документы о представительствовании в этой папке",
            "удали все документы об представительствовании в этой папке",
            "удали все документы для представительствования в этой папке",
            "удали все документы за выдачу представительствования в этой папке",
            "удали все документы за отзыв представительствования в этой папке",
            "удали все документы за отмену представительствования в этой папке",
            "удали все документы за назначение представительствования в этой папке",
            "удали все документы за полномочия представительствования в этой папке",
            "удали все документы за прекращение полномочий представительствования в этой папке",
            "удали все документы за сумму представительствования в этой папке",
            "удали все документы за размер представительствования в этой папке",
            "удали все документы за оценку представительствования в этой папке",
            "удали все документы за расчет представительствования в этой папке",
            "удали все документы за расчёт представительствования в этой папке",
            "удали все документы за открытие представительствования",
            "удали все документы за текущее представительствование",
            "удали все документы за открытое представительствование",
            "удали все документы за текущего представительствования",
            "удали все документы за открытого представительствования",
            "удали все файлы за представительствование в этой папке",
            "удали все документы из представительствований в этой папке",
            "удали все документы за законное представительствование в этой папке",
            "удали все документы за законного представительствования в этой папке",
        )
        for sample in samples:
            self.assertTrue(_pre_fix_selects_active_folder(sample), sample)
            self.assertTrue(_wants_all(sample), sample)
            self.assertTrue(
                representation_verbal_noun_blocks_bulk_document_mutation(sample), sample
            )

        numbered = "удали все документы дела А40-12345/2025 за представительствование"
        self.assertTrue(_wants_all(numbered), numbered)
        self.assertRegex(numbered, r"А40-12345/2025")
        self.assertTrue(representation_verbal_noun_blocks_bulk_document_mutation(numbered), numbered)

        hinted = "удали документы для представительствования"
        self.assertEqual(_pre_fix_dlya_hint(hinted), "представительствования")
        self.assertGreaterEqual(len("представительствования"), 3)
        self.assertIsNone(_pre_fix_pdf_hint(hinted))
        self.assertTrue(representation_verbal_noun_blocks_bulk_document_mutation(hinted), hinted)
        hinted_po = "удали документы по законному представительствованию"
        self.assertEqual(_pre_fix_pdf_hint(hinted_po), "законному представительствованию")
        self.assertTrue(
            representation_verbal_noun_blocks_bulk_document_mutation(hinted_po), hinted_po
        )
        one_word_po = "удали документы по представительствованию"
        self.assertIsNone(_pre_fix_pdf_hint(one_word_po))
        self.assertTrue(
            representation_verbal_noun_blocks_bulk_document_mutation(one_word_po), one_word_po
        )
        noun = "удали документы для представительства"
        self.assertEqual(_pre_fix_dlya_hint(noun), "представительства")
        self.assertFalse(representation_verbal_noun_blocks_bulk_document_mutation(noun), noun)
        dative = "удали документы для представительству"
        self.assertEqual(_pre_fix_dlya_hint(dative), "представительству")
        self.assertFalse(representation_verbal_noun_blocks_bulk_document_mutation(dative), dative)
        short_adj = "удали документы для представительного"
        self.assertEqual(_pre_fix_dlya_hint(short_adj), "представительного")
        self.assertFalse(
            representation_verbal_noun_blocks_bulk_document_mutation(short_adj), short_adj
        )
        long_adj = "удали документы для представительственного"
        self.assertEqual(_pre_fix_dlya_hint(long_adj), "представительственного")
        self.assertFalse(
            representation_verbal_noun_blocks_bulk_document_mutation(long_adj), long_adj
        )
        verb = "удали документы для представительствовать"
        self.assertEqual(_pre_fix_dlya_hint(verb), "представительствовать")
        self.assertFalse(representation_verbal_noun_blocks_bulk_document_mutation(verb), verb)
        participle = "удали документы для представительствующего"
        self.assertEqual(_pre_fix_dlya_hint(participle), "представительствующего")
        self.assertFalse(
            representation_verbal_noun_blocks_bulk_document_mutation(participle), participle
        )
        quality = "удали документы для представительности"
        self.assertEqual(_pre_fix_dlya_hint(quality), "представительности")
        self.assertFalse(representation_verbal_noun_blocks_bulk_document_mutation(quality), quality)
        comparative = "удали документы для представительнее"
        self.assertEqual(_pre_fix_dlya_hint(comparative), "представительнее")
        self.assertFalse(
            representation_verbal_noun_blocks_bulk_document_mutation(comparative), comparative
        )
        person = "удали документы для представителя"
        self.assertEqual(_pre_fix_dlya_hint(person), "представителя")
        self.assertFalse(representation_verbal_noun_blocks_bulk_document_mutation(person), person)

    def test_ordinal_is_not_a_document_id(self) -> None:
        samples = (
            ("удали документы 1-е представительствование", [1]),
            ("удали документы 1-ое представительствование", [1]),
            ("удали документы 1 представительствование", [1]),
            ("удали документы 1-ого представительствования", [1]),
            ("удали документы 1-го представительствования", [1]),
            ("удали документы 2-му представительствованию", [2]),
            ("удали документы 2-ому представительствованию", [2]),
            ("удали документы 1-ым представительствованием", [1]),
            ("удали документы 1-им представительствованием", [1]),
            ("удали документы 1-ом представительствовании", [1]),
            ("удали документы 1-ем представительствовании", [1]),
            ("удали документы 1-е представительствования", [1]),
            ("удали документы 1-х представительствований", [1]),
            ("удали документы 1-я представительствования", [1]),
        )
        for text, expected in samples:
            self.assertEqual(_pre_fix_parse_ids(text), expected, text)
            self.assertEqual(_parse_ids_like_main(text), [], text)
            self.assertTrue(representation_verbal_noun_blocks_bulk_document_mutation(text), text)
        self.assertEqual(_pre_fix_parse_ids("удали документы 100 представительствований"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительствований"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 100 убытков"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 убытков"), [100])
        self.assertEqual(
            _pre_fix_parse_ids("удали документы 12,5% представительствования"),
            [5, 12],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 12,5% представительствования"), [])
        self.assertEqual(
            _pre_fix_parse_ids("удали документы 12.5% представительствования"),
            [12],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 12.5% представительствования"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 214-е представительствование"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214-е представительствование"), [])
        self.assertEqual(
            _pre_fix_parse_ids("удали документы 214-ого представительствования"), [214]
        )
        self.assertEqual(
            _parse_ids_like_main("удали документы 214-ого представительствования"), []
        )
        self.assertEqual(
            _parse_ids_like_main("удали документ 214 за представительствование"), [214]
        )
        self.assertEqual(_parse_ids_like_main("удали документы 214 287"), [214, 287])
        self.assertEqual(
            _parse_ids_like_main("удали документы 214 287 за представительствование"),
            [214, 287],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 1-е представительство"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительств"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительных"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительственных"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительствовать"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 1-й представительный"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 1-й представительствующий"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 1-й представитель"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительностей"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительнее"), [100])

    def test_move_all_with_scope_is_blocked(self) -> None:
        phrases = (
            "перенеси все документы дела А40-12345/2025 за представительствование в папку Архив",
            "перенеси все документы дела А40-12345/2025 по представительствованию в папку Архив",
            "перенеси все документы дела А40-12345/2025 для представительствования в папку Архив",
            "перенеси все документы дела А40-12345/2025 за назначение представительствования в папку Архив",
            "перенеси документ 1-е представительствование в дело Архив",
            "перемести документ 100 представительствований в дело Архив",
        )
        for text in phrases:
            self.assertTrue(representation_verbal_noun_blocks_bulk_document_mutation(text), text)
        kept = "перенеси документ 214 за представительствование в дело Архив"
        kept_ids = [
            int(x)
            for x in re.findall(
                r"(?:документ|файл)\s+(\d+)",
                mask_representation_verbal_noun_ordinals(kept),
                flags=re.IGNORECASE,
            )
        ]
        self.assertEqual(kept_ids, [214])
        amount = (
            "перенеси все документы дела А40-12345/2025 за 100 представительствований в папку Архив"
        )
        masked = mask_representation_verbal_noun_ordinals(amount)
        self.assertIn("12345", masked)
        self.assertIn("2025", masked)
        self.assertNotIn("100", masked)
        other = mask_representation_verbal_noun_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 убытков в папку Архив"
        )
        self.assertIn("100", other)
        noun = mask_representation_verbal_noun_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительств в папку Архив"
        )
        self.assertIn("100", noun)
        short_adj = mask_representation_verbal_noun_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительных в папку Архив"
        )
        self.assertIn("100", short_adj)
        verb = mask_representation_verbal_noun_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительствовать в папку Архив"
        )
        self.assertIn("100", verb)
        quality = mask_representation_verbal_noun_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительностей в папку Архив"
        )
        self.assertIn("100", quality)

    def test_explicit_id_still_allowed(self) -> None:
        self.assertFalse(
            representation_verbal_noun_blocks_bulk_document_mutation(
                "удали документ 214 за представительствование",
                explicit_document_ids=[214],
            )
        )
        self.assertEqual(
            _parse_ids_like_main("удали документ 214 за представительствование"), [214]
        )
        self.assertEqual(_parse_ids_like_main("удали документ 18 для представительствования"), [18])
        self.assertEqual(
            _parse_ids_like_main("удали документы [12] [18] за представительствование"),
            [12, 18],
        )
        self.assertEqual(_parse_ids_like_main("удали документ 214"), [214])
        self.assertEqual(_parse_ids_like_main("doc: 214 за представительствование"), [214])
        self.assertIn("представительствован", DELETE_REFUSED_REPLY)
        self.assertIn("для представительствования", DELETE_REFUSED_REPLY)
        self.assertIn("1-е представительствование", DELETE_REFUSED_REPLY)
        self.assertIn("представительствован", MOVE_REFUSED_REPLY)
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
        self.assertNotIn("представительству", DELETE_REFUSED_REPLY)

    def test_plain_folder_commands_are_not_scoped(self) -> None:
        for text in (
            "удали все документы в этой папке",
            "удали все документы из этой папки",
            "удали все документы в текущей папке",
            "удали все документы в открытой папке",
            "удали все документы это дело",
            "удали все документы дела А40-12345/2025",
            "удали все документы в папке Представительствование",
            "удали все документы в папке «Представительствование»",
            "удали все документы в папке «ПРЕДСТАВИТЕЛЬСТВОВАНИЕ»",
            "удали все документы по делу Представительствование",
            "удали все документы по делу «Представительствование»",
            "удали все документы по делу «Представительствование сторон»",
            "удали все документы в папке «Отзыв представительствования»",
            "удали все документы без представительствования в этой папке",
            "удали все документы за представительство в этой папке",
            "удали все документы за представительству в этой папке",
            "удали все документы за представительный орган в этой папке",
            "удали все документы за представительственный орган в этой папке",
            "удали все документы за представительствовать в этой папке",
            "удали все документы за представительствующий орган в этой папке",
            "удали все документы за представительность в этой папке",
            "удали все документы за представительнее в этой папке",
            "удали все документы за представителя в этой папке",
            "удали все документы за представительницу в этой папке",
            "удали все документы за уполномоченного представителя в этой папке",
            "удали все документы за доверенного представителя в этой папке",
            "перенеси все документы в папку Архив",
            "перенеси все документы в папку Представительствование",
            "собери все документы в папку Представительствование",
            "удали документ 214",
            "удали документы для представительства",
            "удали документы для представительного",
            "удали документы для представительственного",
            "удали документы для представительствовать",
            "удали документы для представительствующего",
            "удали документы для представительности",
            "удали документы для представительнее",
            "перенеси документ 214 в дело Архив",
        ):
            self.assertFalse(
                looks_like_representation_verbal_noun_scoped_document_request(text), text
            )
            self.assertFalse(representation_verbal_noun_blocks_bulk_document_mutation(text), text)

    def test_inflected_forms_are_scoped(self) -> None:
        phrases = (
            "за представительствование",
            "за представительствования",
            "по представительствованию",
            "о представительствовании",
            "об представительствовании",
            "с представительствованием",
            "из представительствований",
            "за «представительствование»",
            "за Представительствование",
            "за ПРЕДСТАВИТЕЛЬСТВОВАНИЕ",
            "за представительствованиями",
            "за представительствованиям",
            "за представительствованиях",
            "за выдачу представительствования",
            "по выдаче представительствования",
            "за отзыв представительствования",
            "за отмену представительствования",
            "за назначение представительствования",
            "за полномочия представительствования",
            "за прекращение полномочий представительствования",
            "за передачу представительствования",
            "за договор представительствования",
            "за сумму представительствования",
            "за размер представительствования",
            "за оценку представительствования",
            "за расчет представительствования",
            "за расчёт представительствования",
            "за открытие представительствования",
            "за текущее представительствование",
            "за открытое представительствование",
            "за текущего представительствования",
            "за открытого представительствования",
            "за моего представительствования",
            "за моё представительствование",
            "за первое представительствование",
            "за все представительствования",
            "за всех представительствований",
            "за не представительствование",
            "во время представительствования",
            "во время выдачи представительствования",
            "на представительствование",
            "документы представительствования",
            "файлы представительствований",
            "за законное представительствование",
            "за законного представительствования",
        )
        for text in phrases:
            self.assertTrue(
                looks_like_representation_verbal_noun_scoped_document_request(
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
        self.assertIn("representation_verbal_noun_blocks_bulk_document_mutation", source)
        self.assertIn("mask_representation_verbal_noun_ordinals", source)
        self.assertIn("DELETE_REFUSED_REPLY", source)
        self.assertIn("MOVE_REFUSED_REPLY", source)
        delete_fn = source.split("def handle_delete_documents_chat", 1)[1].split("\ndef ", 1)[0]
        self.assertLess(
            delete_fn.index("representation_verbal_noun_blocks_bulk_document_mutation"),
            delete_fn.index("wants_all = any"),
        )
        self.assertLess(
            delete_fn.index("representation_verbal_noun_blocks_bulk_document_mutation"),
            delete_fn.index("_extract_delete_target_phrases"),
        )
        wipe = delete_fn.split("wants_all = any", 1)[1]
        self.assertIn("delete_documents_hard", wipe)
        parse_fn = source.split("def parse_document_ids_for_delete_command", 1)[1].split(
            "\ndef ", 1
        )[0]
        self.assertLess(
            parse_fn.index("mask_representation_verbal_noun_ordinals"),
            parse_fn.index("re.search"),
        )
        move_fn = source.split("def move_documents_by_chat_command", 1)[1].split("\ndef ", 1)[0]
        self.assertIn("mask_representation_verbal_noun_ordinals", move_fn)
        bulk = source.split("if looks_like_move_all_from_active_case_to_folder(text):", 1)[1]
        self.assertLess(
            bulk.index("representation_verbal_noun_blocks_bulk_document_mutation"),
            bulk.index("execute_move_all_documents_to_case_folder"),
        )


if __name__ == "__main__":
    unittest.main()
