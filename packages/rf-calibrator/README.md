# RF Calibrator

Location calibration for RF measurement data. Redistributes data points equidistantly along a reference path to correct inaccurate GPS readings.

> Implements **Algorithm 1 "Place Points Equidistantly"** from the research report
> (Section 4.2, p.19).

## Why Calibration?

Indoor GPS accuracy is poor due to signal obstruction. The recorded coordinates deviate significantly from the actual walkway path, which degrades location-aware ML models.

```
  Raw GPS points (indoor)              After calibration
  ~~~~~~~~~~~~~~~~~~~~~~~~              ~~~~~~~~~~~~~~~~

     *
        *   *                           +------------------+
   *          *                         |  *  *  *  *  *   |
  +--*--*--------+                      |                  |
  |     *   *    |                      |* *            * *|
  |  *        *  |                      |                  |
  |    *  *      |                      |  *  *  *  *  *   |
  +----*---------+                      +------------------+
          *    *
     *                                  Points snapped onto
  Scattered off the path               the known walkway path
```

## How It Works

The core idea: we **know** the path the operator walked (or the drone flew), so we redistribute the N recorded data points at equal intervals along that known path.

### Pipeline Overview

```
                    +-----------+
                    | RF Data   |    CSV with LAT, LON, RSSI, RSRP, ...
                    | (CSV/KML) |    or KML with point coordinates
                    +-----+-----+
                          |
                          |  count N data points
                          v
+-------------+    +------+-------+    +----------------+
| Path File   +--->| rf-calibrate +--->| Calibrated     |
| (KML)       |    |              |    | Coordinates    |
| walkway     |    | Algorithm 1: |    | (CSV/KML)      |
| joints      |    | equidistant  |    +-------+--------+
+-------------+    | placement    |            |
                   +--------------+            |  --merge
                                               v
                                      +--------+--------+
                                      | Merged CSV      |
                                      | Original RF cols |
                                      | + calibrated    |
                                      | LAT/LON         |
                                      +-----------------+
```

### Algorithm: Equidistant Point Placement

Given a polyline path with K joints (vertices) and N data points to place:

```
Step 1: Calculate total path length L

  J0 ----d01---- J1 ----d12---- J2 ----d23---- J3
  |<------------- L = d01 + d12 + d23 ---------->|

Step 2: Compute spacing = L / (N + 1)

Step 3: Walk along path, placing a point every `spacing` distance

  J0 ---*---*--- J1 ---*---*--- J2 ---*---*--- J3
        P1  P2         P3  P4         P5  P6

  Each Pi is interpolated within its containing segment
```

#### Interpolation Detail

When a target distance falls within a path segment, the point is linearly interpolated:

```
  Jk ·····················•··················· Jk+1
  |<--- walked so far --->|<-- remaining -->|
                           ^
                           Pi = Jk + ratio * (Jk+1 - Jk)
                           where ratio = remaining / |Jk+1 - Jk|
```

This guarantees all calibrated points lie exactly on the reference path with uniform spacing.

## Comparison with Research Report

The report (Section 4.2) describes a web-based calibration tool. This package extracts the core algorithm into a standalone CLI tool.

| Aspect | Report | rf-calibrator | Note |
|--------|--------|---------------|------|
| **Interface** | Web UI | CLI (`rf-calibrate`) | Batch processing, scriptable |
| **Path input** | Click-to-annotate on floorplan | KML file with ordered joints | KML is standard geospatial format |
| **Floorplan** | Required (image upload) | Not required | Path geometry is independent of visualization |
| **Coord system** | Pixel coordinates only | Both `latlon` and `pixel` | Supports GPS (drone) + floorplan (indoor) |
| **Output** | JSON via API | CSV or KML file | `--merge` preserves all RF columns |
| **Algorithm** | Algorithm 1 (equidistant) | Algorithm 1 (equidistant) | **Identical** core logic |

### Scope

This package focuses only on location calibration. The following are handled separately:

- **Floorplan rendering / path annotation** -- use any GIS tool (QGIS, Google Earth) to create KML
- **Signal colormap visualization** -- downstream visualization tools
- **Wall detection (Canny + Hough)** -- ML pipeline (Chapter 6)
- **Data augmentation** -- separate preprocessing step

## Usage

```bash
# Basic: calibrate and output new coordinates
rf-calibrate rf_data.csv --path walkway.kml --output calibrated.csv

# Merge: replace LAT/LON in original CSV, preserving all RF columns
rf-calibrate rf_data.csv --path walkway.kml --merge --output merged.csv

# Pixel coordinates (for floorplan-based calibration)
rf-calibrate data.kml --path walkway.kml --coord-type pixel --output calibrated.csv

# Custom column names
rf-calibrate data.csv --path route.kml --lat-col Y --lon-col X --output out.csv
```

### As a Python Library

```python
from rf_calibrator import calibrate, calibrate_and_merge

# Get calibrated points
points = calibrate("rf_data.csv", "walkway.kml")
for p in points:
    print(f"  ({p.x:.6f}, {p.y:.6f})")

# Merge into original CSV (preserves RSSI, RSRP, RSRQ, SNR, CQI, ...)
calibrate_and_merge(
    rf_csv_path="rf_data.csv",
    path_kml_path="walkway.kml",
    output="calibrated.csv",
)
```

## Input Formats

### RF Data (`data_file`)

CSV with coordinate columns (default `LAT`, `LON`) and any number of RF measurement columns:

```csv
LAT,LON,RSSI,RSRP,RSRQ,SNR,CQI
-33.863816,151.210813,-85,-84,-7,14,8
-33.863820,151.210850,-82,-81,-6,16,9
...
```

### Reference Path (`--path`)

KML file with ordered Placemark points defining the walkway/flight path joints:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
  <Document>
    <Placemark><Point><coordinates>151.2108,‑33.8638,0</coordinates></Point></Placemark>
    <Placemark><Point><coordinates>151.2112,‑33.8638,0</coordinates></Point></Placemark>
    <Placemark><Point><coordinates>151.2112,‑33.8642,0</coordinates></Point></Placemark>
    <!-- ... more joints defining the path shape -->
  </Document>
</kml>
```

## Development

```bash
# Install dev dependencies
uv sync --group dev

# Run tests
uv run pytest

# Type check
uv run mypy src/

# Lint
uv run ruff check src/ tests/
```
