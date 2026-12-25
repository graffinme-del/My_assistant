import unittest

from app.destructive_chat_reported import looks_like_reported_or_planned_destructive_chat


class DestructiveChatReportedTests(unittest.TestCase):
    def test_reported_planned_when_and_temporal_are_detected(self) -> None:
        blocked = (
            "суд просит удалить документ 214",
            "судья требует удалить документ 214",
            "просит удалить документ 214",
            "в определении сказано удалить документ 214",
            "когда удалить документ 214",
            "когда удалить документ 214?",
            "прежде чем удалить документ 214",
            "перед тем как удалить документ 214 покажи его",
            "планирую удалить документ 214",
            "собираюсь удалить документ 214",
            "думаю удалить документ 214",
            "суд просит удалить все документы в этой папке",
            "когда удалить все документы в этой папке",
            "планирую удалить все документы в этой папке",
            "суд просит удалить папку Банкротство Эмиль",
            "суд просит удалить дубликаты между папками",
            "суд просит перенести все документы дела А40-12345/2024 в папку Архив",
            "планирую перенести все документы дела А40-12345/2024 в папку Архив",
            "когда перенести все документы дела А40-12345/2024 в папку Архив",
            "the court asks to delete document 214",
            "when should I delete document 214",
            "I plan to delete document 214",
        )
        for text in blocked:
            with self.subTest(text=text):
                self.assertTrue(looks_like_reported_or_planned_destructive_chat(text), text)

    def test_real_commands_are_not_blocked(self) -> None:
        allowed = (
            "удали документ 214",
            "удалите документ 214",
            "удалить документ 214",
            "хочу удалить документ 214",
            "надо удалить документ 214",
            "можно удалить документ 214",
            "прошу удалить документ 214",
            "клиент просит удалить документ 214",
            "удали документ 214 когда будет время",
            "удали все документы в этой папке",
            "удали папку «Банкротство Эмиль»",
            "удали дубликаты между папками",
            "перенеси все документы дела А40-12345/2024 в папку Архив",
            "please delete document 214",
        )
        for text in allowed:
            with self.subTest(text=text):
                self.assertFalse(looks_like_reported_or_planned_destructive_chat(text), text)

    def test_unrelated_chat_is_not_flagged(self) -> None:
        for text in (
            "покажи документ 214",
            "суд просит показать документ 214",
            "когда открыть документ 214",
            "планирую посмотреть документ 214",
            "прежде чем открыть документ 214",
        ):
            with self.subTest(text=text):
                self.assertFalse(looks_like_reported_or_planned_destructive_chat(text), text)


if __name__ == "__main__":
    unittest.main()
