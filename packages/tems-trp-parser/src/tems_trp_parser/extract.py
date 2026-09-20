#!/usr/bin/env python
"""Extract RF measurements and export to CSV/JSON.

Supports streaming processing for multi-GB TRP/CDF files with bounded memory usage.
"""

from __future__ import annotations

import contextlib
import csv
import json
import struct
import zlib
from collections.abc import Iterator
from pathlib import Path
from typing import IO, Literal
from zipfile import ZipFile

from tems_trp_parser.constants import SIGNED_KEYWORDS

DEFAULT_CHUNK_SIZE = 1024 * 1024  # 1MB
MAX_MESSAGE_LENGTH = 64 * 1024 * 1024  # 64MB guardrail


def read_varint(data: bytes, pos: int) -> tuple[int, int]:
    """Read a varint from data at position pos.

    Varint encoding (protobuf):
    - Each byte uses 7 bits for data (0x7F mask = 0111_1111)
    - MSB (0x80 = 1000_0000) indicates continuation: 1 = more bytes, 0 = last byte
    - Bytes are in little-endian order

    """
    result = 0
    shift = 0
    while pos < len(data):
        b = data[pos]
        result |= (b & 0x7F) << shift  # 0x7F: extract lower 7 bits
        pos += 1
        shift += 7
        if not (b & 0x80):  # 0x80: check MSB continuation bit
            break
    return result, pos


def decode_zigzag(n: int) -> int:
    """Decode a ZigZag-encoded signed integer.

    ZigZag encoding maps signed integers to unsigned:
    - 0 -> 0, -1 -> 1, 1 -> 2, -2 -> 3, 2 -> 4, ...
    - Allows efficient varint encoding for negative numbers

    Decoding: (n >> 1) XOR -(n & 1)
    - n >> 1: shift right to get magnitude
    - n & 1: extract sign bit (0 = positive, 1 = negative)
    - -(n & 1): creates mask (0x0 or 0xFFFF...)

    """
    return (n >> 1) ^ -(n & 1)


def parse_field(data: bytes, pos: int) -> tuple[int, int, int | bytes, int] | None:
    """Parse a single protobuf field.

    Protobuf wire format:
    - Tag = (field_number << 3) | wire_type
    - Wire types: 0=varint, 1=64-bit, 2=length-delimited, 5=32-bit

    """
    if pos >= len(data):
        return None
    try:
        tag, pos = read_varint(data, pos)
        field_num = tag >> 3  # upper bits = field number
        wire_type = tag & 0x07  # lower 3 bits = wire type

        if wire_type == 0:  # varint
            value, pos = read_varint(data, pos)
            return field_num, wire_type, value, pos
        elif wire_type == 1:  # 64-bit (fixed64, double)
            if pos + 8 > len(data):
                return None
            return field_num, wire_type, data[pos : pos + 8], pos + 8
        elif wire_type == 2:  # length-delimited (string, bytes, embedded message)
            length, pos = read_varint(data, pos)
            if pos + length > len(data):
                return None
            return field_num, wire_type, data[pos : pos + length], pos + length
        elif wire_type == 5:  # 32-bit (fixed32, float)
            if pos + 4 > len(data):
                return None
            return field_num, wire_type, data[pos : pos + 4], pos + 4
        return None
    except Exception:
        return None


def parse_all_fields(data: bytes) -> list[tuple[int, int, int | bytes]]:
    """Parse all fields from binary data."""
    pos = 0
    fields = []
    while pos < len(data):
        result = parse_field(data, pos)
        if result is None:
            break
        field_num, wire_type, value, pos = result
        fields.append((field_num, wire_type, value))
    return fields


def _iter_decompressed_from_stream(
    stream: IO[bytes], chunk_size: int = DEFAULT_CHUNK_SIZE
) -> Iterator[bytes]:
    """Stream decompressed bytes from a binary stream."""
    stream.read(8)  # skip CDF header
    decompressor = zlib.decompressobj()
    while True:
        chunk = stream.read(chunk_size)
        if not chunk:
            break
        out = decompressor.decompress(chunk)
        if out:
            yield out
    tail = decompressor.flush()
    if tail:
        yield tail


def iter_decompressed_chunks(
    path: Path, chunk_size: int = DEFAULT_CHUNK_SIZE
) -> Iterator[bytes]:
    """Stream decompressed bytes from a CDF file.

    Yields:
        Decompressed byte chunks as they become available.

    """
    with path.open("rb") as f:
        yield from _iter_decompressed_from_stream(f, chunk_size)


def decompress_cdf(path: Path) -> bytes:
    """Decompress a CDF file (loads entire file into memory).

    For large files, use iter_decompressed_chunks() instead.

    """
    return b"".join(iter_decompressed_chunks(path))


def try_read_varint(buf: bytearray, pos: int = 0) -> tuple[int, int] | None:
    """Try to read a varint from buffer, returning None if incomplete.

    Same as read_varint but returns None instead of partial result
    when buffer doesn't contain complete varint.

    """
    result = 0
    shift = 0
    i = pos
    while i < len(buf):
        b = buf[i]
        result |= (b & 0x7F) << shift  # 0x7F: extract lower 7 bits
        i += 1
        if not (b & 0x80):  # 0x80: check MSB continuation bit
            return result, i
        shift += 7
        if shift > 70:  # max 10 bytes for 64-bit varint (10 * 7 = 70 bits)
            msg = "varint too long / corrupt stream"
            raise ValueError(msg)
    return None  # incomplete


def iter_length_prefixed_messages(
    chunks: Iterator[bytes],
    *,
    max_msg_len: int = MAX_MESSAGE_LENGTH,
) -> Iterator[bytes]:
    """Frame length-prefixed protobuf messages from a byte stream.

    Handles message boundaries across chunk boundaries.

    Yields:
        Complete message bytes (without length prefix).

    """
    buf = bytearray()
    for chunk in chunks:
        buf.extend(chunk)
        while True:
            hdr = try_read_varint(buf, 0)
            if hdr is None:
                break
            msg_len, after_len = hdr
            if msg_len <= 0:
                return
            if msg_len > max_msg_len:
                msg = f"message too large: {msg_len}"
                raise ValueError(msg)
            if len(buf) < after_len + msg_len:
                break  # wait for more bytes
            msg_bytes = bytes(buf[after_len : after_len + msg_len])
            del buf[: after_len + msg_len]
            yield msg_bytes


def _extract_field_definitions_from_bytes(
    data: bytes,
) -> tuple[dict[int, str], dict[int, str]]:
    """Extract field ID to name and lookup mappings from declaration bytes."""
    field_names: dict[int, str] = {}
    field_lookups: dict[int, str] = {}

    pos = 0
    while pos < len(data):
        msg_len, pos = read_varint(data, pos)
        if msg_len == 0 or pos + msg_len > len(data):
            break

        msg_data = data[pos : pos + msg_len]
        pos += msg_len
        fields = parse_all_fields(msg_data)

        name: str | None = None
        field_id: int | None = None
        lookup_table: str | None = None

        for fnum, wtype, val in fields:
            if fnum == 1 and wtype == 2 and isinstance(val, bytes):
                with contextlib.suppress(Exception):
                    name = val.decode("utf-8")
            elif fnum == 2 and wtype == 0 and isinstance(val, int):
                field_id = val
            elif fnum == 5 and wtype == 2 and isinstance(val, bytes):
                # Metadata: Field 6 inside Field 5 contains lookup table name
                with contextlib.suppress(Exception):
                    meta_fields = parse_all_fields(val)
                    for mfnum, _, mval in meta_fields:
                        if mfnum == 6 and isinstance(mval, bytes):
                            lookup_table = mval.decode("utf-8")

        if name and field_id:
            field_names[field_id] = name
            if lookup_table:
                field_lookups[field_id] = lookup_table

    return field_names, field_lookups


def extract_field_definitions(
    declarations_path: Path,
) -> tuple[dict[int, str], dict[int, str]]:
    """Extract field ID to (name, lookup_table) mappings from a declarations CDF file."""
    data = decompress_cdf(declarations_path)
    return _extract_field_definitions_from_bytes(data)


def extract_lookuptables(lookuptables_path: Path) -> dict[str, dict[int, str]]:
    """Extract lookup tables from lookuptables.cdf."""
    data = decompress_cdf(lookuptables_path)
    return _extract_lookuptables_from_bytes(data)


def _extract_lookuptables_from_bytes(data: bytes) -> dict[str, dict[int, str]]:
    """Parse lookup tables from raw bytes."""
    tables: dict[str, dict[int, str]] = {}
    pos = 0
    while pos < len(data):
        msg_len, pos = read_varint(data, pos)
        if msg_len == 0 or pos + msg_len > len(data):
            break

        msg_data = data[pos : pos + msg_len]
        pos += msg_len
        fields = parse_all_fields(msg_data)

        table_name: str | None = None
        entries: list[str] = []

        for fnum, wtype, val in fields:
            if fnum == 1 and wtype == 2 and isinstance(val, bytes):
                with contextlib.suppress(Exception):
                    table_name = val.decode("utf-8")
            elif fnum == 2 and wtype == 2 and isinstance(val, bytes):
                # Nested entry message: Field 1 is the value
                entry_fields = parse_all_fields(val)
                entry_val = None
                for efnum, _, eval_ in entry_fields:
                    if efnum == 1 and isinstance(eval_, bytes):
                        with contextlib.suppress(Exception):
                            entry_val = eval_.decode("utf-8")
                            break
                if entry_val is not None:
                    entries.append(entry_val)

        if table_name and entries:
            tables[table_name] = {i: v for i, v in enumerate(entries)}

    return tables


def extract_value(
    wire_type: int, raw_value: bytes | int, signed: bool = False
) -> int | float | str | None:
    """Extract value from protobuf wire format."""
    if wire_type == 0:
        if isinstance(raw_value, int):
            return decode_zigzag(raw_value) if signed else raw_value
        return None
    elif wire_type == 1:
        if isinstance(raw_value, bytes):
            try:
                result: float = struct.unpack("<d", raw_value)[0]
                return result
            except Exception:
                return None
        return None
    elif wire_type == 5:
        if isinstance(raw_value, bytes):
            try:
                result_f: float = struct.unpack("<f", raw_value)[0]
                return result_f
            except Exception:
                return None
        return None
    elif wire_type == 2:
        if isinstance(raw_value, bytes):
            try:
                # Try strict decoding first
                val = raw_value.decode("utf-8", errors="strict")

                # Clean up potential bytes-repr artifacts explicitly
                if val.startswith("b'") and val.endswith("'"):
                    return val[2:-1]
                if val.startswith('b"') and val.endswith('"'):
                    return val[2:-1]

                return val
            except UnicodeDecodeError:
                # If strict decoding fails, it's likely binary data (packed fields, sub-messages, etc.)
                # Return hex string to avoid CSV corruption and mojibake
                return f"0x{raw_value.hex()}"
            except Exception:
                return None
        return None
    return None


def parse_data_record(
    msg_data: bytes,
    field_names: dict[int, str],
    field_lookups: dict[int, str] | None = None,
    lookup_tables: dict[str, dict[int, str]] | None = None,
) -> dict[str, int | float | str]:
    """Parse a data record and extract RF measurements."""
    record: dict[str, int | float | str] = {}
    fields = parse_all_fields(msg_data)

    for fnum, wtype, val in fields:
        if fnum == 1 and wtype == 2 and isinstance(val, bytes):  # Timestamp
            nested = parse_all_fields(val)
            for nfnum, nwtype, nval in nested:
                if nfnum == 1 and nwtype == 0 and isinstance(nval, int):
                    record["timestamp_raw"] = nval
                elif nfnum == 2 and nwtype == 0 and isinstance(nval, int):
                    record["timestamp_us"] = nval

        elif fnum == 3 and wtype == 2 and isinstance(val, bytes):  # Data field
            nested = parse_all_fields(val)
            field_id: int | None = None

            for nfnum, nwtype, nval in nested:
                if nfnum == 1 and nwtype == 0 and isinstance(nval, int):
                    field_id = nval
                elif field_id is not None:
                    # Determine field name and signedness
                    field_name = None
                    is_signed = False

                    if field_id in field_names:
                        field_name = field_names[field_id]
                        is_signed = any(
                            kw in field_name.lower() for kw in SIGNED_KEYWORDS
                        )

                    if field_name:
                        value = extract_value(nwtype, nval, signed=is_signed)
                        if value is not None:
                            # Apply lookup if applicable
                            if (
                                isinstance(value, int)
                                and field_lookups
                                and lookup_tables
                                and field_id in field_lookups
                            ):
                                tbl_name = field_lookups[field_id]
                                if (
                                    tbl_name in lookup_tables
                                    and value in lookup_tables[tbl_name]
                                ):
                                    value = lookup_tables[tbl_name][value]

                            record[field_name] = value

    return record


RFRecord = dict[str, int | float | str]


def iter_records(
    data_path: Path, declarations_path: Path, lookuptables_path: Path | None = None
) -> Iterator[RFRecord]:
    """Stream RF measurements from data.cdf (true streaming, memory-efficient).

    Uses chunked decompression and incremental message framing to handle
    multi-GB files with bounded memory usage.

    Yields:
        RF records one at a time, suitable for large files.

    """
    field_names, field_lookups = extract_field_definitions(declarations_path)
    lookup_tables = extract_lookuptables(lookuptables_path) if lookuptables_path else {}
    chunks = iter_decompressed_chunks(data_path)
    msg_num = 0

    for msg_data in iter_length_prefixed_messages(chunks):
        msg_num += 1
        record = parse_data_record(msg_data, field_names, field_lookups, lookup_tables)

        # Only yield records with RF data
        rf_fields = [k for k in record if k not in ("timestamp_raw", "timestamp_us")]
        if rf_fields:
            record["_msg_num"] = msg_num
            yield record


# =============================================================================
# High-level TRP file API
# =============================================================================


def _find_cdf_paths(zf: ZipFile) -> tuple[str, str, str | None]:
    """Find data, declarations, and lookuptables CDF paths in the zip file."""
    data_path = None
    decl_path = None
    lookup_path = None

    for name in zf.namelist():
        if name.endswith("/cdf/data.cdf"):
            data_path = name
        elif name.endswith("/cdf/declarations.cdf"):
            decl_path = name
        elif name.endswith("/cdf/lookuptables.cdf"):
            lookup_path = name

    if not data_path:
        raise ValueError("Could not find data.cdf in TRP file")
    if not decl_path:
        raise ValueError("Could not find declarations.cdf in TRP file")

    return data_path, decl_path, lookup_path


def _iter_records_from_zip(zf: ZipFile) -> Iterator[RFRecord]:
    """Stream RF records from an open ZipFile."""
    data_path, decl_path, lookup_path = _find_cdf_paths(zf)

    # Read declarations (small, load fully)
    with zf.open(decl_path) as decl_file:
        decl_bytes = decl_file.read()
    # Skip 8-byte header and decompress
    decl_data = zlib.decompress(decl_bytes[8:])
    field_names, field_lookups = _extract_field_definitions_from_bytes(decl_data)

    # Read lookup tables if available
    lookup_tables = {}
    if lookup_path:
        with zf.open(lookup_path) as lookup_file:
            lookup_bytes = lookup_file.read()
        lookup_data = zlib.decompress(lookup_bytes[8:])
        lookup_tables = _extract_lookuptables_from_bytes(lookup_data)

    # Stream data.cdf
    with zf.open(data_path) as data_file:
        chunks = _iter_decompressed_from_stream(data_file)
        msg_num = 0

        for msg_data in iter_length_prefixed_messages(chunks):
            msg_num += 1
            record = parse_data_record(
                msg_data, field_names, field_lookups, lookup_tables
            )

            rf_fields = [
                k for k in record if k not in ("timestamp_raw", "timestamp_us")
            ]
            if rf_fields:
                record["_msg_num"] = msg_num
                yield record


def _compute_fieldnames_from_zip(zf: ZipFile) -> list[str]:
    """Compute CSV fieldnames from declarations in ZipFile."""
    _, decl_path, _ = _find_cdf_paths(zf)
    with zf.open(decl_path) as decl_file:
        decl_bytes = decl_file.read()
    decl_data = zlib.decompress(decl_bytes[8:])
    field_names, _ = _extract_field_definitions_from_bytes(decl_data)

    base = ["_msg_num", "timestamp_raw", "timestamp_us"]
    rest = sorted(str(fname) for fname in field_names.values())
    return [*base, *rest]


OutputFormat = Literal["csv", "json", "ndjson"]


VALID_EXTENSIONS = {".csv", ".json", ".ndjson"}


def extract(
    trp_path: str | Path,
    *,
    output: str | Path | None = None,
    format: OutputFormat | None = None,
) -> Path:
    """Extract RF measurements from TRP file.

    Args:
        trp_path: Path to the .trp file
        output: Output path (file or directory). Defaults to same directory as TRP file.
                If directory, uses TRP filename. If file with valid extension, uses that format.
        format: Output format ("csv", "json", or "ndjson"). Overrides extension if specified.

    Returns:
        Path to the output file.

    """
    trp_path = Path(trp_path)

    if output is None:
        fmt: OutputFormat = format or "csv"
        output_path = trp_path.with_suffix(f".{fmt}")
    else:
        output = Path(output)
        if output.is_dir():
            fmt = format or "csv"
            output_path = output / f"{trp_path.stem}.{fmt}"
        else:
            output.parent.mkdir(parents=True, exist_ok=True)
            if (
                output.suffix[1:] in ("csv", "json", "ndjson", "jsonl")
                and format is None
            ):
                output_path = output
                ext = output.suffix[1:]  # remove leading dot
                fmt = ext if ext in ("csv", "json", "ndjson", "jsonl") else "csv"  # type: ignore[assignment]
            else:
                fmt = format or "csv"
                output_path = trp_path.with_suffix(f".{fmt}")
    count = 0

    with ZipFile(trp_path, "r") as zf:
        if fmt == "csv":
            fieldnames = _compute_fieldnames_from_zip(zf)
            with output_path.open("w", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
                writer.writeheader()
                for record in _iter_records_from_zip(zf):
                    writer.writerow(record)
                    count += 1
        elif fmt == "json":
            records = list(_iter_records_from_zip(zf))
            count = len(records)
            with output_path.open("w") as f:
                json.dump(records, f, indent=2)
        else:  # jsonl
            with output_path.open("w") as f:
                for record in _iter_records_from_zip(zf):
                    f.write(json.dumps(record))
                    f.write("\n")
                    count += 1

    print(f"Exported {count} records to {output_path}")
    return output_path
