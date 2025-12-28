"""Capitol Trades scraper using Playwright.

This module scrapes congressional trading data from Capitol Trades,
which provides the most current and comprehensive free data available.

Requires: pip install congress-cli[scraper]
          python -m playwright install chromium
"""

import json
import time
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Optional

from .models import NormalizedTrade


@dataclass
class ScrapeResult:
    """Result from a Capitol Trades scrape."""
    trades: list[NormalizedTrade]
    success: bool
    message: str
    scraped_at: datetime


def check_playwright_available() -> bool:
    """Check if playwright is installed."""
    try:
        from playwright.sync_api import sync_playwright
        return True
    except ImportError:
        return False


def _parse_amount(amount_str: str) -> str:
    """Parse amount string from Capitol Trades format.

    Capitol Trades uses formats like "1K–15K", "15K–50K", etc.
    We convert to standard format like "$1,001 - $15,000".
    """
    if not amount_str:
        return "Unknown"

    amount = amount_str.strip()
    if not amount:
        return "Unknown"

    # Handle various dash types (en-dash, em-dash, regular dash)
    for dash in ["–", "—", "-"]:
        if dash in amount:
            parts = amount.split(dash)
            if len(parts) == 2:
                low = _parse_amount_value(parts[0].strip())
                high = _parse_amount_value(parts[1].strip())
                if low and high:
                    return f"${low:,} - ${high:,}"
            break

    # Single value (e.g., "1M+")
    value = _parse_amount_value(amount)
    if value:
        if "+" in amount:
            return f"${value:,}+"
        return f"${value:,}"

    return amount


def _parse_amount_value(value_str: str) -> Optional[int]:
    """Parse a single amount value like '1K', '15K', '1M', '50,000'."""
    if not value_str:
        return None

    # Clean the string
    value = value_str.strip().upper().replace("$", "").replace(",", "").replace("+", "")

    try:
        # Handle K suffix (thousands)
        if value.endswith("K"):
            return int(float(value[:-1]) * 1000)
        # Handle M suffix (millions)
        elif value.endswith("M"):
            return int(float(value[:-1]) * 1000000)
        # Plain number
        else:
            return int(float(value))
    except (ValueError, TypeError):
        return None


def _parse_date(date_str: str) -> Optional[date]:
    """Parse date from Capitol Trades format (e.g., '25 Dec\n2025')."""
    if not date_str:
        return None

    # Clean up the string - Capitol Trades uses "25 Dec\n2025" format
    date_str = date_str.strip().replace("\n", " ")

    # Try various formats
    formats = [
        "%d %b %Y",       # 25 Dec 2025
        "%b %d, %Y",      # Dec 25, 2025
        "%B %d, %Y",      # December 25, 2025
        "%Y-%m-%d",       # 2025-12-25
        "%m/%d/%Y",       # 12/25/2025
    ]

    for fmt in formats:
        try:
            return datetime.strptime(date_str, fmt).date()
        except ValueError:
            continue

    return None


def _parse_member_info(member_cell: str) -> tuple[str, str, str | None]:
    """Parse member name, chamber, and party from Capitol Trades format.

    Format: 'Ed Case\nDemocratHouseHI' or 'Nancy Pelosi\nDemocratHouseCA'
    Returns: (member_name, chamber, party)
    """
    if not member_cell:
        return ("Unknown", "unknown", None)

    lines = member_cell.split("\n")
    member_name = lines[0].strip() if lines else "Unknown"

    # Second line contains party + chamber + state (e.g., "DemocratHouseHI")
    chamber = "unknown"
    party = None
    if len(lines) > 1:
        info = lines[1]
        if "House" in info:
            chamber = "house"
        elif "Senate" in info:
            chamber = "senate"

        # Extract party
        if info.startswith("Democrat"):
            party = "D"
        elif info.startswith("Republican"):
            party = "R"
        elif info.startswith("Independent"):
            party = "I"

    return (member_name, chamber, party)


def _parse_ticker(issuer_cell: str) -> tuple[str, Optional[str]]:
    """Parse asset description and ticker from Capitol Trades format.

    Format: 'The Procter & Gamble Co\nPG:US'
    Returns: (asset_description, ticker)
    """
    if not issuer_cell:
        return ("Unknown", None)

    lines = issuer_cell.split("\n")
    asset_description = lines[0].strip() if lines else issuer_cell

    ticker = None
    if len(lines) > 1:
        # Parse "PG:US" format - take the part before the colon
        ticker_line = lines[1].strip()
        if ":" in ticker_line:
            ticker = ticker_line.split(":")[0]
        else:
            ticker = ticker_line

        # Handle N/A or empty tickers
        if ticker and ticker.upper() in ("N/A", "NA", "--", ""):
            ticker = None

    return (asset_description, ticker)


def _parse_transaction_type(tx_type: str) -> str:
    """Parse transaction type to normalized form."""
    tx_lower = tx_type.lower().strip()
    if "buy" in tx_lower or "purchase" in tx_lower:
        return "purchase"
    elif "sell" in tx_lower or "sale" in tx_lower:
        return "sale"
    elif "exchange" in tx_lower:
        return "exchange"
    return "unknown"


def _parse_table_rows(page) -> list[NormalizedTrade]:
    """Parse trade rows from the current page."""
    trades = []

    # Try to find trade rows - Capitol Trades uses a table structure
    rows = page.query_selector_all("table tbody tr")

    if not rows:
        rows = page.query_selector_all("[data-testid='trade-row']")

    if not rows:
        rows = page.query_selector_all(".trade-row, .MuiTableRow-root")

    for row in rows:
        try:
            cells = row.query_selector_all("td")

            if len(cells) < 8:
                continue

            # Capitol Trades table structure:
            # 0: Member (name\nPartyChState)
            # 1: Issuer (company\nTICKER:US)
            # 2: Filed date (DD Mon\nYYYY)
            # 3: Traded date (DD Mon\nYYYY)
            # 4: Days (days\nN)
            # 5: Owner (Self/Spouse/etc)
            # 6: Type (BUY/SELL)
            # 7: Size (1K-15K)
            # 8: Price
            # 9: Link

            cell_texts = [cell.inner_text().strip() for cell in cells]

            member_name, chamber, party = _parse_member_info(cell_texts[0])
            asset_description, ticker = _parse_ticker(cell_texts[1])
            filed_date = _parse_date(cell_texts[2])
            traded_date = _parse_date(cell_texts[3])
            owner = cell_texts[5].lower() if len(cell_texts) > 5 else "unknown"
            tx_type_str = cell_texts[6] if len(cell_texts) > 6 else ""
            tx_type = _parse_transaction_type(tx_type_str)
            amount_str = cell_texts[7] if len(cell_texts) > 7 else ""
            amount = _parse_amount(amount_str)

            trade = NormalizedTrade(
                member=member_name,
                chamber=chamber,
                party=party,
                disclosure_date=filed_date,
                transaction_date=traded_date,
                ticker=ticker,
                asset_description=asset_description,
                transaction_type=tx_type,
                amount=amount,
                owner=owner,
            )
            trades.append(trade)

        except Exception:
            continue

    return trades


def scrape_capitol_trades(
    cache_dir: Optional[Path] = None,
    max_trades: int = 500,
    max_pages: int = 50,
    headless: bool = True,
    timeout: int = 30000,
) -> ScrapeResult:
    """Scrape recent trades from Capitol Trades with pagination.

    Args:
        cache_dir: Directory to cache scraped data
        max_trades: Maximum number of trades to scrape (default 500)
        max_pages: Maximum pages to scrape (default 50)
        headless: Run browser in headless mode
        timeout: Page load timeout in milliseconds

    Returns:
        ScrapeResult with trades and status
    """
    if not check_playwright_available():
        return ScrapeResult(
            trades=[],
            success=False,
            message="Playwright not installed. Run: python -m playwright install chromium",
            scraped_at=datetime.now(),
        )

    from playwright.sync_api import sync_playwright

    trades = []
    pages_scraped = 0

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=headless)
            context = browser.new_context(
                user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
            )
            page = context.new_page()

            # Capitol Trades uses URL-based pagination: /trades?page=N
            current_page = 1

            while len(trades) < max_trades and pages_scraped < max_pages:
                # Navigate to trades page
                url = f"https://www.capitoltrades.com/trades?page={current_page}"
                page.goto(url, timeout=timeout)

                try:
                    page.wait_for_selector("table tbody tr", timeout=timeout)
                except Exception:
                    # No table rows found, might be end of data
                    break

                time.sleep(1.5)  # Allow React to fully render

                # Parse the page
                page_trades = _parse_table_rows(page)

                if not page_trades:
                    # No trades on this page, we've reached the end
                    break

                trades.extend(page_trades)
                pages_scraped += 1
                current_page += 1

            browser.close()

        # Deduplicate trades (in case of overlap)
        seen = set()
        unique_trades = []
        for t in trades:
            key = (t.member, t.ticker, t.disclosure_date, t.transaction_date, t.amount)
            if key not in seen:
                seen.add(key)
                unique_trades.append(t)

        trades = unique_trades[:max_trades]

        # Cache the results
        if cache_dir and trades:
            cache_dir.mkdir(parents=True, exist_ok=True)
            cache_file = cache_dir / "capitoltrades_cache.json"
            cache_data = {
                "scraped_at": datetime.now().isoformat(),
                "trades": [t.model_dump(mode="json") for t in trades],
            }
            with open(cache_file, "w") as f:
                json.dump(cache_data, f, default=str)

        return ScrapeResult(
            trades=trades,
            success=True,
            message=f"Scraped {len(trades)} trades from {pages_scraped} pages",
            scraped_at=datetime.now(),
        )

    except Exception as e:
        return ScrapeResult(
            trades=[],
            success=False,
            message=f"Scraping failed: {str(e)}",
            scraped_at=datetime.now(),
        )


def load_cached_trades(cache_dir: Path, max_age_seconds: int = 3600) -> Optional[list[NormalizedTrade]]:
    """Load cached trades if available and fresh.

    Args:
        cache_dir: Directory containing cache files
        max_age_seconds: Maximum age of cache in seconds

    Returns:
        List of trades if cache is valid, None otherwise
    """
    cache_file = cache_dir / "capitoltrades_cache.json"

    if not cache_file.exists():
        return None

    # Check cache age
    cache_age = time.time() - cache_file.stat().st_mtime
    if cache_age > max_age_seconds:
        return None

    try:
        with open(cache_file) as f:
            data = json.load(f)

        trades = []
        for t in data.get("trades", []):
            # Convert date strings back to date objects
            if t.get("disclosure_date"):
                t["disclosure_date"] = date.fromisoformat(t["disclosure_date"])
            if t.get("transaction_date"):
                t["transaction_date"] = date.fromisoformat(t["transaction_date"])
            trades.append(NormalizedTrade(**t))

        return trades
    except Exception:
        return None
