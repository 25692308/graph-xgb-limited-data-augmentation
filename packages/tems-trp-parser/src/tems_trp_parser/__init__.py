"""TEMS TRP Parser.

Parse TEMS Pocket TRP (Trace Recording Packet) RF log files.
"""

from tems_trp_parser.aggregate import aggregate_csv, aggregate_to_rf_csv
from tems_trp_parser.extract import extract
from tems_trp_parser.trp_parser import (
    ChannelInfo,
    DeviceInfo,
    TimeInfo,
    TRPMetadata,
    parse,
)

__all__ = [
    "ChannelInfo",
    "DeviceInfo",
    "TRPMetadata",
    "TimeInfo",
    "aggregate_csv",
    "aggregate_to_rf_csv",
    "extract",
    "parse",
]
__version__ = "0.1.0"
