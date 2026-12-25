import unittest

from finsight.figures import read_answer


# One table row per line: "Net income  $ 20,838  $ 14,017  49 %".
def words(*rows):
    page = []
    for number, row in enumerate(rows):
        x = 50
        for word in row.split():
            page.append([x, 100 + number * 20, x + 30, 112 + number * 20, word])
            x += 40
    return page


META = words(
    "Revenue $ 48,385 $ 40,111 21 % $ 164,501",
    "Net income $ 20,838 $ 14,017 49 % $ 62,360",
    "Diluted earnings per share $ 8.02 $ 5.33 50 %",
)
AMAZON = words(
    "Operating cash flow increased 36% to $115.9 billion for the trailing twelve months",
    "Operating income 21,203 13,209",
)


def located(answer, pages, query=""):
    read = read_answer(answer, pages, query)
    return [(figure["raw"], figure["at"]) for figure in read["figures"]]


class FigureTests(unittest.TestCase):
    def test_finds_the_printed_number_and_its_row(self):
        [(raw, at)] = located("Net income was **$20,838\u202fmillion** [S1].", [META])
        self.assertEqual(raw, "$20,838 million")
        self.assertEqual(at["source"], 0)
        self.assertEqual(at["rect"], [170, 120, 200, 132])
        self.assertEqual(at["row"][0], 50)

    def test_billions_match_a_table_in_millions(self):
        [(_, at)] = located("Net income reached $62.36 billion [S1].", [META])
        self.assertEqual(at["rect"][1], 120)

    def test_arabic_units_and_digits(self):
        for answer in ("التدفق النقدي هو 115.9 مليار دولار [S1].", "هو ١١٥٫٩ مليار دولار [S1]."):
            with self.subTest(answer):
                [(_, at)] = located(answer, [AMAZON])
                self.assertEqual(at["rect"][1], 100)

    def test_percentages_do_not_match_plain_numbers(self):
        page = words("Employees 49", "Net income 49 %")
        [(_, at)] = located("It rose 49\u202f% [S1].", [page])
        self.assertEqual(at["rect"][1], 120)

    def test_repeated_number_uses_the_row_the_sentence_talks_about(self):
        page = words("Total assets 500,000", "Net income 500,000")
        [(_, at)] = located("Net income was $500,000 million [S1].", [page])
        self.assertEqual(at["rect"][1], 120)

    def test_repeated_number_uses_the_search_words_for_arabic(self):
        page = words("Total assets 500,000", "Net income 500,000")
        [(_, at)] = located("بلغ 500,000 مليون دولار [S1].", [page], "net income")
        self.assertEqual(at["rect"][1], 120)

    def test_each_number_uses_the_citation_that_follows_it(self):
        figures = located("Meta made $20,838 million [S1] and Amazon $21,203 million [S2].", [META, AMAZON])
        self.assertEqual([at["source"] for _, at in figures], [0, 1])

    def test_number_that_is_not_printed_is_kept_without_a_place(self):
        [(raw, at)] = located("The gap is $6,821 million [S1].", [META])
        self.assertEqual((raw, at), ("$6,821 million", None))

    def test_number_only_on_an_uncited_page_has_no_place(self):
        [(_, at)] = located("Operating income was $21,203 million [S1].", [META, AMAZON])
        self.assertIsNone(at)

    def test_years_quarters_and_counts_are_not_figures(self):
        self.assertEqual(located("In Q4 2024, over 12 months, 3 units [S1].", [META]), [])


class BlockTests(unittest.TestCase):
    def test_blocks_hold_plain_text_and_figure_numbers(self):
        read = read_answer("**Meta** grew:\n\n* Net income was $20,838 million [S1].", [META])
        self.assertEqual(read["blocks"], [["Meta grew:"], ["Net income was ", 0, "."]])
        self.assertEqual(read["cited"], [0])

    def test_table_rows_become_sentences(self):
        read = read_answer("| Item | 2024 |\n|---|---|\n| Net income | $62,360 [S1] |", [META])
        self.assertEqual(read["blocks"], [["Item: 2024"], ["Net income: ", 0]])

    def test_refusal_cites_nothing(self):
        text = "The supplied reports do not contain enough information to answer this question. [S1]"
        self.assertEqual(read_answer(text, [META])["cited"], [])

    def test_citation_outside_the_sources_is_ignored(self):
        self.assertEqual(read_answer("Sales rose [S9].", [META])["cited"], [])


if __name__ == "__main__":
    unittest.main()
