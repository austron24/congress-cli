"""Data source for congressional trading data.

Scrapes current data from Capitol Trades using Playwright.
"""

from dataclasses import dataclass
from datetime import date
from enum import Enum
from pathlib import Path
from typing import Optional

from .models import NormalizedTrade


class SourceStatus(Enum):
    """Status of a data source."""
    OK = "ok"
    CACHED = "cached"
    UNAVAILABLE = "unavailable"


@dataclass
class SourceResult:
    """Result from a data source fetch."""
    trades: list[NormalizedTrade]
    status: SourceStatus
    message: str
    source_name: str = "capitoltrades"
    data_date: Optional[date] = None


class CapitolTradesSource:
    """Capitol Trades scraper data source.

    Scrapes current data from Capitol Trades using Playwright.
    Requires: python -m playwright install chromium
    """

    def __init__(self, cache_dir: Path, cache_ttl: int = 3600):
        self.cache_dir = cache_dir
        self.cache_ttl = cache_ttl
        self._playwright_available: Optional[bool] = None

    def is_available(self) -> bool:
        """Check if playwright is installed."""
        if self._playwright_available is None:
            try:
                from .capitoltrades import check_playwright_available
                self._playwright_available = check_playwright_available()
            except ImportError:
                self._playwright_available = False
        return self._playwright_available

    def fetch(self, force_refresh: bool = False) -> SourceResult:
        if not self.is_available():
            return SourceResult(
                trades=[],
                status=SourceStatus.UNAVAILABLE,
                message="Playwright not installed. Run: python -m playwright install chromium",
            )

        from .capitoltrades import load_cached_trades, scrape_capitol_trades

        # Try cache first
        if not force_refresh:
            cached = load_cached_trades(self.cache_dir, self.cache_ttl)
            if cached:
                dates = [t.disclosure_date or t.transaction_date for t in cached if t.disclosure_date or t.transaction_date]
                data_date = max(dates) if dates else None
                return SourceResult(
                    trades=cached,
                    status=SourceStatus.CACHED,
                    message=f"Loaded {len(cached)} trades from cache",
                    data_date=data_date,
                )

        # Scrape fresh data with pagination (get up to 500 trades from up to 50 pages)
        result = scrape_capitol_trades(cache_dir=self.cache_dir, max_trades=500, max_pages=50)

        if result.success:
            dates = [t.disclosure_date or t.transaction_date for t in result.trades if t.disclosure_date or t.transaction_date]
            data_date = max(dates) if dates else None
            return SourceResult(
                trades=result.trades,
                status=SourceStatus.OK,
                message=result.message,
                data_date=data_date,
            )
        else:
            return SourceResult(
                trades=[],
                status=SourceStatus.UNAVAILABLE,
                message=result.message,
            )
