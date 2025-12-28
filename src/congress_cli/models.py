"""Data models for congressional trading data."""

from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel, Field, field_validator


class HouseTrade(BaseModel):
    """A trade disclosed by a House member."""

    representative: str = ""
    disclosure_date: Optional[date] = None
    transaction_date: Optional[date] = None
    ticker: Optional[str] = None
    asset_description: str = ""
    type: str = "unknown"
    amount: str = ""
    owner: str = "unknown"
    district: Optional[str] = None
    ptr_link: Optional[str] = None
    cap_gains_over_200_usd: Optional[bool] = None

    model_config = {"extra": "ignore"}

    @field_validator("disclosure_date", "transaction_date", mode="before")
    @classmethod
    def parse_date(cls, v):
        if v is None or v == "":
            return None
        if isinstance(v, date):
            return v
        # Try multiple date formats
        for fmt in ["%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y"]:
            try:
                return datetime.strptime(v, fmt).date()
            except ValueError:
                continue
        return None

    @field_validator("ticker", mode="before")
    @classmethod
    def clean_ticker(cls, v):
        if v == "--" or v == "N/A" or v == "":
            return None
        return v


class SenateTrade(BaseModel):
    """A trade disclosed by a Senate member.

    Note: The actual API schema uses 'senator' (full name) rather than
    first_name/last_name. This model supports both formats.
    """

    # New format: 'senator' field with full name
    senator: Optional[str] = None
    # Legacy format: first_name + last_name (for backwards compatibility)
    first_name: str = ""
    last_name: str = ""
    # Handle typo in source data: "date_recieved" vs "date_received"
    date_received: Optional[date] = Field(default=None, alias="date_recieved")
    office: Optional[str] = None
    ptr_link: Optional[str] = None
    transaction_date: Optional[date] = None
    owner: str = "unknown"
    ticker: Optional[str] = None
    asset_description: str = ""
    asset_type: Optional[str] = None
    type: str = "unknown"
    amount: str = ""
    comment: Optional[str] = None

    model_config = {"populate_by_name": True, "extra": "ignore"}

    @field_validator("date_received", "transaction_date", mode="before")
    @classmethod
    def parse_date(cls, v):
        if v is None or v == "":
            return None
        if isinstance(v, date):
            return v
        for fmt in ["%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y"]:
            try:
                return datetime.strptime(v, fmt).date()
            except ValueError:
                continue
        return None

    @field_validator("ticker", mode="before")
    @classmethod
    def clean_ticker(cls, v):
        if v == "--" or v == "N/A" or v == "":
            return None
        return v

    @property
    def representative(self) -> str:
        """Full name for compatibility with House trades.

        Uses 'senator' field if available (new format), otherwise
        combines first_name + last_name (legacy format).
        """
        if self.senator:
            return self.senator
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def disclosure_date(self) -> Optional[date]:
        """Alias for date_received for compatibility.

        Note: The new API format may not include disclosure date,
        so we fall back to transaction_date if needed.
        """
        return self.date_received or self.transaction_date


class NormalizedTrade(BaseModel):
    """A normalized trade that works for both House and Senate data."""

    member: str
    chamber: str  # "house" or "senate"
    party: Optional[str] = None  # "D", "R", "I", or None
    disclosure_date: Optional[date] = None
    transaction_date: Optional[date] = None
    ticker: Optional[str] = None
    asset_description: str
    transaction_type: str  # "purchase", "sale"
    amount: str
    owner: str
    link: Optional[str] = None

    @classmethod
    def from_house(cls, trade: HouseTrade) -> "NormalizedTrade":
        """Create from House trade."""
        tx_type = "purchase" if "purchase" in trade.type.lower() else "sale"
        return cls(
            member=trade.representative,
            chamber="house",
            disclosure_date=trade.disclosure_date,
            transaction_date=trade.transaction_date,
            ticker=trade.ticker,
            asset_description=trade.asset_description,
            transaction_type=tx_type,
            amount=trade.amount,
            owner=trade.owner.lower(),
            link=trade.ptr_link,
        )

    @classmethod
    def from_senate(cls, trade: SenateTrade) -> "NormalizedTrade":
        """Create from Senate trade."""
        tx_type = "purchase" if "purchase" in trade.type.lower() else "sale"
        return cls(
            member=trade.representative,
            chamber="senate",
            disclosure_date=trade.disclosure_date,
            transaction_date=trade.transaction_date,
            ticker=trade.ticker,
            asset_description=trade.asset_description,
            transaction_type=tx_type,
            amount=trade.amount,
            owner=trade.owner.lower(),
            link=trade.ptr_link,
        )

    def amount_midpoint(self) -> Optional[int]:
        """Extract approximate dollar amount from range string."""
        # Parse ranges like "$1,001 - $15,000" or "$15,001 - $50,000"
        import re
        cleaned = self.amount.replace(",", "").replace("$", "")
        match = re.search(r"(\d+)\s*-\s*(\d+)", cleaned)
        if match:
            low = int(match.group(1))
            high = int(match.group(2))
            return (low + high) // 2
        # Single value
        match = re.search(r"(\d+)", cleaned)
        if match:
            return int(match.group(1))
        return None

    @property
    def display_ticker(self) -> str:
        """Get a display-friendly ticker, with fallback for non-stock assets.

        Returns the actual ticker if available, otherwise returns a category
        indicator based on the asset description:
        - T-BILL: Treasury bills
        - FUND: Mutual funds and ETFs
        - PRIV: Private investments (LLCs, LPs, partnerships)
        - BOND: Bonds
        - OPT: Options
        - First 8 chars of description otherwise
        """
        if self.ticker:
            return self.ticker
        # Categorize non-stock assets
        desc = self.asset_description.upper()
        if "TREASURY" in desc:
            return "T-BILL"
        elif "FUND" in desc or "ETF" in desc:
            return "FUND"
        elif "LLC" in desc or "LP " in desc or " LP" in desc or "PARTNER" in desc:
            return "PRIV"
        elif "BOND" in desc:
            return "BOND"
        elif "OPTION" in desc:
            return "OPT"
        else:
            # Fallback: first 8 chars, no ellipsis
            return self.asset_description[:8].strip().upper()
