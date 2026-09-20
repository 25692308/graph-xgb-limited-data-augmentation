"""TEMS TRP File Parser.

Parse TEMS Pocket TRP (Trace Recording Packet) RF log files.
TRP files are ZIP-based OPC (Open Packaging Conventions) packages containing
XML metadata and binary CDF (Channel Data Format) measurement data.

Note: Full CDF binary data parsing requires TEMS Investigation or
proprietary tools. This parser extracts available metadata and
supported XML content.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
import zlib
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, ClassVar
from zipfile import ZipFile


@dataclass
class DeviceInfo:
    """Device information from system and service provider XML."""

    manufacturer: str = ""
    model: str = ""
    os_name: str = ""
    os_version: str = ""
    imei: str = ""
    imsi: str = ""
    msisdn: str = ""
    firmware_revision: str = ""
    diagnostic_revision: str = ""
    build_date: str = ""
    build_version: str = ""
    label: str = ""
    using_external_decoder: bool = False
    supported_apps: list[str] = field(default_factory=list)


@dataclass
class ChannelInfo:
    """Channel information from service provider channel XML."""

    channel_id: str = ""
    instance_guid: str = ""
    category: str = ""
    producer: str = ""
    element_count: int = 0
    log_size_bytes: int = 0


@dataclass
class TimeInfo:
    """Recording time information."""

    start_time: datetime | None = None
    stop_time: datetime | None = None
    timezone: str = ""
    utc_offset_minutes: int = 0


@dataclass
class TRPMetadata:
    """Complete TRP file metadata."""

    # Identification
    guid: str = ""
    subject: str = ""
    description: str = ""
    tags: list[str] = field(default_factory=list)

    # Probe info
    probe_identity: str = ""
    probe_company: str = ""
    probe_family: str = ""
    probe_version: str = ""
    core_version: str = ""
    subsystem: str = ""

    # Time
    time_info: TimeInfo = field(default_factory=TimeInfo)

    # Device
    device_info: DeviceInfo = field(default_factory=DeviceInfo)

    # Channels
    channels: list[ChannelInfo] = field(default_factory=list)

    # Status
    status: str = ""
    creator: str = ""


class TRPParser:
    """Parser for TEMS TRP (Trace Recording Packet) files.

    TRP files are ZIP-based packages containing:
    - XML metadata files (content.xml, systeminformation.xml, etc.)
    - Binary CDF data files (data.cdf, declarations.cdf, lookuptables.cdf)
    - Channel log files (channel.log)

    This parser extracts metadata and supported content.
    Full binary CDF parsing requires proprietary TEMS tools.
    """

    # XML namespaces used in TRP files
    NAMESPACES: ClassVar[dict[str, str]] = {
        "tems": "http://schemas.ascom.com/TEMS/datacollection/serialization",
        "xsi": "http://www.w3.org/2001/XMLSchema-instance",
        "sys": "http://schemas.datacontract.org/2004/07/System",
        "arr": "http://schemas.microsoft.com/2003/10/Serialization/Arrays",
    }

    def __init__(self, trp_path: str | Path) -> None:
        """Initialize parser with TRP file path.

        Args:
            trp_path: Path to the .trp file

        """
        self.trp_path = Path(trp_path)
        if not self.trp_path.exists():
            msg = f"TRP file not found: {self.trp_path}"
            raise FileNotFoundError(msg)

        self._zip: ZipFile | None = None
        self._metadata: TRPMetadata | None = None

    def __enter__(self) -> TRPParser:
        """Context manager entry."""
        self._zip = ZipFile(self.trp_path, "r")
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Context manager exit."""
        if self._zip:
            self._zip.close()
            self._zip = None

    def _ensure_open(self) -> ZipFile:
        """Ensure ZIP file is open."""
        if self._zip is None:
            msg = "TRP file not open. Use 'with TRPParser(path) as parser:'"
            raise RuntimeError(msg)
        return self._zip

    def list_contents(self) -> list[str]:
        """List all files in the TRP archive.

        Returns:
            List of file paths in the archive

        """
        zf = self._ensure_open()
        return zf.namelist()

    def _read_xml(self, path: str) -> ET.Element | None:
        """Read and parse XML file from archive.

        Args:
            path: Path within the archive

        Returns:
            Parsed XML root element or None if not found

        """
        zf = self._ensure_open()
        try:
            with zf.open(path) as f:
                content = f.read()
                return ET.fromstring(content)
        except (KeyError, ET.ParseError):
            return None

    def _get_text(self, elem: ET.Element | None, tag: str) -> str:
        """Get text content of child element.

        Args:
            elem: Parent element
            tag: Child tag name (without namespace)

        Returns:
            Text content or empty string

        """
        if elem is None:
            return ""

        # Try with namespace
        child = elem.find(f"tems:{tag}", self.NAMESPACES)
        if child is None:
            # Try without namespace
            child = elem.find(tag)
        if child is None:
            # Try with wildcard namespace
            child = elem.find(f".//{{{self.NAMESPACES['tems']}}}{tag}")

        return (child.text or "").strip() if child is not None else ""

    def _parse_version(self, elem: ET.Element | None) -> str:
        """Parse version element to string.

        Args:
            elem: Version element with _Major, _Minor, _Build, _Revision children

        Returns:
            Version string like "25.1.0.79937"

        """
        if elem is None:
            return ""

        major = elem.find(".//sys:_Major", self.NAMESPACES)
        minor = elem.find(".//sys:_Minor", self.NAMESPACES)
        build = elem.find(".//sys:_Build", self.NAMESPACES)
        revision = elem.find(".//sys:_Revision", self.NAMESPACES)

        parts = []
        for part in [major, minor, build, revision]:
            if part is not None and part.text:
                val = int(part.text)
                if val >= 0:
                    parts.append(str(val))

        return ".".join(parts) if parts else ""

    def _parse_datetime(self, time_str: str) -> datetime | None:
        """Parse ISO datetime string.

        Args:
            time_str: ISO format datetime string

        Returns:
            Parsed datetime or None

        """
        if not time_str:
            return None

        # Handle various ISO formats
        formats = [
            "%Y-%m-%dT%H:%M:%S.%fZ",
            "%Y-%m-%dT%H:%M:%SZ",
            "%Y-%m-%dT%H:%M:%S.%f",
            "%Y-%m-%dT%H:%M:%S",
        ]

        for fmt in formats:
            try:
                dt = datetime.strptime(time_str, fmt)
                return dt.replace(tzinfo=UTC)
            except ValueError:
                continue

        return None

    def _parse_content_xml(self) -> None:
        """Parse trp/content.xml for main metadata."""
        root = self._read_xml("trp/content.xml")
        if root is None:
            return

        metadata = self._metadata
        if metadata is None:
            return

        # Identity
        identity = root.find(".//tems:Identity/tems:Guid", self.NAMESPACES)
        if identity is not None and identity.text:
            metadata.guid = identity.text

        # Subject & Description
        metadata.subject = self._get_text(root, "Subject")
        metadata.description = self._get_text(root, "Description")

        # Tags
        tags_text = self._get_text(root, "Tags")
        if tags_text:
            metadata.tags = [t.strip() for t in tags_text.split(";") if t.strip()]

        # Probe info
        probe = root.find(".//tems:Probe", self.NAMESPACES)
        if probe is not None:
            metadata.probe_identity = self._get_text(probe, "ProbeIdentity")
            metadata.probe_company = self._get_text(probe, "Company")
            metadata.probe_family = self._get_text(probe, "Family")
            metadata.subsystem = self._get_text(probe, "Subsystem")

            version_elem = probe.find("tems:Version", self.NAMESPACES)
            metadata.probe_version = self._parse_version(version_elem)

            core_version_elem = probe.find("tems:CoreVersion", self.NAMESPACES)
            metadata.core_version = self._parse_version(core_version_elem)

        # Time info
        time_elem = root.find(".//tems:Time", self.NAMESPACES)
        if time_elem is not None:
            start_time_elem = time_elem.find("tems:StartTime", self.NAMESPACES)
            if start_time_elem is not None:
                time_str = self._get_text(start_time_elem, "Time")
                metadata.time_info.start_time = self._parse_datetime(time_str)
                metadata.time_info.timezone = self._get_text(
                    start_time_elem, "TimeZoneIdentifier"
                )
                offset_str = self._get_text(start_time_elem, "UtcOffset")
                if offset_str:
                    metadata.time_info.utc_offset_minutes = int(offset_str)

            stop_time_elem = time_elem.find("tems:StopTime", self.NAMESPACES)
            if stop_time_elem is not None:
                time_str = self._get_text(stop_time_elem, "Time")
                metadata.time_info.stop_time = self._parse_datetime(time_str)

        # Status
        status_elem = root.find(".//tems:Status/tems:Value", self.NAMESPACES)
        if status_elem is not None and status_elem.text:
            metadata.status = status_elem.text

        # Creator
        creator_elem = root.find(".//tems:Creator/tems:UserName", self.NAMESPACES)
        if creator_elem is not None and creator_elem.text:
            metadata.creator = creator_elem.text

    def _parse_system_info_xml(self) -> None:
        """Parse trp/systeminformation.xml for device info."""
        root = self._read_xml("trp/systeminformation.xml")
        if root is None:
            return

        metadata = self._metadata
        if metadata is None:
            return

        device = metadata.device_info

        # Computer info
        computer = root.find(".//tems:Computer", self.NAMESPACES)
        if computer is not None:
            device.manufacturer = self._get_text(computer, "Manufacturer")
            device.model = self._get_text(computer, "Model")

        # OS info
        os_elem = root.find(".//tems:OperationSystem", self.NAMESPACES)
        if os_elem is not None:
            device.os_name = self._get_text(os_elem, "Caption")
            version_elem = os_elem.find("tems:Version", self.NAMESPACES)
            device.os_version = self._parse_version(version_elem)

    def _find_provider_root(self) -> str | None:
        """Find the root directory for the service provider."""
        zf = self._ensure_open()
        # Look for serviceprovider.xml
        for name in zf.namelist():
            if name.endswith("/serviceprovider.xml"):
                return str(Path(name).parent)
        return None

    def _parse_service_provider_xml(self) -> None:
        """Parse service provider XML for device details."""
        provider_root = self._find_provider_root()
        if not provider_root:
            return

        xml_path = f"{provider_root}/serviceprovider.xml"
        root = self._read_xml(xml_path)
        if root is None:
            return

        metadata = self._metadata
        if metadata is None:
            return

        device = metadata.device_info

        # Parse properties
        properties = root.findall(".//tems:Property", self.NAMESPACES)
        for prop in properties:
            name_elem = prop.find("tems:Name", self.NAMESPACES)
            value_elem = prop.find("tems:Value", self.NAMESPACES)

            if name_elem is None or name_elem.text is None:
                continue

            name = name_elem.text
            value = (value_elem.text or "").strip() if value_elem is not None else ""

            match name:
                case "IMEI":
                    device.imei = value
                case "IMSI":
                    device.imsi = value
                case "MSISDN":
                    device.msisdn = value
                case "Revision":
                    device.firmware_revision = value
                case "DiagnosticRevision":
                    device.diagnostic_revision = value
                case "BuildDate":
                    device.build_date = value
                case "BuildVersion":
                    device.build_version = value
                case "Label":
                    device.label = value
                case "UsingExternalDecoder":
                    device.using_external_decoder = value.lower() == "yes"
                case "OnDeviceSupportedApk":
                    # Parse array of strings
                    if value_elem is not None:
                        strings = value_elem.findall(".//arr:string", self.NAMESPACES)
                        device.supported_apps = [s.text for s in strings if s.text]

    def _parse_channels(self) -> None:
        """Parse channel information from service provider channel XMLs."""
        zf = self._ensure_open()
        metadata = self._metadata
        if metadata is None:
            return

        # Find all channel directories
        provider_root = self._find_provider_root()
        if not provider_root:
            return

        channel_dirs = set()
        channels_root = f"{provider_root}/channels"

        for name in zf.namelist():
            if name.startswith(channels_root) and "/ch" in name:
                # Extract channel ID from path like ".../channels/ch123/..."
                try:
                    rel_path = name[len(channels_root) + 1 :]  # Remove root prefix
                    parts = rel_path.split("/")
                    if parts:
                        ch_dir = parts[0]  # First part is channel dir e.g. "ch1"
                        if ch_dir.startswith("ch"):
                            channel_dirs.add(ch_dir)
                except IndexError:
                    continue

        for ch_id in sorted(channel_dirs):
            ch_info = ChannelInfo(channel_id=ch_id)

            # Parse channel XML
            xml_path = f"{channels_root}/{ch_id}/serviceproviderchannel.xml"
            root = self._read_xml(xml_path)
            if root is not None:
                properties = root.findall(".//tems:Property", self.NAMESPACES)
                for prop in properties:
                    name_elem = prop.find("tems:Name", self.NAMESPACES)
                    value_elem = prop.find("tems:Value", self.NAMESPACES)

                    if name_elem is None or name_elem.text is None:
                        continue

                    name = name_elem.text

                    match name:
                        case "ElementCount":
                            if value_elem is not None and value_elem.text:
                                ch_info.element_count = int(value_elem.text)
                        case "ChannelCategory":
                            val_text = (
                                value_elem.find("tems:Value", self.NAMESPACES)
                                if value_elem is not None
                                else None
                            )
                            if val_text is not None and val_text.text:
                                ch_info.category = val_text.text
                        case "InstanceIdentity":
                            guid = (
                                value_elem.find("tems:Guid", self.NAMESPACES)
                                if value_elem is not None
                                else None
                            )
                            if guid is not None and guid.text:
                                ch_info.instance_guid = guid.text
                        case "ProducerIdentity":
                            val_text = (
                                value_elem.find("tems:Value", self.NAMESPACES)
                                if value_elem is not None
                                else None
                            )
                            if val_text is not None and val_text.text:
                                ch_info.producer = val_text.text

            # Get log file size
            log_path = f"{channels_root}/{ch_id}/channel.log"
            try:
                info = zf.getinfo(log_path)
                ch_info.log_size_bytes = info.file_size
            except KeyError:
                pass

            metadata.channels.append(ch_info)

    def parse(self) -> TRPMetadata:
        """Parse the TRP file and extract all available metadata.

        Returns:
            TRPMetadata object containing parsed information

        """
        self._metadata = TRPMetadata()

        self._parse_content_xml()
        self._parse_system_info_xml()
        self._parse_service_provider_xml()
        self._parse_channels()

        return self._metadata

    def extract_to(self, output_dir: str | Path) -> Path:
        """Extract all files from TRP archive to directory.

        Args:
            output_dir: Target directory for extraction

        Returns:
            Path to the extraction directory

        """
        zf = self._ensure_open()
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        zf.extractall(output_path)
        return output_path

    def try_decompress_cdf(self, cdf_path: str) -> bytes | None:
        """Attempt to decompress a CDF file (experimental).

        CDF files are zlib compressed. This extracts the raw decompressed
        bytes but does not parse the proprietary format.

        Args:
            cdf_path: Path to CDF file within the archive

        Returns:
            Decompressed bytes or None if decompression fails

        """
        zf = self._ensure_open()
        try:
            with zf.open(cdf_path) as f:
                # Skip first 8 bytes (header) and try zlib decompress
                content = f.read()
                # CDF files start with 8 null bytes then zlib stream
                if content[:8] == b"\x00" * 8:
                    return zlib.decompress(content[8:])
                # Or try direct decompression
                return zlib.decompress(content)
        except (KeyError, zlib.error):
            return None

    def get_cdf_paths(self) -> list[str]:
        """Get paths to all CDF data files in the archive.

        Returns:
            List of CDF file paths

        """
        zf = self._ensure_open()
        return [name for name in zf.namelist() if name.endswith(".cdf")]

    def get_channel_log_paths(self) -> list[str]:
        """Get paths to all channel log files in the archive.

        Returns:
            List of channel log file paths

        """
        zf = self._ensure_open()
        return [name for name in zf.namelist() if name.endswith("channel.log")]


def parse(trp_path: str | Path) -> TRPMetadata:
    """Parse TRP file and extract metadata.

    Args:
        trp_path: Path to the .trp file

    Returns:
        TRPMetadata object containing device info, time info, channels, etc.

    """
    with TRPParser(trp_path) as parser:
        return parser.parse()
