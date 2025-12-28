# Congress CLI

Track congressional stock trading from public House and Senate financial disclosures.

## Features

- **Trade Discovery**: Browse recent trades by congress members
- **Member Analysis**: View all trades for a specific politician
- **Ticker Research**: See which congress members are trading a stock
- **Activity Rankings**: Find the most active traders and most traded stocks
- **Party Filtering**: Filter by party affiliation (Democrat, Republican, Independent)
- **Rich Output**: Beautiful terminal tables with color formatting and party indicators
- **JSON Mode**: Machine-readable output for scripting
- **Local Caching**: Fast repeated queries with 1-hour cache

## Data Source

This tool scrapes data from [Capitol Trades](https://www.capitoltrades.com/trades), which provides the most current and comprehensive congressional trading data available.

Data is public under the STOCK Act.

## Installation

```bash
# Install the CLI
pip install congress-cli

# Install the browser for scraping
python -m playwright install chromium
```

### From source

```bash
git clone https://github.com/austron24/congress-cli.git
cd congress-cli
pip install -e .
python -m playwright install chromium
```

## Quick Start

```bash
# See recent trades
congress trades

# Filter by ticker (also works with T-BILL, PRIV, FUND, etc)
congress trades --ticker NVDA
congress trades --ticker PRIV  # Find private investments

# Filter by member (min 2 characters)
congress trades --member "Pelosi"

# Filter by transaction date range
congress trades --traded-after 2025-12-01 --traded-before 2025-12-31

# See who's trading the most
congress members --top 10
```

## Usage

### List Recent Trades

```bash
# Last 30 days (default)
congress trades

# Last 7 days
congress trades --days 7

# Filter by ticker (also matches T-BILL, PRIV, FUND, BOND, OPT)
congress trades --ticker NVDA
congress trades --ticker T-BILL  # Treasury bills
congress trades --ticker PRIV    # Private investments

# Filter by member name (fuzzy match, min 2 chars)
congress trades --member "Pelosi"

# Filter by chamber
congress trades --chamber senate
congress trades --chamber house

# Filter by party
congress trades --party D    # Democrats
congress trades --party R    # Republicans
congress trades --party I    # Independents

# Filter by transaction type
congress trades --type purchase
congress trades --type sale

# Filter by transaction date (when trade was executed)
congress trades --traded-after 2025-12-01
congress trades --traded-before 2025-12-31
congress trades --traded-after 2025-12-01 --traded-before 2025-12-31

# Combine filters
congress trades --ticker AAPL --days 90 --type purchase
congress trades --party R --days 7 --type sale

# Output as JSON
congress trades --json | jq '.[]'
```

### Member Analysis

```bash
# All trades by a member
congress member "Nancy Pelosi"
congress member "Tommy Tuberville"

# Filter by time period
congress member "Pelosi" --days 30

# Filter by transaction type
congress member "Pelosi" --type purchase
congress member "Pelosi" --type sale

# Combine filters
congress member "Pelosi" --days 90 --type purchase --limit 100
```

### Most Active Members

```bash
# Top 20 traders (all time)
congress members

# Top 10 traders in last 30 days
congress members --days 30 --top 10

# Filter by party
congress members --party D --top 10   # Top 10 Democrat traders
congress members --party R --top 10   # Top 10 Republican traders

# Output as JSON or CSV
congress members --json
congress members --csv > traders.csv
```

### Ticker Research

```bash
# All congressional trades for a ticker
congress ticker NVDA
congress ticker AAPL

# Filter by time period
congress ticker NVDA --days 30

# Filter by party
congress ticker NVDA --party D    # Democrats only
congress ticker NVDA --party R    # Republicans only

# Filter by transaction type
congress ticker NVDA --type purchase
congress ticker NVDA --type sale

# Combine filters
congress ticker NVDA --days 90 --party D --type purchase --limit 50
```

### Most Traded Tickers

```bash
# Top 20 tickers (all time)
congress tickers

# Last 30 days
congress tickers --days 30

# Top 10
congress tickers --top 10

# Output as JSON or CSV
congress tickers --json
congress tickers --csv > tickers.csv
```

### Cache Management

```bash
# View cache status
congress cache

# Clear cache (force fresh data)
congress cache --clear

# Or use --refresh on any command
congress trades --refresh
```

### Check Status

```bash
# Check if everything is working
congress status
```

## Export Options

### JSON Output

All commands support `--json` for machine-readable output:

```bash
# Get recent trades as JSON
congress trades --days 7 --json

# Pipe to jq for processing
congress trades --ticker NVDA --json | jq '[.[] | {member, type: .transaction_type, amount}]'

# Get top traders as JSON
congress members --top 10 --json
```

### CSV Output

Export to CSV for spreadsheet analysis:

```bash
# Export trades to CSV
congress trades --csv > trades.csv

# Export specific member's trades
congress member "Pelosi" --csv > pelosi_trades.csv

# Export ticker trades
congress ticker NVDA --csv > nvda_trades.csv
```

## Limitations

- **45-day disclosure lag**: Under the STOCK Act, members have 45 days to disclose trades
- **Amount ranges**: Amounts are reported as ranges (e.g., "$15,001 - $50,000"), not exact values
- **Stock only**: Options, futures, and other derivatives may not be fully captured
- **Recent data only**: By default, only the most recent ~500 trades (~2-3 weeks of disclosures) are fetched to keep queries fast. Use `--refresh` to get the latest data.

## License

MIT License - see [LICENSE](LICENSE) for details.

## Disclaimer

This tool is for informational and educational purposes only. Congressional trading data has inherent delays and limitations. Always verify information from official sources before making any decisions.
