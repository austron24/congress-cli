"""Tests for data fetching and filtering."""

from datetime import date, timedelta

import pytest

from congress_cli.data import filter_trades
from congress_cli.models import NormalizedTrade


def make_trade(
    member: str = "Test Member",
    chamber: str = "house",
    disclosure_date: date = None,
    ticker: str = "TEST",
    transaction_type: str = "purchase",
    amount: str = "$15,001 - $50,000",
) -> NormalizedTrade:
    """Helper to create test trades."""
    return NormalizedTrade(
        member=member,
        chamber=chamber,
        disclosure_date=disclosure_date or date.today(),
        ticker=ticker,
        asset_description="Test Asset",
        transaction_type=transaction_type,
        amount=amount,
        owner="self",
    )


class TestFilterTrades:
    """Tests for filter_trades function."""

    def test_filter_by_days(self):
        """Test filtering by number of days."""
        today = date.today()
        trades = [
            make_trade(disclosure_date=today),
            make_trade(disclosure_date=today - timedelta(days=5)),
            make_trade(disclosure_date=today - timedelta(days=15)),
            make_trade(disclosure_date=today - timedelta(days=40)),
        ]

        result = filter_trades(trades, days=7)
        assert len(result) == 2

        result = filter_trades(trades, days=30)
        assert len(result) == 3

        result = filter_trades(trades, days=60)
        assert len(result) == 4

    def test_filter_by_ticker(self):
        """Test filtering by ticker symbol."""
        trades = [
            make_trade(ticker="AAPL"),
            make_trade(ticker="NVDA"),
            make_trade(ticker="AAPL"),
            make_trade(ticker="MSFT"),
        ]

        result = filter_trades(trades, ticker="AAPL")
        assert len(result) == 2
        assert all(t.ticker == "AAPL" for t in result)

        # Test case insensitivity
        result = filter_trades(trades, ticker="aapl")
        assert len(result) == 2

    def test_filter_by_member(self):
        """Test filtering by member name (fuzzy)."""
        trades = [
            make_trade(member="Nancy Pelosi"),
            make_trade(member="Tommy Tuberville"),
            make_trade(member="Paul Pelosi Jr"),
        ]

        result = filter_trades(trades, member="Pelosi")
        assert len(result) == 2

        result = filter_trades(trades, member="pelosi")  # case insensitive
        assert len(result) == 2

        result = filter_trades(trades, member="Tommy")
        assert len(result) == 1

    def test_filter_by_transaction_type(self):
        """Test filtering by transaction type."""
        trades = [
            make_trade(transaction_type="purchase"),
            make_trade(transaction_type="sale"),
            make_trade(transaction_type="purchase"),
        ]

        result = filter_trades(trades, transaction_type="purchase")
        assert len(result) == 2

        result = filter_trades(trades, transaction_type="buy")
        assert len(result) == 2

        result = filter_trades(trades, transaction_type="sell")
        assert len(result) == 1

    def test_combined_filters(self):
        """Test combining multiple filters."""
        today = date.today()
        trades = [
            make_trade(member="Nancy Pelosi", ticker="AAPL", disclosure_date=today),
            make_trade(member="Nancy Pelosi", ticker="NVDA", disclosure_date=today),
            make_trade(member="Tommy Tuberville", ticker="AAPL", disclosure_date=today),
            make_trade(member="Nancy Pelosi", ticker="AAPL", disclosure_date=today - timedelta(days=60)),
        ]

        result = filter_trades(trades, days=30, member="Pelosi", ticker="AAPL")
        assert len(result) == 1
        assert result[0].member == "Nancy Pelosi"
        assert result[0].ticker == "AAPL"
