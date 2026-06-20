"""Unit tests for technical indicators."""

from __future__ import annotations

import math

from app.market import indicators


def test_sma_and_ema_insufficient_data() -> None:
    assert indicators.sma([1, 2], 5) is None
    assert indicators.ema([1, 2], 5) is None


def test_sma_basic() -> None:
    assert indicators.sma([2, 4, 6, 8], 4) == 5.0


def test_rsi_all_gains_is_100() -> None:
    closes = list(range(1, 30))  # strictly increasing
    assert indicators.rsi(closes) == 100.0


def test_rsi_within_bounds() -> None:
    closes = [10, 11, 10.5, 11.2, 10.8, 11.5, 11.1, 11.8, 11.3, 12.0,
              11.7, 12.2, 11.9, 12.5, 12.1, 12.8]
    val = indicators.rsi(closes)
    assert val is not None
    assert 0.0 <= val <= 100.0


def test_macd_returns_components() -> None:
    closes = [100 + math.sin(i / 3.0) * 5 + i * 0.2 for i in range(60)]
    res = indicators.macd(closes)
    assert res is not None
    assert res.histogram == res.macd - res.signal


def test_bollinger_percent_b() -> None:
    closes = [10.0] * 19 + [12.0]
    res = indicators.bollinger(closes, period=20)
    assert res is not None
    assert res.lower <= res.middle <= res.upper
    assert res.percent_b > 0.5  # last price above the mean


def test_trend_signal() -> None:
    up = [i for i in range(1, 80)]
    assert indicators.trend_signal(up) == "bullish"
    assert indicators.trend_signal([1, 2]) == "insufficient_data"
