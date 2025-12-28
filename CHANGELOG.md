# Changelog

All notable changes to this project will be documented in this file.

## [1.6.0] - 2025-12-27

### Added
- **Transaction date filtering** - New `--traded-after` and `--traded-before` filters
  - `congress trades --traded-after 2025-12-01` - trades executed on/after date
  - `congress trades --traded-before 2025-12-31` - trades executed on/before date
  - Uses YYYY-MM-DD format
- **CSV output for `members` command** - Export member rankings to CSV
  - `congress members --csv > traders.csv`
- **CSV output for `tickers` command** - Export ticker rankings to CSV
  - `congress tickers --csv > tickers.csv`
- **Estimated value summaries** - Shows est. total value in trade summaries
  - Calculates from amount range midpoints
  - Shows formatted values like "$5.0M" or "$250K"
- **Special ticker search** - Can now search by display ticker categories
  - `congress ticker PRIV` - find all private investments
  - `congress ticker T-BILL` - find all treasury bill trades
  - Also works with FUND, BOND, OPT

### Fixed
- **Single-character member search** - No longer matches all trades
  - Now requires minimum 2 characters for member name search
  - `congress member "a"` now returns no results instead of everything
- **Input validation** - Invalid party/chamber values now show clear errors
  - `congress trades --party X` shows "Invalid party 'X'. Must be one of: D, R, I"
  - `congress trades --chamber foo` shows "Invalid chamber 'foo'. Must be one of: house, senate"
- **Table formatting** - Improved column sizing with expand=True
  - Better handling of wide terminals
  - Member column now uses ratio instead of no_wrap

### Changed
- **Simplified setup command** - Removed FMP API references (dead code)
- **Removed config command** - FMP API configuration was never used
- **Cleaner status output** - Shows single data source (Capitol Trades)

### Removed
- **FMP API dead code** - Removed unused config command and FMP references
  - Config module kept for potential future use

## [1.5.0] - 2025-12-27

### Added
- **`--days` filter on `member` command** - Filter member trades by time period
  - `congress member "Pelosi" --days 30` for last 30 days
- **`--type` filter on `member` command** - Filter by transaction type
  - `congress member "Pelosi" --type purchase` for just buys
- **`--days` filter on `ticker` command** - Filter ticker trades by time period
  - `congress ticker NVDA --days 30` for last 30 days
- **`--party` filter on `ticker` command** - Filter by party affiliation
  - `congress ticker NVDA --party D` for Democrat trades only
- **`--type` filter on `ticker` command** - Filter by transaction type
  - `congress ticker NVDA --type sale` for just sells
- **`display_ticker` field in JSON/CSV output** - Consistent ticker display
  - Shows actual ticker or synthetic category (T-BILL, PRIV, FUND, etc.)
  - JSON now includes both `ticker` (raw) and `display_ticker` (display)

### Fixed
- **Trade count accuracy** - Footer now shows "Showing X of Y matching trades"
  - Previously showed total trades instead of filtered count
  - Now accurately reflects the result of all applied filters
- **Table column wrapping** - Member names and amounts no longer wrap to multiple lines
  - Added `no_wrap=True` to prevent awkward line breaks
  - Improves readability on all terminal widths

### Changed
- **Improved ticker display** - Non-stock assets now consistently show categories
  - Uses `display_ticker` property for uniform display across table/JSON/CSV
  - Categories: T-BILL, FUND, PRIV, BOND, OPT (or first 8 chars as fallback)

### Testing
- Added 15 new tests (80 → 95 total)
- Tests for party filtering, display_ticker, new filters, count accuracy
- Mock trades now include party affiliation

## [1.4.0] - 2025-12-27

### Added
- **CSV export** - New `--csv` flag on `trades`, `member`, and `ticker` commands
  - Export data for spreadsheet analysis: `congress trades --csv > trades.csv`
  - Full data including asset descriptions, parties, and dates
- **Non-stock asset indicators** - Clear labels for different asset types in Ticker column:
  - `T-BILL` for Treasury bills
  - `FUND` for mutual funds and ETFs
  - `PRIV` for private investments and LLCs
  - `BOND` for bonds
  - `OPT` for options

### Changed
- **Improved table formatting** - Tables now display without truncation
  - Full dates displayed (2025-12-25 instead of 2025-12-...)
  - Full amounts displayed ($50,000 - $100,000 instead of $50,000 - $100,0...)
  - Member names wrap cleanly instead of being cut off
- **Cleaner party badges** - Removed `[dim]` styling around party badges for better visibility

### Removed
- **`--source` flag** - Removed non-functional flag from trades command
  - Only Capitol Trades source is currently implemented
  - Eliminates confusion from accepting but ignoring the flag

### Fixed
- **Ticker column clarity** - Non-stock assets no longer show confusing partial descriptions
- **Table column widths** - Optimized for common terminal widths

## [1.3.0] - 2025-12-27

### Added
- **Party affiliation display** - Members now show party (D/R/I) with color-coded badges
- **Party filtering** - New `--party` flag on `trades` and `members` commands
  - Filter by party: `congress trades --party D` for Democrats
  - Works with rankings: `congress members --party R --top 10`
- **Asset description display** - When no ticker symbol exists (e.g., Treasury bills), shows abbreviated asset description
- **Comprehensive scraper tests** - 27 new tests for parsing functions

### Changed
- **Cleaner table output** - Removed redundant columns, consolidated member info with party badge
- **Improved member display** - Shows `Name (D-H)` or `Name (R-S)` format for party-chamber
- **Better JSON output** - Includes party field in all JSON exports

### Fixed
- **Table formatting** - Names and values no longer wrap awkwardly or get truncated
- **Owner field display** - No longer truncates to "Undiscl..."

## [1.2.0] - 2025-12-27

### Added
- **New `config` command** - Manage API keys securely (`congress config --set-key YOUR_KEY`)
- **Config file storage** - API keys stored in `~/.congress-cli/.env` with 600 permissions
- **New `sources` module** - Modular data source architecture with automatic fallback
- **`--source` flag** - Choose data source on all commands (`fmp` or `stockwatcher`)
- **`setup` command** - Detailed setup instructions for data sources
- **Comprehensive test suite** - 68 tests covering CLI, config, data, models, and sources
- **Better FMP API integration** - Improved field mapping for both Senate and House data
- **beautifulsoup4/lxml dependencies** - Foundation for future scraping capabilities

### Changed
- **Improved error messages** - Clear guidance when data sources are unavailable
- **Better status command** - Shows source status, data freshness, and setup recommendations
- **Data staleness warnings** - Alerts when data is more than 60 days old
- **Source priority system** - Automatically tries FMP first, falls back to Stock Watcher

### Fixed
- **Data source reliability** - Graceful handling of blocked/outdated sources
- **FMP API parsing** - Correctly handles both new and legacy field formats

### Notes
**Current data source limitations:**
- Stock Watcher (free): House blocked (403), Senate data from 2020
- FMP API: Congress data requires **Starter plan ($22/month)**
- Finnhub: Congress data requires premium subscription

**For current data**, you have these options:
1. **FMP Starter plan** ($22/mo) - most reliable
2. **Capitol Trades** (free, manual) - https://www.capitoltrades.com/trades

## [1.1.0] - 2025-12-27

### Added
- `status` command - Check data source status and data freshness
- Optional FMP API support for current data (set `CONGRESS_CLI_FMP_API_KEY`)
- Test suite with pytest

### Fixed
- **Critical**: Senate model now correctly parses `senator` field from API data
- **Critical**: Data was showing empty member names due to schema mismatch
- Cache age display now shows correct time calculations
- Improved error messages when no trades found (shows total available and suggestions)

### Changed
- Better error handling when data sources are unavailable
- Warning messages now indicate when data is outdated or blocked
- Data source status is tracked and can be viewed with `congress status`

## [1.0.0] - 2024-12-27

### Added
- Initial release
- `trades` command - List recent congressional trades with filtering
- `member` command - View all trades for a specific member
- `members` command - Rank members by trading activity
- `ticker` command - View all trades for a specific ticker
- `tickers` command - Rank tickers by congressional trading activity
- `cache` command - Manage local data cache
- JSON output support for all commands
- Local caching with 1-hour TTL
- Rich terminal output with colored tables
