"""Representative-adjective chat must not wipe a folder or delete the wrong document.

Pre-fix, handle_delete_documents_chat treated «все документы» plus «в этой
папке» (or «текущ» / «открыт», or a case number) as delete-every-file.
«для представительственного» is a PDF-text hint, so «удали документы для
представительственного» deleted every file whose name or text contained that
word. «по законному представительственному» is a two-word hint and did the same.
parse_document_ids_for_delete_command read «1-й представительственный» as
document id 1.

A folder titled «Представительственный» is not this guard. «без
представительственного» is not this guard. «представительство»,
«представитель», «представительница», «уполномоченный представитель»,
«доверенный представитель», «представительный», and «представительствовать»
are not this guard.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from app.calendar_representative_adjective import (
    DELETE_REFUSED_REPLY,
    MOVE_REFUSED_REPLY,
    looks_like_representative_adjective_scoped_document_request,
    mask_representative_adjective_ordinals,
    representative_adjective_blocks_bulk_document_mutation,
)


def _parse_ids_like_main(text: str) -> list[int]:
    raw = text or ""
    ids = [int(x) for x in re.findall(r"\[(\d+)\]", raw)]
    ids.extend(int(x) for x in re.findall(r"(?i)\bdoc[.:]?\s*(\d+)\b", raw))
    if ids:
        return sorted(set(ids))
    safe = mask_representative_adjective_ordinals(raw)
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


class RepresentativeAdjectiveFolderWipeTest(unittest.TestCase):
    def test_pre_fix_folder_phrase_selects_active_case(self) -> None:
        samples = (
            "удали все документы за представительственный орган в этой папке",
            "удали все документы по представительственному органу в этой папке",
            "удали все документы о представительственном органе в этой папке",
            "удали все документы об представительственном органе в этой папке",
            "удали все документы для представительственного органа в этой папке",
            "удали все документы за выдачу представительственного в этой папке",
            "удали все документы за отзыв представительственного в этой папке",
            "удали все документы за отмену представительственного в этой папке",
            "удали все документы за назначение представительственного в этой папке",
            "удали все документы за полномочия представительственного в этой папке",
            "удали все документы за прекращение полномочий представительственного в этой папке",
            "удали все документы за сумму представительственного в этой папке",
            "удали все документы за размер представительственного в этой папке",
            "удали все документы за оценку представительственного в этой папке",
            "удали все документы за расчет представительственного в этой папке",
            "удали все документы за расчёт представительственного в этой папке",
            "удали все документы за открытие представительственного",
            "удали все документы за текущего представительственного",
            "удали все документы за открытого представительственного",
            "удали все документы за текущее представительственное",
            "удали все документы за открытое представительственное",
            "удали все файлы за представительственный орган в этой папке",
            "удали все документы из представительственных в этой папке",
            "удали все документы за законного представительственного в этой папке",
            "удали все документы за законное представительственное в этой папке",
        )
        for sample in samples:
            self.assertTrue(_pre_fix_selects_active_folder(sample), sample)
            self.assertTrue(_wants_all(sample), sample)
            self.assertTrue(representative_adjective_blocks_bulk_document_mutation(sample), sample)

        numbered = "удали все документы дела А40-12345/2025 за представительственный орган"
        self.assertTrue(_wants_all(numbered), numbered)
        self.assertRegex(numbered, r"А40-12345/2025")
        self.assertTrue(representative_adjective_blocks_bulk_document_mutation(numbered), numbered)

        hinted = "удали документы для представительственного"
        self.assertEqual(_pre_fix_dlya_hint(hinted), "представительственного")
        self.assertGreaterEqual(len("представительственного"), 3)
        self.assertIsNone(_pre_fix_pdf_hint(hinted))
        self.assertTrue(representative_adjective_blocks_bulk_document_mutation(hinted), hinted)
        hinted_po = "удали документы по законному представительственному"
        self.assertEqual(_pre_fix_pdf_hint(hinted_po), "законному представительственному")
        self.assertTrue(representative_adjective_blocks_bulk_document_mutation(hinted_po), hinted_po)
        one_word_po = "удали документы по представительственному"
        self.assertIsNone(_pre_fix_pdf_hint(one_word_po))
        self.assertTrue(representative_adjective_blocks_bulk_document_mutation(one_word_po), one_word_po)
        noun = "удали документы для представительства"
        self.assertEqual(_pre_fix_dlya_hint(noun), "представительства")
        self.assertFalse(representative_adjective_blocks_bulk_document_mutation(noun), noun)
        person = "удали документы для представителя"
        self.assertEqual(_pre_fix_dlya_hint(person), "представителя")
        self.assertFalse(representative_adjective_blocks_bulk_document_mutation(person), person)
        female_dlya = "удали документы для представительницы"
        self.assertEqual(_pre_fix_dlya_hint(female_dlya), "представительницы")
        self.assertFalse(representative_adjective_blocks_bulk_document_mutation(female_dlya), female_dlya)
        shorter = "удали документы для представительного"
        self.assertEqual(_pre_fix_dlya_hint(shorter), "представительного")
        self.assertFalse(representative_adjective_blocks_bulk_document_mutation(shorter), shorter)
        verb = "удали документы для представительствовать"
        self.assertEqual(_pre_fix_dlya_hint(verb), "представительствовать")
        self.assertFalse(representative_adjective_blocks_bulk_document_mutation(verb), verb)

    def test_ordinal_is_not_a_document_id(self) -> None:
        samples = (
            ("удали документы 1-й представительственный", [1]),
            ("удали документы 1-ый представительственный орган", [1]),
            ("удали документы 1 представительственный", [1]),
            ("удали документы 1-ого представительственного", [1]),
            ("удали документы 1-го представительственного", [1]),
            ("удали документы 2-му представительственному", [2]),
            ("удали документы 2-ому представительственному", [2]),
            ("удали документы 1-ым представительственным", [1]),
            ("удали документы 1-им представительственным", [1]),
            ("удали документы 1-ом представительственном", [1]),
            ("удали документы 2-ое представительственное", [2]),
            ("удали документы 1-ая представительственная", [1]),
            ("удали документы 1-ую представительственную", [1]),
            ("удали документы 1-ые представительственные", [1]),
            ("удали документы 1-ых представительственных", [1]),
        )
        for text, expected in samples:
            self.assertEqual(_pre_fix_parse_ids(text), expected, text)
            self.assertEqual(_parse_ids_like_main(text), [], text)
            self.assertTrue(representative_adjective_blocks_bulk_document_mutation(text), text)
        self.assertEqual(_pre_fix_parse_ids("удали документы 100 представительственных"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительственных"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 100 убытков"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 убытков"), [100])
        self.assertEqual(
            _pre_fix_parse_ids("удали документы 12,5% представительственного"),
            [5, 12],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 12,5% представительственного"), [])
        self.assertEqual(
            _pre_fix_parse_ids("удали документы 12.5% представительственного"),
            [12],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 12.5% представительственного"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 214-й представительственный"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214-й представительственный"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 214-ого представительственного"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214-ого представительственного"), [])
        self.assertEqual(_parse_ids_like_main("удали документ 214 за представительственный орган"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214 287"), [214, 287])
        self.assertEqual(
            _parse_ids_like_main("удали документы 214 287 за представительственный орган"),
            [214, 287],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 214-й представитель"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 1-е представительство"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительств"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительный"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительствовать"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 1-й представитель"), [1])

    def test_move_all_with_scope_is_blocked(self) -> None:
        phrases = (
            "перенеси все документы дела А40-12345/2025 за представительственный орган в папку Архив",
            "перенеси все документы дела А40-12345/2025 по представительственному органу в папку Архив",
            "перенеси все документы дела А40-12345/2025 для представительственного органа в папку Архив",
            "перенеси все документы дела А40-12345/2025 за назначение представительственного в папку Архив",
            "перенеси документ 1-й представительственный в дело Архив",
            "перемести документ 100 представительственных в дело Архив",
        )
        for text in phrases:
            self.assertTrue(representative_adjective_blocks_bulk_document_mutation(text), text)
        kept = "перенеси документ 214 за представительственный орган в дело Архив"
        kept_ids = [
            int(x)
            for x in re.findall(
                r"(?:документ|файл)\s+(\d+)",
                mask_representative_adjective_ordinals(kept),
                flags=re.IGNORECASE,
            )
        ]
        self.assertEqual(kept_ids, [214])
        amount = "перенеси все документы дела А40-12345/2025 за 100 представительственных в папку Архив"
        masked = mask_representative_adjective_ordinals(amount)
        self.assertIn("12345", masked)
        self.assertIn("2025", masked)
        self.assertNotIn("100", masked)
        other = mask_representative_adjective_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 убытков в папку Архив"
        )
        self.assertIn("100", other)
        noun = mask_representative_adjective_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительств в папку Архив"
        )
        self.assertIn("100", noun)
        shorter = mask_representative_adjective_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительный в папку Архив"
        )
        self.assertIn("100", shorter)
        verb = mask_representative_adjective_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительствовать в папку Архив"
        )
        self.assertIn("100", verb)

    def test_explicit_id_still_allowed(self) -> None:
        self.assertFalse(
            representative_adjective_blocks_bulk_document_mutation(
                "удали документ 214 за представительственный орган",
                explicit_document_ids=[214],
            )
        )
        self.assertEqual(_parse_ids_like_main("удали документ 214 за представительственный орган"), [214])
        self.assertEqual(_parse_ids_like_main("удали документ 18 для представительственного"), [18])
        self.assertEqual(
            _parse_ids_like_main("удали документы [12] [18] за представительственный орган"),
            [12, 18],
        )
        self.assertEqual(_parse_ids_like_main("удали документ 214"), [214])
        self.assertEqual(_parse_ids_like_main("doc: 214 за представительственный орган"), [214])
        self.assertIn("представительственн", DELETE_REFUSED_REPLY)
        self.assertIn("для представительственного", DELETE_REFUSED_REPLY)
        self.assertIn("1-й представительственный", DELETE_REFUSED_REPLY)
        self.assertIn("представительственн", MOVE_REFUSED_REPLY)
        self.assertNotIn("уполномочен", DELETE_REFUSED_REPLY)
        self.assertNotIn("уполномочен", MOVE_REFUSED_REPLY)
        self.assertNotIn("доверител", DELETE_REFUSED_REPLY)
        self.assertNotIn("управляющ", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительниц", DELETE_REFUSED_REPLY)
        self.assertNotIn("представителя", DELETE_REFUSED_REPLY)
        self.assertNotIn("представителя", MOVE_REFUSED_REPLY)
        self.assertNotIn("представительствовать", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительный", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительство", DELETE_REFUSED_REPLY)

    def test_plain_folder_commands_are_not_scoped(self) -> None:
        for text in (
            "удали все документы в этой папке",
            "удали все документы из этой папки",
            "удали все документы в текущей папке",
            "удали все документы в открытой папке",
            "удали все документы это дело",
            "удали все документы дела А40-12345/2025",
            "удали все документы в папке Представительственный",
            "удали все документы в папке «Представительственный»",
            "удали все документы в папке «ПРЕДСТАВИТЕЛЬСТВЕННЫЙ»",
            "удали все документы по делу Представительственный",
            "удали все документы по делу «Представительственный»",
            "удали все документы по делу «Представительственный орган»",
            "удали все документы в папке «Отзыв представительственного органа»",
            "удали все документы без представительственного в этой папке",
            "удали все документы за представительство в этой папке",
            "удали все документы за представителя в этой папке",
            "удали все документы за представительницу в этой папке",
            "удали все документы за уполномоченного представителя в этой папке",
            "удали все документы за доверенного представителя в этой папке",
            "удали все документы за представительный отчет в этой папке",
            "удали все документы за представительствовать в этой папке",
            "перенеси все документы в папку Архив",
            "перенеси все документы в папку Представительственный",
            "собери все документы в папку Представительственный",
            "удали документ 214",
            "удали документы для представительства",
            "удали документы для представителя",
            "удали документы для представительного",
            "удали документы для представительствовать",
            "перенеси документ 214 в дело Архив",
        ):
            self.assertFalse(looks_like_representative_adjective_scoped_document_request(text), text)
            self.assertFalse(representative_adjective_blocks_bulk_document_mutation(text), text)

    def test_inflected_forms_are_scoped(self) -> None:
        phrases = (
            "за представительственный",
            "за представительственный орган",
            "за представительственного",
            "по представительственному",
            "о представительственном",
            "об представительственном",
            "с представительственным",
            "из представительственных",
            "за «представительственный»",
            "за Представительственный",
            "за ПРЕДСТАВИТЕЛЬСТВЕННЫЙ",
            "за представительственными",
            "за представительственная",
            "за представительственную",
            "за представительственное",
            "за представительственной",
            "за представительственною",
            "за представительственно",
            "за выдачу представительственного",
            "по выдаче представительственного",
            "за отзыв представительственного",
            "за отмену представительственного",
            "за назначение представительственного",
            "за полномочия представительственного",
            "за прекращение полномочий представительственного",
            "за передачу представительственного",
            "за договор представительственного",
            "за сумму представительственного",
            "за размер представительственного",
            "за оценку представительственного",
            "за расчет представительственного",
            "за расчёт представительственного",
            "за открытие представительственного",
            "за текущего представительственного",
            "за открытого представительственного",
            "за текущее представительственное",
            "за открытое представительственное",
            "за моего представительственного",
            "за моё представительственное",
            "за первое представительственное",
            "за первый представительственный",
            "за все представительственные",
            "за всех представительственных",
            "за не представительственный",
            "во время представительственного",
            "во время выдачи представительственного",
            "на представительственный",
            "документы представительственного",
            "файлы представительственных",
            "за законного представительственного",
            "за законное представительственное",
        )
        for text in phrases:
            self.assertTrue(
                looks_like_representative_adjective_scoped_document_request(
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
        self.assertIn("representative_adjective_blocks_bulk_document_mutation", source)
        self.assertIn("mask_representative_adjective_ordinals", source)
        self.assertIn("DELETE_REFUSED_REPLY", source)
        self.assertIn("MOVE_REFUSED_REPLY", source)
        delete_fn = source.split("def handle_delete_documents_chat", 1)[1].split("\ndef ", 1)[0]
        self.assertLess(
            delete_fn.index("representative_adjective_blocks_bulk_document_mutation"),
            delete_fn.index("wants_all = any"),
        )
        self.assertLess(
            delete_fn.index("representative_adjective_blocks_bulk_document_mutation"),
            delete_fn.index("_extract_delete_target_phrases"),
        )
        wipe = delete_fn.split("wants_all = any", 1)[1]
        self.assertIn("delete_documents_hard", wipe)
        parse_fn = source.split("def parse_document_ids_for_delete_command", 1)[1].split(
            "\ndef ", 1
        )[0]
        self.assertLess(
            parse_fn.index("mask_representative_adjective_ordinals"),
            parse_fn.index("re.search"),
        )
        move_fn = source.split("def move_documents_by_chat_command", 1)[1].split("\ndef ", 1)[0]
        self.assertIn("mask_representative_adjective_ordinals", move_fn)
        bulk = source.split("if looks_like_move_all_from_active_case_to_folder(text):", 1)[1]
        self.assertLess(
            bulk.index("representative_adjective_blocks_bulk_document_mutation"),
            bulk.index("execute_move_all_documents_to_case_folder"),
        )


if __name__ == "__main__":
    unittest.main()
