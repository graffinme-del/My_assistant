import unittest

from app.destructive_chat_refusal import looks_like_refused_destructive_chat


class DestructiveChatRefusalTests(unittest.TestCase):
    def test_refusal_prohibition_and_trailing_decline_are_detected(self) -> None:
        blocked = (
            "удалить документ 214 не надо",
            "удали документ 214, не надо",
            "удали документ 214 не надо",
            "удали все документы в этой папке не надо",
            "не надо было удалить документ 214",
            "не нужно было удалить документ 214",
            "нельзя было удалить документ 214",
            "не следовало удалить документ 214",
            "запрещено удалить документ 214",
            "запрещается удалить документ 214",
            "я отказываюсь удалить документ 214",
            "отказываюсь удалить все документы в этой папке",
            "запрещено удалить все документы в этой папке",
            "не надо было удалить все документы в этой папке",
            "удалить папку Банкротство Эмиль не надо",
            "не надо было удалить папку Банкротство Эмиль",
            "удалить пустые папки не надо",
            "перенести все документы дела А40-12345/2024 в папку Архив не надо",
            "не надо было перенести все документы дела А40-12345/2024 в папку Архив",
            "объедини папки А40-1/2024 и А40-2/2024 не надо",
            "I refuse to delete document 214",
        )
        for text in blocked:
            with self.subTest(text=text):
                self.assertTrue(looks_like_refused_destructive_chat(text), text)

    def test_real_commands_are_not_blocked(self) -> None:
        allowed = (
            "удали документ 214",
            "удалите документ 214",
            "удалить документ 214",
            "хочу удалить документ 214",
            "надо удалить документ 214",
            "прошу удалить документ 214",
            "удали все документы в этой папке",
            "удали папку «Банкротство Эмиль»",
            "удали документы которые не надо хранить",
            "удали все документы которые не надо",
            "перенеси все документы дела А40-12345/2024 в папку Архив",
            "please delete document 214",
        )
        for text in allowed:
            with self.subTest(text=text):
                self.assertFalse(looks_like_refused_destructive_chat(text), text)

    def test_unrelated_chat_is_not_flagged(self) -> None:
        for text in (
            "покажи документ 214",
            "не надо открывать документ 214",
            "документ 214 не надо показывать",
            "хочу посмотреть все документы в этой папке",
        ):
            with self.subTest(text=text):
                self.assertFalse(looks_like_refused_destructive_chat(text), text)


if __name__ == "__main__":
    unittest.main()
