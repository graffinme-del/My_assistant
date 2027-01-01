"""Regression: ingest must not file unrelated documents into the wrong case."""

from __future__ import annotations

import os
import unittest

os.environ.setdefault("POSTGRES_HOST", "127.0.0.1")
os.environ.setdefault("POSTGRES_USER", "my_assistant")
os.environ.setdefault("POSTGRES_PASSWORD", "change_me")
os.environ.setdefault("POSTGRES_DB", "my_assistant")
os.environ.setdefault("APP_ENV", "development")
os.environ.setdefault("STORAGE_ROOT", "/tmp/my_assistant_storage")
os.environ.setdefault("OPENAI_API_KEY", "")
os.environ.setdefault("CHAT_TOOLS_ROUTER", "0")

from app.ai_service import case_number_mentioned_in_text, match_case
from app.db import Base, SessionLocal, engine
from app.models import Case, CaseTag
from app.participant_learning import (
    find_cases_by_participant_hint,
    learn_participant_tags_from_document,
    resolve_case_if_unique_participant_hint,
)


class MatchCaseRoutingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)

    def setUp(self) -> None:
        self.db = SessionLocal()
        for table in reversed(Base.metadata.sorted_tables):
            self.db.execute(table.delete())
        self.db.commit()

    def tearDown(self) -> None:
        self.db.close()

    def _case(self, number: str, title: str, court: str = "неизвестно") -> Case:
        case = Case(
            title=title,
            court_name=court,
            case_number=number,
            status="analysis",
            stage="analysis",
        )
        self.db.add(case)
        self.db.commit()
        self.db.refresh(case)
        return case

    def test_formatted_case_number_still_matches(self) -> None:
        case = self._case("A40-11111/2025", "Дело Иванова")
        matched, conf = match_case(
            self.db,
            filename="note.txt",
            text="Документ по делу А40-11111/2025.",
        )
        self.assertIsNotNone(matched)
        self.assertEqual(matched.id, case.id)
        self.assertGreaterEqual(conf, 0.95)

    def test_stripped_digit_run_is_not_a_case_number(self) -> None:
        self._case("2-123/2025", "Дело 2-123")
        self.assertFalse(
            case_number_mentioned_in_text(
                "2-123/2025",
                "Платежное поручение. Назначение: оплата по счету 21232025 от 01 марта.",
            )
        )
        matched, conf = match_case(
            self.db,
            filename="payment.txt",
            text="Платежное поручение. Назначение: оплата по счету 21232025 от 01 марта.",
        )
        self.assertIsNone(matched)
        self.assertEqual(conf, 0.0)

    def test_surname_tag_does_not_capture_another_person(self) -> None:
        case = self._case("A40-11111/2025", "Дело Иванова")
        learn_participant_tags_from_document(
            self.db,
            case=case,
            filename="zayavlenie.txt",
            extracted_text="Заявитель: Иванов Иван Иванович по делу A40-11111/2025.",
        )
        tags = {(t.kind, t.value) for t in self.db.query(CaseTag).filter(CaseTag.case_id == case.id)}
        self.assertIn(("participant", "Иванов"), tags)

        matched, _conf = match_case(
            self.db,
            filename="pretenziya_ivanov.txt",
            text="Претензия. Покупатель Иванов Петр Сергеевич требует вернуть оплату.",
        )
        self.assertIsNone(matched)

        self.assertIsNone(
            resolve_case_if_unique_participant_hint(self.db, "Иванов Петр Сергеевич")
        )
        self.assertEqual(find_cases_by_participant_hint(self.db, "Иванов Петр Сергеевич"), [])

    def test_full_fio_still_routes_to_the_same_case(self) -> None:
        case = self._case("A40-11111/2025", "Дело Иванова")
        learn_participant_tags_from_document(
            self.db,
            case=case,
            filename="zayavlenie.txt",
            extracted_text="Заявитель: Иванов Иван Иванович по делу A40-11111/2025.",
        )
        matched, conf = match_case(
            self.db,
            filename="hodataistvo.txt",
            text="Ходатайство. Заявитель Иванов Иван Иванович просит отложить заседание.",
        )
        self.assertIsNotNone(matched)
        self.assertEqual(matched.id, case.id)
        self.assertGreaterEqual(conf, 0.6)
        unique = resolve_case_if_unique_participant_hint(self.db, "Иванов Иван Иванович")
        self.assertIsNotNone(unique)
        self.assertEqual(unique.id, case.id)

    def test_generic_keyword_tag_does_not_route(self) -> None:
        case = self._case("A40-22222/2025", "Поставка")
        self.db.add(CaseTag(case_id=case.id, value="договор", kind="keyword"))
        self.db.commit()
        matched, conf = match_case(
            self.db,
            filename="arenda.txt",
            text="Стороны заключили договор аренды помещения. Номер дела не указан.",
        )
        self.assertIsNone(matched)
        self.assertEqual(conf, 0.0)


class IngestRoutingApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        from fastapi.testclient import TestClient
        from app.main import app

        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)
        cls.client = TestClient(app)
        cls.headers = {"X-API-Token": "owner-dev-token"}

    def setUp(self) -> None:
        db = SessionLocal()
        for table in reversed(Base.metadata.sorted_tables):
            db.execute(table.delete())
        db.commit()
        db.close()

    def test_ingest_keeps_unrelated_ivanov_claim_out_of_other_case(self) -> None:
        created = self.client.post(
            "/cases",
            json={
                "title": "Дело Иванова",
                "court_name": "АС города Москвы",
                "case_number": "A40-11111/2025",
            },
            headers=self.headers,
        )
        self.assertEqual(created.status_code, 200, created.text)
        first = self.client.post(
            "/documents/ingest",
            files={
                "file": (
                    "zayavlenie.txt",
                    "Заявитель: Иванов Иван Иванович по делу A40-11111/2025 просит приобщить документы.",
                    "text/plain",
                )
            },
            headers=self.headers,
        )
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(first.json()["matched_case_number"], "A40-11111/2025")

        second = self.client.post(
            "/documents/ingest",
            files={
                "file": (
                    "pretenziya_ivanov.txt",
                    "Претензия. Покупатель Иванов Петр Сергеевич требует вернуть оплату по договору поставки.",
                    "text/plain",
                )
            },
            headers=self.headers,
        )
        self.assertEqual(second.status_code, 200, second.text)
        self.assertEqual(second.json()["matched_case_number"], "UNSORTED")

    def test_ingest_does_not_file_payment_digits_as_case_number(self) -> None:
        created = self.client.post(
            "/cases",
            json={
                "title": "Дело 2-123",
                "court_name": "районный суд",
                "case_number": "2-123/2025",
            },
            headers=self.headers,
        )
        self.assertEqual(created.status_code, 200, created.text)
        ingested = self.client.post(
            "/documents/ingest",
            files={
                "file": (
                    "payment.txt",
                    "Платежное поручение. Назначение: оплата по счету 21232025 от 01 марта.",
                    "text/plain",
                )
            },
            headers=self.headers,
        )
        self.assertEqual(ingested.status_code, 200, ingested.text)
        self.assertEqual(ingested.json()["matched_case_number"], "UNSORTED")


if __name__ == "__main__":
    unittest.main()
