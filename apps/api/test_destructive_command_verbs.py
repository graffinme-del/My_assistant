import unittest

from app.destructive_command_verbs import (
    has_document_delete_command_verb,
    has_duplicate_cleanup_execute_verb,
)


class DestructiveCommandVerbTests(unittest.TestCase):
    def test_command_forms_match(self) -> None:
        for text in (
            "удали документ 214",
            "удалите документ 214",
            "удалить документ 214",
            "надо удалить документ 214",
            "убери документ 214",
            "уберите файл 214",
            "убрать документ 214",
            "стереть документ 214",
            "please delete document 214",
            "remove file 214",
        ):
            with self.subTest(text=text):
                self.assertTrue(has_document_delete_command_verb(text), text)

    def test_future_hortative_and_past_forms_do_not_match(self) -> None:
        for text in (
            "удалим документ 214",
            "давай удалим документ 214",
            "потом удалим документ 214",
            "завтра удалим все документы в этой папке",
            "удалишь документ 214",
            "удалит документ 214",
            "удалят документ 214",
            "суд удалил документ 214",
            "почему удалили документ 214",
            "yesterday we deleted document 214",
        ):
            with self.subTest(text=text):
                self.assertFalse(has_document_delete_command_verb(text), text)

    def test_cleanup_preview_questions_are_not_execute_verbs(self) -> None:
        self.assertFalse(has_duplicate_cleanup_execute_verb("что удалишь с дубликатами между папками?"))
        self.assertFalse(has_duplicate_cleanup_execute_verb("что удалится при очистке дубликатов"))
        self.assertTrue(has_duplicate_cleanup_execute_verb("удали дубликаты между папками"))
        self.assertTrue(has_duplicate_cleanup_execute_verb("удалите дубликаты между папками"))


class DeleteHeuristicMatcherTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        from app.duplicate_cleanup import looks_like_cross_folder_duplicate_cleanup_request
        from app.main import looks_like_delete_documents_command

        cls.looks_like_delete = staticmethod(looks_like_delete_documents_command)
        cls.looks_like_cleanup = staticmethod(looks_like_cross_folder_duplicate_cleanup_request)

    def test_real_delete_commands_still_match(self) -> None:
        for text in (
            "удали документ 214",
            "удалите документ 214",
            "надо удалить документ 214",
            "удали все документы в этой папке",
            "please delete document 214",
        ):
            with self.subTest(text=text):
                self.assertTrue(self.looks_like_delete(text), text)

    def test_future_and_past_delete_chat_does_not_match(self) -> None:
        for text in (
            "удалим документ 214",
            "потом удалим документ 214",
            "давай удалим все документы в этой папке",
            "суд удалил документ 214",
            "yesterday we deleted document 214",
        ):
            with self.subTest(text=text):
                self.assertFalse(self.looks_like_delete(text), text)

    def test_cleanup_preview_is_not_treated_as_execute(self) -> None:
        self.assertTrue(self.looks_like_cleanup("что удалишь с дубликатами между папками?"))
        self.assertTrue(self.looks_like_cleanup("удали дубликаты между папками"))
        self.assertFalse(self.looks_like_cleanup("потом удалим дубликаты между папками"))


if __name__ == "__main__":
    unittest.main()
