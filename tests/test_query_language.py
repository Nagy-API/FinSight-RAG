import unittest

from finsight.query_language import to_search_query


class ArabicQueryTests(unittest.TestCase):
    def test_english_question_is_unchanged(self):
        question = "What were Apple's total net sales in Q1 FY2025?"
        self.assertEqual(to_search_query(question), question)

    def test_company_metric_and_period_are_translated(self):
        self.assertEqual(
            to_search_query("ما هو إجمالي مبيعات شركة أبل في الربع الأول 2025؟"),
            "total net sales Apple Q1 2025",
        )

    def test_longest_phrase_wins(self):
        self.assertEqual(to_search_query("صافي الدخل"), "net income")
        self.assertEqual(to_search_query("الدخل التشغيلي"), "operating income")

    def test_attached_prefixes_and_suffixes_are_ignored(self):
        self.assertEqual(to_search_query("وبالمبيعات لأمازون"), "net sales Amazon")
        self.assertEqual(to_search_query("إيراداتها"), "revenue")

    def test_arabic_digits_and_latin_names_are_kept(self):
        self.assertEqual(to_search_query("إيرادات AWS في ٢٠٢٤"), "revenue AWS 2024")

    def test_question_without_known_terms_is_unchanged(self):
        self.assertEqual(to_search_query("مرحبا يا صديقي 2024"), "مرحبا يا صديقي 2024")


if __name__ == "__main__":
    unittest.main()
