import unittest

from finsight.generation import tidy_citations


class ArabicCitationTests(unittest.TestCase):
    def test_arabic_letter_and_digits_become_a_normal_citation(self) -> None:
        self.assertEqual(tidy_citations("عدد الموظفين 74,067 [س1]."), "عدد الموظفين 74,067 [S1].")
        self.assertEqual(tidy_citations("كان 32% [س١، س٢]"), "كان 32% [S1] [S2]")

    def test_other_arabic_brackets_stay(self) -> None:
        self.assertEqual(tidy_citations("القيمة [بالمليون]"), "القيمة [بالمليون]")


if __name__ == "__main__":
    unittest.main()
