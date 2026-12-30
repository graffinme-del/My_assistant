import tempfile
import unittest
from pathlib import Path

from app.ingest_duplicate import documents_match_as_duplicate, sha256_file


class IngestDuplicateMatchTests(unittest.TestCase):
    def test_same_name_empty_text_distinct_bytes_are_not_duplicates(self) -> None:
        self.assertFalse(
            documents_match_as_duplicate(
                existing_filename="ходатайство.doc",
                existing_text="",
                existing_sha256="aaa",
                incoming_filename="ходатайство.doc",
                incoming_text="",
                incoming_sha256="bbb",
            )
        )

    def test_same_name_empty_text_identical_bytes_are_duplicates(self) -> None:
        self.assertTrue(
            documents_match_as_duplicate(
                existing_filename="Запись.mp3",
                existing_text="",
                existing_sha256="samehash",
                incoming_filename="запись.mp3",
                incoming_text="",
                incoming_sha256="samehash",
            )
        )

    def test_same_name_and_full_text_are_duplicates(self) -> None:
        text = "Арбитражный суд города Москвы. Определение. " + ("x" * 4100)
        self.assertTrue(
            documents_match_as_duplicate(
                existing_filename="note.txt",
                existing_text=text,
                existing_sha256=None,
                incoming_filename="note.txt",
                incoming_text=text,
                incoming_sha256=None,
            )
        )

    def test_same_name_shared_prefix_but_different_tail_are_not_duplicates(self) -> None:
        prefix = "A" * 4000
        self.assertFalse(
            documents_match_as_duplicate(
                existing_filename="note.txt",
                existing_text=prefix + " UNIQUE-TAIL-ONE",
                existing_sha256=None,
                incoming_filename="note.txt",
                incoming_text=prefix + " UNIQUE-TAIL-TWO-DIFFERENT",
                incoming_sha256=None,
            )
        )

    def test_empty_text_without_hashes_is_not_treated_as_duplicate(self) -> None:
        self.assertFalse(
            documents_match_as_duplicate(
                existing_filename="scan.doc",
                existing_text="",
                existing_sha256=None,
                incoming_filename="scan.doc",
                incoming_text="",
                incoming_sha256=None,
            )
        )

    def test_sha256_file_differs_for_distinct_payloads(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            first = Path(td) / "a.doc"
            second = Path(td) / "b.doc"
            first.write_bytes(b"OLE-DOC-CONTENT-FIRST-UNIQUE-AAA")
            second.write_bytes(b"OLE-DOC-CONTENT-SECOND-UNIQUE-BBB-DIFFERENT")
            self.assertNotEqual(sha256_file(first), sha256_file(second))
            self.assertEqual(sha256_file(first), sha256_file(first))


if __name__ == "__main__":
    unittest.main()
