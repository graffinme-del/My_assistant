import unittest

from app.destructive_chat_deliberation import looks_like_deliberative_or_hesitant_destructive_chat


class DestructiveChatDeliberationTests(unittest.TestCase):
    def test_deliberation_hesitation_and_past_intention_are_detected(self) -> None:
        blocked = (
            "стоит удалить документ 214",
            "Стоит удалить документ 214?",
            "боюсь удалить документ 214",
            "не решаюсь удалить документ 214",
            "сомневаюсь удалить документ 214",
            "не рекомендуется удалить документ 214",
            "не советую удалить документ 214",
            "хотел удалить документ 214",
            "я хотел удалить документ 214",
            "хотела удалить документ 214",
            "опасно удалить документ 214",
            "страшно удалить документ 214",
            "рано удалить документ 214",
            "не уверен что надо удалить документ 214",
            "чтобы удалить документ 214 нужно подтверждение",
            "пример: удали документ 214",
            "например удали документ 214",
            "стоит удалить все документы в этой папке",
            "хотел удалить все документы в этой папке",
            "боюсь удалить все документы в этой папке",
            "стоит удалить папку Банкротство Эмиль",
            "хотел удалить дубликаты между папками",
            "стоит перенести все документы дела А40-12345/2024 в папку Архив",
            "I wanted to delete document 214",
            "afraid to delete document 214",
        )
        for text in blocked:
            with self.subTest(text=text):
                self.assertTrue(looks_like_deliberative_or_hesitant_destructive_chat(text), text)

    def test_real_commands_are_not_blocked(self) -> None:
        allowed = (
            "удали документ 214",
            "удалите документ 214",
            "удалить документ 214",
            "хочу удалить документ 214",
            "надо удалить документ 214",
            "можно удалить документ 214",
            "можешь удалить документ 214",
            "лучше удалить документ 214",
            "прошу удалить документ 214",
            "удали все документы в этой папке",
            "удали папку «Банкротство Эмиль»",
            "удали дубликаты между папками",
            "перенеси все документы дела А40-12345/2024 в папку Архив",
            "please delete document 214",
        )
        for text in allowed:
            with self.subTest(text=text):
                self.assertFalse(looks_like_deliberative_or_hesitant_destructive_chat(text), text)

    def test_unrelated_chat_is_not_flagged(self) -> None:
        for text in (
            "покажи документ 214",
            "стоит открыть документ 214",
            "хотел посмотреть документ 214",
            "боюсь потерять документ 214",
            "пример поиска документа 214",
        ):
            with self.subTest(text=text):
                self.assertFalse(looks_like_deliberative_or_hesitant_destructive_chat(text), text)


if __name__ == "__main__":
    unittest.main()
