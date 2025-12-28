"""Tests for Capitol Trades scraper parsing functions."""

import pytest

from congress_cli.capitoltrades import (
    _parse_amount,
    _parse_amount_value,
    _parse_date,
    _parse_member_info,
    _parse_ticker,
    _parse_transaction_type,
)


class TestParseAmount:
    """Tests for _parse_amount function."""

    def test_range_with_k(self):
        """Test parsing ranges with K suffix."""
        assert _parse_amount("1K–15K") == "$1,000 - $15,000"
        assert _parse_amount("15K–50K") == "$15,000 - $50,000"
        assert _parse_amount("50K–100K") == "$50,000 - $100,000"

    def test_range_with_m(self):
        """Test parsing ranges with M suffix."""
        assert _parse_amount("1M–5M") == "$1,000,000 - $5,000,000"

    def test_single_value(self):
        """Test parsing single values."""
        assert _parse_amount("1M+") == "$1,000,000+"

    def test_empty_or_none(self):
        """Test empty or None input."""
        assert _parse_amount("") == "Unknown"
        assert _parse_amount("  ") == "Unknown"

    def test_different_dash_types(self):
        """Test handling of different dash characters."""
        assert _parse_amount("15K-50K") == "$15,000 - $50,000"  # regular dash
        assert _parse_amount("15K–50K") == "$15,000 - $50,000"  # en-dash
        assert _parse_amount("15K—50K") == "$15,000 - $50,000"  # em-dash


class TestParseAmountValue:
    """Tests for _parse_amount_value function."""

    def test_k_suffix(self):
        """Test parsing K suffix."""
        assert _parse_amount_value("1K") == 1000
        assert _parse_amount_value("15K") == 15000
        assert _parse_amount_value("100K") == 100000

    def test_m_suffix(self):
        """Test parsing M suffix."""
        assert _parse_amount_value("1M") == 1000000
        assert _parse_amount_value("5M") == 5000000

    def test_plain_number(self):
        """Test parsing plain numbers."""
        assert _parse_amount_value("1000") == 1000
        assert _parse_amount_value("50,000") == 50000

    def test_with_dollar_sign(self):
        """Test parsing with dollar sign."""
        assert _parse_amount_value("$15K") == 15000
        assert _parse_amount_value("$1,000") == 1000


class TestParseDate:
    """Tests for _parse_date function."""

    def test_capitol_trades_format(self):
        """Test Capitol Trades format (DD Mon YYYY)."""
        from datetime import date
        assert _parse_date("25 Dec 2025") == date(2025, 12, 25)
        assert _parse_date("1 Jan 2024") == date(2024, 1, 1)

    def test_with_newline(self):
        """Test format with newline separator."""
        from datetime import date
        assert _parse_date("25 Dec\n2025") == date(2025, 12, 25)

    def test_iso_format(self):
        """Test ISO format."""
        from datetime import date
        assert _parse_date("2025-12-25") == date(2025, 12, 25)

    def test_us_format(self):
        """Test US date format."""
        from datetime import date
        assert _parse_date("12/25/2025") == date(2025, 12, 25)

    def test_empty(self):
        """Test empty input."""
        assert _parse_date("") is None
        assert _parse_date(None) is None


class TestParseMemberInfo:
    """Tests for _parse_member_info function."""

    def test_democrat_house(self):
        """Test parsing Democrat House member."""
        name, chamber, party = _parse_member_info("Nancy Pelosi\nDemocratHouseCA")
        assert name == "Nancy Pelosi"
        assert chamber == "house"
        assert party == "D"

    def test_republican_senate(self):
        """Test parsing Republican Senate member."""
        name, chamber, party = _parse_member_info("Tommy Tuberville\nRepublicanSenateAL")
        assert name == "Tommy Tuberville"
        assert chamber == "senate"
        assert party == "R"

    def test_independent(self):
        """Test parsing Independent member."""
        name, chamber, party = _parse_member_info("Bernie Sanders\nIndependentSenateVT")
        assert name == "Bernie Sanders"
        assert chamber == "senate"
        assert party == "I"

    def test_empty(self):
        """Test empty input."""
        name, chamber, party = _parse_member_info("")
        assert name == "Unknown"
        assert chamber == "unknown"
        assert party is None


class TestParseTicker:
    """Tests for _parse_ticker function."""

    def test_standard_ticker(self):
        """Test parsing standard ticker format."""
        desc, ticker = _parse_ticker("NVIDIA Corporation\nNVDA:US")
        assert desc == "NVIDIA Corporation"
        assert ticker == "NVDA"

    def test_no_ticker(self):
        """Test when no ticker is present."""
        desc, ticker = _parse_ticker("US TREASURY BILLS")
        assert desc == "US TREASURY BILLS"
        assert ticker is None

    def test_na_ticker(self):
        """Test N/A ticker."""
        desc, ticker = _parse_ticker("Some Asset\nN/A")
        assert desc == "Some Asset"
        assert ticker is None

    def test_empty(self):
        """Test empty input."""
        desc, ticker = _parse_ticker("")
        assert desc == "Unknown"
        assert ticker is None


class TestParseTransactionType:
    """Tests for _parse_transaction_type function."""

    def test_buy(self):
        """Test parsing buy transactions."""
        assert _parse_transaction_type("Buy") == "purchase"
        assert _parse_transaction_type("BUY") == "purchase"
        assert _parse_transaction_type("Purchase") == "purchase"

    def test_sell(self):
        """Test parsing sell transactions."""
        assert _parse_transaction_type("Sell") == "sale"
        assert _parse_transaction_type("SELL") == "sale"
        assert _parse_transaction_type("Sale") == "sale"

    def test_exchange(self):
        """Test parsing exchange transactions."""
        assert _parse_transaction_type("Exchange") == "exchange"

    def test_unknown(self):
        """Test unknown transaction types."""
        assert _parse_transaction_type("Unknown") == "unknown"
        assert _parse_transaction_type("") == "unknown"
