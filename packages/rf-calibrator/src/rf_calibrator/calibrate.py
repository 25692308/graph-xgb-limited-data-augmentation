"""Location calibration for RF measurement data.

Calibrates GPS coordinates by redistributing data points equidistantly
along a reference path. This corrects inaccurate GPS readings (especially
indoors) by snapping measurements to the known path taken by the drone
or walk-test operator.

Reference: PDF Section 4.2, Algorithm 1 "Place Points Equidistantly"
"""

from __future__ import annotations

import csv
import math
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Literal


@dataclass
class Point:
    """A 2D point (can represent lat/lon or pixel x/y)."""

    x: float
    y: float

    def distance_to(self, other: Point) -> float:
        dx = other.x - self.x
        dy = other.y - self.y
        return math.sqrt(dx * dx + dy * dy)


def _total_path_length(path_points: list[Point]) -> float:
    """Calculate the total length of a polyline path."""
    total = 0.0
    for i in range(len(path_points) - 1):
        total += path_points[i].distance_to(path_points[i + 1])
    return total


def place_points_equidistantly(
    path_points: list[Point],
    num_data_points: int,
) -> list[Point]:
    """Place data points equidistantly along a polyline path.

    Implementation of Algorithm 1 from the PDF (Section 4.2, p.19).

    Args:
        path_points: Ordered vertices (joints) defining the reference path.
        num_data_points: Number of data points to distribute along the path.

    Returns:
        List of new points placed at equal intervals along the path.

    """
    if num_data_points <= 0:
        return []
    if num_data_points == 1:
        # Place single point at path midpoint
        mid = _total_path_length(path_points) / 2.0
        return [_point_at_distance(path_points, mid)]
    if len(path_points) < 2:
        return [Point(path_points[0].x, path_points[0].y)] * num_data_points

    total_length = _total_path_length(path_points)
    # Segment length between consecutive data points
    segment_length = total_length / (num_data_points + 1)

    new_points: list[Point] = []
    current_length = 0.0
    nxt = 1  # index into path_points

    for i in range(num_data_points):
        target_length = segment_length * (i + 1)

        # Walk along path segments until we reach the target distance
        while (
            nxt < len(path_points)
            and current_length
            + path_points[nxt - 1].distance_to(path_points[nxt])
            < target_length
        ):
            current_length += path_points[nxt - 1].distance_to(path_points[nxt])
            nxt += 1

        if nxt >= len(path_points):
            nxt = len(path_points) - 1

        # Interpolate within the current segment
        segment_remaining = target_length - current_length
        segment_total = path_points[nxt - 1].distance_to(path_points[nxt])

        if segment_total > 0:
            ratio = segment_remaining / segment_total
        else:
            ratio = 0.0

        diff_x = path_points[nxt].x - path_points[nxt - 1].x
        diff_y = path_points[nxt].y - path_points[nxt - 1].y
        new_x = path_points[nxt - 1].x + ratio * diff_x
        new_y = path_points[nxt - 1].y + ratio * diff_y

        new_points.append(Point(new_x, new_y))

    return new_points


def _point_at_distance(path_points: list[Point], target_dist: float) -> Point:
    """Find the point at a given distance along the path."""
    walked = 0.0
    for i in range(len(path_points) - 1):
        seg_len = path_points[i].distance_to(path_points[i + 1])
        if walked + seg_len >= target_dist:
            ratio = (target_dist - walked) / seg_len if seg_len > 0 else 0.0
            return Point(
                path_points[i].x + ratio * (path_points[i + 1].x - path_points[i].x),
                path_points[i].y + ratio * (path_points[i + 1].y - path_points[i].y),
            )
        walked += seg_len
    return Point(path_points[-1].x, path_points[-1].y)


# =============================================================================
# KML parsing
# =============================================================================

KML_NS = {"kml": "http://www.opengis.net/kml/2.2"}


def parse_kml_points(kml_path: str | Path) -> list[Point]:
    """Parse point coordinates from a KML file.

    Handles both lat/lon KML (lon,lat,alt) and pixel coordinate KML (x,y,0).

    Args:
        kml_path: Path to the KML file.

    Returns:
        List of Points. For geographic KML, x=longitude, y=latitude.
        For pixel KML, x and y are pixel coordinates.

    """
    tree = ET.parse(kml_path)  # noqa: S314
    root = tree.getroot()

    points: list[Point] = []
    for coords_elem in root.iter(f"{{{KML_NS['kml']}}}coordinates"):
        text = (coords_elem.text or "").strip()
        if not text:
            continue
        parts = text.split(",")
        if len(parts) >= 2:
            x = float(parts[0].strip())
            y = float(parts[1].strip())
            points.append(Point(x, y))

    return points


def parse_csv_points(
    csv_path: str | Path,
    x_column: str = "LON",
    y_column: str = "LAT",
) -> list[Point]:
    """Parse point coordinates from a CSV file.

    Args:
        csv_path: Path to the CSV file.
        x_column: Column name for X / longitude values.
        y_column: Column name for Y / latitude values.

    Returns:
        List of Points extracted from the CSV.

    """
    points: list[Point] = []
    with Path(csv_path).open(newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            x_val = row.get(x_column, "").strip()
            y_val = row.get(y_column, "").strip()
            if x_val and y_val:
                points.append(Point(float(x_val), float(y_val)))
    return points


def count_csv_rows(csv_path: str | Path) -> int:
    """Count data rows in a CSV file (excluding header)."""
    with Path(csv_path).open(newline="") as f:
        reader = csv.reader(f)
        next(reader, None)  # skip header
        return sum(1 for _ in reader)


# =============================================================================
# Output writers
# =============================================================================


def write_calibrated_csv(
    points: list[Point],
    output_path: str | Path,
    x_header: str = "LON",
    y_header: str = "LAT",
) -> Path:
    """Write calibrated points to CSV.

    Args:
        points: Calibrated point coordinates.
        output_path: Output CSV file path.
        x_header: Header name for X / longitude column.
        y_header: Header name for Y / latitude column.

    Returns:
        Path to the written file.

    """
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([y_header, x_header])
        for p in points:
            writer.writerow([p.y, p.x])
    return out


def write_calibrated_kml(
    points: list[Point],
    output_path: str | Path,
    name: str = "Calibrated Points",
) -> Path:
    """Write calibrated points to KML.

    Args:
        points: Calibrated point coordinates.
        output_path: Output KML file path.
        name: Document name in the KML.

    Returns:
        Path to the written file.

    """
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    root = ET.Element("kml", xmlns="http://www.opengis.net/kml/2.2")
    doc = ET.SubElement(root, "Document")
    name_elem = ET.SubElement(doc, "name")
    name_elem.text = name

    for p in points:
        pm = ET.SubElement(doc, "Placemark")
        pt = ET.SubElement(pm, "Point")
        coords = ET.SubElement(pt, "coordinates")
        coords.text = f"{p.x},{p.y},0"

    tree = ET.ElementTree(root)
    ET.indent(tree, space="\t")
    tree.write(out, encoding="utf-8", xml_declaration=True)
    return out


# =============================================================================
# High-level calibration API
# =============================================================================

CoordType = Literal["latlon", "pixel"]


def calibrate(
    data_path: str | Path,
    path_path: str | Path,
    output: str | Path | None = None,
    *,
    coord_type: CoordType = "latlon",
    data_x_col: str = "LON",
    data_y_col: str = "LAT",
) -> list[Point]:
    """Calibrate data points by redistributing them along a reference path.

    Args:
        data_path: Path to CSV with RF data (used to determine point count),
                   or a KML file with data point locations.
        path_path: Path to KML file defining the reference path (ordered joints).
        output: Optional output path. Extension determines format (.csv or .kml).
                If None, returns points without writing.
        coord_type: "latlon" for geographic or "pixel" for floorplan pixel coords.
        data_x_col: CSV column name for X/longitude (only for CSV data_path).
        data_y_col: CSV column name for Y/latitude (only for CSV data_path).

    Returns:
        List of calibrated Point coordinates.

    """
    data_path = Path(data_path)
    path_path = Path(path_path)

    # Parse reference path
    if path_path.suffix.lower() == ".kml":
        path_points = parse_kml_points(path_path)
    else:
        path_points = parse_csv_points(path_path, x_column=data_x_col, y_column=data_y_col)

    if len(path_points) < 2:
        msg = f"Reference path must have at least 2 points, got {len(path_points)}"
        raise ValueError(msg)

    # Determine number of data points
    if data_path.suffix.lower() == ".kml":
        data_points = parse_kml_points(data_path)
        num_points = len(data_points)
    elif data_path.suffix.lower() in (".csv", ".tsv"):
        # For CSV, try parsing coordinates first; fall back to row count
        data_points = parse_csv_points(data_path, x_column=data_x_col, y_column=data_y_col)
        num_points = len(data_points) if data_points else count_csv_rows(data_path)
    else:
        num_points = count_csv_rows(data_path)

    if num_points == 0:
        msg = f"No data points found in {data_path}"
        raise ValueError(msg)

    # Calibrate
    calibrated = place_points_equidistantly(path_points, num_points)

    # Write output if requested
    if output is not None:
        output_path = Path(output)
        x_hdr = "X" if coord_type == "pixel" else "LON"
        y_hdr = "Y" if coord_type == "pixel" else "LAT"

        if output_path.suffix.lower() == ".kml":
            write_calibrated_kml(calibrated, output_path)
        else:
            write_calibrated_csv(calibrated, output_path, x_header=x_hdr, y_header=y_hdr)

    print(f"Calibrated {num_points} points along path with {len(path_points)} joints")
    return calibrated


def calibrate_and_merge(
    rf_csv_path: str | Path,
    path_kml_path: str | Path,
    output: str | Path,
    *,
    coord_type: CoordType = "latlon",
    lat_col: str = "LAT",
    lon_col: str = "LON",
) -> Path:
    """Calibrate locations and merge back into the original RF CSV.

    Replaces the LAT/LON (or X/Y) columns in the RF CSV with the
    calibrated coordinates, preserving all other RF measurement columns.

    Args:
        rf_csv_path: Path to the original RF measurement CSV.
        path_kml_path: Path to KML defining the reference path.
        output: Output CSV path for the merged result.
        coord_type: "latlon" or "pixel".
        lat_col: Column name for latitude/Y in the RF CSV.
        lon_col: Column name for longitude/X in the RF CSV.

    Returns:
        Path to the output CSV.

    """
    rf_csv_path = Path(rf_csv_path)
    output_path = Path(output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Read original RF data
    with rf_csv_path.open(newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    if not rows:
        msg = f"No rows found in {rf_csv_path}"
        raise ValueError(msg)

    # Parse path and calibrate
    path_points = parse_kml_points(path_kml_path)
    if len(path_points) < 2:
        msg = f"Reference path must have at least 2 points, got {len(path_points)}"
        raise ValueError(msg)

    calibrated = place_points_equidistantly(path_points, len(rows))

    # Determine output column names
    if coord_type == "pixel":
        x_col, y_col = "X", "Y"
        if x_col not in fieldnames:
            fieldnames.append(x_col)
        if y_col not in fieldnames:
            fieldnames.append(y_col)
    else:
        x_col, y_col = lon_col, lat_col
        if x_col not in fieldnames:
            fieldnames.append(x_col)
        if y_col not in fieldnames:
            fieldnames.append(y_col)

    # Merge calibrated coordinates into rows
    for row, point in zip(rows, calibrated):
        row[x_col] = str(point.x)
        row[y_col] = str(point.y)

    # Write merged output
    with output_path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    print(
        f"Calibrated {len(rows)} points along path with {len(path_points)} joints "
        f"-> {output_path}"
    )
    return output_path
