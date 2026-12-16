import unittest

from app.document_id_parse import parse_document_ids_for_delete_command


class DeleteHintTests(unittest.TestCase):
    def test_unquoted_one_word_hint_is_not_a_global_delete(self) -> None:
        from app.document_id_parse import keep_explicit_delete_hints

        hints = keep_explicit_delete_hints(
            "удали документы для представительского",
            ["представительского"],
        )
        self.assertEqual(hints, [])

    def test_name_and_quoted_phrase_still_delete(self) -> None:
        from app.document_id_parse import keep_explicit_delete_hints

        self.assertEqual(
            keep_explicit_delete_hints(
                "удали документы для Вартанов Эмиль",
                ["Вартанов Эмиль"],
            ),
            ["Вартанов Эмиль"],
        )
        self.assertEqual(
            keep_explicit_delete_hints("удали документы «договор»", ["договор"]),
            ["договор"],
        )


class DocumentIdParseTests(unittest.TestCase):
    def test_explicit_ids(self) -> None:
        self.assertEqual(parse_document_ids_for_delete_command("удали документ 214"), [214])
        self.assertEqual(parse_document_ids_for_delete_command("удали документы 214 287"), [214, 287])
        self.assertEqual(parse_document_ids_for_delete_command("удали документы 214 и 287"), [214, 287])
        self.assertEqual(parse_document_ids_for_delete_command("удали документы 214, 287."), [214, 287])
        self.assertEqual(parse_document_ids_for_delete_command("удали документ №214"), [214])
        self.assertEqual(parse_document_ids_for_delete_command("удали документы с id 214"), [214])
        self.assertEqual(parse_document_ids_for_delete_command("удали [214] и [287]"), [214, 287])
        self.assertEqual(parse_document_ids_for_delete_command("delete doc:12"), [12])

    def test_id_plus_containing_folder(self) -> None:
        self.assertEqual(
            parse_document_ids_for_delete_command("удали документ 214 и папку, где он лежит"),
            [214],
        )

    def test_amount_percent_and_ordinal_are_not_ids(self) -> None:
        self.assertEqual(
            parse_document_ids_for_delete_command("удали документы 12,5% пени"),
            [],
        )
        self.assertEqual(
            parse_document_ids_for_delete_command("удали документы 100 представительских"),
            [],
        )
        self.assertEqual(
            parse_document_ids_for_delete_command("удали документ 214-й представительский"),
            [],
        )
        for ordinal in ("1-й", "1-ый", "1-ий", "1-ого", "1-го"):
            self.assertEqual(
                parse_document_ids_for_delete_command(f"удали документ {ordinal} представительский"),
                [],
                ordinal,
            )

    def test_explicit_id_still_wins_when_scope_words_follow_a_bracket(self) -> None:
        self.assertEqual(
            parse_document_ids_for_delete_command("удали документ [214] за представительский"),
            [214],
        )

    def test_bare_id_ignores_trailing_scope_and_politeness(self) -> None:
        self.assertEqual(
            parse_document_ids_for_delete_command("удали документ 214 за представительский"),
            [214],
        )
        self.assertEqual(
            parse_document_ids_for_delete_command("удали документ 214 пожалуйста"),
            [214],
        )
        self.assertEqual(
            parse_document_ids_for_delete_command("удали документы 214 287 пожалуйста"),
            [214, 287],
        )

    def test_spaced_ordinal_word_is_not_an_id(self) -> None:
        self.assertEqual(
            parse_document_ids_for_delete_command("удали документ 1 го представительский"),
            [],
        )


if __name__ == "__main__":
    unittest.main()
