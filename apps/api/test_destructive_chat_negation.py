import unittest

from app.destructive_chat_negation import looks_like_negated_destructive_chat_command


class DestructiveChatNegationTests(unittest.TestCase):
    def test_negated_document_delete_is_detected(self) -> None:
        for text in (
            "не удали документ 214",
            "Не удали все документы в этой папке",
            "не удалить документы 214 287",
            "пожалуйста не удали документ 214",
            "не удаляй документы 214",
            "нельзя удалить документ 214",
            "do not delete document 214",
        ):
            self.assertTrue(looks_like_negated_destructive_chat_command(text), text)

    def test_negated_folder_move_and_merge_are_detected(self) -> None:
        for text in (
            "не удали папку «Банкротство Эмиль»",
            "не удали пустые папки",
            "не перенеси все",
            "не перенеси все документы дела А40-12345/2025 в папку Архив",
            "не переноси все",
            "не объедини папки А40-1/2025 и А40-2/2025",
            "не надо удалять дубликаты между папками",
        ):
            self.assertTrue(looks_like_negated_destructive_chat_command(text), text)

    def test_plain_destructive_commands_are_not_negation(self) -> None:
        for text in (
            "удали документ 214",
            "удали все документы в этой папке",
            "удали папку «Банкротство Эмиль»",
            "перенеси все",
            "да, перенеси",
            "объедини папки А40-1/2025 и А40-2/2025",
            "удали дубликаты между папками",
        ):
            self.assertFalse(looks_like_negated_destructive_chat_command(text), text)

    def test_unrelated_negation_does_not_block_delete(self) -> None:
        self.assertFalse(
            looks_like_negated_destructive_chat_command(
                "удали документы которые не относятся к делу"
            )
        )
        self.assertFalse(
            looks_like_negated_destructive_chat_command("покажи документы которые не удалены")
        )


if __name__ == "__main__":
    unittest.main()
