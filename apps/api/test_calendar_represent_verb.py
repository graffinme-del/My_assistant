"""Represent-verb chat must not wipe a folder or delete the wrong document.

Pre-fix, handle_delete_documents_chat treated «все документы» plus «в этой
папке» (or «текущ» / «открыт», or a case number) as delete-every-file.
«для представительствовать» is a PDF-text hint, so «удали документы для
представительствовать» deleted every file whose name or text contained that
word. «по законному представительствующему» is a two-word hint and did the same.
parse_document_ids_for_delete_command read «1-й представительствующий» as
document id 1.

A folder titled «Представительствовать» is not this guard. «без
представительствующего» is not this guard. «представительство» (including
dative «представительству»), «представительствование»,
«представительственный», «представительный», «представитель»,
«представительница», «уполномоченный представитель», and «доверенный
представитель» are not this guard.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from app.calendar_represent_verb import (
    DELETE_REFUSED_REPLY,
    MOVE_REFUSED_REPLY,
    looks_like_represent_verb_scoped_document_request,
    mask_represent_verb_ordinals,
    represent_verb_blocks_bulk_document_mutation,
)


def _parse_ids_like_main(text: str) -> list[int]:
    raw = text or ""
    ids = [int(x) for x in re.findall(r"\[(\d+)\]", raw)]
    ids.extend(int(x) for x in re.findall(r"(?i)\bdoc[.:]?\s*(\d+)\b", raw))
    if ids:
        return sorted(set(ids))
    safe = mask_represent_verb_ordinals(raw)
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


class RepresentVerbFolderWipeTest(unittest.TestCase):
    def test_pre_fix_folder_phrase_selects_active_case(self) -> None:
        samples = (
            "удали все документы за представительствовать в этой папке",
            "удали все документы за представительствующий орган в этой папке",
            "удали все документы по представительствующему органу в этой папке",
            "удали все документы о представительствующем органе в этой папке",
            "удали все документы об представительствующем органе в этой папке",
            "удали все документы для представительствующего органа в этой папке",
            "удали все документы за выдачу представительствующего в этой папке",
            "удали все документы за отзыв представительствующего в этой папке",
            "удали все документы за отмену представительствующего в этой папке",
            "удали все документы за назначение представительствующего в этой папке",
            "удали все документы за полномочия представительствующего в этой папке",
            "удали все документы за прекращение полномочий представительствующего в этой папке",
            "удали все документы за сумму представительствующего в этой папке",
            "удали все документы за размер представительствующего в этой папке",
            "удали все документы за оценку представительствующего в этой папке",
            "удали все документы за расчет представительствующего в этой папке",
            "удали все документы за расчёт представительствующего в этой папке",
            "удали все документы за открытие представительствующего",
            "удали все документы за текущего представительствующего",
            "удали все документы за открытого представительствующего",
            "удали все документы за текущее представительствующее",
            "удали все документы за открытое представительствующее",
            "удали все файлы за представительствовать в этой папке",
            "удали все документы из представительствующих в этой папке",
            "удали все документы за законного представительствующего в этой папке",
            "удали все документы за законное представительствующее в этой папке",
            "удали все документы за представительствовавший орган в этой папке",
            "удали все документы за представительствуя в этой папке",
        )
        for sample in samples:
            self.assertTrue(_pre_fix_selects_active_folder(sample), sample)
            self.assertTrue(_wants_all(sample), sample)
            self.assertTrue(represent_verb_blocks_bulk_document_mutation(sample), sample)

        numbered = "удали все документы дела А40-12345/2025 за представительствующий орган"
        self.assertTrue(_wants_all(numbered), numbered)
        self.assertRegex(numbered, r"А40-12345/2025")
        self.assertTrue(represent_verb_blocks_bulk_document_mutation(numbered), numbered)

        hinted = "удали документы для представительствовать"
        self.assertEqual(_pre_fix_dlya_hint(hinted), "представительствовать")
        self.assertGreaterEqual(len("представительствовать"), 3)
        self.assertIsNone(_pre_fix_pdf_hint(hinted))
        self.assertTrue(represent_verb_blocks_bulk_document_mutation(hinted), hinted)
        hinted_part = "удали документы для представительствующего"
        self.assertEqual(_pre_fix_dlya_hint(hinted_part), "представительствующего")
        self.assertTrue(represent_verb_blocks_bulk_document_mutation(hinted_part), hinted_part)
        hinted_po = "удали документы по законному представительствующему"
        self.assertEqual(_pre_fix_pdf_hint(hinted_po), "законному представительствующему")
        self.assertTrue(represent_verb_blocks_bulk_document_mutation(hinted_po), hinted_po)
        one_word_po = "удали документы по представительствующему"
        self.assertIsNone(_pre_fix_pdf_hint(one_word_po))
        self.assertTrue(represent_verb_blocks_bulk_document_mutation(one_word_po), one_word_po)

        noun = "удали документы для представительства"
        self.assertEqual(_pre_fix_dlya_hint(noun), "представительства")
        self.assertFalse(represent_verb_blocks_bulk_document_mutation(noun), noun)
        dative = "удали документы для представительству"
        self.assertEqual(_pre_fix_dlya_hint(dative), "представительству")
        self.assertFalse(represent_verb_blocks_bulk_document_mutation(dative), dative)
        instrumental = "удали документы для представительством"
        self.assertEqual(_pre_fix_dlya_hint(instrumental), "представительством")
        self.assertFalse(represent_verb_blocks_bulk_document_mutation(instrumental), instrumental)
        verbal_noun = "удали документы для представительствования"
        self.assertEqual(_pre_fix_dlya_hint(verbal_noun), "представительствования")
        self.assertFalse(represent_verb_blocks_bulk_document_mutation(verbal_noun), verbal_noun)
        adjective = "удали документы для представительственного"
        self.assertEqual(_pre_fix_dlya_hint(adjective), "представительственного")
        self.assertFalse(represent_verb_blocks_bulk_document_mutation(adjective), adjective)
        shorter = "удали документы для представительного"
        self.assertEqual(_pre_fix_dlya_hint(shorter), "представительного")
        self.assertFalse(represent_verb_blocks_bulk_document_mutation(shorter), shorter)
        person = "удали документы для представителя"
        self.assertEqual(_pre_fix_dlya_hint(person), "представителя")
        self.assertFalse(represent_verb_blocks_bulk_document_mutation(person), person)
        female = "удали документы для представительницы"
        self.assertEqual(_pre_fix_dlya_hint(female), "представительницы")
        self.assertFalse(represent_verb_blocks_bulk_document_mutation(female), female)

    def test_ordinal_is_not_a_document_id(self) -> None:
        samples = (
            ("удали документы 1-й представительствующий", [1]),
            ("удали документы 1-ый представительствующий орган", [1]),
            ("удали документы 1 представительствующий", [1]),
            ("удали документы 1-ого представительствующего", [1]),
            ("удали документы 1-го представительствующего", [1]),
            ("удали документы 2-му представительствующему", [2]),
            ("удали документы 2-ому представительствующему", [2]),
            ("удали документы 1-ым представительствующим", [1]),
            ("удали документы 1-им представительствующим", [1]),
            ("удали документы 1-ом представительствующем", [1]),
            ("удали документы 2-ое представительствующее", [2]),
            ("удали документы 1-ая представительствующая", [1]),
            ("удали документы 1-ую представительствующую", [1]),
            ("удали документы 1-ые представительствующие", [1]),
            ("удали документы 1-ых представительствующих", [1]),
            ("удали документы 1-й представительствовавший", [1]),
        )
        for text, expected in samples:
            self.assertEqual(_pre_fix_parse_ids(text), expected, text)
            self.assertEqual(_parse_ids_like_main(text), [], text)
            self.assertTrue(represent_verb_blocks_bulk_document_mutation(text), text)
        self.assertEqual(_pre_fix_parse_ids("удали документы 100 представительствующих"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительствующих"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 100 убытков"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 убытков"), [100])
        self.assertEqual(
            _pre_fix_parse_ids("удали документы 12,5% представительствующего"),
            [5, 12],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 12,5% представительствующего"), [])
        self.assertEqual(
            _pre_fix_parse_ids("удали документы 12.5% представительствующего"),
            [12],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 12.5% представительствующего"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 214-й представительствующий"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214-й представительствующий"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 214-ого представительствующего"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214-ого представительствующего"), [])
        self.assertEqual(_parse_ids_like_main("удали документ 214 за представительствовать"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214 287"), [214, 287])
        self.assertEqual(
            _parse_ids_like_main("удали документы 214 287 за представительствующий орган"),
            [214, 287],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 214-й представитель"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 1-е представительство"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительств"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительный"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительственных"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 представительствований"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 1-й представительственный"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 1 представительству"), [1])

    def test_move_all_with_scope_is_blocked(self) -> None:
        phrases = (
            "перенеси все документы дела А40-12345/2025 за представительствующий орган в папку Архив",
            "перенеси все документы дела А40-12345/2025 по представительствующему органу в папку Архив",
            "перенеси все документы дела А40-12345/2025 для представительствующего органа в папку Архив",
            "перенеси все документы дела А40-12345/2025 за назначение представительствующего в папку Архив",
            "перенеси все документы дела А40-12345/2025 за представительствовать в папку Архив",
            "перенеси документ 1-й представительствующий в дело Архив",
            "перемести документ 100 представительствующих в дело Архив",
        )
        for text in phrases:
            self.assertTrue(represent_verb_blocks_bulk_document_mutation(text), text)
        kept = "перенеси документ 214 за представительствовать в дело Архив"
        kept_ids = [
            int(x)
            for x in re.findall(
                r"(?:документ|файл)\s+(\d+)",
                mask_represent_verb_ordinals(kept),
                flags=re.IGNORECASE,
            )
        ]
        self.assertEqual(kept_ids, [214])
        amount = "перенеси все документы дела А40-12345/2025 за 100 представительствующих в папку Архив"
        masked = mask_represent_verb_ordinals(amount)
        self.assertIn("12345", masked)
        self.assertIn("2025", masked)
        self.assertNotIn("100", masked)
        other = mask_represent_verb_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 убытков в папку Архив"
        )
        self.assertIn("100", other)
        noun = mask_represent_verb_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительств в папку Архив"
        )
        self.assertIn("100", noun)
        shorter = mask_represent_verb_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительный в папку Архив"
        )
        self.assertIn("100", shorter)
        adjective = mask_represent_verb_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительственных в папку Архив"
        )
        self.assertIn("100", adjective)
        verbal_noun = mask_represent_verb_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 представительствований в папку Архив"
        )
        self.assertIn("100", verbal_noun)

    def test_explicit_id_still_allowed(self) -> None:
        self.assertFalse(
            represent_verb_blocks_bulk_document_mutation(
                "удали документ 214 за представительствовать",
                explicit_document_ids=[214],
            )
        )
        self.assertEqual(_parse_ids_like_main("удали документ 214 за представительствующий орган"), [214])
        self.assertEqual(_parse_ids_like_main("удали документ 18 для представительствующего"), [18])
        self.assertEqual(
            _parse_ids_like_main("удали документы [12] [18] за представительствовать"),
            [12, 18],
        )
        self.assertEqual(_parse_ids_like_main("удали документ 214"), [214])
        self.assertEqual(_parse_ids_like_main("doc: 214 за представительствовать"), [214])
        self.assertIn("представительствовать", DELETE_REFUSED_REPLY)
        self.assertIn("для представительствующего", DELETE_REFUSED_REPLY)
        self.assertIn("1-й представительствующий", DELETE_REFUSED_REPLY)
        self.assertIn("представительствовать", MOVE_REFUSED_REPLY)
        self.assertNotIn("уполномочен", DELETE_REFUSED_REPLY)
        self.assertNotIn("уполномочен", MOVE_REFUSED_REPLY)
        self.assertNotIn("доверител", DELETE_REFUSED_REPLY)
        self.assertNotIn("управляющ", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительниц", DELETE_REFUSED_REPLY)
        self.assertNotIn("представителя", DELETE_REFUSED_REPLY)
        self.assertNotIn("представителя", MOVE_REFUSED_REPLY)
        self.assertNotIn("представительственн", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительный", DELETE_REFUSED_REPLY)
        self.assertNotIn("представительствовани", DELETE_REFUSED_REPLY)

    def test_plain_folder_commands_are_not_scoped(self) -> None:
        for text in (
            "удали все документы в этой папке",
            "удали все документы из этой папки",
            "удали все документы в текущей папке",
            "удали все документы в открытой папке",
            "удали все документы это дело",
            "удали все документы дела А40-12345/2025",
            "удали все документы в папке Представительствовать",
            "удали все документы в папке «Представительствовать»",
            "удали все документы в папке «ПРЕДСТАВИТЕЛЬСТВОВАТЬ»",
            "удали все документы в папке «Представительствующий»",
            "удали все документы по делу Представительствовать",
            "удали все документы по делу «Представительствовать»",
            "удали все документы по делу «Представительствующий орган»",
            "удали все документы в папке «Отзыв представительствующего органа»",
            "удали все документы без представительствующего в этой папке",
            "удали все документы за представительство в этой папке",
            "удали все документы за представительству в этой папке",
            "удали все документы за представительством в этой папке",
            "удали все документы за представительствование в этой папке",
            "удали все документы за представительственный орган в этой папке",
            "удали все документы за представительный отчет в этой папке",
            "удали все документы за представителя в этой папке",
            "удали все документы за представительницу в этой папке",
            "удали все документы за уполномоченного представителя в этой папке",
            "удали все документы за доверенного представителя в этой папке",
            "перенеси все документы в папку Архив",
            "перенеси все документы в папку Представительствовать",
            "собери все документы в папку Представительствующий",
            "удали документ 214",
            "удали документы для представительства",
            "удали документы для представительству",
            "удали документы для представительствования",
            "удали документы для представительственного",
            "удали документы для представительного",
            "удали документы для представителя",
            "перенеси документ 214 в дело Архив",
        ):
            self.assertFalse(looks_like_represent_verb_scoped_document_request(text), text)
            self.assertFalse(represent_verb_blocks_bulk_document_mutation(text), text)

    def test_inflected_forms_are_scoped(self) -> None:
        phrases = (
            "за представительствовать",
            "за представительствоваться",
            "за представительствующий",
            "за представительствующий орган",
            "за представительствующего",
            "по представительствующему",
            "о представительствующем",
            "об представительствующем",
            "с представительствующим",
            "из представительствующих",
            "за «представительствовать»",
            "за Представительствовать",
            "за ПРЕДСТАВИТЕЛЬСТВОВАТЬ",
            "за представительствующими",
            "за представительствующая",
            "за представительствующую",
            "за представительствующее",
            "за представительствующей",
            "за представительствующею",
            "за представительствую",
            "за представительствует",
            "за представительствуйте",
            "за представительствуй",
            "за представительствуя",
            "за представительствовал",
            "за представительствовала",
            "за представительствовали",
            "за представительствовавший",
            "за представительствовавшего",
            "за представительствованный",
            "за выдачу представительствующего",
            "по выдаче представительствующего",
            "за отзыв представительствующего",
            "за отмену представительствующего",
            "за назначение представительствующего",
            "за полномочия представительствующего",
            "за прекращение полномочий представительствующего",
            "за передачу представительствующего",
            "за договор представительствующего",
            "за сумму представительствующего",
            "за размер представительствующего",
            "за оценку представительствующего",
            "за расчет представительствующего",
            "за расчёт представительствующего",
            "за открытие представительствующего",
            "за текущего представительствующего",
            "за открытого представительствующего",
            "за текущее представительствующее",
            "за открытое представительствующее",
            "за моего представительствующего",
            "за моё представительствующее",
            "за первое представительствующее",
            "за первый представительствующий",
            "за все представительствующие",
            "за всех представительствующих",
            "за не представительствующий",
            "во время представительствующего",
            "во время выдачи представительствующего",
            "на представительствующий",
            "документы представительствующего",
            "файлы представительствующих",
            "за законного представительствующего",
            "за законное представительствующее",
        )
        for text in phrases:
            self.assertTrue(
                looks_like_represent_verb_scoped_document_request(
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
        self.assertIn("represent_verb_blocks_bulk_document_mutation", source)
        self.assertIn("mask_represent_verb_ordinals", source)
        self.assertIn("DELETE_REFUSED_REPLY", source)
        self.assertIn("MOVE_REFUSED_REPLY", source)
        delete_fn = source.split("def handle_delete_documents_chat", 1)[1].split("\ndef ", 1)[0]
        self.assertLess(
            delete_fn.index("represent_verb_blocks_bulk_document_mutation"),
            delete_fn.index("wants_all = any"),
        )
        self.assertLess(
            delete_fn.index("represent_verb_blocks_bulk_document_mutation"),
            delete_fn.index("_extract_delete_target_phrases"),
        )
        wipe = delete_fn.split("wants_all = any", 1)[1]
        self.assertIn("delete_documents_hard", wipe)
        parse_fn = source.split("def parse_document_ids_for_delete_command", 1)[1].split(
            "\ndef ", 1
        )[0]
        self.assertLess(
            parse_fn.index("mask_represent_verb_ordinals"),
            parse_fn.index("re.search"),
        )
        move_fn = source.split("def move_documents_by_chat_command", 1)[1].split("\ndef ", 1)[0]
        self.assertIn("mask_represent_verb_ordinals", move_fn)
        bulk = source.split("if looks_like_move_all_from_active_case_to_folder(text):", 1)[1]
        self.assertLess(
            bulk.index("represent_verb_blocks_bulk_document_mutation"),
            bulk.index("execute_move_all_documents_to_case_folder"),
        )


if __name__ == "__main__":
    unittest.main()
