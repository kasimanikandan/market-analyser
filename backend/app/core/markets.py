"""Supported markets / exchanges configuration.

Configuration-driven so admins can add exchanges without code changes
(REQ-MARKET-002). Each exchange declares its country, currency, timezone,
and local trading hours.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import time


@dataclass(frozen=True)
class Exchange:
    code: str
    name: str
    country: str
    currency: str
    timezone: str
    open_time: time
    close_time: time
    index_symbols: tuple[str, ...]


SUPPORTED_EXCHANGES: dict[str, Exchange] = {
    "NYSE": Exchange("NYSE", "New York Stock Exchange", "US", "USD",
                     "America/New_York", time(9, 30), time(16, 0), ("^GSPC", "^DJI")),
    "NASDAQ": Exchange("NASDAQ", "NASDAQ", "US", "USD",
                       "America/New_York", time(9, 30), time(16, 0), ("^IXIC",)),
    "AMEX": Exchange("AMEX", "NYSE American", "US", "USD",
                     "America/New_York", time(9, 30), time(16, 0), ("^XAX",)),
    "NSE": Exchange("NSE", "National Stock Exchange of India", "IN", "INR",
                    "Asia/Kolkata", time(9, 15), time(15, 30), ("^NSEI",)),
    "BSE": Exchange("BSE", "Bombay Stock Exchange", "IN", "INR",
                    "Asia/Kolkata", time(9, 15), time(15, 30), ("^BSESN",)),
    "LSE": Exchange("LSE", "London Stock Exchange", "GB", "GBP",
                    "Europe/London", time(8, 0), time(16, 30), ("^FTSE",)),
    "AIM": Exchange("AIM", "Alternative Investment Market", "GB", "GBP",
                    "Europe/London", time(8, 0), time(16, 30), ("^FTAI",)),
    "XETRA": Exchange("XETRA", "Deutsche Börse XETRA", "DE", "EUR",
                      "Europe/Berlin", time(9, 0), time(17, 30), ("^GDAXI",)),
    "TSE": Exchange("TSE", "Tokyo Stock Exchange", "JP", "JPY",
                    "Asia/Tokyo", time(9, 0), time(15, 0), ("^N225",)),
    "ASX": Exchange("ASX", "Australian Securities Exchange", "AU", "AUD",
                    "Australia/Sydney", time(10, 0), time(16, 0), ("^AXJO",)),
    "TSX": Exchange("TSX", "Toronto Stock Exchange", "CA", "CAD",
                    "America/Toronto", time(9, 30), time(16, 0), ("^GSPTSE",)),
    "SGX": Exchange("SGX", "Singapore Exchange", "SG", "SGD",
                    "Asia/Singapore", time(9, 0), time(17, 0), ("^STI",)),
}


def get_exchange(code: str) -> Exchange:
    exchange = SUPPORTED_EXCHANGES.get(code.upper())
    if exchange is None:
        raise KeyError(f"Unsupported exchange: {code}")
    return exchange
