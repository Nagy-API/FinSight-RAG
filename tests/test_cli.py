import unittest
from unittest.mock import patch

from finsight import cli


class EvaluateCommandTests(unittest.TestCase):
    def test_ragas_uses_the_requested_mode(self):
        argv = ["finsight", "evaluate", "--mode", "sparse", "--ragas"]
        with (
            patch("sys.argv", argv),
            patch.object(cli, "FinSightRAG"),
            patch.object(cli, "evaluate_with_ragas", return_value={}) as evaluate,
            patch("builtins.print"),
        ):
            cli.main()
        self.assertEqual(evaluate.call_args.kwargs, {"mode": "sparse"})


if __name__ == "__main__":
    unittest.main()
