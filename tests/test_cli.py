"""Integration tests for CLI commands."""

import json
from unittest.mock import patch

import pytest
from typer.testing import CliRunner

from congress_cli.cli import app
from congress_cli.models import NormalizedTrade
from congress_cli.sources import SourceResult, SourceStatus

runner = CliRunner()


# Mock data for testing
MOCK_TRADES = [
    NormalizedTrade(
        member="Nancy Pelosi",
        chamber="house",
        party="D",
        disclosure_date=None,  # Will be set dynamically
        transaction_date=None,
        ticker="NVDA",
        asset_description="NVIDIA Corporation",
        transaction_type="purchase",
        amount="$500,001 - $1,000,000",
        owner="spouse",
    ),
    NormalizedTrade(
        member="Tommy Tuberville",
        chamber="senate",
        party="R",
        disclosure_date=None,
        transaction_date=None,
        ticker="AAPL",
        asset_description="Apple Inc",
        transaction_type="sale",
        amount="$15,001 - $50,000",
        owner="self",
    ),
    NormalizedTrade(
        member="Dan Crenshaw",
        chamber="house",
        party="R",
        disclosure_date=None,
        transaction_date=None,
        ticker="MSFT",
        asset_description="Microsoft Corporation",
        transaction_type="purchase",
        amount="$1,001 - $15,000",
        owner="self",
    ),
    NormalizedTrade(
        member="Richard Blumenthal",
        chamber="senate",
        party="D",
        disclosure_date=None,
        transaction_date=None,
        ticker=None,  # Non-stock asset
        asset_description="COMMODORE CAPITAL DOMESTIC LP",
        transaction_type="sale",
        amount="$15,001 - $50,000",
        owner="self",
    ),
]


def get_mock_trades():
    """Get mock trades with current dates."""
    from datetime import date, timedelta
    today = date.today()
    trades = []
    for i, t in enumerate(MOCK_TRADES):
        trade = NormalizedTrade(
            member=t.member,
            chamber=t.chamber,
            party=t.party,
            disclosure_date=today - timedelta(days=i * 5),
            transaction_date=today - timedelta(days=i * 5 + 2),
            ticker=t.ticker,
            asset_description=t.asset_description,
            transaction_type=t.transaction_type,
            amount=t.amount,
            owner=t.owner,
        )
        trades.append(trade)
    return trades


def mock_fetch_result():
    """Create a mock SourceResult."""
    from datetime import date
    return SourceResult(
        trades=get_mock_trades(),
        status=SourceStatus.OK,
        message="Mock data for testing",
        source_name="mock",
        data_date=date.today(),
    )


class TestVersionCommand:
    """Tests for version command."""

    def test_version(self):
        """Test --version flag."""
        result = runner.invoke(app, ["--version"])
        assert result.exit_code == 0
        assert "congress-cli version" in result.stdout


class TestHelpCommand:
    """Tests for help output."""

    def test_help(self):
        """Test --help flag."""
        result = runner.invoke(app, ["--help"])
        assert result.exit_code == 0
        assert "Track congressional stock trading" in result.stdout

    def test_trades_help(self):
        """Test trades --help."""
        result = runner.invoke(app, ["trades", "--help"])
        assert result.exit_code == 0
        assert "--days" in result.stdout
        assert "--ticker" in result.stdout
        assert "--csv" in result.stdout

    def test_member_help(self):
        """Test member --help."""
        result = runner.invoke(app, ["member", "--help"])
        assert result.exit_code == 0
        assert "--limit" in result.stdout

    def test_status_help(self):
        """Test status --help."""
        result = runner.invoke(app, ["status", "--help"])
        assert result.exit_code == 0
        assert "--refresh" in result.stdout

    def test_setup_help(self):
        """Test setup --help."""
        result = runner.invoke(app, ["setup", "--help"])
        assert result.exit_code == 0


class TestTradesCommand:
    """Tests for trades command with mocked data."""

    @patch("congress_cli.cli.fetch_all_trades")
    @patch("congress_cli.cli.get_last_fetch_result")
    def test_trades_default(self, mock_result, mock_fetch):
        """Test trades command with default options."""
        mock_fetch.return_value = get_mock_trades()
        mock_result.return_value = mock_fetch_result()

        result = runner.invoke(app, ["trades"])
        assert result.exit_code == 0
        assert "Congressional Trades" in result.stdout
        assert "Nancy Pelosi" in result.stdout or "NVDA" in result.stdout

    @patch("congress_cli.cli.fetch_all_trades")
    @patch("congress_cli.cli.get_last_fetch_result")
    def test_trades_json(self, mock_result, mock_fetch):
        """Test trades --json output."""
        mock_fetch.return_value = get_mock_trades()
        mock_result.return_value = mock_fetch_result()

        result = runner.invoke(app, ["trades", "--json"])
        assert result.exit_code == 0
        data = json.loads(result.stdout)
        assert isinstance(data, list)
        assert len(data) > 0
        assert "member" in data[0]
        assert "ticker" in data[0]

    @patch("congress_cli.cli.fetch_all_trades")
    @patch("congress_cli.cli.get_last_fetch_result")
    def test_trades_with_ticker_filter(self, mock_result, mock_fetch):
        """Test trades --ticker filter."""
        mock_fetch.return_value = get_mock_trades()
        mock_result.return_value = mock_fetch_result()

        result = runner.invoke(app, ["trades", "--ticker", "NVDA", "--json"])
        assert result.exit_code == 0
        data = json.loads(result.stdout)
        assert all(t["ticker"] == "NVDA" for t in data)

    @patch("congress_cli.cli.fetch_all_trades")
    @patch("congress_cli.cli.get_last_fetch_result")
    def test_trades_no_results(self, mock_result, mock_fetch):
        """Test trades with no matching results."""
        mock_fetch.return_value = get_mock_trades()
        mock_result.return_value = mock_fetch_result()

        result = runner.invoke(app, ["trades", "--ticker", "NONEXISTENT"])
        assert result.exit_code == 0
        assert "No trades found" in result.stdout


class TestMemberCommand:
    """Tests for member command."""

    @patch("congress_cli.data.fetch_all_trades")
    def test_member_search(self, mock_fetch):
        """Test member search."""
        mock_fetch.return_value = get_mock_trades()

        result = runner.invoke(app, ["member", "Pelosi"])
        assert result.exit_code == 0
        # Should find Nancy Pelosi

    @patch("congress_cli.data.fetch_all_trades")
    def test_member_json(self, mock_fetch):
        """Test member --json output."""
        mock_fetch.return_value = get_mock_trades()

        result = runner.invoke(app, ["member", "Pelosi", "--json"])
        assert result.exit_code == 0
        data = json.loads(result.stdout)
        assert isinstance(data, list)

    @patch("congress_cli.data.fetch_all_trades")
    def test_member_not_found(self, mock_fetch):
        """Test member search with no results."""
        mock_fetch.return_value = get_mock_trades()

        result = runner.invoke(app, ["member", "Nonexistent Person"])
        assert result.exit_code == 0
        assert "No trades found" in result.stdout


class TestMembersCommand:
    """Tests for members command."""

    @patch("congress_cli.data.fetch_all_trades")
    def test_members_ranking(self, mock_fetch):
        """Test members ranking command."""
        mock_fetch.return_value = get_mock_trades()

        result = runner.invoke(app, ["members"])
        assert result.exit_code == 0
        assert "Most Active" in result.stdout

    @patch("congress_cli.data.fetch_all_trades")
    def test_members_json(self, mock_fetch):
        """Test members --json output."""
        mock_fetch.return_value = get_mock_trades()

        result = runner.invoke(app, ["members", "--json"])
        assert result.exit_code == 0
        data = json.loads(result.stdout)
        assert isinstance(data, list)
        assert all("member" in item and "trades" in item for item in data)


class TestTickerCommand:
    """Tests for ticker command."""

    @patch("congress_cli.data.fetch_all_trades")
    def test_ticker_search(self, mock_fetch):
        """Test ticker search."""
        mock_fetch.return_value = get_mock_trades()

        result = runner.invoke(app, ["ticker", "NVDA"])
        assert result.exit_code == 0
        assert "Congressional Trades" in result.stdout

    @patch("congress_cli.data.fetch_all_trades")
    def test_ticker_json(self, mock_fetch):
        """Test ticker --json output."""
        mock_fetch.return_value = get_mock_trades()

        result = runner.invoke(app, ["ticker", "NVDA", "--json"])
        assert result.exit_code == 0
        data = json.loads(result.stdout)
        assert isinstance(data, list)


class TestTickersCommand:
    """Tests for tickers command."""

    @patch("congress_cli.data.fetch_all_trades")
    def test_tickers_ranking(self, mock_fetch):
        """Test tickers ranking command."""
        mock_fetch.return_value = get_mock_trades()

        result = runner.invoke(app, ["tickers"])
        assert result.exit_code == 0
        assert "Most Traded" in result.stdout

    @patch("congress_cli.data.fetch_all_trades")
    def test_tickers_json(self, mock_fetch):
        """Test tickers --json output."""
        mock_fetch.return_value = get_mock_trades()

        result = runner.invoke(app, ["tickers", "--json"])
        assert result.exit_code == 0
        data = json.loads(result.stdout)
        assert isinstance(data, list)


class TestCacheCommand:
    """Tests for cache command."""

    def test_cache_status(self):
        """Test cache command without clear."""
        result = runner.invoke(app, ["cache"])
        assert result.exit_code == 0
        # Should show cache info or empty message

    @patch("congress_cli.cli.clear_cache")
    def test_cache_clear(self, mock_clear):
        """Test cache --clear command."""
        result = runner.invoke(app, ["cache", "--clear"])
        assert result.exit_code == 0
        assert "cleared" in result.stdout.lower()
        mock_clear.assert_called_once()


class TestSetupCommand:
    """Tests for setup command."""

    def test_setup(self):
        """Test setup command shows instructions."""
        result = runner.invoke(app, ["setup"])
        assert result.exit_code == 0
        assert "Setup" in result.stdout
        assert "Playwright" in result.stdout or "playwright" in result.stdout


class TestStatusCommand:
    """Tests for status command."""

    @patch("congress_cli.cli.fetch_all_trades")
    @patch("congress_cli.cli.get_last_fetch_result")
    def test_status(self, mock_result, mock_fetch):
        """Test status command."""
        mock_fetch.return_value = get_mock_trades()
        mock_result.return_value = mock_fetch_result()

        result = runner.invoke(app, ["status"])
        assert result.exit_code == 0
        assert "Data Source" in result.stdout


class TestCsvOutput:
    """Tests for CSV output across commands."""

    @patch("congress_cli.cli.fetch_all_trades")
    @patch("congress_cli.cli.get_last_fetch_result")
    def test_trades_csv(self, mock_result, mock_fetch):
        """Test trades --csv output."""
        mock_fetch.return_value = get_mock_trades()
        mock_result.return_value = mock_fetch_result()

        result = runner.invoke(app, ["trades", "--csv"])
        assert result.exit_code == 0
        assert "disclosure_date" in result.stdout  # CSV header
        assert "member" in result.stdout

    @patch("congress_cli.data.fetch_all_trades")
    def test_ticker_csv(self, mock_fetch):
        """Test ticker --csv output."""
        mock_fetch.return_value = get_mock_trades()

        result = runner.invoke(app, ["ticker", "NVDA", "--csv"])
        assert result.exit_code == 0
        assert "disclosure_date" in result.stdout


class TestPartyFiltering:
    """Tests for party filtering functionality."""

    @patch("congress_cli.cli.fetch_all_trades")
    @patch("congress_cli.cli.get_last_fetch_result")
    def test_trades_party_filter(self, mock_result, mock_fetch):
        """Test trades --party filter."""
        mock_fetch.return_value = get_mock_trades()
        mock_result.return_value = mock_fetch_result()

        result = runner.invoke(app, ["trades", "--party", "D", "--json"])
        assert result.exit_code == 0
        data = json.loads(result.stdout)
        assert all(t["party"] == "D" for t in data)

    @patch("congress_cli.cli.fetch_all_trades")
    @patch("congress_cli.cli.get_last_fetch_result")
    def test_trades_party_filter_republicans(self, mock_result, mock_fetch):
        """Test trades --party R filter."""
        mock_fetch.return_value = get_mock_trades()
        mock_result.return_value = mock_fetch_result()

        result = runner.invoke(app, ["trades", "--party", "R", "--json"])
        assert result.exit_code == 0
        data = json.loads(result.stdout)
        assert all(t["party"] == "R" for t in data)


class TestDisplayTicker:
    """Tests for display_ticker functionality."""

    @patch("congress_cli.cli.fetch_all_trades")
    @patch("congress_cli.cli.get_last_fetch_result")
    def test_json_includes_display_ticker(self, mock_result, mock_fetch):
        """Test that JSON output includes display_ticker field."""
        mock_fetch.return_value = get_mock_trades()
        mock_result.return_value = mock_fetch_result()

        result = runner.invoke(app, ["trades", "--json"])
        assert result.exit_code == 0
        data = json.loads(result.stdout)
        assert all("display_ticker" in t for t in data)

    @patch("congress_cli.cli.fetch_all_trades")
    @patch("congress_cli.cli.get_last_fetch_result")
    def test_display_ticker_for_non_stock(self, mock_result, mock_fetch):
        """Test display_ticker shows PRIV for private investments."""
        mock_fetch.return_value = get_mock_trades()
        mock_result.return_value = mock_fetch_result()

        result = runner.invoke(app, ["trades", "--json"])
        assert result.exit_code == 0
        data = json.loads(result.stdout)
        # Find the Blumenthal trade (no ticker, LP asset)
        blumenthal_trades = [t for t in data if t["member"] == "Richard Blumenthal"]
        assert len(blumenthal_trades) > 0
        assert blumenthal_trades[0]["display_ticker"] == "PRIV"
        assert blumenthal_trades[0]["ticker"] is None


class TestNewFilters:
    """Tests for new filter options on member and ticker commands."""

    @patch("congress_cli.data.fetch_all_trades")
    def test_member_days_filter(self, mock_fetch):
        """Test member command --days filter."""
        mock_fetch.return_value = get_mock_trades()

        result = runner.invoke(app, ["member", "Pelosi", "--days", "7", "--json"])
        assert result.exit_code == 0

    @patch("congress_cli.data.fetch_all_trades")
    def test_member_type_filter(self, mock_fetch):
        """Test member command --type filter."""
        mock_fetch.return_value = get_mock_trades()

        result = runner.invoke(app, ["member", "Pelosi", "--type", "purchase", "--json"])
        assert result.exit_code == 0
        data = json.loads(result.stdout)
        assert all(t["transaction_type"] == "purchase" for t in data)

    @patch("congress_cli.data.fetch_all_trades")
    def test_ticker_days_filter(self, mock_fetch):
        """Test ticker command --days filter."""
        mock_fetch.return_value = get_mock_trades()

        result = runner.invoke(app, ["ticker", "NVDA", "--days", "7", "--json"])
        assert result.exit_code == 0

    @patch("congress_cli.data.fetch_all_trades")
    def test_ticker_party_filter(self, mock_fetch):
        """Test ticker command --party filter."""
        mock_fetch.return_value = get_mock_trades()

        result = runner.invoke(app, ["ticker", "NVDA", "--party", "D", "--json"])
        assert result.exit_code == 0
        data = json.loads(result.stdout)
        assert all(t["party"] == "D" for t in data)

    @patch("congress_cli.data.fetch_all_trades")
    def test_ticker_type_filter(self, mock_fetch):
        """Test ticker command --type filter."""
        mock_fetch.return_value = get_mock_trades()

        result = runner.invoke(app, ["ticker", "NVDA", "--type", "purchase", "--json"])
        assert result.exit_code == 0
        data = json.loads(result.stdout)
        assert all(t["transaction_type"] == "purchase" for t in data)


class TestTradeCountAccuracy:
    """Tests for accurate trade count in footer."""

    @patch("congress_cli.cli.fetch_all_trades")
    @patch("congress_cli.cli.get_last_fetch_result")
    def test_count_reflects_filters(self, mock_result, mock_fetch):
        """Test that count message reflects filtered results."""
        mock_fetch.return_value = get_mock_trades()
        mock_result.return_value = mock_fetch_result()

        # Filter to just purchases (should be 2 of 4 trades)
        result = runner.invoke(app, ["trades", "--type", "purchase"])
        assert result.exit_code == 0
        # The count should reflect filtered results
        assert "matching trades" in result.stdout
