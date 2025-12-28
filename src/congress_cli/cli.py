"""Congress CLI - Track congressional stock trading."""

import json
from datetime import date, datetime
from typing import Optional

import typer
from rich import print as rprint
from rich.console import Console
from rich.table import Table

from . import __version__

# Valid values for filters
VALID_PARTIES = {"D", "R", "I"}
VALID_CHAMBERS = {"house", "senate"}
PARTY_COLORS = {"D": "blue", "R": "red", "I": "yellow"}


def _validate_party(party: Optional[str]) -> Optional[str]:
    """Validate and normalize party filter."""
    if party is None:
        return None
    party_upper = party.upper()
    if party_upper not in VALID_PARTIES:
        rprint(f"[red]Invalid party '{party}'. Must be one of: D, R, I[/red]")
        raise typer.Exit(1)
    return party_upper


def _validate_chamber(chamber: Optional[str]) -> Optional[str]:
    """Validate and normalize chamber filter."""
    if chamber is None:
        return None
    chamber_lower = chamber.lower()
    if chamber_lower not in VALID_CHAMBERS:
        rprint(f"[red]Invalid chamber '{chamber}'. Must be one of: house, senate[/red]")
        raise typer.Exit(1)
    return chamber_lower


def _parse_date_arg(date_str: Optional[str]) -> Optional[date]:
    """Parse a date string from CLI argument (YYYY-MM-DD format)."""
    if date_str is None:
        return None
    try:
        return datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        rprint(f"[red]Invalid date '{date_str}'. Use YYYY-MM-DD format (e.g., 2025-01-15)[/red]")
        raise typer.Exit(1)


def _format_value(value: int) -> str:
    """Format a dollar value with K/M suffix for readability."""
    if value >= 1_000_000:
        return f"${value / 1_000_000:.1f}M"
    elif value >= 1_000:
        return f"${value / 1_000:.0f}K"
    return f"${value:,}"


def _estimate_total_value(trades: list) -> Optional[int]:
    """Calculate estimated total value from trade midpoints."""
    total = 0
    for t in trades:
        midpoint = t.amount_midpoint()
        if midpoint:
            total += midpoint
    return total if total > 0 else None


# Config module available for future use if needed
# from .config import get_config_path
from .data import (
    CACHE_DIR,
    CACHE_TTL_SECONDS,
    clear_cache,
    fetch_all_trades,
    filter_trades,
    get_last_fetch_result,
    get_member_trades,
    get_ticker_trades,
    get_top_tickers,
    get_top_traders,
    is_source_available,
)
from .sources import SourceStatus

app = typer.Typer(
    name="congress",
    help="Track congressional stock trading from House and Senate disclosures.",
    no_args_is_help=True,
)
console = Console()


def _format_date(d: date | None) -> str:
    """Format a date for display (MMM DD format)."""
    if d is None:
        return "N/A"
    return d.strftime("%b %d")


def _format_date_full(d: date | None) -> str:
    """Format a date in full format (YYYY-MM-DD)."""
    if d is None:
        return "N/A"
    return str(d)


def _format_ticker(t) -> str:
    """Format ticker display - show ticker or asset type indicator."""
    display = t.display_ticker
    # Dim non-stock tickers (those that aren't actual stock symbols)
    if not t.ticker:
        return f"[dim]{display}[/dim]"
    return display


def _trade_to_dict(t) -> dict:
    """Convert a trade to a dict with display_ticker included."""
    data = t.model_dump(mode="json")
    data["display_ticker"] = t.display_ticker
    return data


def _output_trades_json(trades: list) -> None:
    """Output trades as JSON to stdout with display_ticker included."""
    print(json.dumps([_trade_to_dict(t) for t in trades], indent=2, default=str))


def _output_trades_csv(trades: list) -> None:
    """Output trades as CSV to stdout."""
    import csv
    import sys
    writer = csv.writer(sys.stdout)
    # Header
    writer.writerow([
        "disclosure_date", "transaction_date", "member", "party", "chamber",
        "ticker", "display_ticker", "asset_description", "transaction_type", "amount", "owner"
    ])
    # Data rows
    for t in trades:
        writer.writerow([
            t.disclosure_date or "",
            t.transaction_date or "",
            t.member,
            t.party or "",
            t.chamber,
            t.ticker or "",
            t.display_ticker,
            t.asset_description,
            t.transaction_type,
            t.amount,
            t.owner,
        ])


def version_callback(value: bool):
    if value:
        print(f"congress-cli version {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        None, "--version", "-v", callback=version_callback, is_eager=True,
        help="Show version and exit."
    ),
):
    """Track congressional stock trading from public disclosures."""
    pass


@app.command()
def trades(
    days: int = typer.Option(30, "--days", "-d", help="Look back N days (disclosure date)"),
    ticker: Optional[str] = typer.Option(None, "--ticker", "-t", help="Filter by ticker symbol (also matches T-BILL, PRIV, etc)"),
    member: Optional[str] = typer.Option(None, "--member", "-m", help="Filter by member name (min 2 chars)"),
    chamber: Optional[str] = typer.Option(None, "--chamber", "-c", help="Filter by chamber (house/senate)"),
    party: Optional[str] = typer.Option(None, "--party", "-p", help="Filter by party (D/R/I)"),
    transaction_type: Optional[str] = typer.Option(None, "--type", help="Filter by type (purchase/sale)"),
    traded_after: Optional[str] = typer.Option(None, "--traded-after", help="Trades on/after date (YYYY-MM-DD)"),
    traded_before: Optional[str] = typer.Option(None, "--traded-before", help="Trades on/before date (YYYY-MM-DD)"),
    limit: int = typer.Option(50, "--limit", "-l", help="Max results to show"),
    refresh: bool = typer.Option(False, "--refresh", "-r", help="Force refresh cache"),
    output_json: bool = typer.Option(False, "--json", help="Output as JSON"),
    output_csv: bool = typer.Option(False, "--csv", help="Output as CSV"),
):
    """List recent congressional trades."""
    # Validate inputs
    party = _validate_party(party)
    chamber = _validate_chamber(chamber)
    traded_after_date = _parse_date_arg(traded_after)
    traded_before_date = _parse_date_arg(traded_before)

    all_trades = fetch_all_trades(force_refresh=refresh, chamber=chamber)
    total_available = len(all_trades)

    # Filter by party if specified
    if party:
        all_trades = [t for t in all_trades if t.party == party]
    filtered = filter_trades(
        all_trades,
        days=days,
        ticker=ticker,
        member=member,
        transaction_type=transaction_type,
        traded_after=traded_after_date,
        traded_before=traded_before_date,
    )

    # Track count after all filters but before limit
    total_matching = len(filtered)

    # Sort by disclosure date descending
    filtered.sort(key=lambda t: t.disclosure_date or date.min, reverse=True)
    filtered = filtered[:limit]

    if output_json:
        _output_trades_json(filtered)
        return

    if output_csv:
        _output_trades_csv(filtered)
        return

    if not filtered:
        if total_available == 0:
            rprint("[red]No data available.[/red]")
            rprint("[dim]Run 'congress status' for more information.[/dim]")
        else:
            rprint("[yellow]No trades found matching your filters.[/yellow]")
            rprint(f"[dim]Total trades available: {total_available}[/dim]")
            if days and days < 365:
                rprint(f"[dim]Try increasing --days (currently: {days})[/dim]")
        return

    # Show data source info
    result = get_last_fetch_result()
    source_info = ""
    if result and result.data_date:
        source_info = f"data through {result.data_date}"

    table = Table(title=f"Congressional Trades (last {days} days)\n[dim]{source_info}[/dim]", expand=True)
    table.add_column("Date", style="cyan", width=10, no_wrap=True)
    table.add_column("Member", style="green", ratio=2)
    table.add_column("Ticker", style="yellow", width=8, no_wrap=True)
    table.add_column("Type", justify="center", width=6, no_wrap=True)
    table.add_column("Amount", style="magenta", ratio=1, no_wrap=True)

    for t in filtered:
        tx_style = "green" if t.transaction_type == "purchase" else "red"
        tx_label = "BUY" if t.transaction_type == "purchase" else "SELL"
        # Show party and chamber indicator
        party_str = t.party or "?"
        party_color = PARTY_COLORS.get(party_str, "white")
        chamber_chr = "H" if t.chamber == "house" else "S"
        badge = f"[{party_color}]{party_str}[/{party_color}]-{chamber_chr}"
        table.add_row(
            _format_date_full(t.disclosure_date),
            f"{t.member} ({badge})",
            _format_ticker(t),
            f"[{tx_style}]{tx_label}[/{tx_style}]",
            t.amount,
        )

    console.print(table)
    est_value = _estimate_total_value(filtered)
    value_str = f", est. value: {_format_value(est_value)}" if est_value else ""
    rprint(f"\n[dim]Showing {len(filtered)} of {total_matching} matching trades{value_str}[/dim]")


@app.command("member")
def member_cmd(
    name: str = typer.Argument(..., help="Member name to search for"),
    days: Optional[int] = typer.Option(None, "--days", "-d", help="Look back N days"),
    transaction_type: Optional[str] = typer.Option(None, "--type", help="Filter by type (purchase/sale)"),
    limit: int = typer.Option(50, "--limit", "-l", help="Max results"),
    refresh: bool = typer.Option(False, "--refresh", "-r", help="Force refresh cache"),
    output_json: bool = typer.Option(False, "--json", help="Output as JSON"),
    output_csv: bool = typer.Option(False, "--csv", help="Output as CSV"),
):
    """Show all trades for a specific member."""
    trades = get_member_trades(name, force_refresh=refresh)

    # Apply additional filters
    if days is not None or transaction_type is not None:
        trades = filter_trades(trades, days=days, transaction_type=transaction_type)

    trades.sort(key=lambda t: t.disclosure_date or date.min, reverse=True)
    total_matching = len(trades)
    trades = trades[:limit]

    if output_json:
        _output_trades_json(trades)
        return

    if output_csv:
        _output_trades_csv(trades)
        return

    if not trades:
        rprint(f"[yellow]No trades found for '{name}'[/yellow]")
        return

    # Get unique member name from results
    actual_name = trades[0].member
    party_str = trades[0].party or "?"
    party_color = PARTY_COLORS.get(party_str, "white")
    chamber = trades[0].chamber.upper()

    period_str = f" (last {days} days)" if days else ""
    table = Table(title=f"Trades by {actual_name} ([{party_color}]{party_str}[/{party_color}]-{chamber[0]}){period_str}", expand=True)
    table.add_column("Disclosed", style="cyan", width=10, no_wrap=True)
    table.add_column("Traded", style="dim", width=10, no_wrap=True)
    table.add_column("Ticker", style="yellow", width=8, no_wrap=True)
    table.add_column("Asset", overflow="ellipsis", no_wrap=True, ratio=1)
    table.add_column("Type", justify="center", width=6, no_wrap=True)
    table.add_column("Amount", style="magenta", no_wrap=True)

    for t in trades:
        tx_style = "green" if t.transaction_type == "purchase" else "red"
        tx_label = "BUY" if t.transaction_type == "purchase" else "SELL"
        table.add_row(
            _format_date_full(t.disclosure_date),
            _format_date_full(t.transaction_date),
            _format_ticker(t),
            t.asset_description,
            f"[{tx_style}]{tx_label}[/{tx_style}]",
            t.amount,
        )

    console.print(table)

    # Summary stats
    purchases = [t for t in trades if t.transaction_type == "purchase"]
    sales = [t for t in trades if t.transaction_type == "sale"]
    est_value = _estimate_total_value(trades)
    value_str = f", est. value: {_format_value(est_value)}" if est_value else ""
    rprint(f"\n[dim]Showing {len(trades)} of {total_matching} trades ({len(purchases)} purchases, {len(sales)} sales{value_str})[/dim]")


@app.command("members")
def members_cmd(
    days: Optional[int] = typer.Option(None, "--days", "-d", help="Only count trades from last N days"),
    top: int = typer.Option(20, "--top", "-t", help="Show top N traders"),
    party: Optional[str] = typer.Option(None, "--party", "-p", help="Filter by party (D/R/I)"),
    refresh: bool = typer.Option(False, "--refresh", "-r", help="Force refresh cache"),
    output_json: bool = typer.Option(False, "--json", help="Output as JSON"),
    output_csv: bool = typer.Option(False, "--csv", help="Output as CSV"),
):
    """List members ranked by trading activity."""
    party = _validate_party(party)
    top_traders = get_top_traders(days=days, limit=top, force_refresh=refresh, party=party)

    if output_json:
        data = [{"member": name, "chamber": chamber, "party": p, "trades": count}
                for name, chamber, p, count in top_traders]
        print(json.dumps(data, indent=2))
        return

    if output_csv:
        import csv
        import sys
        writer = csv.writer(sys.stdout)
        writer.writerow(["rank", "member", "party", "chamber", "trades"])
        for i, (name, chamber, p, count) in enumerate(top_traders, 1):
            writer.writerow([i, name, p or "", chamber, count])
        return

    period = f"last {days} days" if days else "all time"
    party_filter = f" - {party}" if party else ""
    table = Table(title=f"Most Active Congressional Traders ({period}{party_filter})")
    table.add_column("Rank", style="dim")
    table.add_column("Member", style="green", no_wrap=True)
    table.add_column("Trades", style="cyan", justify="right")

    for i, (name, chamber, p, count) in enumerate(top_traders, 1):
        party_str = p or "?"
        party_color = PARTY_COLORS.get(party_str, "white")
        chamber_chr = "H" if chamber == "house" else "S"
        badge = f"[{party_color}]{party_str}[/{party_color}]-{chamber_chr}"
        table.add_row(
            str(i),
            f"{name} [dim]({badge})[/dim]",
            str(count),
        )

    console.print(table)


@app.command("ticker")
def ticker_cmd(
    symbol: str = typer.Argument(..., help="Ticker symbol to search for (also matches T-BILL, PRIV, etc)"),
    days: Optional[int] = typer.Option(None, "--days", "-d", help="Look back N days"),
    party: Optional[str] = typer.Option(None, "--party", "-p", help="Filter by party (D/R/I)"),
    transaction_type: Optional[str] = typer.Option(None, "--type", help="Filter by type (purchase/sale)"),
    limit: int = typer.Option(50, "--limit", "-l", help="Max results"),
    refresh: bool = typer.Option(False, "--refresh", "-r", help="Force refresh cache"),
    output_json: bool = typer.Option(False, "--json", help="Output as JSON"),
    output_csv: bool = typer.Option(False, "--csv", help="Output as CSV"),
):
    """Show all congressional trades for a specific ticker."""
    party = _validate_party(party)
    trades = get_ticker_trades(symbol, force_refresh=refresh)

    # Apply additional filters
    if party:
        trades = [t for t in trades if t.party == party]
    if days is not None or transaction_type is not None:
        trades = filter_trades(trades, days=days, transaction_type=transaction_type)

    trades.sort(key=lambda t: t.disclosure_date or date.min, reverse=True)
    total_matching = len(trades)
    trades = trades[:limit]

    if output_json:
        _output_trades_json(trades)
        return

    if output_csv:
        _output_trades_csv(trades)
        return

    if not trades:
        rprint(f"[yellow]No trades found for '{symbol}'[/yellow]")
        return

    period_str = f" (last {days} days)" if days else ""
    table = Table(title=f"Congressional Trades: {symbol.upper()}{period_str}", expand=True)
    table.add_column("Disclosed", style="cyan", width=10, no_wrap=True)
    table.add_column("Member", style="green", ratio=2)
    table.add_column("Type", justify="center", width=6, no_wrap=True)
    table.add_column("Amount", style="magenta", ratio=1, no_wrap=True)

    for t in trades:
        tx_style = "green" if t.transaction_type == "purchase" else "red"
        tx_label = "BUY" if t.transaction_type == "purchase" else "SELL"
        party_str = t.party or "?"
        party_color = PARTY_COLORS.get(party_str, "white")
        chamber_chr = "H" if t.chamber == "house" else "S"
        badge = f"[{party_color}]{party_str}[/{party_color}]-{chamber_chr}"
        table.add_row(
            _format_date_full(t.disclosure_date),
            f"{t.member} ({badge})",
            f"[{tx_style}]{tx_label}[/{tx_style}]",
            t.amount,
        )

    console.print(table)

    # Summary
    purchases = [t for t in trades if t.transaction_type == "purchase"]
    sales = [t for t in trades if t.transaction_type == "sale"]
    unique_members = len(set(t.member for t in trades))
    est_value = _estimate_total_value(trades)
    value_str = f", est. value: {_format_value(est_value)}" if est_value else ""
    rprint(f"\n[dim]Showing {len(trades)} of {total_matching} trades by {unique_members} members ({len(purchases)} buys, {len(sales)} sells{value_str})[/dim]")


@app.command("tickers")
def tickers_cmd(
    days: Optional[int] = typer.Option(None, "--days", "-d", help="Only count trades from last N days"),
    top: int = typer.Option(20, "--top", "-t", help="Show top N tickers"),
    refresh: bool = typer.Option(False, "--refresh", "-r", help="Force refresh cache"),
    output_json: bool = typer.Option(False, "--json", help="Output as JSON"),
    output_csv: bool = typer.Option(False, "--csv", help="Output as CSV"),
):
    """List most traded tickers by Congress."""
    top_tickers = get_top_tickers(days=days, limit=top, force_refresh=refresh)

    if output_json:
        data = [{"ticker": ticker, "buys": buys, "sells": sells, "total": buys + sells}
                for ticker, buys, sells in top_tickers]
        print(json.dumps(data, indent=2))
        return

    if output_csv:
        import csv
        import sys
        writer = csv.writer(sys.stdout)
        writer.writerow(["rank", "ticker", "buys", "sells", "total"])
        for i, (ticker, buys, sells) in enumerate(top_tickers, 1):
            writer.writerow([i, ticker, buys, sells, buys + sells])
        return

    period = f"last {days} days" if days else "all time"
    table = Table(title=f"Most Traded Tickers by Congress ({period})")
    table.add_column("Rank", style="dim")
    table.add_column("Ticker", style="yellow")
    table.add_column("Buys", style="green", justify="right")
    table.add_column("Sells", style="red", justify="right")
    table.add_column("Total", style="cyan", justify="right")

    for i, (ticker, buys, sells) in enumerate(top_tickers, 1):
        table.add_row(
            str(i),
            ticker,
            str(buys),
            str(sells),
            str(buys + sells),
        )

    console.print(table)


@app.command("cache")
def cache_cmd(
    clear: bool = typer.Option(False, "--clear", "-c", help="Clear cached data"),
):
    """Manage cached data."""
    import time
    if clear:
        clear_cache()
        rprint("[green]Cache cleared successfully.[/green]")
    else:
        if CACHE_DIR.exists():
            files = list(CACHE_DIR.glob("*.json"))
            if files:
                rprint(f"[cyan]Cache directory:[/cyan] {CACHE_DIR}")
                for f in files:
                    size = f.stat().st_size / 1024
                    age_secs = time.time() - f.stat().st_mtime
                    age_mins = age_secs / 60
                    fresh = age_secs < CACHE_TTL_SECONDS
                    status = "[green]fresh[/green]" if fresh else "[yellow]stale[/yellow]"
                    rprint(f"  {f.name}: {size:.1f} KB, {age_mins:.0f}m old ({status})")
            else:
                rprint("[yellow]Cache is empty[/yellow]")
        else:
            rprint("[yellow]Cache directory does not exist[/yellow]")


@app.command("status")
def status_cmd(
    refresh: bool = typer.Option(False, "--refresh", "-r", help="Force refresh to check live source"),
):
    """Check data source status and data freshness."""
    rprint("\n[bold]Congress CLI Status[/bold]\n")

    # Check if Playwright is available
    if is_source_available():
        rprint("[green]Playwright:[/green] Installed")
    else:
        rprint("[red]Playwright:[/red] Not installed")
        rprint("\n[yellow]To install:[/yellow]")
        rprint("  python -m playwright install chromium")
        return

    # Fetch data to check actual status
    rprint("\n[dim]Fetching data...[/dim]")
    all_trades = fetch_all_trades(force_refresh=refresh)
    result = get_last_fetch_result()

    if result:
        status_color = {
            SourceStatus.OK: "green",
            SourceStatus.CACHED: "cyan",
            SourceStatus.UNAVAILABLE: "red",
        }.get(result.status, "white")

        rprint(f"\n[bold]Data Status:[/bold]")
        rprint(f"  Status: [{status_color}]{result.status.value}[/{status_color}]")
        rprint(f"  Message: {result.message}")
        if result.data_date:
            days_old = (date.today() - result.data_date).days
            date_color = "green" if days_old < 7 else "yellow" if days_old < 30 else "red"
            rprint(f"  Most recent data: [{date_color}]{result.data_date}[/{date_color}] ({days_old} days ago)")

    # Show data summary
    if all_trades:
        dates = [t.disclosure_date or t.transaction_date for t in all_trades if t.disclosure_date or t.transaction_date]
        if dates:
            min_date = min(dates)
            max_date = max(dates)
            rprint(f"\n[bold]Data Summary:[/bold]")
            rprint(f"  Total trades: {len(all_trades)}")
            rprint(f"  Date range: {min_date} to {max_date}")
            # Count by transaction type
            from collections import Counter
            tx_counts = Counter(t.transaction_type for t in all_trades)
            rprint(f"  Purchases: {tx_counts.get('purchase', 0)}, Sales: {tx_counts.get('sale', 0)}, Exchanges: {tx_counts.get('exchange', 0)}")
            # Count unique members
            unique_members = len(set(t.member for t in all_trades))
            rprint(f"  Unique members: {unique_members}")
    else:
        rprint("\n[red]No data available.[/red]")

    # Show data sources info
    rprint(f"\n[bold]Data Source:[/bold]")
    rprint("  Capitol Trades: [green]Active[/green] (scrapes capitoltrades.com)")
    rprint("  [dim]Note: Only recent ~500 trades are fetched. Use --refresh for latest data.[/dim]")


@app.command("setup")
def setup_cmd():
    """Show setup instructions."""
    rprint("\n[bold]Congress CLI Setup[/bold]\n")

    rprint("[bold]Data Source:[/bold]")
    rprint("  Capitol Trades - Scrapes capitoltrades.com")
    rprint("")

    rprint("[bold]Requirements:[/bold]")
    rprint("  Playwright browser: python -m playwright install chromium")
    rprint("")

    rprint("[bold]Check status:[/bold]")
    rprint("  congress status")


if __name__ == "__main__":
    app()
