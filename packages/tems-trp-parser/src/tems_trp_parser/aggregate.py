"""Aggregate sparse CDF messages into per-timestamp RF snapshots.

The CDF binary extraction produces sparse rows where each message contains
only a few fields. This module groups messages by timestamp and merges them
into complete snapshots, then maps CDF field names to standard RF column names.

Usage:
    aggregate("data/tems/output/20231004T150530Z.csv", "output/rf_data.csv")
"""

from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path
from typing import Literal

# =============================================================================
# CDF field → standard RF column mapping
# =============================================================================

# Priority order: first match wins per output column
FIELD_MAP: dict[str, list[str]] = {
    "RSSI": ["LTE.ServingCell.Rssi", "LTE.ServingCell.Rx.Rssi", "Pocket.Radio.Common.Rssi", "Radio.Lte.ServingCell[8].Rssi", "Radio.Lte.ServingCell[8].RxAntenna[4].Rssi"],
    "RSRP": ["LTE.ServingCell.Rsrp", "LTE.ServingCell.Rx.Rsrp", "Radio.Lte.ServingCell[8].Rsrp", "Radio.Lte.ServingCell[8].RxAntenna[4].Rsrp", "Radio.Common.Mrdc.Cell[64].Rsrp"],
    "RSRQ": ["LTE.ServingCell.Rsrq", "LTE.ServingCell.Rx.Rsrq", "Radio.Lte.ServingCell[8].Rsrq", "Radio.Lte.ServingCell[8].RxAntenna[4].Rsrq", "Radio.Common.Mrdc.Cell[64].Rsrq"],
    "SNR": ["LTE.ServingCell.RsSinr", "LTE.ServingCell.Rx.Cinr", "Radio.Lte.ServingCell[8].RsSinr", "Radio.Lte.ServingCell[8].RxAntenna[4].Cinr", "Radio.Common.Mrdc.Cell[64].Sinr"],
    "PCI": ["LTE.ServingCell.Pci", "Radio.Lte.ServingCell[8].Pci", "Radio.Common.Mrdc.Cell[64].Pci"],
    "EARFCN": ["LTE.ServingCell.DL.Earfcn", "LTE.CellStats.Earfcn", "Radio.Lte.ServingCell[8].Downlink.Earfcn", "Radio.Lte.CellStatistics[20].Earfcn", "Radio.Common.Mrdc.Cell[64].Channel"],
    "BAND": ["LTE.ServingCell.Band", "Radio.Lte.ServingCell[8].Band", "Radio.Common.Mrdc.Cell[64].Band"],
    "CQI": ["Radio.Lte.ServingCell[8].CqiRank1Codeword0", "Radio.Lte.ServingCell[8].CqiCodeword0Average", "Radio.Lte.ServingCell[8].Stream[2].Cqi"],
    "UL": ["Pocket.Radio.Common.Uplink.Throughput", "Radio.Common.Uplink.LowLevelThroughput"],
    "DL": ["Pocket.Radio.Common.Downlink.Throughput", "Radio.Common.Downlink.LowLevelThroughput"],
    "PATHLOSS": ["LTE.ServingCell.Downlink.Pathloss", "Radio.Lte.ServingCell[8].Downlink.Pathloss"],
    "REF_SIGNAL_POWER": ["LTE.ServingCellTotal.ReferenceSignalPower", "Radio.Lte.ServingCellTotal.ReferenceSignalPower"],
    "RANK": ["LTE.ServingCell.RankIndication", "Radio.Lte.ServingCell[8].RankIndication"],
    "LAT": ["Location.Latitude"],
    "LON": ["Location.Longitude"],
    "ALT": ["Location.Altitude"],
}

# Output columns in order
OUTPUT_COLUMNS = ["timestamp", "RSSI", "RSRP", "RSRQ", "SNR", "CQI", "PCI", "EARFCN", "BAND", "UL", "DL", "PATHLOSS", "REF_SIGNAL_POWER", "RANK", "LAT", "LON", "ALT"]

Technology = Literal["lte", "nr", "auto"]


def _resolve_field(
    snapshot: dict[str, str],
    candidates: list[str],
) -> str:
    """Return the first non-empty value from candidate CDF fields."""
    for field in candidates:
        val = snapshot.get(field, "").strip()
        if val:
            return val
    return ""


def aggregate_csv(
    input_path: str | Path,
    output_path: str | Path | None = None,
    *,
    timestamp_col: str = "timestamp_raw",
    min_fields: int = 2,
) -> list[dict[str, str]]:
    """Aggregate sparse CDF CSV into per-timestamp RF snapshots.

    Args:
        input_path: Path to the sparse extracted CSV (from tems-trp-parser).
        output_path: Optional output CSV path. If None, returns rows without writing.
        timestamp_col: Column name for the timestamp field.
        min_fields: Minimum number of mapped RF fields required to keep a snapshot.

    Returns:
        List of aggregated row dicts with standard RF column names.

    """
    input_path = Path(input_path)

    # Phase 1: Group sparse rows by timestamp
    snapshots: dict[str, dict[str, str]] = defaultdict(dict)
    with input_path.open(newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            ts = row.get(timestamp_col, "").strip()
            if not ts:
                continue
            for k, v in row.items():
                v = v.strip()
                if v:
                    snapshots[ts][k] = v

    # Phase 2: Map CDF fields to standard RF columns
    result: list[dict[str, str]] = []
    for ts in sorted(snapshots.keys()):
        snapshot = snapshots[ts]
        mapped: dict[str, str] = {"timestamp": ts}

        filled = 0
        for out_col, candidates in FIELD_MAP.items():
            val = _resolve_field(snapshot, candidates)
            mapped[out_col] = val
            if val:
                filled += 1

        if filled >= min_fields:
            result.append(mapped)

    # Phase 3: Write output if requested
    if output_path is not None:
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=OUTPUT_COLUMNS)
            writer.writeheader()
            writer.writerows(result)

    return result


def aggregate_to_rf_csv(
    input_path: str | Path,
    output_path: str | Path,
    *,
    timestamp_col: str = "timestamp_raw",
    extra_fields: dict[str, list[str]] | None = None,
) -> Path:
    """Aggregate and write RF CSV with optional extra field mappings.

    Args:
        input_path: Path to the sparse extracted CSV.
        output_path: Output CSV path.
        timestamp_col: Column name for the timestamp field.
        extra_fields: Additional field mappings {output_col: [cdf_candidates]}.

    Returns:
        Path to the written CSV.

    """
    field_map = dict(FIELD_MAP)
    columns = list(OUTPUT_COLUMNS)

    if extra_fields:
        field_map.update(extra_fields)
        for col in extra_fields:
            if col not in columns:
                columns.append(col)

    input_path = Path(input_path)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Group by timestamp
    snapshots: dict[str, dict[str, str]] = defaultdict(dict)
    with input_path.open(newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            ts = row.get(timestamp_col, "").strip()
            if not ts:
                continue
            for k, v in row.items():
                v = v.strip()
                if v:
                    snapshots[ts][k] = v

    # Map and write
    rows: list[dict[str, str]] = []
    for ts in sorted(snapshots.keys()):
        snapshot = snapshots[ts]
        mapped: dict[str, str] = {"timestamp": ts}
        for out_col, candidates in field_map.items():
            mapped[out_col] = _resolve_field(snapshot, candidates)
        rows.append(mapped)

    with output_path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Aggregated {len(snapshots)} timestamps -> {len(rows)} RF snapshots -> {output_path}")
    return output_path
