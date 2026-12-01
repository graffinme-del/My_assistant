"""Trust-management chat must not wipe a folder or delete the wrong document.

Pre-fix, handle_delete_documents_chat treated «все документы» plus «в этой
папке» (or «текущ» / «открыт», or a case number) as delete-every-file.
«для доверительного управления» is a PDF-text hint, so «удали документы для
доверительного управления» deleted every file whose name or text contained
those words. «по доверительному управлению» is a two-word hint and did the
same. parse_document_ids_for_delete_command read «1-е доверительное
управление» as document id 1.

A folder titled «Доверительное управление» is not this guard. «без
доверительного управления» is not this guard. Bare «управление»,
«доверитель», «доверенное лицо», «доверенность», «уполномоченное лицо»,
«доверительный управляющий», «уполномоченный представитель», «претензия»,
and «упущенная прибыль» are not this guard.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from app.calendar_trust_management import (
    DELETE_REFUSED_REPLY,
    MOVE_REFUSED_REPLY,
    looks_like_trust_management_scoped_document_request,
    mask_trust_management_ordinals,
    trust_management_blocks_bulk_document_mutation,
)


def _parse_ids_like_main(text: str) -> list[int]:
    raw = text or ""
    ids = [int(x) for x in re.findall(r"\[(\d+)\]", raw)]
    ids.extend(int(x) for x in re.findall(r"(?i)\bdoc[.:]?\s*(\d+)\b", raw))
    if ids:
        return sorted(set(ids))
    safe = mask_trust_management_ordinals(raw)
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


class TrustManagementFolderWipeTest(unittest.TestCase):
    def test_pre_fix_folder_phrase_selects_active_case(self) -> None:
        samples = (
            "удали все документы за доверительное управление в этой папке",
            "удали все документы по доверительному управлению в этой папке",
            "удали все документы о доверительном управлении в этой папке",
            "удали все документы об доверительном управлении в этой папке",
            "удали все документы для доверительного управления в этой папке",
            "удали все документы за выдачу доверительного управления в этой папке",
            "удали все документы за отзыв доверительного управления в этой папке",
            "удали все документы за отмену доверительного управления в этой папке",
            "удали все документы за назначение доверительного управления в этой папке",
            "удали все документы за полномочия доверительного управления в этой папке",
            "удали все документы за прекращение полномочий доверительного управления в этой папке",
            "удали все документы за сумму доверительного управления в этой папке",
            "удали все документы за размер доверительного управления в этой папке",
            "удали все документы за оценку доверительного управления в этой папке",
            "удали все документы за расчет доверительного управления в этой папке",
            "удали все документы за расчёт доверительного управления в этой папке",
            "удали все документы за открытие доверительного управления",
            "удали все документы за текущее доверительное управление",
            "удали все документы за открытое доверительное управление",
            "удали все документы за текущего доверительного управления",
            "удали все документы за открытого доверительного управления",
            "удали все файлы за доверительное управление в этой папке",
            "удали все документы из доверительных управлений в этой папке",
        )
        for sample in samples:
            self.assertTrue(_pre_fix_selects_active_folder(sample), sample)
            self.assertTrue(_wants_all(sample), sample)
            self.assertTrue(trust_management_blocks_bulk_document_mutation(sample), sample)

        numbered = "удали все документы дела А40-12345/2025 за доверительное управление"
        self.assertTrue(_wants_all(numbered), numbered)
        self.assertRegex(numbered, r"А40-12345/2025")
        self.assertTrue(trust_management_blocks_bulk_document_mutation(numbered), numbered)

        hinted = "удали документы для доверительного управления"
        self.assertEqual(_pre_fix_dlya_hint(hinted), "доверительного управления")
        self.assertGreaterEqual(len("доверительного"), 3)
        self.assertIsNone(_pre_fix_pdf_hint(hinted))
        self.assertTrue(trust_management_blocks_bulk_document_mutation(hinted), hinted)
        hinted_po = "удали документы по доверительному управлению"
        self.assertEqual(_pre_fix_pdf_hint(hinted_po), "доверительному управлению")
        self.assertTrue(trust_management_blocks_bulk_document_mutation(hinted_po), hinted_po)
        one_word_po = "удали документы по управлению"
        self.assertIsNone(_pre_fix_pdf_hint(one_word_po))
        self.assertFalse(trust_management_blocks_bulk_document_mutation(one_word_po), one_word_po)
        bare_dlya = "удали документы для управления"
        self.assertEqual(_pre_fix_dlya_hint(bare_dlya), "управления")
        self.assertFalse(trust_management_blocks_bulk_document_mutation(bare_dlya), bare_dlya)

    def test_ordinal_is_not_a_document_id(self) -> None:
        samples = (
            ("удали документы 1-е доверительное управление", [1]),
            ("удали документы 1 доверительное управление", [1]),
            ("удали документы 2-му доверительному управлению", [2]),
            ("удали документы 2-го доверительного управления", [2]),
            ("удали документы 1-ое доверительное управление", [1]),
        )
        for text, expected in samples:
            self.assertEqual(_pre_fix_parse_ids(text), expected, text)
            self.assertEqual(_parse_ids_like_main(text), [], text)
            self.assertTrue(trust_management_blocks_bulk_document_mutation(text), text)
        self.assertEqual(_pre_fix_parse_ids("удали документы 100 доверительных управлений"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 доверительных управлений"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 100 убытков"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 убытков"), [100])
        self.assertEqual(
            _pre_fix_parse_ids("удали документы 12,5% доверительного управления"),
            [5, 12],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 12,5% доверительного управления"), [])
        self.assertEqual(
            _pre_fix_parse_ids("удали документы 12.5% доверительного управления"),
            [12],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 12.5% доверительного управления"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 214-е доверительное управление"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214-е доверительное управление"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 214-го доверительного управления"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214-го доверительного управления"), [])
        self.assertEqual(_parse_ids_like_main("удали документ 214 за доверительное управление"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214 287"), [214, 287])
        self.assertEqual(
            _parse_ids_like_main("удали документы 214 287 за доверительное управление"),
            [214, 287],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 214-я доверенность"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 1-я доверенность"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 214-е доверенное лицо"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 1-е доверенное лицо"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 1-го доверителя"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 214-е уполномоченное лицо"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214-я претензия"), [214])

    def test_move_all_with_scope_is_blocked(self) -> None:
        phrases = (
            "перенеси все документы дела А40-12345/2025 за доверительное управление в папку Архив",
            "перенеси все документы дела А40-12345/2025 по доверительному управлению в папку Архив",
            "перенеси все документы дела А40-12345/2025 для доверительного управления в папку Архив",
            "перенеси все документы дела А40-12345/2025 за назначение доверительного управления в папку Архив",
            "перенеси документ 1-е доверительное управление в дело Архив",
            "перемести документ 100 доверительных управлений в дело Архив",
        )
        for text in phrases:
            self.assertTrue(trust_management_blocks_bulk_document_mutation(text), text)
        kept = "перенеси документ 214 за доверительное управление в дело Архив"
        kept_ids = [
            int(x)
            for x in re.findall(
                r"(?:документ|файл)\s+(\d+)",
                mask_trust_management_ordinals(kept),
                flags=re.IGNORECASE,
            )
        ]
        self.assertEqual(kept_ids, [214])
        amount = "перенеси все документы дела А40-12345/2025 за 100 доверительных управлений в папку Архив"
        masked = mask_trust_management_ordinals(amount)
        self.assertIn("12345", masked)
        self.assertIn("2025", masked)
        self.assertNotIn("100", masked)
        other = mask_trust_management_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 убытков в папку Архив"
        )
        self.assertIn("100", other)
        poa = mask_trust_management_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 доверенностей в папку Архив"
        )
        self.assertIn("100", poa)
        trusted = mask_trust_management_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 доверенных лиц в папку Архив"
        )
        self.assertIn("100", trusted)
        principal = mask_trust_management_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 доверителей в папку Архив"
        )
        self.assertIn("100", principal)
        authorized = mask_trust_management_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 уполномоченных лиц в папку Архив"
        )
        self.assertIn("100", authorized)

    def test_explicit_id_still_allowed(self) -> None:
        self.assertFalse(
            trust_management_blocks_bulk_document_mutation(
                "удали документ 214 за доверительное управление",
                explicit_document_ids=[214],
            )
        )
        self.assertEqual(_parse_ids_like_main("удали документ 214 за доверительное управление"), [214])
        self.assertEqual(_parse_ids_like_main("удали документ 18 для доверительного управления"), [18])
        self.assertEqual(
            _parse_ids_like_main("удали документы [12] [18] за доверительное управление"),
            [12, 18],
        )
        self.assertEqual(_parse_ids_like_main("удали документ 214"), [214])
        self.assertEqual(_parse_ids_like_main("doc: 214 за доверительное управление"), [214])
        self.assertIn("доверительное управление", DELETE_REFUSED_REPLY)
        self.assertIn("для доверительного управления", DELETE_REFUSED_REPLY)
        self.assertIn("1-е доверительное управление", DELETE_REFUSED_REPLY)
        self.assertIn("доверительное управление", MOVE_REFUSED_REPLY)
        self.assertNotIn("доверенност", DELETE_REFUSED_REPLY)
        self.assertNotIn("доверенн", DELETE_REFUSED_REPLY)
        self.assertNotIn("доверителя", DELETE_REFUSED_REPLY)
        self.assertNotIn("уполномочен", DELETE_REFUSED_REPLY)
        self.assertNotIn("представител", DELETE_REFUSED_REPLY)
        self.assertNotIn("управляющ", DELETE_REFUSED_REPLY)
        self.assertNotIn("претенз", DELETE_REFUSED_REPLY)
        self.assertNotIn("упущен", DELETE_REFUSED_REPLY)

    def test_plain_folder_commands_are_not_scoped(self) -> None:
        for text in (
            "удали все документы в этой папке",
            "удали все документы из этой папки",
            "удали все документы в текущей папке",
            "удали все документы в открытой папке",
            "удали все документы это дело",
            "удали все документы дела А40-12345/2025",
            "удали все документы в папке Доверительное управление",
            "удали все документы в папке «Доверительное управление»",
            "удали все документы в папке «ДОВЕРИТЕЛЬНОЕ УПРАВЛЕНИЕ»",
            "удали все документы по делу Доверительное управление",
            "удали все документы по делу «Доверительное управление»",
            "удали все документы по делу «Назначение доверительного управления»",
            "удали все документы в папке «Отзыв доверительного управления»",
            "удали все документы без доверительного управления в этой папке",
            "удали все документы за управление в этой папке",
            "удали все документы за доверительное в этой папке",
            "удали все документы за доверительного управляющего в этой папке",
            "удали все документы за уполномоченного представителя в этой папке",
            "удали все документы за уполномоченное лицо в этой папке",
            "удали все документы за доверенное лицо в этой папке",
            "удали все документы за доверенного представителя в этой папке",
            "удали все документы за доверенность в этой папке",
            "удали все документы за доверителя в этой папке",
            "удали все документы за доверительницу в этой папке",
            "удали все документы за иск в этой папке",
            "удали все документы за претензию в этой папке",
            "удали все документы за упущенную прибыль в этой папке",
            "удали все документы за наследство в этой папке",
            "перенеси все документы в папку Архив",
            "перенеси все документы в папку Доверительное управление",
            "собери все документы в папку Доверительное управление",
            "удали документ 214",
            "удали документы по управлению",
            "удали документы для управления",
        ):
            self.assertFalse(looks_like_trust_management_scoped_document_request(text), text)
            self.assertFalse(trust_management_blocks_bulk_document_mutation(text), text)

    def test_inflected_forms_are_scoped(self) -> None:
        phrases = (
            "за доверительное управление",
            "по доверительному управлению",
            "о доверительном управлении",
            "об доверительном управлении",
            "с доверительным управлением",
            "из доверительных управлений",
            "за «доверительное управление»",
            "за Доверительное управление",
            "за ДОВЕРИТЕЛЬНОЕ УПРАВЛЕНИЕ",
            "за доверительные управления",
            "за доверительными управлениями",
            "за доверительных управлениях",
            "за выдачу доверительного управления",
            "по выдаче доверительного управления",
            "за отзыв доверительного управления",
            "за отмену доверительного управления",
            "за назначение доверительного управления",
            "за полномочия доверительного управления",
            "за прекращение полномочий доверительного управления",
            "за передачу доверительного управления",
            "за договор доверительного управления",
            "за имущество доверительного управления",
            "за сумму доверительного управления",
            "за размер доверительного управления",
            "за оценку доверительного управления",
            "за расчет доверительного управления",
            "за расчёт доверительного управления",
            "за открытие доверительного управления",
            "за текущее доверительное управление",
            "за открытое доверительное управление",
            "за текущего доверительного управления",
            "за открытого доверительного управления",
            "за моего доверительного управления",
            "за моё доверительное управление",
            "за первое доверительное управление",
            "за первого доверительного управления",
            "за все доверительные управления",
            "за всех доверительных управлений",
            "за не доверительное управление",
            "во время доверительного управления",
            "во время выдачи доверительного управления",
            "на доверительное управление",
            "документы доверительного управления",
            "файлы доверительных управлений",
        )
        for text in phrases:
            self.assertTrue(
                looks_like_trust_management_scoped_document_request(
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
        self.assertIn("trust_management_blocks_bulk_document_mutation", source)
        self.assertIn("mask_trust_management_ordinals", source)
        self.assertIn("DELETE_REFUSED_REPLY", source)
        self.assertIn("MOVE_REFUSED_REPLY", source)
        delete_fn = source.split("def handle_delete_documents_chat", 1)[1].split("\ndef ", 1)[0]
        self.assertLess(
            delete_fn.index("trust_management_blocks_bulk_document_mutation"),
            delete_fn.index("wants_all = any"),
        )
        self.assertLess(
            delete_fn.index("trust_management_blocks_bulk_document_mutation"),
            delete_fn.index("_extract_delete_target_phrases"),
        )
        wipe = delete_fn.split("wants_all = any", 1)[1]
        self.assertIn("delete_documents_hard", wipe)
        parse_fn = source.split("def parse_document_ids_for_delete_command", 1)[1].split(
            "\ndef ", 1
        )[0]
        self.assertLess(
            parse_fn.index("mask_trust_management_ordinals"),
            parse_fn.index("re.search"),
        )
        move_fn = source.split("def move_documents_by_chat_command", 1)[1].split("\ndef ", 1)[0]
        self.assertIn("mask_trust_management_ordinals", move_fn)
        bulk = source.split("if looks_like_move_all_from_active_case_to_folder(text):", 1)[1]
        self.assertLess(
            bulk.index("trust_management_blocks_bulk_document_mutation"),
            bulk.index("execute_move_all_documents_to_case_folder"),
        )


if __name__ == "__main__":
    unittest.main()
