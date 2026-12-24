import unittest

from finsight.formatting import escape_dollars


class EscapeDollarsTests(unittest.TestCase):
    def test_dollar_amounts_are_not_read_as_math(self):
        self.assertEqual(escape_dollars("$36.3B versus $33.9B"), r"\$36.3B versus \$33.9B")

    def test_escaping_twice_changes_nothing_more(self):
        self.assertEqual(escape_dollars(r"\$36.3B"), r"\$36.3B")

    def test_code_is_left_alone(self):
        self.assertEqual(escape_dollars("`$5 - $3` = $2"), r"`$5 - $3` = \$2")


if __name__ == "__main__":
    unittest.main()
