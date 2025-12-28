"""Data fetching and caching for congressional trading data."""

import shutil
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

from .models import NormalizedTrade
from .sources import CapitolTradesSource, SourceResult, SourceStatus

# Cache configuration
CACHE_DIR = Path.home() / ".congress-cli" / "cache"
CACHE_TTL_SECONDS = 3600  # 1 hour default

# Global source and result
_source: Optional[CapitolTradesSource] = None
_last_result: Optional[SourceResult] = None


def _get_source() -> CapitolTradesSource:
    """Get or create the data source."""
    global _source
    if _source is None:
        _source = CapitolTradesSource(CACHE_DIR, CACHE_TTL_SECONDS)
    return _source


def fetch_all_trades(
    force_refresh: bool = False,
    chamber: Optional[str] = None,
) -> list[NormalizedTrade]:
    """Fetch and normalize all trading data.

    Args:
        force_refresh: Force refresh from source (ignore cache)
        chamber: Filter by chamber ("house" or "senate")

    Returns:
        List of normalized trades
    """
    global _last_result
    data_source = _get_source()
    result = data_source.fetch(force_refresh=force_refresh)
    _last_result = result

    trades = result.trades

    # Filter by chamber if requested
    if chamber:
        chamber_lower = chamber.lower()
        trades = [t for t in trades if t.chamber == chamber_lower]

    return trades


def filter_trades(
    trades: list[NormalizedTrade],
    days: Optional[int] = None,
    ticker: Optional[str] = None,
    member: Optional[str] = None,
    transaction_type: Optional[str] = None,
    traded_after: Optional[date] = None,
    traded_before: Optional[date] = None,
) -> list[NormalizedTrade]:
    """Filter trades by various criteria."""
    result = trades

    # Filter by days (based on disclosure date)
    if days is not None:
        cutoff = date.today() - timedelta(days=days)
        result = [t for t in result if t.disclosure_date and t.disclosure_date >= cutoff]

    # Filter by transaction date range
    if traded_after is not None:
        result = [t for t in result if t.transaction_date and t.transaction_date >= traded_after]
    if traded_before is not None:
        result = [t for t in result if t.transaction_date and t.transaction_date <= traded_before]

    # Filter by ticker (searches both actual ticker and display_ticker for non-stock assets)
    if ticker is not None:
        ticker_upper = ticker.upper()
        result = [
            t for t in result
            if (t.ticker and ticker_upper in t.ticker.upper())
            or ticker_upper in t.display_ticker.upper()
        ]

    # Filter by member name (fuzzy) - require at least 2 characters
    if member is not None:
        member_lower = member.lower().strip()
        if len(member_lower) >= 2:
            result = [t for t in result if member_lower in t.member.lower()]
        elif member_lower:  # 1 character - no match
            result = []

    # Filter by transaction type
    if transaction_type is not None:
        tx_type = transaction_type.lower()
        if tx_type in ("buy", "purchase"):
            result = [t for t in result if t.transaction_type == "purchase"]
        elif tx_type in ("sell", "sale"):
            result = [t for t in result if t.transaction_type == "sale"]

    return result


def get_member_trades(
    member_name: str,
    force_refresh: bool = False,
) -> list[NormalizedTrade]:
    """Get all trades for a specific member."""
    trades = fetch_all_trades(force_refresh)
    return filter_trades(trades, member=member_name)


def get_ticker_trades(
    ticker: str,
    force_refresh: bool = False,
) -> list[NormalizedTrade]:
    """Get all trades for a specific ticker."""
    trades = fetch_all_trades(force_refresh)
    return filter_trades(trades, ticker=ticker)


def get_top_traders(
    days: Optional[int] = None,
    limit: int = 20,
    force_refresh: bool = False,
    party: Optional[str] = None,
) -> list[tuple[str, str, str | None, int]]:
    """Get members with most trades, returns (name, chamber, party, count)."""
    trades = fetch_all_trades(force_refresh)
    if days:
        trades = filter_trades(trades, days=days)

    # Filter by party if specified
    if party:
        party_upper = party.upper()
        trades = [t for t in trades if t.party == party_upper]

    from collections import Counter
    # Track party for each member
    member_party: dict[tuple[str, str], str | None] = {}
    for t in trades:
        key = (t.member, t.chamber)
        if key not in member_party:
            member_party[key] = t.party

    counts = Counter((t.member, t.chamber) for t in trades)
    top = counts.most_common(limit)
    return [(name, chamber, member_party.get((name, chamber)), count) for (name, chamber), count in top]


def get_top_tickers(
    days: Optional[int] = None,
    limit: int = 20,
    force_refresh: bool = False,
) -> list[tuple[str, int, int]]:
    """Get most traded tickers, returns (ticker, buy_count, sell_count)."""
    trades = fetch_all_trades(force_refresh)
    if days:
        trades = filter_trades(trades, days=days)

    # Only include trades with tickers
    trades = [t for t in trades if t.ticker]

    from collections import defaultdict
    ticker_counts: dict[str, dict[str, int]] = defaultdict(lambda: {"buy": 0, "sell": 0})

    for t in trades:
        if t.transaction_type == "purchase":
            ticker_counts[t.ticker]["buy"] += 1
        else:
            ticker_counts[t.ticker]["sell"] += 1

    # Sort by total trades
    sorted_tickers = sorted(
        ticker_counts.items(),
        key=lambda x: x[1]["buy"] + x[1]["sell"],
        reverse=True,
    )

    return [(ticker, counts["buy"], counts["sell"]) for ticker, counts in sorted_tickers[:limit]]


def clear_cache():
    """Clear all cached data."""
    if CACHE_DIR.exists():
        shutil.rmtree(CACHE_DIR)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)


def get_last_fetch_result() -> Optional[SourceResult]:
    """Get the result from the last fetch operation."""
    return _last_result


def is_source_available() -> bool:
    """Check if the data source (Playwright) is available."""
    return _get_source().is_available()
