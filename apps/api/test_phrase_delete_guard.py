"""Phrase delete must not hard-delete a multi-document substring match."""

from __future__ import annotations

import os
import unittest
from pathlib import Path
from uuid import uuid4

os.environ.setdefault("POSTGRES_HOST", "127.0.0.1")
os.environ.setdefault("POSTGRES_PASSWORD", "change_me")
os.environ.setdefault("STORAGE_ROOT", "/tmp/my_assistant_storage_phrase_delete")

from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import (  # noqa: E402
    STORAGE_ROOT,
    get_or_create_conversation,
    handle_delete_documents_chat,
)
from app.models import Case, Document  # noqa: E402


class PhraseDeleteGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        STORAGE_ROOT.mkdir(parents=True, exist_ok=True)
        Base.metadata.create_all(bind=engine)

    def setUp(self) -> None:
        self.db = SessionLocal()
        suffix = uuid4().hex[:8]
        self.case_a = Case(
            title=f"Phrase A {suffix}",
            court_name="АС",
            case_number=f"A40-91{suffix[:5]}/2025",
            status="analysis",
            stage="analysis",
        )
        self.case_b = Case(
            title=f"Phrase B {suffix}",
            court_name="АС",
            case_number=f"A40-92{suffix[:5]}/2025",
            status="analysis",
            stage="analysis",
        )
        self.db.add_all([self.case_a, self.case_b])
        self.db.commit()
        self.db.refresh(self.case_a)
        self.db.refresh(self.case_b)
        self.conversation = get_or_create_conversation(self.db, f"phrase-delete:{suffix}")
        self.conversation.active_case_id = self.case_a.id
        self.db.add(self.conversation)
        self.db.commit()

    def tearDown(self) -> None:
        self.db.close()

    def _add_doc(self, case: Case, filename: str, text: str) -> Document:
        storage_name = f"{uuid4().hex}-{filename}"
        path = Path(STORAGE_ROOT) / storage_name
        path.write_text(text, encoding="utf-8")
        doc = Document(
            case_id=case.id,
            filename=filename,
            category="other",
            s3_key=f"local://{storage_name}",
            extracted_text=text,
        )
        self.db.add(doc)
        self.db.commit()
        self.db.refresh(doc)
        return doc

    def test_generic_phrase_lists_matches_and_keeps_files(self) -> None:
        doc_a = self._add_doc(self.case_a, "dog1.txt", "Договор поставки Альфа уникальный AAA")
        doc_b = self._add_doc(self.case_b, "dog2.txt", "Договор аренды Бета уникальный BBB")
        path_a = STORAGE_ROOT / doc_a.s3_key.replace("local://", "", 1)
        path_b = STORAGE_ROOT / doc_b.s3_key.replace("local://", "", 1)

        out = handle_delete_documents_chat(self.db, "удали документы «договор»", self.conversation)
        self.assertIsNotNone(out)
        reply, _case = out
        self.assertIn("файлы не трогал", reply)
        self.assertIn(f"[{doc_a.id}]", reply)
        self.assertIn(f"[{doc_b.id}]", reply)

        self.db.expire_all()
        self.assertIsNotNone(self.db.query(Document).filter(Document.id == doc_a.id).first())
        self.assertIsNotNone(self.db.query(Document).filter(Document.id == doc_b.id).first())
        self.assertTrue(path_a.is_file())
        self.assertTrue(path_b.is_file())

    def test_unique_phrase_still_deletes_one_document(self) -> None:
        marker = f"уникальныймаркер{uuid4().hex[:10]}"
        doc = self._add_doc(self.case_a, "unique.txt", f"Текст с {marker} внутри")
        path = STORAGE_ROOT / doc.s3_key.replace("local://", "", 1)

        out = handle_delete_documents_chat(
            self.db, f"удали документы «{marker}»", self.conversation
        )
        self.assertIsNotNone(out)
        reply, _case = out
        self.assertIn("Удалено по совпадению", reply)
        self.db.expire_all()
        self.assertIsNone(self.db.query(Document).filter(Document.id == doc.id).first())
        self.assertFalse(path.exists())

    def test_explicit_ids_still_delete(self) -> None:
        doc = self._add_doc(self.case_a, "by-id.txt", "файл для удаления по номеру")
        path = STORAGE_ROOT / doc.s3_key.replace("local://", "", 1)
        out = handle_delete_documents_chat(
            self.db, f"удали документ {doc.id}", self.conversation
        )
        self.assertIsNotNone(out)
        reply, _case = out
        self.assertIn("Удалено из приложения", reply)
        self.db.expire_all()
        self.assertIsNone(self.db.query(Document).filter(Document.id == doc.id).first())
        self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
