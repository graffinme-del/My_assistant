import unittest

from app.destructive_chat_reluctance import looks_like_reluctant_or_hypothetical_destructive_chat


class DestructiveChatReluctanceTests(unittest.TestCase):
    def test_reluctance_and_hypotheticals_are_detected(self) -> None:
        blocked = (
            "не хочу удалить документ 214",
            "я не хочу удалить документ 214",
            "не хочу удалить все документы в этой папке",
            "не хочу удалить папку «Банкротство Эмиль»",
            "не буду удалить документ 214",
            "не собираюсь удалить документ 214",
            "лучше не удалить документ 214",
            "если удалить документ 214",
            "если удалить документ 214, поиск сломается",
            "не хочу перенести все документы дела А40-12345/2024 в папку Архив",
            "если перенести все документы дела А40-12345/2024 в папку Архив",
            "I don't want to delete document 214",
            "I do not want to delete document [214]",
            "if I delete document 214",
        )
        for text in blocked:
            with self.subTest(text=text):
                self.assertTrue(looks_like_reluctant_or_hypothetical_destructive_chat(text), text)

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
            "перенеси все документы дела А40-12345/2024 в папку Архив",
            "please delete document 214",
            "удали документы которые я не хочу хранить",
            "удали документ 214 если он дубликат",
        )
        for text in allowed:
            with self.subTest(text=text):
                self.assertFalse(looks_like_reluctant_or_hypothetical_destructive_chat(text), text)

    def test_unrelated_chat_is_not_flagged(self) -> None:
        for text in (
            "покажи документ 214",
            "не хочу открывать документ 214",
            "если найти документ 214",
            "хочу посмотреть все документы в этой папке",
        ):
            with self.subTest(text=text):
                self.assertFalse(looks_like_reluctant_or_hypothetical_destructive_chat(text), text)


if __name__ == "__main__":
    unittest.main()
