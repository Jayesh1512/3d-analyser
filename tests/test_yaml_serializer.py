import unittest

from three_d_analyser.serializers.yaml_serializer import dump_yaml


class YamlSerializerTests(unittest.TestCase):
    def test_renders_nested_json_compatible_data(self):
        yaml = dump_yaml(
            {
                "metadata": {"source_format": "STEP"},
                "entities": {"faces": [{"id": "face_0001", "type": "face"}]},
                "quality": {"open_boundaries": []},
            }
        )

        self.assertIn("metadata:", yaml)
        self.assertIn("source_format: STEP", yaml)
        self.assertIn("- id: face_0001", yaml)
        self.assertIn("open_boundaries:", yaml)
        self.assertIn("[]", yaml)


if __name__ == "__main__":
    unittest.main()

