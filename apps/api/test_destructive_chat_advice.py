import unittest

from app.destructive_chat_advice import looks_like_advice_or_quoted_destructive_chat


class DestructiveChatAdviceTests(unittest.TestCase):
    def test_advice_past_obligation_quoted_and_hypothetical_are_detected(self) -> None:
        blocked = (
            "надо было удалить документ 214",
            "нужно было удалить документ 214",
            "следовало удалить документ 214",
            "стоило удалить документ 214",
            "пришлось удалить документ 214",
            "забыл удалить документ 214",
            "не успел удалить документ 214",
            "рекомендую удалить документ 214",
            "советую удалить документ 214",
            "юрист советует удалить документ 214",
            "адвокат рекомендует удалить документ 214",
            "он сказал удали документ 214",
            "клиент написал удали документ 214",
            "определение суда: удалить документ 214",
            "допустим удалить документ 214",
            "предположим удалить документ 214",
            "надо было удалить все документы в этой папке",
            "рекомендую удалить все документы в этой папке",
            "определение суда: удалить все документы в этой папке",
            "надо было удалить папку Банкротство Эмиль",
            "рекомендую удалить пустые папки",
            "надо было удалить дубликаты между папками",
            "рекомендую перенести все документы дела А40-12345/2024 в папку Архив",
            "надо было перенести все документы дела А40-12345/2024 в папку Архив",
            "I should have deleted document 214",
            "I recommend delete document 214",
            "he said delete document 214",
        )
        for text in blocked:
            with self.subTest(text=text):
                self.assertTrue(looks_like_advice_or_quoted_destructive_chat(text), text)

    def test_real_commands_are_not_blocked(self) -> None:
        allowed = (
            "удали документ 214",
            "удалите документ 214",
            "удалить документ 214",
            "хочу удалить документ 214",
            "надо удалить документ 214",
            "нужно удалить документ 214",
            "следует удалить документ 214",
            "лучше удалить документ 214",
            "можно удалить документ 214",
            "прошу удалить документ 214",
            "клиент просит удалить документ 214",
            "удали все документы в этой папке",
            "удали папку «Банкротство Эмиль»",
            "удали пустые папки",
            "удали дубликаты между папками",
            "перенеси все документы дела А40-12345/2024 в папку Архив",
            "please delete document 214",
        )
        for text in allowed:
            with self.subTest(text=text):
                self.assertFalse(looks_like_advice_or_quoted_destructive_chat(text), text)

    def test_unrelated_chat_is_not_flagged(self) -> None:
        for text in (
            "покажи документ 214",
            "надо было открыть документ 214",
            "рекомендую посмотреть документ 214",
            "он сказал покажи документ 214",
            "допустим найти документ 214",
        ):
            with self.subTest(text=text):
                self.assertFalse(looks_like_advice_or_quoted_destructive_chat(text), text)


if __name__ == "__main__":
    unittest.main()
