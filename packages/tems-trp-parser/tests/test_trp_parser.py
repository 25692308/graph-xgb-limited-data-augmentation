"""Tests for trp_parser module."""

from __future__ import annotations

import tempfile
import zipfile
from datetime import UTC, datetime
from pathlib import Path

import pytest

from tems_trp_parser.trp_parser import (
    ChannelInfo,
    DeviceInfo,
    TimeInfo,
    TRPMetadata,
    TRPParser,
)


class TestDataclasses:
    """Tests for dataclass initialization."""

    def test_device_info_defaults(self) -> None:
        """Test DeviceInfo has correct defaults."""
        device = DeviceInfo()
        assert device.manufacturer == ""
        assert device.model == ""
        assert device.os_name == ""
        assert device.imei == ""
        assert device.using_external_decoder is False
        assert device.supported_apps == []

    def test_channel_info_defaults(self) -> None:
        """Test ChannelInfo has correct defaults."""
        channel = ChannelInfo()
        assert channel.channel_id == ""
        assert channel.element_count == 0
        assert channel.log_size_bytes == 0

    def test_time_info_defaults(self) -> None:
        """Test TimeInfo has correct defaults."""
        time_info = TimeInfo()
        assert time_info.start_time is None
        assert time_info.stop_time is None
        assert time_info.timezone == ""
        assert time_info.utc_offset_minutes == 0

    def test_trp_metadata_defaults(self) -> None:
        """Test TRPMetadata has correct defaults."""
        metadata = TRPMetadata()
        assert metadata.guid == ""
        assert metadata.tags == []
        assert metadata.channels == []
        assert isinstance(metadata.device_info, DeviceInfo)
        assert isinstance(metadata.time_info, TimeInfo)


class TestTRPParserInit:
    """Tests for TRPParser initialization."""

    def test_file_not_found(self) -> None:
        """Test FileNotFoundError for non-existent file."""
        with pytest.raises(FileNotFoundError, match="TRP file not found"):
            TRPParser("/nonexistent/path/file.trp")

    def test_path_stored(self, tmp_path: Path) -> None:
        """Test path is stored correctly."""
        trp_file = tmp_path / "test.trp"
        # Create minimal zip file
        with zipfile.ZipFile(trp_file, "w") as zf:
            zf.writestr("dummy.txt", "test")

        parser = TRPParser(trp_file)
        assert parser.trp_path == trp_file

    def test_string_path(self, tmp_path: Path) -> None:
        """Test string path is converted to Path."""
        trp_file = tmp_path / "test.trp"
        with zipfile.ZipFile(trp_file, "w") as zf:
            zf.writestr("dummy.txt", "test")

        parser = TRPParser(str(trp_file))
        assert isinstance(parser.trp_path, Path)


class TestTRPParserContextManager:
    """Tests for TRPParser context manager."""

    def test_context_manager(self, tmp_path: Path) -> None:
        """Test context manager opens and closes file."""
        trp_file = tmp_path / "test.trp"
        with zipfile.ZipFile(trp_file, "w") as zf:
            zf.writestr("dummy.txt", "test")

        with TRPParser(trp_file) as parser:
            assert parser._zip is not None
        assert parser._zip is None

    def test_list_contents(self, tmp_path: Path) -> None:
        """Test listing archive contents."""
        trp_file = tmp_path / "test.trp"
        with zipfile.ZipFile(trp_file, "w") as zf:
            zf.writestr("file1.txt", "content1")
            zf.writestr("dir/file2.txt", "content2")

        with TRPParser(trp_file) as parser:
            contents = parser.list_contents()
            assert "file1.txt" in contents
            assert "dir/file2.txt" in contents

    def test_ensure_open_raises(self, tmp_path: Path) -> None:
        """Test _ensure_open raises when not in context."""
        trp_file = tmp_path / "test.trp"
        with zipfile.ZipFile(trp_file, "w") as zf:
            zf.writestr("dummy.txt", "test")

        parser = TRPParser(trp_file)
        with pytest.raises(RuntimeError, match="TRP file not open"):
            parser._ensure_open()


class TestTRPParserParsing:
    """Tests for TRPParser XML parsing."""

    def test_parse_empty_archive(self, tmp_path: Path) -> None:
        """Test parsing archive with no XML files."""
        trp_file = tmp_path / "test.trp"
        with zipfile.ZipFile(trp_file, "w") as zf:
            zf.writestr("dummy.txt", "test")

        with TRPParser(trp_file) as parser:
            metadata = parser.parse()
            assert metadata.guid == ""
            assert metadata.tags == []

    def test_parse_content_xml(self, tmp_path: Path) -> None:
        """Test parsing content.xml."""
        trp_file = tmp_path / "test.trp"
        content_xml = """<?xml version="1.0" encoding="utf-8"?>
        <Recording xmlns="http://schemas.ascom.com/TEMS/datacollection/serialization">
            <Identity>
                <Guid>test-guid-1234</Guid>
            </Identity>
            <Subject>Test Subject</Subject>
            <Tags>tag1;tag2;tag3</Tags>
        </Recording>
        """
        with zipfile.ZipFile(trp_file, "w") as zf:
            zf.writestr("trp/content.xml", content_xml)

        with TRPParser(trp_file) as parser:
            metadata = parser.parse()
            assert metadata.guid == "test-guid-1234"
            assert metadata.subject == "Test Subject"
            assert metadata.tags == ["tag1", "tag2", "tag3"]

    def test_parse_system_info_xml(self, tmp_path: Path) -> None:
        """Test parsing systeminformation.xml."""
        trp_file = tmp_path / "test.trp"
        sysinfo_xml = """<?xml version="1.0" encoding="utf-8"?>
        <SystemInformation xmlns="http://schemas.ascom.com/TEMS/datacollection/serialization">
            <Computer>
                <Manufacturer>Samsung</Manufacturer>
                <Model>Galaxy S21</Model>
            </Computer>
            <OperationSystem>
                <Caption>Android</Caption>
            </OperationSystem>
        </SystemInformation>
        """
        with zipfile.ZipFile(trp_file, "w") as zf:
            zf.writestr("trp/systeminformation.xml", sysinfo_xml)

        with TRPParser(trp_file) as parser:
            metadata = parser.parse()
            assert metadata.device_info.manufacturer == "Samsung"
            assert metadata.device_info.model == "Galaxy S21"
            assert metadata.device_info.os_name == "Android"


class TestTRPParserCDF:
    """Tests for CDF-related methods."""

    def test_get_cdf_paths(self, tmp_path: Path) -> None:
        """Test getting CDF file paths."""
        trp_file = tmp_path / "test.trp"
        with zipfile.ZipFile(trp_file, "w") as zf:
            zf.writestr("trp/providers/sp1/cdf/data.cdf", b"\x00" * 10)
            zf.writestr("trp/providers/sp1/cdf/declarations.cdf", b"\x00" * 10)
            zf.writestr("other/file.txt", "text")

        with TRPParser(trp_file) as parser:
            cdf_paths = parser.get_cdf_paths()
            assert len(cdf_paths) == 2
            assert all(p.endswith(".cdf") for p in cdf_paths)

    def test_get_channel_log_paths(self, tmp_path: Path) -> None:
        """Test getting channel log paths."""
        trp_file = tmp_path / "test.trp"
        with zipfile.ZipFile(trp_file, "w") as zf:
            zf.writestr("trp/providers/sp1/channels/ch1/channel.log", b"log")
            zf.writestr("trp/providers/sp1/channels/ch2/channel.log", b"log")

        with TRPParser(trp_file) as parser:
            log_paths = parser.get_channel_log_paths()
            assert len(log_paths) == 2
            assert all(p.endswith("channel.log") for p in log_paths)


class TestTRPParserExtract:
    """Tests for extraction methods."""

    def test_extract_to(self, tmp_path: Path) -> None:
        """Test extracting archive contents."""
        trp_file = tmp_path / "test.trp"
        with zipfile.ZipFile(trp_file, "w") as zf:
            zf.writestr("file1.txt", "content1")
            zf.writestr("subdir/file2.txt", "content2")

        output_dir = tmp_path / "output"
        with TRPParser(trp_file) as parser:
            result_path = parser.extract_to(output_dir)

        assert result_path == output_dir
        assert (output_dir / "file1.txt").exists()
        assert (output_dir / "subdir" / "file2.txt").exists()
        assert (output_dir / "file1.txt").read_text() == "content1"
