"""Presentable-adjective chat must not wipe a folder or delete the wrong document.

Pre-fix, handle_delete_documents_chat treated «все документы» plus «в этой
папке» (or «текущ» / «открыт», or a case number) as delete-every-file.
«для представительного» is a PDF-text hint, so «удали документы для
представительного» deleted every file whose name or text contained that
word. «по законному представительному» is a two-word hint and did the same.
parse_document_ids_for_delete_command read «1-й представительный» as
document id 1.

A folder titled «Представительный» is not this guard. «без
представительного» is not this guard. «представительство»,
«представитель», «представительница», «уполномоченный представитель»,
«доверенный представитель», «представительственный»,
«представительствование», and «представительствовать» are not this guard.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from app.calendar_presentable_adjective import (
    DELETE_REFUSED_REPLY,
    MOVE_REFUSED_REPLY,
    looks_like_presentable_adjective_scoped_document_request,
    mask_presentable_adjective_ordinals,
    presentable_adjective_blocks_bulk_document_mutation,
)


def _parse_ids_like_main(text: str) -> list[int]:
    raw = text or ""
    ids = [int(x) for x in re.findall(r"\[(\d+)\]", raw)]
    ids.extend(int(x) for x in re.findall(r"(?i)\bdoc[.:]?\s*(\d+)\b", raw))
    if ids:
        return sorted(set(ids))
    safe = mask_presentable_adjective_ordinals(raw)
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


class PresentableAdjectiveFolderWipeTest(unittest.TestCase):
    def test_pre_fix_folder_phrase_selects_active_case(self) -> None:
        samples = (
            "удали все документы за представительный орган в этой папке",
            "удали все документы по представительному органу в этой папке",
            "удали все документы о представительном органе в этой папке",
            "удали все документы об представительном органе в этой папке",
            "удали все документы для представительного органа в этой папке",
            "удали все документы за выдачу представительного в этой папке",
            "удали все документы за отзыв представительного в этой папке",
            "удали все документы за отмену представительного в этой папке",
            "удали все документы за назначение представительного в этой папке",
            "удали все документы за полномочия представительного в этой папке",
            "удали все документы за прекращение полномочий представительного в этой папке",
            "удали все документы за сумму представительного в этой папке",
            "удали все документы за размер представительного в этой папке",
            "удали все документы за оценку представительного в этой папке",
            "удали все документы за расчет представительного в этой папке",
            "удали все документы за расчёт представительного в этой папке",
            "удали все документы за открытие представительного",
            "удали все документы за текущего представительного",
            "удали все документы за открытого представительного",
            "удали все документы за текущее представительное",
            "удали все документы за открытое представительное",
            "удали все файлы за представительный орган в этой папке",
            "удали все документы из представительных в этой папке",
            "удали все документы за законного представительного в этой папке",
            "удали все документы за законное представительное в этой папке",
        )
        for sample in samples:
            self.assertTrue(_pre_fix_selects_active_folder(sample), sample)
            self.assertTrue(_wants_all(sample), sample)
            self.assertTrue(presentable_adjective_blocks_bulk_document_mutation(sample), sample)

        numbered = "удали все документы дела А40-12345/2025 за представительный орган"
        self.assertTrue(_wants_all(numbered), numbered)
        self.assertRegex(numbered, r"А40-12345/2025")
        self.assertTrue(presentable_adjective_blocks_bulk_document_mutation(numbered), numbered)

        hinted = "удали документы для представительного"
        self.assertEqual(_pre_fix_dlya_hint(hinted), "представительного")
        self.assertGreaterEqual(len("представительного"), 3)
        self.assertIsNone(_pre_fix_pdf_hint(hinted))
        self.assertTrue(presentable_adjective_blocks_bulk_document_mutation(hinted), hinted)
        hinted_po = "удали документы по законному представительному"
        self.assertEqual(_pre_fix_pdf_hint(hinted_po), "законному представительному")
        self.assertTrue(presentable_adjective_blocks_bulk_document_mutation(hinted_po), hinted_po)
        one_word_po = "удали документы по представительному"
        self.assertIsNone(_pre_fix_pdf_hint(one_word_po))
        self.assertTrue(presentable_adjective_blocks_bulk_document_mutation(one_word_po), one_word_po)
        noun = "удали документы для представительства"
        self.assertEqual(_pre_fix_dlya_hint(noun), "представительства")
        self.assertFalse(presentable_adjective_blocks_bulk_document_mutation(noun), noun)
        person = "удали документы для представителя"
        self.assertEqual(_pre_fix_dlya_hint(person), "представителя")
        self.assertFalse(presentable_adjective_blocks_bulk_document_mutation(person), person)
        female_dlya = "удали документы для представительницы"
        self.assertEqual(_pre_fix_dlya_hint(female_dlya), "представительницы")
        self.assertFalse(presentable_adjective_blocks_bulk_document_mutation(female_dlya), female_dlya)
        long_adj = "удали документы для представительственного"
        self.assertEqual(_pre_fix_dlya_hint(long_adj), "представительственного")
        self.assertFalse(presentable_adjective_blocks_bulk_document_mutation(long_adj), long_adj)
        verbal_noun = "удали документы для представительствования"
        self.assertEqual(_pre_fix_dlya_hint(verbal_noun), "представительствования")
        self.assertFalse(presentable_adjective_blocks_bulk_document_mutation(verbal_noun), verbal_noun)
        participle = "удали документы для представительствующего"
        self.assertEqual(_pre_fix_dlya_hint(participle), "представительствующего")
        self.assertFalse(presentable_adjective_blocks_bulk_document_mutation(participle), participle)
        verb = "удали документы для представительствовать"
        self.assertEqual(_pre_fix_dlya_hint(verb), "представительствовать")
        self.assertFalse(presentable_adjective_blocks_bulk_document_mutation(verb), verb)

    def test_ordinal_is_not_a_document_id(self) -> None:
        samples = (
            ("удали документы 1-й представительный", [1]),
            ("удали документы 1-ый представительный орган", [1]),
            ("удали документы 1 представительный", [1]),
            ("удали документы 1-ого представительного", [1]),
            ("удали документы 1-го представительного", [1]),
            ("удали документы 2-му представительному", [2]),
            ("удали документы 2-ому представительному", [2]),
            ("удали документы 1-ым представительным", [1]),
            ("удали документы 1-им представительным", [1]),
            ("удали документы 1-ом представительном", [1]),
            ("удали документы 2-ое представительное", [2]),
            ("удали документы 1-ая представительная", [1]),
            ("удали документы 1-ую представительную", [1]),
            ("удали документы 1-ые представительные", [1]),
            ("удали документы 1-ых представительных", [1]),
        )
        for text, expected in samples:
            self.assertEqual(_pre_fix_parse_ids(text), expected, text)
            self.assertEqual(_parse_ids_like_main(text), [], text)
            self.assertTrue(presentable_adjective_blocks_bulk_document_mutation(text), text)
        self.assertEqual(_pre_fix_parse_ids("удали документы 100 представительных"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительных"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 100 убытков"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 убытков"), [100])
        self.assertEqual(
            _pre_fix_parse_ids("удали документы 12,5% представительного"),
            [5, 12],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 12,5% представительного"), [])
        self.assertEqual(
            _pre_fix_parse_ids("удали документы 12.5% представительного"),
            [12],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 12.5% представительного"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 214-й представительный"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214-й представительный"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 214-ого представительного"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214-ого представительного"), [])
        self.assertEqual(_parse_ids_like_main("удали документ 214 за представительный орган"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214 287"), [214, 287])
        self.assertEqual(
            _parse_ids_like_main("удали документы 214 287 за представительный орган"),
            [214, 287],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 214-й представитель"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 1-е представительство"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительств"), [100])
        self.assertEqual(_pre_fix_parse_ids("удали документы 100 представительственных"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительственных"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительствований"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 1-й представительственный"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 1-й представительствующий"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительствовать"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 1-й представитель"), [1])

    def test_move_all_with_scope_is_blocked(self) -> None:
        phrases = (
            "перенеси все документы дела А40-12345/2025 за представительный орган в папку Архив",
            "перенеси все документы дела А40-12345/2025 по представительному органу в папку Архив",
            "перенеси все документы дела А40-12345/2025 для представительного органа в папку Архив",
            "перенеси все документы дела А40-12345/2025 за назначение представительного в папку Архив",
            "перенеси документ 1-й представительный в дело Архив",
            "перемести документ 100 представительных в дело Архив",
        )
        for text in phrases:
            self.assertTrue(presentable_adjective_blocks_bulk_document_mutation(text), text)
        kept = "перенеси документ 214 за представительный орган в дело Архив"
        kept_ids = [
            int(x)
            for x in re.findall(
                r"(?:документ|файл)\s+(\d+)",
                mask_presentable_adjective_ordinals(kept),
                flags=re.IGNORECASE,
            )
        ]
        self.assertEqual(kept_ids, [214])
        amount = "перенеси все документы дела А40-12345/2025 за 100 представительных в папку Архив"
        masked = mask_presentable_adjective_ordinals(amount)
        self.assertIn("12345", masked)
        self.assertIn("2025", masked)
        self.assertNotIn("100", masked)
        other = mask_presentable_adjective_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 убытков в папку Архив"
        )
        self.assertIn("100", other)
        noun = mask_presentable_adjective_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительств в папку Архив"
        )
        self.assertIn("100", noun)
        long_adj = mask_presentable_adjective_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительственных в папку Архив"
        )
        self.assertIn("100", long_adj)
        verbal_noun = mask_presentable_adjective_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительствований в папку Архив"
        )
        self.assertIn("100", verbal_noun)
        verb = mask_presentable_adjective_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительствовать в папку Архив"
        )
        self.assertIn("100", verb)

    def test_explicit_id_still_allowed(self) -> None:
        self.assertFalse(
            presentable_adjective_blocks_bulk_document_mutation(
                "удали документ 214 за представительный орган",
                explicit_document_ids=[214],
            )
        )
        self.assertEqual(_parse_ids_like_main("удали документ 214 за представительный орган"), [214])
        self.assertEqual(_parse_ids_like_main("удали документ 18 для представительного"), [18])
        self.assertEqual(
            _parse_ids_like_main("удали документы [12] [18] за представительный орган"),
            [12, 18],
        )
        self.assertEqual(_parse_ids_like_main("удали документ 214"), [214])
        self.assertEqual(_parse_ids_like_main("doc: 214 за представительный орган"), [214])
        self.assertIn("представительн", DELETE_REFUSED_REPLY)
        self.assertIn("для представительного", DELETE_REFUSED_REPLY)
        self.assertIn("1-й представительный", DELETE_REFUSED_REPLY)
        self.assertIn("представительн", MOVE_REFUSED_REPLY)
        self.assertNotIn("уполномочен", DELETE_REFUSED_REPLY)
        self.assertNotIn("уполномочен", MOVE_REFUSED_REPLY)
        self.assertNotIn("доверител", DELETE_REFUSED_REPLY)
        self.assertNotIn("управляющ", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительниц", DELETE_REFUSED_REPLY)
        self.assertNotIn("представителя", DELETE_REFUSED_REPLY)
        self.assertNotIn("представителя", MOVE_REFUSED_REPLY)
        self.assertNotIn("представительствовать", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительственн", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительствован", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительствующ", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительство", DELETE_REFUSED_REPLY)

    def test_plain_folder_commands_are_not_scoped(self) -> None:
        for text in (
            "удали все документы в этой папке",
            "удали все документы из этой папки",
            "удали все документы в текущей папке",
            "удали все документы в открытой папке",
            "удали все документы это дело",
            "удали все документы дела А40-12345/2025",
            "удали все документы в папке Представительный",
            "удали все документы в папке «Представительный»",
            "удали все документы в папке «ПРЕДСТАВИТЕЛЬНЫЙ»",
            "удали все документы по делу Представительный",
            "удали все документы по делу «Представительный»",
            "удали все документы по делу «Представительный орган»",
            "удали все документы в папке «Отзыв представительного органа»",
            "удали все документы без представительного в этой папке",
            "удали все документы за представительство в этой папке",
            "удали все документы за представителя в этой папке",
            "удали все документы за представительницу в этой папке",
            "удали все документы за уполномоченного представителя в этой папке",
            "удали все документы за доверенного представителя в этой папке",
            "удали все документы за представительственный орган в этой папке",
            "удали все документы за представительствование в этой папке",
            "удали все документы за представительствующий орган в этой папке",
            "удали все документы за представительству в этой папке",
            "удали все документы за представительствовать в этой папке",
            "удали все документы за представительность в этой папке",
            "удали все документы за представительнее в этой папке",
            "перенеси все документы в папку Архив",
            "перенеси все документы в папку Представительный",
            "собери все документы в папку Представительный",
            "удали документ 214",
            "удали документы для представительства",
            "удали документы для представителя",
            "удали документы для представительственного",
            "удали документы для представительствования",
            "удали документы для представительствующего",
            "удали документы для представительствовать",
            "перенеси документ 214 в дело Архив",
        ):
            self.assertFalse(looks_like_presentable_adjective_scoped_document_request(text), text)
            self.assertFalse(presentable_adjective_blocks_bulk_document_mutation(text), text)

    def test_inflected_forms_are_scoped(self) -> None:
        phrases = (
            "за представительный",
            "за представительный орган",
            "за представительного",
            "по представительному",
            "о представительном",
            "об представительном",
            "с представительным",
            "из представительных",
            "за «представительный»",
            "за Представительный",
            "за ПРЕДСТАВИТЕЛЬНЫЙ",
            "за представительными",
            "за представительная",
            "за представительную",
            "за представительное",
            "за представительной",
            "за представительною",
            "за представительно",
            "за выдачу представительного",
            "по выдаче представительного",
            "за отзыв представительного",
            "за отмену представительного",
            "за назначение представительного",
            "за полномочия представительного",
            "за прекращение полномочий представительного",
            "за передачу представительного",
            "за договор представительного",
            "за сумму представительного",
            "за размер представительного",
            "за оценку представительного",
            "за расчет представительного",
            "за расчёт представительного",
            "за открытие представительного",
            "за текущего представительного",
            "за открытого представительного",
            "за текущее представительное",
            "за открытое представительное",
            "за моего представительного",
            "за моё представительное",
            "за первое представительное",
            "за первый представительный",
            "за все представительные",
            "за всех представительных",
            "за не представительный",
            "во время представительного",
            "во время выдачи представительного",
            "на представительный",
            "документы представительного",
            "файлы представительных",
            "за законного представительного",
            "за законное представительное",
        )
        for text in phrases:
            self.assertTrue(
                looks_like_presentable_adjective_scoped_document_request(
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
        self.assertIn("presentable_adjective_blocks_bulk_document_mutation", source)
        self.assertIn("mask_presentable_adjective_ordinals", source)
        self.assertIn("DELETE_REFUSED_REPLY", source)
        self.assertIn("MOVE_REFUSED_REPLY", source)
        delete_fn = source.split("def handle_delete_documents_chat", 1)[1].split("\ndef ", 1)[0]
        self.assertLess(
            delete_fn.index("presentable_adjective_blocks_bulk_document_mutation"),
            delete_fn.index("wants_all = any"),
        )
        self.assertLess(
            delete_fn.index("presentable_adjective_blocks_bulk_document_mutation"),
            delete_fn.index("_extract_delete_target_phrases"),
        )
        wipe = delete_fn.split("wants_all = any", 1)[1]
        self.assertIn("delete_documents_hard", wipe)
        parse_fn = source.split("def parse_document_ids_for_delete_command", 1)[1].split(
            "\ndef ", 1
        )[0]
        self.assertLess(
            parse_fn.index("mask_presentable_adjective_ordinals"),
            parse_fn.index("re.search"),
        )
        move_fn = source.split("def move_documents_by_chat_command", 1)[1].split("\ndef ", 1)[0]
        self.assertIn("mask_presentable_adjective_ordinals", move_fn)
        bulk = source.split("if looks_like_move_all_from_active_case_to_folder(text):", 1)[1]
        self.assertLess(
            bulk.index("presentable_adjective_blocks_bulk_document_mutation"),
            bulk.index("execute_move_all_documents_to_case_folder"),
        )


if __name__ == "__main__":
    unittest.main()
