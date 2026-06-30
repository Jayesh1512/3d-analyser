import unittest
from pathlib import Path

from three_d_analyser.exceptions import UnsupportedFormatError
from three_d_analyser.pipeline import analyse_file


class PipelineTests(unittest.TestCase):
    def test_rejects_non_phase_one_formats(self):
        with self.assertRaises(UnsupportedFormatError):
            analyse_file(Path("mesh.fbx"))


if __name__ == "__main__":
    unittest.main()
