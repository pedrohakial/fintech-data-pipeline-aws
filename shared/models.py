"""
Domain models for the fintech data pipeline.
"""
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Optional
import uuid


@dataclass
class PriceRecord:
    """Raw price record from ingest CSV."""
    ticker: str
    timestamp: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int

    @classmethod
    def from_dict(cls, d: dict) -> "PriceRecord":
        return cls(
            ticker=d["ticker"].upper(),
            timestamp=datetime.fromisoformat(d["timestamp"]),
            open=Decimal(str(d["open"])),
            high=Decimal(str(d["high"])),
            low=Decimal(str(d["low"])),
            close=Decimal(str(d["close"])),
            volume=int(d["volume"]),
        )


@dataclass
class MarketMetrics:
    """Processed metrics for a ticker window."""
    record_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    ticker: str = ""
    window_start: Optional[datetime] = None
    window_end: Optional[datetime] = None
    sma_5: Optional[Decimal] = None      # 5-period simple moving average
    sma_20: Optional[Decimal] = None     # 20-period simple moving average
    ema_12: Optional[Decimal] = None     # 12-period exponential moving average
    volatility: Optional[Decimal] = None # annualised volatility (std of log-returns)
    vwap: Optional[Decimal] = None       # volume-weighted average price
    rsi: Optional[Decimal] = None        # relative strength index (14)
    alert_triggered: bool = False
    alert_reason: str = ""
    processed_at: datetime = field(default_factory=datetime.utcnow)

    def to_dynamodb_item(self) -> dict:
        """Serialise to a DynamoDB-compatible dict."""
        return {
            "record_id": self.record_id,
            "ticker": self.ticker,
            "window_start": self.window_start.isoformat() if self.window_start else None,
            "window_end": self.window_end.isoformat() if self.window_end else None,
            "sma_5": str(self.sma_5) if self.sma_5 is not None else None,
            "sma_20": str(self.sma_20) if self.sma_20 is not None else None,
            "ema_12": str(self.ema_12) if self.ema_12 is not None else None,
            "volatility": str(self.volatility) if self.volatility is not None else None,
            "vwap": str(self.vwap) if self.vwap is not None else None,
            "rsi": str(self.rsi) if self.rsi is not None else None,
            "alert_triggered": self.alert_triggered,
            "alert_reason": self.alert_reason,
            "processed_at": self.processed_at.isoformat(),
        }
