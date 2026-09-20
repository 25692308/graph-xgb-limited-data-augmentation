"""Tests for extract module."""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from tems_trp_parser.extract import (
    decode_zigzag,
    extract_value,
    iter_length_prefixed_messages,
    parse_all_fields,
    parse_field,
    read_varint,
    try_read_varint,
)


class TestReadVarint:
    """Tests for read_varint function."""

    def test_single_byte(self) -> None:
        """Test reading single-byte varint."""
        data = bytes([0x01])
        value, pos = read_varint(data, 0)
        assert value == 1
        assert pos == 1

    def test_zero(self) -> None:
        """Test reading zero varint."""
        data = bytes([0x00])
        value, pos = read_varint(data, 0)
        assert value == 0
        assert pos == 1

    def test_multi_byte(self) -> None:
        """Test reading multi-byte varint (300 = 0xAC 0x02)."""
        data = bytes([0xAC, 0x02])
        value, pos = read_varint(data, 0)
        assert value == 300
        assert pos == 2

    def test_large_value(self) -> None:
        """Test reading large varint."""
        # 150 = 0x96 0x01
        data = bytes([0x96, 0x01])
        value, pos = read_varint(data, 0)
        assert value == 150
        assert pos == 2

    def test_with_offset(self) -> None:
        """Test reading varint from non-zero position."""
        data = bytes([0xFF, 0xFF, 0x01])
        value, pos = read_varint(data, 2)
        assert value == 1
        assert pos == 3


class TestDecodeZigzag:
    """Tests for decode_zigzag function."""

    def test_zero(self) -> None:
        """Test decoding zero."""
        assert decode_zigzag(0) == 0

    def test_positive_one(self) -> None:
        """Test decoding 1 -> -1."""
        assert decode_zigzag(1) == -1

    def test_positive_two(self) -> None:
        """Test decoding 2 -> 1."""
        assert decode_zigzag(2) == 1

    def test_positive_three(self) -> None:
        """Test decoding 3 -> -2."""
        assert decode_zigzag(3) == -2

    def test_large_positive(self) -> None:
        """Test decoding large positive."""
        # 200 encoded as zigzag = 400
        assert decode_zigzag(400) == 200

    def test_large_negative(self) -> None:
        """Test decoding large negative."""
        # -100 encoded as zigzag = 199
        assert decode_zigzag(199) == -100


class TestParseField:
    """Tests for parse_field function."""

    def test_varint_field(self) -> None:
        """Test parsing varint field (wire type 0)."""
        # Field 1, wire type 0, value 150
        data = bytes([0x08, 0x96, 0x01])
        result = parse_field(data, 0)
        assert result is not None
        field_num, wire_type, value, pos = result
        assert field_num == 1
        assert wire_type == 0
        assert value == 150
        assert pos == 3

    def test_length_delimited_field(self) -> None:
        """Test parsing length-delimited field (wire type 2)."""
        # Field 2, wire type 2, length 3, data "abc"
        data = bytes([0x12, 0x03, 0x61, 0x62, 0x63])
        result = parse_field(data, 0)
        assert result is not None
        field_num, wire_type, value, pos = result
        assert field_num == 2
        assert wire_type == 2
        assert value == b"abc"
        assert pos == 5

    def test_64bit_field(self) -> None:
        """Test parsing 64-bit field (wire type 1)."""
        # Field 1, wire type 1, 8 bytes
        data = bytes([0x09, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0xF0, 0x3F])
        result = parse_field(data, 0)
        assert result is not None
        field_num, wire_type, value, pos = result
        assert field_num == 1
        assert wire_type == 1
        assert len(value) == 8
        assert pos == 9

    def test_32bit_field(self) -> None:
        """Test parsing 32-bit field (wire type 5)."""
        # Field 1, wire type 5, 4 bytes
        data = bytes([0x0D, 0x00, 0x00, 0x80, 0x3F])
        result = parse_field(data, 0)
        assert result is not None
        field_num, wire_type, value, pos = result
        assert field_num == 1
        assert wire_type == 5
        assert len(value) == 4
        assert pos == 5

    def test_empty_data(self) -> None:
        """Test parsing empty data returns None."""
        result = parse_field(b"", 0)
        assert result is None

    def test_truncated_data(self) -> None:
        """Test parsing truncated data returns None."""
        # Length-delimited claiming 10 bytes but only 3 available
        data = bytes([0x12, 0x0A, 0x61, 0x62, 0x63])
        result = parse_field(data, 0)
        assert result is None


class TestParseAllFields:
    """Tests for parse_all_fields function."""

    def test_multiple_fields(self) -> None:
        """Test parsing multiple fields."""
        # Field 1 = 1, Field 2 = 2
        data = bytes([0x08, 0x01, 0x10, 0x02])
        fields = parse_all_fields(data)
        assert len(fields) == 2
        assert fields[0] == (1, 0, 1)
        assert fields[1] == (2, 0, 2)

    def test_empty_data(self) -> None:
        """Test parsing empty data."""
        fields = parse_all_fields(b"")
        assert fields == []


class TestExtractValue:
    """Tests for extract_value function."""

    def test_varint_unsigned(self) -> None:
        """Test extracting unsigned varint."""
        value = extract_value(0, 100, signed=False)
        assert value == 100

    def test_varint_signed(self) -> None:
        """Test extracting signed varint (zigzag)."""
        # zigzag(199) = -100
        value = extract_value(0, 199, signed=True)
        assert value == -100

    def test_double(self) -> None:
        """Test extracting double (wire type 1)."""
        import struct

        raw = struct.pack("<d", 3.14159)
        value = extract_value(1, raw)
        assert value is not None
        assert abs(value - 3.14159) < 0.00001

    def test_float(self) -> None:
        """Test extracting float (wire type 5)."""
        import struct

        raw = struct.pack("<f", 1.5)
        value = extract_value(5, raw)
        assert value is not None
        assert abs(value - 1.5) < 0.001

    def test_string(self) -> None:
        """Test extracting string (wire type 2)."""
        value = extract_value(2, b"hello")
        assert value == "hello"

    def test_invalid_string(self) -> None:
        """Test extracting invalid UTF-8 returns hex string."""
        # 0xFF 0xFE is invalid UTF-8 sequence
        value = extract_value(2, bytes([0xFF, 0xFE]))
        assert value == "0xfffe"


class TestTryReadVarint:
    """Tests for try_read_varint function."""

    def test_complete_single_byte(self) -> None:
        """Test reading complete single-byte varint."""
        buf = bytearray([0x01])
        result = try_read_varint(buf)
        assert result == (1, 1)

    def test_complete_multi_byte(self) -> None:
        """Test reading complete multi-byte varint (300 = 0xAC 0x02)."""
        buf = bytearray([0xAC, 0x02])
        result = try_read_varint(buf)
        assert result == (300, 2)

    def test_incomplete_varint(self) -> None:
        """Test incomplete varint returns None."""
        # 0x80 has continuation bit set but no next byte
        buf = bytearray([0x80])
        result = try_read_varint(buf)
        assert result is None

    def test_incomplete_multi_byte(self) -> None:
        """Test incomplete multi-byte varint returns None."""
        # First byte of 300 without second byte
        buf = bytearray([0xAC])
        result = try_read_varint(buf)
        assert result is None

    def test_empty_buffer(self) -> None:
        """Test empty buffer returns None."""
        buf = bytearray()
        result = try_read_varint(buf)
        assert result is None

    def test_with_offset(self) -> None:
        """Test reading from non-zero position."""
        buf = bytearray([0xFF, 0xFF, 0x01])
        result = try_read_varint(buf, pos=2)
        assert result == (1, 3)

    def test_varint_too_long_raises(self) -> None:
        """Test that varint > 10 bytes raises ValueError."""
        # 11 bytes with continuation bits
        buf = bytearray([0x80] * 11)
        with pytest.raises(ValueError, match="varint too long"):
            try_read_varint(buf)


class TestIterLengthPrefixedMessages:
    """Tests for iter_length_prefixed_messages function."""

    def test_single_message(self) -> None:
        """Test extracting single length-prefixed message."""
        # Length 3, then "abc"
        chunks = [bytes([0x03, 0x61, 0x62, 0x63])]
        messages = list(iter_length_prefixed_messages(iter(chunks)))
        assert messages == [b"abc"]

    def test_multiple_messages(self) -> None:
        """Test extracting multiple messages."""
        # Message 1: length 2, "ab"; Message 2: length 2, "cd"
        chunks = [bytes([0x02, 0x61, 0x62, 0x02, 0x63, 0x64])]
        messages = list(iter_length_prefixed_messages(iter(chunks)))
        assert messages == [b"ab", b"cd"]

    def test_message_across_chunks(self) -> None:
        """Test message split across multiple chunks."""
        # Length 4, then "abcd" split across chunks
        chunk1 = bytes([0x04, 0x61, 0x62])  # length + "ab"
        chunk2 = bytes([0x63, 0x64])  # "cd"
        messages = list(iter_length_prefixed_messages(iter([chunk1, chunk2])))
        assert messages == [b"abcd"]

    def test_length_across_chunks(self) -> None:
        """Test varint length split across chunks."""
        # Multi-byte length (300 = 0xAC 0x02) split
        chunk1 = bytes([0xAC])  # first byte of length
        chunk2 = bytes([0x02]) + b"x" * 300  # second byte + data
        messages = list(iter_length_prefixed_messages(iter([chunk1, chunk2])))
        assert len(messages) == 1
        assert len(messages[0]) == 300

    def test_zero_length_stops(self) -> None:
        """Test that zero length stops iteration."""
        chunks = [bytes([0x02, 0x61, 0x62, 0x00, 0x02, 0x63, 0x64])]
        messages = list(iter_length_prefixed_messages(iter(chunks)))
        assert messages == [b"ab"]  # stops at zero length

    def test_empty_chunks(self) -> None:
        """Test with empty chunks."""
        messages = list(iter_length_prefixed_messages(iter([])))
        assert messages == []

    def test_message_too_large_raises(self) -> None:
        """Test that message exceeding max_msg_len raises."""
        # Length claiming 1000 bytes
        chunks = [bytes([0xE8, 0x07])]  # varint for 1000
        with pytest.raises(ValueError, match="message too large"):
            list(iter_length_prefixed_messages(iter(chunks), max_msg_len=100))
