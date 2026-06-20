"""Technical indicators computed with numpy (no pandas dependency).

Each function takes a sequence of closing prices (or OHLC) and returns the most
recent value(s). Functions return ``None`` when there is insufficient history,
so callers can surface "not enough data" rather than a misleading number.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np


def sma(closes: Sequence[float], period: int) -> float | None:
    if len(closes) < period:
        return None
    return float(np.mean(np.asarray(closes[-period:], dtype=float)))


def ema(closes: Sequence[float], period: int) -> float | None:
    if len(closes) < period:
        return None
    arr = np.asarray(closes, dtype=float)
    k = 2.0 / (period + 1.0)
    ema_val = float(np.mean(arr[:period]))  # seed with SMA of first `period`
    for price in arr[period:]:
        ema_val = price * k + ema_val * (1.0 - k)
    return ema_val


def rsi(closes: Sequence[float], period: int = 14) -> float | None:
    if len(closes) < period + 1:
        return None
    arr = np.asarray(closes, dtype=float)
    deltas = np.diff(arr)
    gains = np.where(deltas > 0, deltas, 0.0)
    losses = np.where(deltas < 0, -deltas, 0.0)
    avg_gain = float(np.mean(gains[:period]))
    avg_loss = float(np.mean(losses[:period]))
    # Wilder's smoothing for the remaining periods.
    for i in range(period, len(deltas)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1.0 + rs))


@dataclass(frozen=True, slots=True)
class MACDResult:
    macd: float
    signal: float
    histogram: float


def macd(
    closes: Sequence[float], fast: int = 12, slow: int = 26, signal: int = 9
) -> MACDResult | None:
    if len(closes) < slow + signal:
        return None
    arr = np.asarray(closes, dtype=float)
    macd_series = []
    # Build the MACD line over a trailing window, then EMA it for the signal.
    for end in range(slow, len(arr) + 1):
        window = arr[:end]
        fast_ema = ema(window, fast)
        slow_ema = ema(window, slow)
        if fast_ema is None or slow_ema is None:
            continue
        macd_series.append(fast_ema - slow_ema)
    if len(macd_series) < signal:
        return None
    signal_line = ema(macd_series, signal)
    if signal_line is None:
        return None
    macd_line = macd_series[-1]
    return MACDResult(macd=macd_line, signal=signal_line, histogram=macd_line - signal_line)


@dataclass(frozen=True, slots=True)
class BollingerResult:
    upper: float
    middle: float
    lower: float
    percent_b: float


def bollinger(
    closes: Sequence[float], period: int = 20, num_std: float = 2.0
) -> BollingerResult | None:
    if len(closes) < period:
        return None
    window = np.asarray(closes[-period:], dtype=float)
    middle = float(np.mean(window))
    std = float(np.std(window))
    upper = middle + num_std * std
    lower = middle - num_std * std
    last = float(closes[-1])
    percent_b = (last - lower) / (upper - lower) if upper != lower else 0.5
    return BollingerResult(upper=upper, middle=middle, lower=lower, percent_b=percent_b)


def atr(
    highs: Sequence[float],
    lows: Sequence[float],
    closes: Sequence[float],
    period: int = 14,
) -> float | None:
    n = len(closes)
    if n < period + 1 or len(highs) != n or len(lows) != n:
        return None
    h = np.asarray(highs, dtype=float)
    low_arr = np.asarray(lows, dtype=float)
    c = np.asarray(closes, dtype=float)
    prev_close = c[:-1]
    tr = np.maximum.reduce([
        h[1:] - low_arr[1:],
        np.abs(h[1:] - prev_close),
        np.abs(low_arr[1:] - prev_close),
    ])
    return float(np.mean(tr[-period:]))


def trend_signal(closes: Sequence[float]) -> str:
    """Quick qualitative trend label from SMA(20) vs SMA(50)."""
    s20, s50 = sma(closes, 20), sma(closes, 50)
    if s20 is None or s50 is None:
        return "insufficient_data"
    if s20 > s50 * 1.01:
        return "bullish"
    if s20 < s50 * 0.99:
        return "bearish"
    return "neutral"
