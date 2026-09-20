#!/usr/bin/env python
"""CLI for RF Calibrator.

Usage:
    rf-calibrate <data_file> --path <path_kml> [--output <output>] [--merge] [--coord-type latlon|pixel]

Examples:
    rf-calibrate rf_data.csv --path walkway.kml --output calibrated.csv
    rf-calibrate rf_data.csv --path walkway.kml --merge --output merged.csv
    rf-calibrate data.kml --path walkway.kml --coord-type pixel --output calibrated.csv
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from rf_calibrator.calibrate import calibrate, calibrate_and_merge


def main() -> int:
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Calibrate RF measurement locations along a reference path",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  rf-calibrate rf_data.csv --path walkway.kml --output calibrated.csv
  rf-calibrate rf_data.csv --path walkway.kml --merge --output merged.csv
  rf-calibrate data.kml --path walkway.kml --coord-type pixel
        """,
    )

    parser.add_argument(
        "data_file",
        type=Path,
        help="Path to the RF data file (CSV or KML)",
    )

    parser.add_argument(
        "--path",
        "-p",
        type=Path,
        required=True,
        metavar="PATH_KML",
        help="Path to the reference path KML file (ordered joints)",
    )

    parser.add_argument(
        "--output",
        "-o",
        type=Path,
        metavar="OUTPUT",
        help="Output file path (.csv or .kml). "
        "Defaults to <data_file>-calibrated.<ext>",
    )

    parser.add_argument(
        "--coord-type",
        choices=["latlon", "pixel"],
        default="latlon",
        help="Coordinate type (default: latlon)",
    )

    parser.add_argument(
        "--merge",
        action="store_true",
        help="Merge calibrated coordinates back into the RF CSV, "
        "preserving all original columns",
    )

    parser.add_argument(
        "--lat-col",
        default="LAT",
        help="Column name for latitude/Y in the CSV (default: LAT)",
    )

    parser.add_argument(
        "--lon-col",
        default="LON",
        help="Column name for longitude/X in the CSV (default: LON)",
    )

    args = parser.parse_args()

    if not args.data_file.exists():
        print(f"Error: File not found: {args.data_file}", file=sys.stderr)
        return 1

    if not args.path.exists():
        print(f"Error: Path KML not found: {args.path}", file=sys.stderr)
        return 1

    try:
        output = args.output

        if args.merge:
            if output is None:
                output = args.data_file.with_name(
                    f"{args.data_file.stem}-calibrated{args.data_file.suffix}"
                )
            calibrate_and_merge(
                rf_csv_path=args.data_file,
                path_kml_path=args.path,
                output=output,
                coord_type=args.coord_type,
                lat_col=args.lat_col,
                lon_col=args.lon_col,
            )
        else:
            if output is None:
                output = args.data_file.with_name(
                    f"{args.data_file.stem}-calibrated.csv"
                )
            calibrate(
                data_path=args.data_file,
                path_path=args.path,
                output=output,
                coord_type=args.coord_type,
                data_x_col=args.lon_col,
                data_y_col=args.lat_col,
            )

    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
