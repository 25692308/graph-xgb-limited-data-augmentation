# TEMS TRP Parser

Parse TEMS Pocket TRP (Trace Recording Packet) RF log files without TEMS Investigation software.

## Installation

```bash
pip install tems-trp-parser
```

## Quick Start

### CLI

```bash
# Display metadata
tems-trp sample.trp

# Extract to CSV
tems-trp sample.trp --export sample.csv

# Extract to JSONL (Newline Delimited JSON)
tems-trp sample.trp --export sample.jsonl
```

### Python API

```python
from tems_trp_parser import parse, extract

# Parse metadata
meta = parse("sample.trp")
print(f"Device: {meta.device_info.model}")
print(f"Start: {meta.time_info.start_time}")

# Extract RF data to CSV (same directory as TRP file)
extract("sample.trp")

# Specify output path (format inferred from extension)
extract("sample.trp", output="/output/rf_data.json")

# Specify output directory
extract("sample.trp", output="/output")  # -> /output/sample.csv
```

## How It Works

```mermaid
flowchart LR
    subgraph Step1["1. Extract"]
        TRP["TRP File"] --> ZIP["ZIP Archive"]
    end
    
    subgraph Step2["2. Parse"]
        ZIP --> XML["XML Files"]
        ZIP --> CDF["CDF Files"]
        XML --> Meta["Metadata"]
        CDF --> Decompress["Zlib Decompress"]
    end
    
    subgraph Step3["3. Decode"]
        Decompress --> Proto["Protobuf Decode"]
        Proto --> RF["RF Measurements"]
    end
```

| Step | Input | Output |
|------|-------|--------|
| **Extract** | `.trp` file | ZIP contents |
| **Parse** | XML + CDF | Metadata + Binary stream |
| **Decode** | Protobuf messages | RSRP, RSRQ, SINR, ... |

## Extracted RF Fields

| Category | Fields |
|----------|--------|
| **LTE Serving** | RSRP, RSRQ, RSSI, SINR, PCI, EARFCN, Band |
| **LTE Neighbor** | RSRP, RSRQ, RSSI, PCI, EARFCN |
| **5G NR (MRDC)** | RSRP, RSRQ, SINR, PCI, Band, Channel |
| **WiFi** | RSSI, Channel |
| **Throughput** | UL/DL Throughput |

## Requirements

- Python 3.12+
- No external dependencies

## License

MIT
