"""Tests for data models."""

from datetime import date

import pytest

from congress_cli.models import HouseTrade, NormalizedTrade, SenateTrade


class TestHouseTrade:
    """Tests for HouseTrade model."""

    def test_basic_parsing(self):
        """Test parsing a basic house trade."""
        data = {
            "representative": "Nancy Pelosi",
            "disclosure_date": "2024-01-15",
            "transaction_date": "2024-01-10",
            "ticker": "NVDA",
            "asset_description": "NVIDIA Corporation",
            "type": "purchase",
            "amount": "$15,001 - $50,000",
            "owner": "Spouse",
        }
        trade = HouseTrade(**data)
        assert trade.representative == "Nancy Pelosi"
        assert trade.ticker == "NVDA"
        assert trade.disclosure_date == date(2024, 1, 15)
        assert trade.type == "purchase"

    def test_date_formats(self):
        """Test various date formats."""
        # ISO format
        trade = HouseTrade(disclosure_date="2024-01-15")
        assert trade.disclosure_date == date(2024, 1, 15)

        # US format
        trade = HouseTrade(disclosure_date="01/15/2024")
        assert trade.disclosure_date == date(2024, 1, 15)

        # Short year format
        trade = HouseTrade(disclosure_date="01/15/24")
        assert trade.disclosure_date == date(2024, 1, 15)

    def test_ticker_cleaning(self):
        """Test ticker field cleaning."""
        assert HouseTrade(ticker="AAPL").ticker == "AAPL"
        assert HouseTrade(ticker="--").ticker is None
        assert HouseTrade(ticker="N/A").ticker is None
        assert HouseTrade(ticker="").ticker is None


class TestSenateTrade:
    """Tests for SenateTrade model."""

    def test_new_format_with_senator(self):
        """Test parsing new format with 'senator' field."""
        data = {
            "senator": "Tommy Tuberville",
            "transaction_date": "11/10/2020",
            "ticker": "NVDA",
            "asset_description": "NVIDIA Corporation",
            "type": "Purchase",
            "amount": "$15,001 - $50,000",
            "owner": "Self",
        }
        trade = SenateTrade(**data)
        assert trade.representative == "Tommy Tuberville"
        assert trade.senator == "Tommy Tuberville"
        assert trade.ticker == "NVDA"

    def test_legacy_format_with_names(self):
        """Test parsing legacy format with first_name/last_name."""
        data = {
            "first_name": "Tommy",
            "last_name": "Tuberville",
            "transaction_date": "2020-11-10",
            "ticker": "NVDA",
            "type": "Purchase",
        }
        trade = SenateTrade(**data)
        assert trade.representative == "Tommy Tuberville"

    def test_disclosure_date_fallback(self):
        """Test that disclosure_date falls back to transaction_date."""
        trade = SenateTrade(transaction_date="2024-01-15")
        assert trade.disclosure_date == date(2024, 1, 15)


class TestNormalizedTrade:
    """Tests for NormalizedTrade model."""

    def test_from_house(self):
        """Test creating normalized trade from house trade."""
        house_trade = HouseTrade(
            representative="Nancy Pelosi",
            disclosure_date="2024-01-15",
            ticker="NVDA",
            type="purchase",
            amount="$15,001 - $50,000",
            owner="Spouse",
        )
        normalized = NormalizedTrade.from_house(house_trade)
        assert normalized.member == "Nancy Pelosi"
        assert normalized.chamber == "house"
        assert normalized.transaction_type == "purchase"

    def test_from_senate(self):
        """Test creating normalized trade from senate trade."""
        senate_trade = SenateTrade(
            senator="Tommy Tuberville",
            transaction_date="2024-01-15",
            ticker="NVDA",
            type="Sale (Full)",
            amount="$15,001 - $50,000",
            owner="Self",
        )
        normalized = NormalizedTrade.from_senate(senate_trade)
        assert normalized.member == "Tommy Tuberville"
        assert normalized.chamber == "senate"
        assert normalized.transaction_type == "sale"

    def test_amount_midpoint(self):
        """Test amount midpoint extraction."""
        trade = NormalizedTrade(
            member="Test",
            chamber="house",
            asset_description="Test",
            transaction_type="purchase",
            amount="$15,001 - $50,000",
            owner="self",
        )
        assert trade.amount_midpoint() == 32500

        trade2 = NormalizedTrade(
            member="Test",
            chamber="house",
            asset_description="Test",
            transaction_type="purchase",
            amount="$1,000,001+",
            owner="self",
        )
        assert trade2.amount_midpoint() == 1000001

    def test_party_field(self):
        """Test that party field is optional and works correctly."""
        trade_with_party = NormalizedTrade(
            member="Test Member",
            chamber="house",
            party="D",
            asset_description="Test Asset",
            transaction_type="purchase",
            amount="$1,001 - $15,000",
            owner="self",
        )
        assert trade_with_party.party == "D"

        trade_without_party = NormalizedTrade(
            member="Test Member",
            chamber="senate",
            asset_description="Test Asset",
            transaction_type="sale",
            amount="$1,001 - $15,000",
            owner="self",
        )
        assert trade_without_party.party is None

    def test_display_ticker_with_ticker(self):
        """Test display_ticker returns actual ticker when available."""
        trade = NormalizedTrade(
            member="Test Member",
            chamber="house",
            ticker="NVDA",
            asset_description="NVIDIA Corporation",
            transaction_type="purchase",
            amount="$1,001 - $15,000",
            owner="self",
        )
        assert trade.display_ticker == "NVDA"

    def test_display_ticker_treasury(self):
        """Test display_ticker returns T-BILL for treasury assets."""
        trade = NormalizedTrade(
            member="Test Member",
            chamber="house",
            ticker=None,
            asset_description="US TREASURY BILLS",
            transaction_type="purchase",
            amount="$1,001 - $15,000",
            owner="self",
        )
        assert trade.display_ticker == "T-BILL"

    def test_display_ticker_private(self):
        """Test display_ticker returns PRIV for private investments."""
        trade = NormalizedTrade(
            member="Test Member",
            chamber="house",
            ticker=None,
            asset_description="COMMODORE CAPITAL DOMESTIC LP",
            transaction_type="sale",
            amount="$1,001 - $15,000",
            owner="self",
        )
        assert trade.display_ticker == "PRIV"

    def test_display_ticker_fund(self):
        """Test display_ticker returns FUND for mutual funds."""
        trade = NormalizedTrade(
            member="Test Member",
            chamber="house",
            ticker=None,
            asset_description="Vanguard Total Stock Market Index Fund",
            transaction_type="purchase",
            amount="$1,001 - $15,000",
            owner="self",
        )
        assert trade.display_ticker == "FUND"

    def test_display_ticker_fallback(self):
        """Test display_ticker falls back to first 8 chars for unknown assets."""
        trade = NormalizedTrade(
            member="Test Member",
            chamber="house",
            ticker=None,
            asset_description="Some Unknown Asset Type",
            transaction_type="sale",
            amount="$1,001 - $15,000",
            owner="self",
        )
        assert trade.display_ticker == "SOME UNK"
