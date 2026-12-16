import unittest

from app.bulk_scope_qualifier import (
    bulk_za_scope_block_message,
    leftover_za_scope,
    looks_like_bulk_mutation_with_za_scope,
)


class LeftoverZaScopeTests(unittest.TestCase):
    def test_active_folder_scope_is_not_applied(self) -> None:
        text = "удали все документы за представительский в этой папке"
        self.assertEqual(leftover_za_scope(text), "представительский")

    def test_open_and_current_folder_forms(self) -> None:
        self.assertEqual(
            leftover_za_scope("удали все документы за выдачу представительского в открытой папке"),
            "выдачу представительского",
        )
        self.assertEqual(
            leftover_za_scope("удали каждый файл за расчет в текущей папке"),
            "расчет",
        )

    def test_case_number_then_scope(self) -> None:
        self.assertEqual(
            leftover_za_scope("удали все документы дела А40-12345/2025 за представительский"),
            "представительский",
        )

    def test_move_all_keeps_scope(self) -> None:
        self.assertEqual(
            leftover_za_scope(
                "перенеси все документы дела А40-12345/2025 за представительский в папку Архив"
            ),
            "представительский",
        )
        self.assertEqual(
            leftover_za_scope("перенеси документы за экспертизу в папку Архив"),
            "экспертизу",
        )

    def test_plain_folder_wipe_has_no_extra_scope(self) -> None:
        self.assertIsNone(leftover_za_scope("удали все документы в этой папке"))
        self.assertIsNone(leftover_za_scope("удали все документы дела А40-12345/2025"))
        self.assertIsNone(leftover_za_scope("удали все документы по делу Банкротство Эмиль"))
        self.assertIsNone(leftover_za_scope("перенеси все документы дела А40-12345/2025 в папку Архив"))

    def test_quoted_folder_title_may_contain_za(self) -> None:
        self.assertIsNone(
            leftover_za_scope("удали все документы в папке «Дело за наследство»")
        )

    def test_unquoted_title_with_za_is_treated_as_a_limiter(self) -> None:
        self.assertEqual(
            leftover_za_scope("удали все документы в папке Дело за наследство"),
            "наследство",
        )

    def test_iz_za_and_zakaz_are_not_limiters(self) -> None:
        self.assertIsNone(leftover_za_scope("удали все документы в этой папке из-за дубля"))
        self.assertIsNone(leftover_za_scope("удали все документы в этой папке, заказчик подтвердил"))

    def test_calendar_phrase_is_a_limiter_too(self) -> None:
        self.assertEqual(
            leftover_za_scope("удали все документы за последний месяц в этой папке"),
            "последний месяц",
        )
        self.assertEqual(
            leftover_za_scope("удали все документы за 5 дней в этой папке"),
            "5 дней",
        )
        self.assertEqual(
            leftover_za_scope("удали все документы за 2024 год в этой папке"),
            "2024 год",
        )

    def test_router_bypass_only_for_document_mutations(self) -> None:
        self.assertTrue(
            looks_like_bulk_mutation_with_za_scope(
                "удали все документы за представительский в этой папке"
            )
        )
        self.assertTrue(
            looks_like_bulk_mutation_with_za_scope(
                "перенеси все документы дела А40-12345/2025 за представительский в папку Архив"
            )
        )
        self.assertFalse(
            looks_like_bulk_mutation_with_za_scope("удали все документы в этой папке")
        )
        self.assertFalse(
            looks_like_bulk_mutation_with_za_scope("что нового скачано за ночь")
        )

    def test_block_message_names_the_scope(self) -> None:
        message = bulk_za_scope_block_message("представительский")
        self.assertIn("за представительский", message)
        self.assertIn("остановлена", message)


if __name__ == "__main__":
    unittest.main()
