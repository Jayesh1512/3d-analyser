import unittest
from pathlib import Path

from three_d_analyser.schema import EntityIdFactory, make_empty_document


class SchemaTests(unittest.TestCase):
    def test_empty_document_has_prd_top_level_sections(self):
        document = make_empty_document(Path("sample.step"), "STEP").to_dict()

        self.assertEqual(
            list(document.keys()),
            [
                "metadata",
                "geometry",
                "topology",
                "entities",
                "relationships",
                "measurements",
                "manufacturing",
                "quality",
            ],
        )

    def test_entity_ids_are_stable_and_prefixed(self):
        ids = EntityIdFactory()

        self.assertEqual(ids.next("face"), "face_0001")
        self.assertEqual(ids.next("face"), "face_0002")
        self.assertEqual(ids.next("edge"), "edge_0001")


if __name__ == "__main__":
    unittest.main()

