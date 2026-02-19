"""
Unit tests for financial metric calculations (no AWS mocking needed).
"""
from decimal import Decimal

import numpy as np
import pandas as pd
import pytest

from shared.metrics import (
    compute_ema,
    compute_rsi,
    compute_sma,
    compute_volatility,
    compute_vwap,
)


def _series(*values):
    return pd.Series(list(values), dtype=float)


class TestSMA:
    def test_basic(self):
        s = _series(10, 20, 30, 40, 50)
        result = compute_sma(s, 5)
        assert result == Decimal("30.0")

    def test_insufficient_data_returns_none(self):
        s = _series(10, 20)
        assert compute_sma(s, 5) is None

    def test_window_of_one(self):
        s = _series(42.0)
        assert compute_sma(s, 1) == Decimal("42.0")

    def test_uses_tail(self):
        s = _series(100, 200, 10, 20, 30)  # tail is [10,20,30], avg=20 for w=3
        result = compute_sma(s, 3)
        assert result == Decimal("20.0")


class TestEMA:
    def test_sufficient_data(self):
        prices = [float(i) for i in range(1, 14)]
        s = pd.Series(prices)
        result = compute_ema(s, 12)
        assert result is not None
        # EMA-12 of 1..13 should be between 1 and 13
        assert Decimal("1") < result < Decimal("13")

    def test_insufficient_data(self):
        s = _series(10, 20)
        assert compute_ema(s, 12) is None


class TestVolatility:
    def test_constant_prices_zero_vol(self):
        s = _series(*([100.0] * 30))
        result = compute_volatility(s)
        assert result is not None
        assert result == Decimal("0.0")

    def test_returns_positive_for_random(self):
        rng = np.random.default_rng(42)
        prices = pd.Series(100 * np.cumprod(1 + rng.normal(0, 0.01, 50)))
        result = compute_volatility(prices)
        assert result is not None
        assert result > Decimal("0")

    def test_too_short(self):
        s = _series(100.0)
        assert compute_volatility(s) is None


class TestVWAP:
    def test_basic(self):
        close = _series(10.0, 20.0, 30.0)
        volume = _series(100, 200, 300)
        # (10*100 + 20*200 + 30*300) / 600 = (1000+4000+9000)/600 = 14000/600
        expected = Decimal("23.333333")
        result = compute_vwap(close, volume)
        assert result is not None
        assert abs(result - expected) < Decimal("0.00001")

    def test_zero_volume(self):
        close = _series(10.0)
        volume = _series(0)
        assert compute_vwap(close, volume) is None


class TestRSI:
    def test_sufficient_data(self):
        rng = np.random.default_rng(7)
        prices = pd.Series(100 * np.cumprod(1 + rng.normal(0, 0.01, 30)))
        result = compute_rsi(prices, 14)
        assert result is not None
        assert Decimal("0") <= result <= Decimal("100")

    def test_insufficient_data(self):
        s = _series(*([10.0] * 5))
        assert compute_rsi(s, 14) is None

    def test_all_gains_near_100(self):
        # Monotonically increasing prices → RSI should approach 100
        prices = pd.Series([float(i) for i in range(1, 40)])
        result = compute_rsi(prices, 14)
        assert result is not None
        assert result > Decimal("90")

    def test_all_losses_near_0(self):
        # Monotonically decreasing prices → RSI should approach 0
        prices = pd.Series([float(i) for i in range(40, 0, -1)])
        result = compute_rsi(prices, 14)
        assert result is not None
        assert result < Decimal("10")
