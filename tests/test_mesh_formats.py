import json
import struct
import tempfile
import unittest
import csv
from pathlib import Path

from three_d_analyser.cli import main
from three_d_analyser.pipeline import analyse_file


class MeshFormatTests(unittest.TestCase):
    def test_obj_mesh_is_extracted(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "square.obj"
            path.write_text(
                "\n".join(
                    [
                        "v 0 0 0",
                        "v 1 0 0",
                        "v 1 1 0",
                        "v 0 1 0",
                        "f 1 2 3 4",
                    ]
                ),
                encoding="utf-8",
            )

            document = analyse_file(path).to_dict()

        self.assertEqual(document["metadata"]["source_format"], "OBJ")
        self.assertEqual(document["topology"]["face_count"], 1)
        self.assertEqual(document["topology"]["edge_count"], 4)
        self.assertEqual(document["topology"]["vertex_count"], 4)
        self.assertEqual(len(document["topology"]["open_edges"]), 4)
        self.assertAlmostEqual(document["geometry"]["surface_area"], 1.0)

    def test_ascii_stl_mesh_is_extracted(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "triangle.stl"
            path.write_text(
                "\n".join(
                    [
                        "solid triangle",
                        "facet normal 0 0 1",
                        "outer loop",
                        "vertex 0 0 0",
                        "vertex 1 0 0",
                        "vertex 0 1 0",
                        "endloop",
                        "endfacet",
                        "endsolid triangle",
                    ]
                ),
                encoding="utf-8",
            )

            document = analyse_file(path).to_dict()

        self.assertEqual(document["metadata"]["source_format"], "STL")
        self.assertEqual(document["topology"]["face_count"], 1)
        self.assertEqual(document["topology"]["edge_count"], 3)
        self.assertAlmostEqual(document["geometry"]["surface_area"], 0.5)

    def test_ascii_ply_mesh_is_extracted(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "triangle.ply"
            path.write_text(
                "\n".join(
                    [
                        "ply",
                        "format ascii 1.0",
                        "element vertex 3",
                        "property float x",
                        "property float y",
                        "property float z",
                        "element face 1",
                        "property list uchar int vertex_indices",
                        "end_header",
                        "0 0 0",
                        "1 0 0",
                        "0 1 0",
                        "3 0 1 2",
                    ]
                ),
                encoding="utf-8",
            )

            document = analyse_file(path).to_dict()

        self.assertEqual(document["metadata"]["source_format"], "PLY")
        self.assertEqual(document["topology"]["vertex_count"], 3)
        self.assertAlmostEqual(document["geometry"]["surface_area"], 0.5)

    def test_gltf_mesh_with_external_buffer_is_extracted(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            directory = Path(temp_dir)
            bin_path = directory / "triangle.bin"
            positions = struct.pack(
                "<fffffffff",
                0.0,
                0.0,
                0.0,
                1.0,
                0.0,
                0.0,
                0.0,
                1.0,
                0.0,
            )
            bin_path.write_bytes(positions)
            gltf_path = directory / "triangle.gltf"
            gltf_path.write_text(
                json.dumps(
                    {
                        "asset": {"version": "2.0"},
                        "buffers": [{"uri": "triangle.bin", "byteLength": len(positions)}],
                        "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(positions)}],
                        "accessors": [
                            {
                                "bufferView": 0,
                                "componentType": 5126,
                                "count": 3,
                                "type": "VEC3",
                            }
                        ],
                        "meshes": [
                            {
                                "primitives": [
                                    {"attributes": {"POSITION": 0}, "mode": 4}
                                ]
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )

            document = analyse_file(gltf_path).to_dict()

        self.assertEqual(document["metadata"]["source_format"], "GLTF")
        self.assertEqual(document["topology"]["face_count"], 1)
        self.assertAlmostEqual(document["geometry"]["surface_area"], 0.5)

    def test_cli_writes_csv_when_output_extension_is_csv(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            directory = Path(temp_dir)
            obj_path = directory / "square.obj"
            csv_path = directory / "square.csv"
            obj_path.write_text(
                "\n".join(
                    [
                        "v 0 0 0",
                        "v 1 0 0",
                        "v 1 1 0",
                        "v 0 1 0",
                        "f 1 2 3 4",
                    ]
                ),
                encoding="utf-8",
            )

            exit_code = main([str(obj_path), "--output", str(csv_path)])

            self.assertEqual(exit_code, 0)
            with csv_path.open(newline="") as csv_file:
                rows = list(csv.reader(csv_file))

        self.assertEqual(rows[0][0], "Section")
        self.assertEqual(rows[0][1], "Group")
        self.assertEqual(rows[0][2], "Category")
        self.assertTrue(any(row[0] == "Summary" and row[2] == "Overall Dimensions" for row in rows[1:]))


if __name__ == "__main__":
    unittest.main()
