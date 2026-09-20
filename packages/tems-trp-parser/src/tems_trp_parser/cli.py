#!/usr/bin/env python
"""CLI for TEMS TRP Parser.

Usage:
    tems-trp <trp_file> [--extract <output_dir>] [--json]

Examples:
    tems-trp data/tems/20231004T150530Z.trp
    tems-trp data/tems/20231004T150530Z.trp --extract output/
    tems-trp data/tems/20231004T150530Z.trp --json
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from tems_trp_parser.trp_parser import TRPParser


def datetime_serializer(obj: object) -> str:
    """JSON serializer for datetime objects."""
    if isinstance(obj, datetime):
        return obj.isoformat()
    msg = f"Object of type {type(obj).__name__} is not JSON serializable"
    raise TypeError(msg)


def print_metadata_text(parser: TRPParser) -> None:
    """Print metadata in human-readable format."""
    metadata = parser.parse()

    print("=" * 60)
    print("TEMS TRP RF Log File Analysis")
    print("=" * 60)

    # File info
    print(f"\n📁 File: {parser.trp_path.name}")
    print(f"   GUID: {metadata.guid}")

    # Time info
    print("\n⏱️  Recording Time:")
    if metadata.time_info.start_time:
        print(f"   Start: {metadata.time_info.start_time.isoformat()}")
    if metadata.time_info.stop_time:
        print(f"   Stop:  {metadata.time_info.stop_time.isoformat()}")
    if metadata.time_info.timezone:
        print(f"   Timezone: {metadata.time_info.timezone}")
    if metadata.time_info.utc_offset_minutes:
        hours = metadata.time_info.utc_offset_minutes // 60
        print(f"   UTC Offset: +{hours}h")

    # Duration
    if metadata.time_info.start_time and metadata.time_info.stop_time:
        duration = metadata.time_info.stop_time - metadata.time_info.start_time
        print(f"   Duration: {duration.total_seconds():.1f} seconds")

    # Probe info
    print("\n📡 Probe Information:")
    print(f"   Identity: {metadata.probe_identity}")
    print(f"   Company: {metadata.probe_company}")
    print(f"   Family: {metadata.probe_family}")
    print(f"   Version: {metadata.probe_version}")
    if metadata.core_version:
        print(f"   Core Version: {metadata.core_version}")
    print(f"   Subsystem: {metadata.subsystem}")

    # Device info
    device = metadata.device_info
    print("\n📱 Device Information:")
    print(f"   Manufacturer: {device.manufacturer}")
    print(f"   Model: {device.model}")
    print(f"   OS: {device.os_name} {device.os_version}")
    if device.imei:
        print(f"   IMEI: {device.imei}")
    if device.firmware_revision:
        print(f"   Firmware: {device.firmware_revision}")
    if device.label:
        print(f"   Label: {device.label}")
    if device.using_external_decoder:
        print("   External Decoder: Yes")

    # Tags
    if metadata.tags:
        print(f"\n🏷️  Tags: {', '.join(metadata.tags)}")

    # Channels
    print("\n📊 Data Channels:")
    print("-" * 50)
    print(f"{'Channel':<10} {'Category':<15} {'Producer':<20} {'Elements':>8}")
    print("-" * 50)
    for ch in metadata.channels:
        print(
            f"{ch.channel_id:<10} "
            f"{ch.category:<15} "
            f"{ch.producer:<20} "
            f"{ch.element_count:>8}"
        )
    print("-" * 50)

    # Supported apps
    if device.supported_apps:
        print("\n📦 Supported Test Types:")
        for app in sorted(device.supported_apps):
            if not app.startswith("?"):
                print(f"   • {app}")

    # CDF files
    cdf_paths = parser.get_cdf_paths()
    if cdf_paths:
        print("\n💾 CDF Data Files:")
        for path in cdf_paths:
            print(f"   • {path}")

    print("\n" + "=" * 60)
    print("Note: Full binary CDF data parsing requires TEMS Investigation")
    print("=" * 60)


def print_metadata_json(parser: TRPParser) -> None:
    """Print metadata in JSON format."""
    metadata = parser.parse()
    data = asdict(metadata)
    print(json.dumps(data, indent=2, default=datetime_serializer))


def main() -> int:
    """Main CLI entry point."""
    arg_parser = argparse.ArgumentParser(
        description="Parse TEMS TRP RF log files",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  tems-trp data/tems/20231004T150530Z.trp
  tems-trp data/tems/20231004T150530Z.trp --extract output/
  tems-trp data/tems/20231004T150530Z.trp --json
        """,
    )

    arg_parser.add_argument(
        "trp_file",
        type=Path,
        help="Path to the TRP file to parse",
    )

    arg_parser.add_argument(
        "--extract",
        "-e",
        type=Path,
        metavar="DIR",
        help="Extract all files to the specified directory",
    )

    arg_parser.add_argument(
        "--json",
        "-j",
        action="store_true",
        help="Output metadata as JSON instead of text",
    )

    arg_parser.add_argument(
        "--list",
        "-l",
        action="store_true",
        help="List all files in the TRP archive",
    )

    arg_parser.add_argument(
        "--export",
        type=Path,
        help="Export RF measurements to CSV/JSON/NDJSON file",
    )

    arg_parser.add_argument(
        "--aggregate",
        type=Path,
        metavar="OUTPUT",
        help="Aggregate a sparse extracted CSV into per-timestamp RF snapshots. "
        "Input is the extracted CSV (not a TRP file).",
    )

    args = arg_parser.parse_args()

    # Validate file exists
    if not args.trp_file.exists():
        print(f"Error: File not found: {args.trp_file}", file=sys.stderr)
        return 1

    try:
        # Handle aggregate command (input is extracted CSV, not TRP)
        if args.aggregate:
            from tems_trp_parser.aggregate import aggregate_to_rf_csv

            aggregate_to_rf_csv(args.trp_file, args.aggregate)
            return 0

        # Handle export command separately as it doesn't use TRPParser context yet
        if args.export:
            from tems_trp_parser.extract import extract

            output_path = extract(args.trp_file, output=args.export)
            # print(f"Exported to: {output_path}") # extract() already prints this
            return 0

        with TRPParser(args.trp_file) as parser:
            # List contents
            if args.list:
                print("Files in TRP archive:")
                for path in parser.list_contents():
                    print(f"  {path}")
                return 0

            # Extract if requested
            if args.extract:
                output_path = parser.extract_to(args.extract)
                print(f"Extracted to: {output_path}")

            # Print metadata
            if args.json:
                print_metadata_json(parser)
            else:
                print_metadata_text(parser)

    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"Error parsing TRP file: {e}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
