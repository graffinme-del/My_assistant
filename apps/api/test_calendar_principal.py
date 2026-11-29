"""Principal chat must not wipe a folder or delete the wrong document.

Pre-fix, handle_delete_documents_chat treated «все документы» plus «в этой
папке» (or «текущ» / «открыт», or a case number) as delete-every-file.
«для доверителя» is a one-word PDF-text hint, so «удали документы для
доверителя» deleted every file whose name or text contained that word.
«по генеральному доверителю» is a two-word hint and did the same.
parse_document_ids_for_delete_command read «1-го доверителя» as document id 1.

A folder titled «Доверитель» is not this guard. «без доверителя» is not
this guard. «доверенность», «доверенное лицо», «доверительное управление»,
«уполномоченное лицо», «претензия», and «упущенная прибыль» are not this guard.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from app.calendar_principal import (
    DELETE_REFUSED_REPLY,
    MOVE_REFUSED_REPLY,
    looks_like_principal_scoped_document_request,
    mask_principal_ordinals,
    principal_blocks_bulk_document_mutation,
)


def _parse_ids_like_main(text: str) -> list[int]:
    raw = text or ""
    ids = [int(x) for x in re.findall(r"\[(\d+)\]", raw)]
    ids.extend(int(x) for x in re.findall(r"(?i)\bdoc[.:]?\s*(\d+)\b", raw))
    if ids:
        return sorted(set(ids))
    safe = mask_principal_ordinals(raw)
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


class PrincipalFolderWipeTest(unittest.TestCase):
    def test_pre_fix_folder_phrase_selects_active_case(self) -> None:
        samples = (
            "удали все документы за доверителя в этой папке",
            "удали все документы по доверителю в этой папке",
            "удали все документы о доверителе в этой папке",
            "удали все документы об доверителе в этой папке",
            "удали все документы для доверителя в этой папке",
            "удали все документы за доверительницу в этой папке",
            "удали все документы за выдачу доверителя в этой папке",
            "удали все документы за отзыв доверителя в этой папке",
            "удали все документы за отмену доверителя в этой папке",
            "удали все документы за назначение доверителя в этой папке",
            "удали все документы за полномочия доверителя в этой папке",
            "удали все документы за прекращение полномочий доверителя в этой папке",
            "удали все документы за сумму доверителя в этой папке",
            "удали все документы за размер доверителя в этой папке",
            "удали все документы за оценку доверителя в этой папке",
            "удали все документы за расчет доверителя в этой папке",
            "удали все документы за расчёт доверителя в этой папке",
            "удали все документы за открытие доверителя",
            "удали все документы за текущее доверителя",
            "удали все документы за открытое доверителя",
            "удали все документы за текущего доверителя",
            "удали все документы за открытого доверителя",
            "удали все файлы за доверителя в этой папке",
            "удали все документы из доверителей в этой папке",
        )
        for sample in samples:
            self.assertTrue(_pre_fix_selects_active_folder(sample), sample)
            self.assertTrue(_wants_all(sample), sample)
            self.assertTrue(principal_blocks_bulk_document_mutation(sample), sample)

        numbered = "удали все документы дела А40-12345/2025 за доверителя"
        self.assertTrue(_wants_all(numbered), numbered)
        self.assertRegex(numbered, r"А40-12345/2025")
        self.assertTrue(principal_blocks_bulk_document_mutation(numbered), numbered)
        feminine = "удали все документы дела А40-12345/2025 за доверительницу"
        self.assertTrue(principal_blocks_bulk_document_mutation(feminine), feminine)

        hinted = "удали документы для доверителя"
        self.assertEqual(_pre_fix_dlya_hint(hinted), "доверителя")
        self.assertGreaterEqual(len("доверителя"), 3)
        self.assertIsNone(_pre_fix_pdf_hint(hinted))
        self.assertTrue(principal_blocks_bulk_document_mutation(hinted), hinted)
        hinted_fem = "удали документы для доверительницы"
        self.assertEqual(_pre_fix_dlya_hint(hinted_fem), "доверительницы")
        self.assertTrue(principal_blocks_bulk_document_mutation(hinted_fem), hinted_fem)
        hinted_po = "удали документы по генеральному доверителю"
        self.assertEqual(_pre_fix_pdf_hint(hinted_po), "генеральному доверителю")
        self.assertTrue(principal_blocks_bulk_document_mutation(hinted_po), hinted_po)
        one_word_po = "удали документы по доверителю"
        self.assertIsNone(_pre_fix_pdf_hint(one_word_po))
        self.assertTrue(principal_blocks_bulk_document_mutation(one_word_po), one_word_po)

    def test_ordinal_is_not_a_document_id(self) -> None:
        samples = (
            ("удали документы 1-го доверителя", [1]),
            ("удали документы 1 доверитель", [1]),
            ("удали документы 1-й доверитель", [1]),
            ("удали документы 2-му доверителю", [2]),
            ("удали документы 2-го доверителя", [2]),
            ("удали документы 1-я доверительница", [1]),
            ("удали документы 2-ю доверительницу", [2]),
        )
        for text, expected in samples:
            self.assertEqual(_pre_fix_parse_ids(text), expected, text)
            self.assertEqual(_parse_ids_like_main(text), [], text)
            self.assertTrue(principal_blocks_bulk_document_mutation(text), text)
        self.assertEqual(_pre_fix_parse_ids("удали документы 100 доверителей"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 доверителей"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 100 доверительниц"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 доверительниц"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 100 убытков"), [100])
        self.assertEqual(_parse_ids_like_main("удали документы 100 убытков"), [100])
        self.assertEqual(
            _pre_fix_parse_ids("удали документы 12,5% доверителя"),
            [5, 12],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 12,5% доверителя"), [])
        self.assertEqual(
            _pre_fix_parse_ids("удали документы 12.5% доверительницы"),
            [12],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 12.5% доверительницы"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 214-го доверителя"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214-го доверителя"), [])
        self.assertEqual(_pre_fix_parse_ids("удали документы 214-я доверительница"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214-я доверительница"), [])
        self.assertEqual(_parse_ids_like_main("удали документ 214 за доверителя"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 214 287"), [214, 287])
        self.assertEqual(
            _parse_ids_like_main("удали документы 214 287 за доверителя"),
            [214, 287],
        )
        self.assertEqual(_parse_ids_like_main("удали документы 214-я доверенность"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 1-я доверенность"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 214-е доверенное лицо"), [214])
        self.assertEqual(_parse_ids_like_main("удали документы 1-е доверенное лицо"), [1])
        self.assertEqual(_parse_ids_like_main("удали документы 214-я претензия"), [214])

    def test_move_all_with_scope_is_blocked(self) -> None:
        phrases = (
            "перенеси все документы дела А40-12345/2025 за доверителя в папку Архив",
            "перенеси все документы дела А40-12345/2025 за доверительницу в папку Архив",
            "перенеси все документы дела А40-12345/2025 по доверителю в папку Архив",
            "перенеси все документы дела А40-12345/2025 для доверителя в папку Архив",
            "перенеси все документы дела А40-12345/2025 за назначение доверителя в папку Архив",
            "перенеси документ 1-го доверителя в дело Архив",
            "перемести документ 100 доверителей в дело Архив",
        )
        for text in phrases:
            self.assertTrue(principal_blocks_bulk_document_mutation(text), text)
        kept = "перенеси документ 214 за доверителя в дело Архив"
        kept_ids = [
            int(x)
            for x in re.findall(
                r"(?:документ|файл)\s+(\d+)",
                mask_principal_ordinals(kept),
                flags=re.IGNORECASE,
            )
        ]
        self.assertEqual(kept_ids, [214])
        amount = "перенеси все документы дела А40-12345/2025 за 100 доверителей в папку Архив"
        masked = mask_principal_ordinals(amount)
        self.assertIn("12345", masked)
        self.assertIn("2025", masked)
        self.assertNotIn("100", masked)
        other = mask_principal_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 убытков в папку Архив"
        )
        self.assertIn("100", other)
        poa = mask_principal_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 доверенностей в папку Архив"
        )
        self.assertIn("100", poa)
        trusted = mask_principal_ordinals(
            "перенеси все документы дела А40-12345/2025 за 100 доверенных лиц в папку Архив"
        )
        self.assertIn("100", trusted)

    def test_explicit_id_still_allowed(self) -> None:
        self.assertFalse(
            principal_blocks_bulk_document_mutation(
                "удали документ 214 за доверителя",
                explicit_document_ids=[214],
            )
        )
        self.assertEqual(_parse_ids_like_main("удали документ 214 за доверителя"), [214])
        self.assertEqual(_parse_ids_like_main("удали документ 18 для доверителя"), [18])
        self.assertEqual(
            _parse_ids_like_main("удали документы [12] [18] за доверителя"),
            [12, 18],
        )
        self.assertEqual(_parse_ids_like_main("удали документ 214"), [214])
        self.assertEqual(_parse_ids_like_main("doc: 214 за доверителя"), [214])
        self.assertIn("доверитель", DELETE_REFUSED_REPLY)
        self.assertIn("доверительница", DELETE_REFUSED_REPLY)
        self.assertIn("для доверителя", DELETE_REFUSED_REPLY)
        self.assertIn("доверитель", MOVE_REFUSED_REPLY)
        self.assertNotIn("доверенност", DELETE_REFUSED_REPLY)
        self.assertNotIn("доверенн", DELETE_REFUSED_REPLY)
        self.assertNotIn("уполномоч", DELETE_REFUSED_REPLY)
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
            "удали все документы в папке Доверитель",
            "удали все документы в папке «Доверитель»",
            "удали все документы в папке «ДОВЕРИТЕЛЬ»",
            "удали все документы в папке «Доверительница»",
            "удали все документы по делу Доверитель",
            "удали все документы по делу «Доверитель»",
            "удали все документы по делу «Доверительница»",
            "удали все документы по делу «Назначение доверителя»",
            "удали все документы в папке «Отзыв доверителя»",
            "удали все документы без доверителя в этой папке",
            "удали все документы без доверительницы в этой папке",
            "удали все документы за доверенность в этой папке",
            "удали все документы по доверенности в этой папке",
            "удали все документы за выдачу доверенности в этой папке",
            "удали все документы за доверенное лицо в этой папке",
            "удали все документы за доверенного представителя в этой папке",
            "удали все документы за доверительное управление в этой папке",
            "удали все документы за доверительного управляющего в этой папке",
            "удали все документы за уполномоченное лицо в этой папке",
            "удали все документы за лицо в этой папке",
            "удали все документы за иск в этой папке",
            "удали все документы за претензию в этой папке",
            "удали все документы за упущенную прибыль в этой папке",
            "удали все документы за наследство в этой папке",
            "перенеси все документы в папку Архив",
            "перенеси все документы в папку Доверитель",
            "собери все документы в папку Доверительница",
            "удали документ 214",
            "удали документы по лицу",
        ):
            self.assertFalse(looks_like_principal_scoped_document_request(text), text)
            self.assertFalse(principal_blocks_bulk_document_mutation(text), text)

    def test_inflected_forms_are_scoped(self) -> None:
        phrases = (
            "за доверителя",
            "за доверитель",
            "по доверителю",
            "о доверителе",
            "об доверителе",
            "с доверителем",
            "из доверителей",
            "за «доверителя»",
            "за Доверителя",
            "за ДОВЕРИТЕЛЯ",
            "за доверительницу",
            "по доверительнице",
            "о доверительнице",
            "с доверительницей",
            "за доверительниц",
            "за доверителями",
            "за доверительницами",
            "за выдачу доверителя",
            "по выдаче доверителя",
            "за отзыв доверителя",
            "по отзыву доверительницы",
            "за отмену доверителя",
            "за назначение доверителя",
            "за полномочия доверителя",
            "за прекращение полномочий доверителя",
            "за участие доверителя",
            "за замену доверителя",
            "за явку доверителя",
            "за допуск доверительницы",
            "за отвод доверителя",
            "за статус доверителя",
            "за сумму доверителя",
            "за размер доверителя",
            "за оценку доверителя",
            "за расчет доверителя",
            "за расчёт доверителя",
            "за открытие доверителя",
            "за текущее доверителя",
            "за открытое доверителя",
            "за текущего доверителя",
            "за открытого доверителя",
            "за моего доверителя",
            "за мою доверительницу",
            "за моё доверителя",
            "за первое доверителя",
            "за первого доверителя",
            "за первую доверительницу",
            "за все доверители",
            "за всех доверителей",
            "за не доверителя",
            "во время доверителя",
            "во время выдачи доверителя",
            "на доверителя",
            "документы доверителя",
            "файлы доверительницы",
        )
        for text in phrases:
            self.assertTrue(
                looks_like_principal_scoped_document_request(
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
        self.assertIn("principal_blocks_bulk_document_mutation", source)
        self.assertIn("mask_principal_ordinals", source)
        self.assertIn("DELETE_REFUSED_REPLY", source)
        self.assertIn("MOVE_REFUSED_REPLY", source)
        delete_fn = source.split("def handle_delete_documents_chat", 1)[1].split("\ndef ", 1)[0]
        self.assertLess(
            delete_fn.index("principal_blocks_bulk_document_mutation"),
            delete_fn.index("wants_all = any"),
        )
        self.assertLess(
            delete_fn.index("principal_blocks_bulk_document_mutation"),
            delete_fn.index("_extract_delete_target_phrases"),
        )
        wipe = delete_fn.split("wants_all = any", 1)[1]
        self.assertIn("delete_documents_hard", wipe)
        parse_fn = source.split("def parse_document_ids_for_delete_command", 1)[1].split(
            "\ndef ", 1
        )[0]
        self.assertLess(
            parse_fn.index("mask_principal_ordinals"),
            parse_fn.index("re.search"),
        )
        move_fn = source.split("def move_documents_by_chat_command", 1)[1].split("\ndef ", 1)[0]
        self.assertIn("mask_principal_ordinals", move_fn)
        bulk = source.split("if looks_like_move_all_from_active_case_to_folder(text):", 1)[1]
        self.assertLess(
            bulk.index("principal_blocks_bulk_document_mutation"),
            bulk.index("execute_move_all_documents_to_case_folder"),
        )


if __name__ == "__main__":
    unittest.main()
