"""
Financial metrics calculation utilities.
Uses pandas/numpy; keeps pure-Python so unit tests run without AWS.
"""
from decimal import Decimal
from typing import Optional

import numpy as np
import pandas as pd


def compute_sma(series: pd.Series, window: int) -> Optional[Decimal]:
    """Simple moving average for the last `window` periods."""
    if len(series) < window:
        return None
    return Decimal(str(round(series.iloc[-window:].mean(), 6)))


def compute_ema(series: pd.Series, span: int) -> Optional[Decimal]:
    """Exponential moving average (EWM) for the last `span` periods."""
    if len(series) < span:
        return None
    ema = series.ewm(span=span, adjust=False).mean()
    return Decimal(str(round(float(ema.iloc[-1]), 6)))


def compute_volatility(close_series: pd.Series, trading_days: int = 252) -> Optional[Decimal]:
    """Annualised historical volatility from log-returns."""
    if len(close_series) < 2:
        return None
    log_returns = np.log(close_series / close_series.shift(1)).dropna()
    if log_returns.empty:
        return None
    daily_vol = log_returns.std()
    annualised = daily_vol * np.sqrt(trading_days)
    return Decimal(str(round(float(annualised), 6)))


def compute_vwap(close_series: pd.Series, volume_series: pd.Series) -> Optional[Decimal]:
    """Volume-weighted average price."""
    if len(close_series) == 0 or volume_series.sum() == 0:
        return None
    vwap = (close_series * volume_series).sum() / volume_series.sum()
    return Decimal(str(round(float(vwap), 6)))


def compute_rsi(close_series: pd.Series, period: int = 14) -> Optional[Decimal]:
    """Relative Strength Index (RSI-14)."""
    if len(close_series) < period + 1:
        return None
    delta = close_series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(com=period - 1, min_periods=period).mean()
    avg_loss = loss.ewm(com=period - 1, min_periods=period).mean()
    last_gain = float(avg_gain.iloc[-1])
    last_loss = float(avg_loss.iloc[-1])
    if last_loss == 0:
        # No losses in window → fully overbought
        return Decimal("100.0") if last_gain > 0 else Decimal("50.0")
    rs = last_gain / last_loss
    rsi_value = 100 - (100 / (1 + rs))
    if np.isnan(rsi_value):
        return None
    return Decimal(str(round(float(rsi_value), 2)))
