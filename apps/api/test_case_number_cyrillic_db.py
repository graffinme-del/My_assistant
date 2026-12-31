import os
import unittest

from sqlalchemy.orm import Session

# Importing app.main pulls create_all; keep this as a DB-backed lookup check.
from app.db import SessionLocal
from app.main import find_case_by_arbitr_number
from app.models import Case


@unittest.skipUnless(os.getenv("POSTGRES_HOST"), "POSTGRES_HOST is required")
class FindCaseByCyrillicStoredNumberTests(unittest.TestCase):
    def setUp(self) -> None:
        self.db: Session = SessionLocal()
        self.db.query(Case).filter(Case.case_number.in_(["А40-77777/2026", "A40-77777/2026"])).delete(
            synchronize_session=False
        )
        self.db.commit()
        case = Case(
            title="Кириллическая папка",
            court_name="тест",
            case_number="А40-77777/2026",
            status="new",
            stage="analysis",
        )
        self.db.add(case)
        self.db.commit()
        self.db.refresh(case)
        self.case_id = case.id

    def tearDown(self) -> None:
        self.db.query(Case).filter(Case.id == self.case_id).delete(synchronize_session=False)
        self.db.commit()
        self.db.close()

    def test_latin_query_finds_cyrillic_stored_folder(self) -> None:
        found = find_case_by_arbitr_number(self.db, "A40-77777/2026")
        self.assertIsNotNone(found)
        assert found is not None
        self.assertEqual(found.id, self.case_id)

    def test_short_year_latin_query_finds_cyrillic_stored_folder(self) -> None:
        found = find_case_by_arbitr_number(self.db, "A40-77777/26")
        self.assertIsNotNone(found)
        assert found is not None
        self.assertEqual(found.id, self.case_id)


if __name__ == "__main__":
    unittest.main()
