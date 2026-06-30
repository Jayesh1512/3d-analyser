"""Command-line interface for the analyser."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Optional, Sequence

from three_d_analyser.exceptions import ThreeDAnalyserError
from three_d_analyser.pipeline import analyse_file
from three_d_analyser.schema import make_empty_document
from three_d_analyser.serializers.weldment_csv_serializer import dump_weldment_csv, write_weldment_csv
from three_d_analyser.serializers.yaml_serializer import dump_yaml, write_yaml


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="3d-analyser",
        description="Analyse a CAD or mesh model and emit deterministic YAML.",
    )
    parser.add_argument(
        "input",
        nargs="?",
        help="Input .step, .stp, .iges, .igs, .obj, .stl, .ply, .gltf, or .glb file",
    )
    parser.add_argument("-o", "--output", help="Output path. .csv selects weldment CSV; otherwise YAML.")
    parser.add_argument(
        "--format",
        choices=("yaml", "csv"),
        help="Output format. Defaults to the output file extension, then yaml.",
    )
    parser.add_argument(
        "--material",
        default="Steel",
        help="Material label used in CSV mass-property rows.",
    )
    parser.add_argument(
        "--density-g-per-mm3",
        type=float,
        default=0.00785,
        help="Density used for CSV mass estimates. Defaults to steel at 0.00785 g/mm3.",
    )
    parser.add_argument(
        "--print-empty-schema",
        action="store_true",
        help="Print an empty YAML document without loading model geometry.",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.print_empty_schema:
        document = make_empty_document(Path(args.input or "model.step"), "STEP")
        output_format = _resolve_output_format(args.format, args.output)
        output = _dump_document(document.to_dict(), output_format, args.material, args.density_g_per_mm3)
        if args.output:
            _write_document(
                document.to_dict(),
                Path(args.output),
                output_format,
                args.material,
                args.density_g_per_mm3,
            )
        else:
            sys.stdout.write(output)
        return 0

    if not args.input:
        parser.error("input is required unless --print-empty-schema is used")

    try:
        document = analyse_file(args.input)
    except ThreeDAnalyserError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    output_format = _resolve_output_format(args.format, args.output)
    if args.output:
        _write_document(
            document.to_dict(),
            Path(args.output),
            output_format,
            args.material,
            args.density_g_per_mm3,
        )
    else:
        sys.stdout.write(
            _dump_document(document.to_dict(), output_format, args.material, args.density_g_per_mm3)
        )
    return 0


def _resolve_output_format(format_arg: Optional[str], output: Optional[str]) -> str:
    if format_arg:
        return format_arg
    if output and Path(output).suffix.lower() == ".csv":
        return "csv"
    return "yaml"


def _dump_document(
    document: dict,
    output_format: str,
    material: str,
    density_g_per_mm3: float,
) -> str:
    if output_format == "csv":
        return dump_weldment_csv(document, material, density_g_per_mm3)
    return dump_yaml(document)


def _write_document(
    document: dict,
    output_path: Path,
    output_format: str,
    material: str,
    density_g_per_mm3: float,
) -> None:
    if output_format == "csv":
        write_weldment_csv(document, output_path, material, density_g_per_mm3)
    else:
        write_yaml(document, output_path)


if __name__ == "__main__":
    raise SystemExit(main())
