"""RF Calibrator.

Calibrate GPS coordinates by redistributing data points equidistantly
along a reference path for RF measurement data.
"""

from rf_calibrator.calibrate import calibrate, calibrate_and_merge

__all__ = [
    "calibrate",
    "calibrate_and_merge",
]
__version__ = "0.1.0"
