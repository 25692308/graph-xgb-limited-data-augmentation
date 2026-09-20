"""Tests for constants module."""

from __future__ import annotations

from tems_trp_parser.constants import (
    ALL_FIELD_IDS,
    SIGNED_KEYWORDS,
)


class TestFieldIds:
    """Tests for field ID mappings."""

    def test_all_field_ids_not_empty(self) -> None:
        """Test ALL_FIELD_IDS contains entries."""
        assert len(ALL_FIELD_IDS) > 0

    def test_field_names_are_strings(self) -> None:
        """Test all field names are non-empty strings."""
        for field_id, name in ALL_FIELD_IDS.items():
            assert isinstance(field_id, int)
            assert isinstance(name, str)
            assert len(name) > 0


class TestKeywords:
    """Tests for keyword lists."""

    def test_signed_keywords_not_empty(self) -> None:
        """Test SIGNED_KEYWORDS contains entries."""
        assert len(SIGNED_KEYWORDS) > 0

    def test_signed_keywords_lowercase(self) -> None:
        """Test all signed keywords are lowercase."""
        for kw in SIGNED_KEYWORDS:
            assert kw == kw.lower()

    def test_signed_keywords_contain_rf_terms(self) -> None:
        """Test SIGNED_KEYWORDS includes key RF measurement terms."""
        assert "rsrp" in SIGNED_KEYWORDS
        assert "rsrq" in SIGNED_KEYWORDS
        assert "rssi" in SIGNED_KEYWORDS
        assert "sinr" in SIGNED_KEYWORDS
        assert "pathloss" in SIGNED_KEYWORDS
        assert "referencesignalpower" in SIGNED_KEYWORDS


class TestSpecificFields:
    """Tests for specific field mappings."""

    def test_lte_serving_cell_fields(self) -> None:
        """Test LTE serving cell fields are mapped."""
        assert 6317 in ALL_FIELD_IDS  # RSRP
        assert "Rsrp" in ALL_FIELD_IDS[6317]
        assert 6309 in ALL_FIELD_IDS  # RSRQ
        assert "Rsrq" in ALL_FIELD_IDS[6309]

    def test_lte_pathloss_and_ref_power(self) -> None:
        """Test Pathloss and ReferenceSignalPower are mapped."""
        assert 6989 in ALL_FIELD_IDS
        assert "Pathloss" in ALL_FIELD_IDS[6989]
        assert 7674 in ALL_FIELD_IDS
        assert "ReferenceSignalPower" in ALL_FIELD_IDS[7674]

    def test_mrdc_fields(self) -> None:
        """Test MRDC (5G NR) fields are mapped."""
        assert 3372 in ALL_FIELD_IDS  # MRDC RSRP
        assert 3308 in ALL_FIELD_IDS  # MRDC RSRQ
        assert 3500 in ALL_FIELD_IDS  # MRDC SINR

    def test_wifi_fields(self) -> None:
        """Test WiFi fields are mapped."""
        assert 2359 in ALL_FIELD_IDS  # WiFi RSSI
        assert 2743 in ALL_FIELD_IDS  # WiFi Channel

    def test_location_fields(self) -> None:
        """Test Location/GPS fields are mapped."""
        assert 545 in ALL_FIELD_IDS  # Latitude
        assert 544 in ALL_FIELD_IDS  # Longitude
        assert 543 in ALL_FIELD_IDS  # Altitude
