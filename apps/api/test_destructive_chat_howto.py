import unittest

from app.destructive_chat_howto import looks_like_howto_or_question_destructive_chat


class DestructiveChatHowtoTests(unittest.TestCase):
    def test_howto_and_questions_are_detected(self) -> None:
        blocked = [
            "как удалить документ 214",
            "Как удалить документ 214?",
            "можно ли удалить документ 214?",
            "подскажи как удалить документ 214",
            "расскажи, как удалить этот документ 214",
            "что будет если удалить документ 214",
            "почему удалили документ 214",
            "как удалить все документы в этой папке",
            "как удалить папку Банкротство Эмиль",
            "как удалить пустые папки",
            "можно ли удалить папку «Банкротство Эмиль»?",
            "как удалить дубликаты между папками",
            "как перенести все документы дела А40-12345/2025 в папку Архив",
            "how to delete document 214",
            "can I delete document 214?",
        ]
        for text in blocked:
            with self.subTest(text=text):
                self.assertTrue(looks_like_howto_or_question_destructive_chat(text), text)

    def test_real_commands_are_not_blocked(self) -> None:
        allowed = [
            "удали документ 214",
            "удали документ 214?",
            "удали все документы в этой папке",
            "удали папку «Банкротство Эмиль»",
            "удали пустые папки",
            "удали дубликаты между папками",
            "перенеси все документы дела А40-12345/2025 в папку Архив",
            "please delete document 214",
            "убери файл 12",
        ]
        for text in allowed:
            with self.subTest(text=text):
                self.assertFalse(looks_like_howto_or_question_destructive_chat(text), text)

    def test_non_destructive_questions_are_not_blocked(self) -> None:
        allowed = [
            "как найти документ 214",
            "как скачать дело из КАД",
            "почему документ 214 не в папке",
            "покажи документ 214",
        ]
        for text in allowed:
            with self.subTest(text=text):
                self.assertFalse(looks_like_howto_or_question_destructive_chat(text), text)


if __name__ == "__main__":
    unittest.main()
