import csv
import io
import unittest

from three_d_analyser.serializers.weldment_csv_serializer import (
    WELDMENT_COLUMNS,
    dump_weldment_csv,
)


class WeldmentCsvSerializerTests(unittest.TestCase):
    def test_uses_reference_columns_and_summary_rows(self):
        csv_text = dump_weldment_csv(
            {
                "geometry": {
                    "bounding_box": {
                        "min": {"x": 0.0, "y": 0.0, "z": 0.0},
                        "max": {"x": 10.0, "y": 20.0, "z": 30.0},
                    },
                    "volume": 100.0,
                    "surface_area": 60.0,
                },
                "topology": {
                    "body_count": 1,
                    "face_count": 6,
                    "edge_count": 12,
                    "vertex_count": 8,
                    "open_edges": [],
                    "non_manifold_edges": [],
                    "face_type_counts": {"plane": 6, "cylinder": 0},
                },
                "entities": {
                    "bodies": [
                        {
                            "name": "Body1",
                            "geometry": {},
                            "measurements": {
                                "extents": {"x": 10.0, "y": 20.0, "z": 30.0},
                                "volume": 100.0,
                            },
                        }
                    ]
                },
            }
        )

        rows = list(csv.reader(io.StringIO(csv_text)))
        self.assertEqual(rows[0], WELDMENT_COLUMNS)
        self.assertIn(
            [
                "Summary",
                "Assembly Overview",
                "Overall Dimensions",
                "Assembly",
                "Bounding Box (X)",
                "1",
                "10.00",
                "NULL",
                "NULL",
                "NULL",
                "Width (X-axis)",
            ],
            rows,
        )
        self.assertTrue(any(row[0] == "Summary" and row[2] == "Mass Properties" for row in rows[1:]))
        self.assertTrue(any(row[0] == "Geometry" and row[1] == "Other Bodies" for row in rows[1:]))
        self.assertTrue(any(row[0] == "Topology" and row[2] == "Face Topology" for row in rows[1:]))


if __name__ == "__main__":
    unittest.main()
