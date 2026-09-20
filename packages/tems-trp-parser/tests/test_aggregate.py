"""Tests for the aggregate module."""

from __future__ import annotations

from pathlib import Path

import pytest

from tems_trp_parser.aggregate import (
    FIELD_MAP,
    OUTPUT_COLUMNS,
    _resolve_field,
    aggregate_csv,
    aggregate_to_rf_csv,
)


class TestResolveField:
    def test_first_candidate_wins(self):
        snapshot = {"A": "10", "B": "20"}
        assert _resolve_field(snapshot, ["A", "B"]) == "10"

    def test_fallback_to_second(self):
        snapshot = {"B": "20"}
        assert _resolve_field(snapshot, ["A", "B"]) == "20"

    def test_empty_when_no_match(self):
        snapshot = {"C": "30"}
        assert _resolve_field(snapshot, ["A", "B"]) == ""

    def test_skips_empty_values(self):
        snapshot = {"A": "", "B": "  ", "C": "30"}
        assert _resolve_field(snapshot, ["A", "B", "C"]) == "30"


class TestAggregateCsv:
    def _make_sparse_csv(self, tmp_path: Path, rows: list[dict[str, str]]) -> Path:
        """Create a sparse CSV mimicking CDF extraction."""
        all_keys = set()
        for row in rows:
            all_keys.update(row.keys())
        all_keys = sorted(all_keys)

        csv_file = tmp_path / "sparse.csv"
        lines = [",".join(all_keys)]
        for row in rows:
            lines.append(",".join(row.get(k, "") for k in all_keys))
        csv_file.write_text("\n".join(lines) + "\n")
        return csv_file

    def test_groups_by_timestamp(self, tmp_path: Path):
        rows = [
            {"timestamp_raw": "100", "Radio.Lte.ServingCell[8].Rsrp": "-95.0"},
            {"timestamp_raw": "100", "Radio.Lte.ServingCell[8].RsSinr": "14.0"},
            {"timestamp_raw": "101", "Radio.Lte.ServingCell[8].Rsrp": "-100.0"},
            {"timestamp_raw": "101", "Radio.Lte.ServingCell[8].Rsrq": "-9.0"},
        ]
        csv_file = self._make_sparse_csv(tmp_path, rows)
        result = aggregate_csv(csv_file)

        assert len(result) == 2
        assert result[0]["timestamp"] == "100"
        assert result[0]["RSRP"] == "-95.0"
        assert result[0]["SNR"] == "14.0"
        assert result[1]["timestamp"] == "101"
        assert result[1]["RSRP"] == "-100.0"
        assert result[1]["RSRQ"] == "-9.0"

    def test_maps_columns_correctly(self, tmp_path: Path):
        rows = [
            {
                "timestamp_raw": "100",
                "Radio.Lte.ServingCell[8].Rsrp": "-95.0",
                "Radio.Lte.ServingCell[8].Rsrq": "-9.0",
                "Radio.Lte.ServingCell[8].Rssi": "-74.0",
                "Radio.Lte.ServingCell[8].RsSinr": "14.0",
                "Radio.Lte.ServingCell[8].Pci": "253",
                "Radio.Lte.ServingCell[8].Downlink.Earfcn": "3350",
                "Pocket.Radio.Common.Downlink.Throughput": "500.0",
                "Pocket.Radio.Common.Uplink.Throughput": "100.0",
                "Location.Latitude": "-34.035",
                "Location.Longitude": "151.085",
                "Location.Altitude": "73.7",
            },
        ]
        csv_file = self._make_sparse_csv(tmp_path, rows)
        result = aggregate_csv(csv_file)

        assert len(result) == 1
        r = result[0]
        assert r["RSRP"] == "-95.0"
        assert r["RSRQ"] == "-9.0"
        assert r["RSSI"] == "-74.0"
        assert r["SNR"] == "14.0"
        assert r["PCI"] == "253"
        assert r["EARFCN"] == "3350"
        assert r["DL"] == "500.0"
        assert r["UL"] == "100.0"
        assert r["LAT"] == "-34.035"
        assert r["LON"] == "151.085"
        assert r["ALT"] == "73.7"

    def test_fallback_field_priority(self, tmp_path: Path):
        """MRDC fields should be used when LTE fields are missing."""
        rows = [
            {
                "timestamp_raw": "100",
                "Radio.Common.Mrdc.Cell[64].Rsrp": "-103.0",
                "Radio.Common.Mrdc.Cell[64].Sinr": "12.0",
            },
        ]
        csv_file = self._make_sparse_csv(tmp_path, rows)
        result = aggregate_csv(csv_file)

        assert len(result) == 1
        assert result[0]["RSRP"] == "-103.0"
        assert result[0]["SNR"] == "12.0"

    def test_prefers_lte_field_names(self, tmp_path: Path):
        rows = [
            {
                "timestamp_raw": "100",
                "LTE.ServingCell.Rssi": "-79.0",
                "LTE.ServingCell.Rsrp": "-114.0",
                "LTE.ServingCell.Rsrq": "-15.0",
                "LTE.ServingCell.RsSinr": "-1.0",
                "LTE.ServingCell.Band": "Band2",
                "LTE.ServingCell.DL.Earfcn": "299",
                "LTE.ServingCellTotal.ReferenceSignalPower": "-91.0",
            },
        ]
        csv_file = self._make_sparse_csv(tmp_path, rows)
        result = aggregate_csv(csv_file)

        assert len(result) == 1
        assert result[0]["RSSI"] == "-79.0"
        assert result[0]["RSRP"] == "-114.0"
        assert result[0]["RSRQ"] == "-15.0"
        assert result[0]["SNR"] == "-1.0"
        assert result[0]["BAND"] == "Band2"
        assert result[0]["EARFCN"] == "299"
        assert result[0]["REF_SIGNAL_POWER"] == "-91.0"

    def test_min_fields_filter(self, tmp_path: Path):
        rows = [
            {"timestamp_raw": "100", "Radio.Lte.ServingCell[8].Rsrp": "-95.0"},
            {"timestamp_raw": "101"},
        ]
        csv_file = self._make_sparse_csv(tmp_path, rows)

        result = aggregate_csv(csv_file, min_fields=2)
        assert len(result) == 0

        result = aggregate_csv(csv_file, min_fields=1)
        assert len(result) == 1

    def test_writes_output_csv(self, tmp_path: Path):
        rows = [
            {
                "timestamp_raw": "100",
                "Radio.Lte.ServingCell[8].Rsrp": "-95.0",
                "Radio.Lte.ServingCell[8].RsSinr": "14.0",
            },
        ]
        csv_file = self._make_sparse_csv(tmp_path, rows)
        output = tmp_path / "output.csv"
        result = aggregate_csv(csv_file, output)

        assert output.exists()
        assert len(result) == 1

        import csv

        with output.open() as f:
            reader = csv.DictReader(f)
            written_rows = list(reader)
        assert len(written_rows) == 1
        assert written_rows[0]["RSRP"] == "-95.0"
        assert set(reader.fieldnames) == set(OUTPUT_COLUMNS)

    def test_empty_input(self, tmp_path: Path):
        csv_file = tmp_path / "empty.csv"
        csv_file.write_text("timestamp_raw,Radio.Lte.ServingCell[8].Rsrp\n")
        result = aggregate_csv(csv_file)
        assert result == []


class TestAggregateToRfCsv:
    def test_writes_with_extra_fields(self, tmp_path: Path):
        csv_file = tmp_path / "sparse.csv"
        csv_file.write_text(
            "timestamp_raw,Radio.Lte.ServingCell[8].Rsrp,Radio.Wifi.Cell[64].Rssi\n"
            "100,-95.0,-87\n"
        )
        output = tmp_path / "rf.csv"
        result = aggregate_to_rf_csv(
            csv_file,
            output,
            extra_fields={"WIFI_RSSI": ["Radio.Wifi.Cell[64].Rssi"]},
        )

        assert result == output
        assert output.exists()

        import csv

        with output.open() as f:
            reader = csv.DictReader(f)
            rows = list(reader)
        assert rows[0]["WIFI_RSSI"] == "-87"
        assert rows[0]["RSRP"] == "-95.0"


class TestFieldMapConsistency:
    def test_all_output_columns_have_mapping(self):
        for col in OUTPUT_COLUMNS:
            if col == "timestamp":
                continue
            assert col in FIELD_MAP, f"OUTPUT_COLUMNS has '{col}' but no FIELD_MAP entry"

    def test_all_mapped_columns_in_output(self):
        for col in FIELD_MAP:
            assert col in OUTPUT_COLUMNS, f"FIELD_MAP has '{col}' but not in OUTPUT_COLUMNS"
