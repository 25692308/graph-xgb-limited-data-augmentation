"""Tests for location calibration module."""

from __future__ import annotations

import csv
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from rf_calibrator.calibrate import (
    Point,
    _total_path_length,
    calibrate,
    calibrate_and_merge,
    count_csv_rows,
    parse_csv_points,
    parse_kml_points,
    place_points_equidistantly,
    write_calibrated_csv,
    write_calibrated_kml,
)


# =============================================================================
# Point and geometry tests
# =============================================================================


class TestPoint:
    def test_distance_to_same_point(self):
        p = Point(0.0, 0.0)
        assert p.distance_to(p) == 0.0

    def test_distance_to_horizontal(self):
        p1 = Point(0.0, 0.0)
        p2 = Point(3.0, 0.0)
        assert p1.distance_to(p2) == 3.0

    def test_distance_to_diagonal(self):
        p1 = Point(0.0, 0.0)
        p2 = Point(3.0, 4.0)
        assert p1.distance_to(p2) == 5.0


class TestTotalPathLength:
    def test_two_points(self):
        path = [Point(0, 0), Point(3, 4)]
        assert _total_path_length(path) == 5.0

    def test_three_points_straight(self):
        path = [Point(0, 0), Point(5, 0), Point(10, 0)]
        assert _total_path_length(path) == 10.0

    def test_rectangle_path(self):
        path = [Point(0, 0), Point(10, 0), Point(10, 5), Point(0, 5), Point(0, 0)]
        assert _total_path_length(path) == 30.0


# =============================================================================
# Equidistant placement tests
# =============================================================================


class TestPlacePointsEquidistantly:
    def test_zero_points(self):
        path = [Point(0, 0), Point(10, 0)]
        assert place_points_equidistantly(path, 0) == []

    def test_single_point_at_midpoint(self):
        path = [Point(0, 0), Point(10, 0)]
        result = place_points_equidistantly(path, 1)
        assert len(result) == 1
        assert abs(result[0].x - 5.0) < 1e-9
        assert abs(result[0].y - 0.0) < 1e-9

    def test_two_points_on_straight_line(self):
        path = [Point(0, 0), Point(9, 0)]
        result = place_points_equidistantly(path, 2)
        assert len(result) == 2
        assert abs(result[0].x - 3.0) < 1e-9
        assert abs(result[1].x - 6.0) < 1e-9

    def test_three_points_on_straight_line(self):
        path = [Point(0, 0), Point(12, 0)]
        result = place_points_equidistantly(path, 3)
        assert len(result) == 3
        assert abs(result[0].x - 3.0) < 1e-9
        assert abs(result[1].x - 6.0) < 1e-9
        assert abs(result[2].x - 9.0) < 1e-9

    def test_points_on_l_shaped_path(self):
        # L-shape: right 10, then up 10; total = 20
        path = [Point(0, 0), Point(10, 0), Point(10, 10)]
        result = place_points_equidistantly(path, 3)
        assert len(result) == 3

        # segment = 20/4 = 5.0
        # Point 0 at distance 5: (5, 0)
        assert abs(result[0].x - 5.0) < 1e-9
        assert abs(result[0].y - 0.0) < 1e-9

        # Point 1 at distance 10: (10, 0) - corner
        assert abs(result[1].x - 10.0) < 1e-9
        assert abs(result[1].y - 0.0) < 1e-9

        # Point 2 at distance 15: (10, 5)
        assert abs(result[2].x - 10.0) < 1e-9
        assert abs(result[2].y - 5.0) < 1e-9

    def test_preserves_count(self):
        path = [Point(0, 0), Point(100, 0), Point(100, 100), Point(0, 100)]
        for n in [1, 5, 10, 50, 204]:
            result = place_points_equidistantly(path, n)
            assert len(result) == n

    def test_all_points_on_path(self):
        """All generated points should lie on (or very close to) the path segments."""
        path = [Point(0, 0), Point(10, 0), Point(10, 10)]
        result = place_points_equidistantly(path, 5)
        for p in result:
            # Should be on segment 1 (y==0, 0<=x<=10) or segment 2 (x==10, 0<=y<=10)
            on_seg1 = abs(p.y) < 1e-6 and -1e-6 <= p.x <= 10 + 1e-6
            on_seg2 = abs(p.x - 10) < 1e-6 and -1e-6 <= p.y <= 10 + 1e-6
            assert on_seg1 or on_seg2, f"Point ({p.x}, {p.y}) not on path"


# =============================================================================
# KML parsing tests
# =============================================================================


class TestParseKmlPoints:
    def test_parse_latlon_kml(self, tmp_path: Path):
        kml_content = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
<Document>
    <Placemark><Point><coordinates>151.210,-33.863,0</coordinates></Point></Placemark>
    <Placemark><Point><coordinates>151.211,-33.864,0</coordinates></Point></Placemark>
</Document>
</kml>"""
        kml_file = tmp_path / "test.kml"
        kml_file.write_text(kml_content)

        points = parse_kml_points(kml_file)
        assert len(points) == 2
        assert abs(points[0].x - 151.210) < 1e-6
        assert abs(points[0].y - (-33.863)) < 1e-6

    def test_parse_pixel_kml(self, tmp_path: Path):
        kml_content = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
<Document>
    <Placemark><Point><coordinates>476.13,310.11,0</coordinates></Point></Placemark>
    <Placemark><Point><coordinates>420.23,309.48,0</coordinates></Point></Placemark>
</Document>
</kml>"""
        kml_file = tmp_path / "pixels.kml"
        kml_file.write_text(kml_content)

        points = parse_kml_points(kml_file)
        assert len(points) == 2
        assert abs(points[0].x - 476.13) < 1e-6
        assert abs(points[0].y - 310.11) < 1e-6

    def test_empty_kml(self, tmp_path: Path):
        kml_content = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2"><Document></Document></kml>"""
        kml_file = tmp_path / "empty.kml"
        kml_file.write_text(kml_content)

        points = parse_kml_points(kml_file)
        assert len(points) == 0


# =============================================================================
# CSV parsing tests
# =============================================================================


class TestParseCsvPoints:
    def test_parse_latlon_csv(self, tmp_path: Path):
        csv_file = tmp_path / "data.csv"
        csv_file.write_text("LAT,LON\n-33.863,151.210\n-33.864,151.211\n")

        points = parse_csv_points(csv_file)
        assert len(points) == 2
        assert abs(points[0].x - 151.210) < 1e-6  # LON -> x
        assert abs(points[0].y - (-33.863)) < 1e-6  # LAT -> y

    def test_custom_columns(self, tmp_path: Path):
        csv_file = tmp_path / "data.csv"
        csv_file.write_text("X,Y,val\n100,200,5\n300,400,6\n")

        points = parse_csv_points(csv_file, x_column="X", y_column="Y")
        assert len(points) == 2
        assert points[0].x == 100.0
        assert points[0].y == 200.0


class TestCountCsvRows:
    def test_count_rows(self, tmp_path: Path):
        csv_file = tmp_path / "data.csv"
        csv_file.write_text("A,B,C\n1,2,3\n4,5,6\n7,8,9\n")
        assert count_csv_rows(csv_file) == 3

    def test_count_empty(self, tmp_path: Path):
        csv_file = tmp_path / "empty.csv"
        csv_file.write_text("A,B,C\n")
        assert count_csv_rows(csv_file) == 0

    def test_count_no_latlon_columns(self, tmp_path: Path):
        """CSV without LAT/LON should still be countable."""
        csv_file = tmp_path / "rf.csv"
        csv_file.write_text("_msg_num,timestamp_raw,RSSI\n1,123,,-85\n2,124,,-80\n")
        assert count_csv_rows(csv_file) == 2


# =============================================================================
# Output writer tests
# =============================================================================


class TestWriteCalibrated:
    def test_write_csv(self, tmp_path: Path):
        points = [Point(151.21, -33.86), Point(151.22, -33.87)]
        out = write_calibrated_csv(points, tmp_path / "out.csv")

        assert out.exists()
        with out.open() as f:
            reader = csv.DictReader(f)
            rows = list(reader)
        assert len(rows) == 2
        assert "LAT" in rows[0]
        assert "LON" in rows[0]

    def test_write_kml(self, tmp_path: Path):
        points = [Point(151.21, -33.86), Point(151.22, -33.87)]
        out = write_calibrated_kml(points, tmp_path / "out.kml")

        assert out.exists()
        tree = ET.parse(out)
        root = tree.getroot()
        ns = {"kml": "http://www.opengis.net/kml/2.2"}
        coords = root.findall(".//kml:coordinates", ns)
        assert len(coords) == 2


# =============================================================================
# High-level API tests
# =============================================================================


class TestCalibrate:
    def _make_path_kml(self, tmp_path: Path) -> Path:
        """Create a simple rectangular path KML."""
        kml = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
<Document>
    <Placemark><Point><coordinates>0,0,0</coordinates></Point></Placemark>
    <Placemark><Point><coordinates>100,0,0</coordinates></Point></Placemark>
    <Placemark><Point><coordinates>100,50,0</coordinates></Point></Placemark>
    <Placemark><Point><coordinates>0,50,0</coordinates></Point></Placemark>
</Document>
</kml>"""
        p = tmp_path / "path.kml"
        p.write_text(kml)
        return p

    def _make_data_csv(self, tmp_path: Path, n: int = 10) -> Path:
        """Create a dummy data CSV with n rows."""
        csv_file = tmp_path / "data.csv"
        lines = ["LAT,LON"] + [f"{i},{i}" for i in range(n)]
        csv_file.write_text("\n".join(lines) + "\n")
        return csv_file

    def test_calibrate_csv_output(self, tmp_path: Path):
        path_kml = self._make_path_kml(tmp_path)
        data_csv = self._make_data_csv(tmp_path, n=5)
        output = tmp_path / "calibrated.csv"

        result = calibrate(data_csv, path_kml, output, coord_type="pixel")
        assert len(result) == 5
        assert output.exists()

    def test_calibrate_kml_output(self, tmp_path: Path):
        path_kml = self._make_path_kml(tmp_path)
        data_csv = self._make_data_csv(tmp_path, n=5)
        output = tmp_path / "calibrated.kml"

        result = calibrate(data_csv, path_kml, output, coord_type="pixel")
        assert len(result) == 5
        assert output.exists()

    def test_calibrate_no_output(self, tmp_path: Path):
        path_kml = self._make_path_kml(tmp_path)
        data_csv = self._make_data_csv(tmp_path, n=3)

        result = calibrate(data_csv, path_kml)
        assert len(result) == 3

    def test_calibrate_error_on_empty_data(self, tmp_path: Path):
        path_kml = self._make_path_kml(tmp_path)
        csv_file = tmp_path / "empty.csv"
        csv_file.write_text("LAT,LON\n")

        with pytest.raises(ValueError, match="No data points"):
            calibrate(csv_file, path_kml)

    def test_calibrate_error_on_short_path(self, tmp_path: Path):
        kml = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
<Document>
    <Placemark><Point><coordinates>0,0,0</coordinates></Point></Placemark>
</Document>
</kml>"""
        path_kml = tmp_path / "short.kml"
        path_kml.write_text(kml)
        data_csv = self._make_data_csv(tmp_path, n=5)

        with pytest.raises(ValueError, match="at least 2 points"):
            calibrate(data_csv, path_kml)

    def test_calibrate_csv_without_latlon(self, tmp_path: Path):
        """CSV without LAT/LON columns should use row count."""
        path_kml = self._make_path_kml(tmp_path)
        csv_file = tmp_path / "rf.csv"
        csv_file.write_text("_msg_num,timestamp_raw,RSSI\n1,123,-85\n2,124,-80\n3,125,-75\n")

        result = calibrate(csv_file, path_kml)
        assert len(result) == 3


class TestCalibrateAndMerge:
    def test_merge_preserves_rf_columns(self, tmp_path: Path):
        rf_csv = tmp_path / "rf.csv"
        rf_csv.write_text(
            "RSSI,RSRP,LAT,LON,SNR\n"
            "-85,-84,0,0,14\n"
            "-81,-82,1,1,11\n"
            "-79,-80,2,2,9\n"
        )

        path_kml = tmp_path / "path.kml"
        path_kml.write_text("""<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
<Document>
    <Placemark><Point><coordinates>151.210,-33.863,0</coordinates></Point></Placemark>
    <Placemark><Point><coordinates>151.211,-33.864,0</coordinates></Point></Placemark>
</Document>
</kml>""")

        output = tmp_path / "merged.csv"
        calibrate_and_merge(rf_csv, path_kml, output)

        assert output.exists()
        with output.open() as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        assert len(rows) == 3
        assert rows[0]["RSSI"] == "-85"
        assert rows[0]["RSRP"] == "-84"
        assert rows[0]["SNR"] == "14"
        assert rows[0]["LAT"] != "0"
        assert rows[0]["LON"] != "0"

    def test_merge_adds_pixel_columns(self, tmp_path: Path):
        rf_csv = tmp_path / "rf.csv"
        rf_csv.write_text("RSSI,LAT,LON\n-85,0,0\n-81,1,1\n")

        path_kml = tmp_path / "path.kml"
        path_kml.write_text("""<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
<Document>
    <Placemark><Point><coordinates>100,200,0</coordinates></Point></Placemark>
    <Placemark><Point><coordinates>400,600,0</coordinates></Point></Placemark>
</Document>
</kml>""")

        output = tmp_path / "merged.csv"
        calibrate_and_merge(rf_csv, path_kml, output, coord_type="pixel")

        with output.open() as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        assert "X" in rows[0]
        assert "Y" in rows[0]

    def test_merge_adds_latlon_to_csv_without_coords(self, tmp_path: Path):
        """Merging into a CSV that has no LAT/LON columns should add them."""
        rf_csv = tmp_path / "rf.csv"
        rf_csv.write_text("_msg_num,RSSI,RSRP\n1,-85,-84\n2,-81,-82\n")

        path_kml = tmp_path / "path.kml"
        path_kml.write_text("""<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
<Document>
    <Placemark><Point><coordinates>151.210,-33.863,0</coordinates></Point></Placemark>
    <Placemark><Point><coordinates>151.211,-33.864,0</coordinates></Point></Placemark>
</Document>
</kml>""")

        output = tmp_path / "merged.csv"
        calibrate_and_merge(rf_csv, path_kml, output)

        with output.open() as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        assert len(rows) == 2
        assert "LAT" in rows[0]
        assert "LON" in rows[0]
        assert rows[0]["RSSI"] == "-85"
