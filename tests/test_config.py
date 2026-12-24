import os
import unittest
from pathlib import Path
from unittest.mock import patch

from finsight.config import Settings


class HostedSettingsTests(unittest.TestCase):
    def test_index_folder_and_read_only_mode_come_from_the_environment(self):
        with patch.dict(os.environ, {"CHROMA_DIR": "/tmp/index", "FINSIGHT_READ_ONLY": "1"}):
            settings = Settings.from_env()
        self.assertEqual(settings.chroma_dir, Path("/tmp/index"))
        self.assertTrue(settings.read_only)

    def test_local_defaults_are_unchanged(self):
        with patch.dict(os.environ):
            os.environ.pop("CHROMA_DIR", None)
            os.environ.pop("FINSIGHT_READ_ONLY", None)
            settings = Settings.from_env()
        self.assertEqual(settings.chroma_dir, Settings().chroma_dir)
        self.assertFalse(settings.read_only)


if __name__ == "__main__":
    unittest.main()
