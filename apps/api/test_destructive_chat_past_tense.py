import unittest

from app.destructive_chat_command_verbs import (
    has_delete_command_verb,
    looks_like_noncommand_delete_narrative,
)


class DestructiveChatPastTenseTests(unittest.TestCase):
    def test_real_delete_commands_still_match(self) -> None:
        for text in (
            "удали документ 214",
            "удалите документ 214",
            "удалить документ 214",
            "давай удалим документ 214",
            "убери файл 12",
            "уберите файлы 12 и 13",
            "убрать документ 214",
            "стереть файл 9",
            "please delete document 214",
            "remove file 12",
            "удали все документы в этой папке",
            "удали дубликаты между папками",
        ):
            with self.subTest(text=text):
                self.assertTrue(has_delete_command_verb(text), text)
                self.assertFalse(looks_like_noncommand_delete_narrative(text), text)

    def test_past_tense_and_questions_are_not_commands(self) -> None:
        blocked = (
            "я удалил документ 214",
            "удалили документ 214",
            "суд удалил документ 214 из материалов",
            "вчера в КАД удалили документ 214",
            "удалишь документ 214?",
            "I deleted document 214",
            "удалили все документы в этой папке",
            "я удалил все документы в этой папке",
            "удалили дубликаты между папками",
            "я удалил дубликаты",
        )
        for text in blocked:
            with self.subTest(text=text):
                self.assertFalse(has_delete_command_verb(text), text)
                self.assertTrue(looks_like_noncommand_delete_narrative(text), text)

    def test_unrelated_chat_is_not_flagged(self) -> None:
        for text in (
            "покажи документ 214",
            "документ 214 удален",
            "найди файл договора",
        ):
            with self.subTest(text=text):
                self.assertFalse(has_delete_command_verb(text), text)


if __name__ == "__main__":
    unittest.main()
