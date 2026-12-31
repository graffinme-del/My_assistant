import unittest

from app.case_number import (
    arbitr_case_number_lookup_keys,
    canonicalize_stored_case_number,
    normalize_arbitr_case_number,
)


class CaseNumberCyrillicLookupTests(unittest.TestCase):
    def test_normalize_cyrillic_leading_a(self) -> None:
        self.assertEqual(normalize_arbitr_case_number("А40-12345/2025"), "A40-12345/2025")
        self.assertEqual(normalize_arbitr_case_number("а40-12345/2025"), "A40-12345/2025")

    def test_lookup_keys_include_cyrillic_and_year_variants(self) -> None:
        keys = arbitr_case_number_lookup_keys("A40-12345/2025")
        self.assertIn("A40-12345/2025", keys)
        self.assertIn("A40-12345/25", keys)
        self.assertIn("А40-12345/2025", keys)
        self.assertIn("А40-12345/25", keys)
        self.assertIn("а40-12345/2025", keys)

    def test_lookup_keys_from_cyrillic_input_still_find_latin_and_cyrillic(self) -> None:
        keys = arbitr_case_number_lookup_keys("А40-12345/25")
        self.assertIn("A40-12345/25", keys)
        self.assertIn("A40-12345/2025", keys)
        self.assertIn("А40-12345/2025", keys)

    def test_canonicalize_stores_latin_arbitr_numbers(self) -> None:
        self.assertEqual(canonicalize_stored_case_number("А40-12345/2025"), "A40-12345/2025")
        self.assertEqual(canonicalize_stored_case_number("TAG-ABCD1234"), "TAG-ABCD1234")
        self.assertEqual(canonicalize_stored_case_number("UNSORTED"), "UNSORTED")
        self.assertEqual(canonicalize_stored_case_number("2-123/2026"), "2-123/2026")


if __name__ == "__main__":
    unittest.main()
