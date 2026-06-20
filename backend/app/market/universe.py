"""Seed ticker universes per exchange.

yfinance has no constituent-listing endpoint, so we ship a curated seed list of
liquid, large-cap names per exchange to make the pipeline runnable end-to-end.
A production deployment replaces/augments this with a reference-data feed
(index constituents) loaded into a `universe` table and refreshed periodically.
"""

from __future__ import annotations

_SEED: dict[str, list[str]] = {
    "NSE": [
        "RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS", "ICICIBANK.NS",
        "HINDUNILVR.NS", "SBIN.NS", "BHARTIARTL.NS", "ITC.NS", "KOTAKBANK.NS",
        "LT.NS", "AXISBANK.NS", "BAJFINANCE.NS", "ASIANPAINT.NS", "MARUTI.NS",
        "SUNPHARMA.NS", "TITAN.NS", "WIPRO.NS", "ULTRACEMCO.NS", "NESTLEIND.NS",
    ],
    "BSE": [
        "RELIANCE.BO", "TCS.BO", "HDFCBANK.BO", "INFY.BO", "ICICIBANK.BO",
        "SBIN.BO", "ITC.BO", "BHARTIARTL.BO", "LT.BO", "KOTAKBANK.BO",
    ],
    "NASDAQ": [
        "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA", "AVGO",
        "COST", "PEP", "ADBE", "NFLX", "AMD", "INTC", "QCOM", "CSCO",
        "TXN", "AMGN", "HON", "INTU",
    ],
    "NYSE": [
        "JPM", "V", "WMT", "MA", "PG", "HD", "BAC", "KO", "DIS", "MRK",
        "CVX", "ABBV", "CRM", "WFC", "MCD", "XOM", "PFE", "T", "NKE", "ORCL",
    ],
    "LSE": [
        "AZN.L", "SHEL.L", "HSBA.L", "ULVR.L", "BP.L", "GSK.L", "RIO.L",
        "DGE.L", "GLEN.L", "BATS.L",
    ],
    "XETRA": [
        "SAP.DE", "SIE.DE", "ALV.DE", "DTE.DE", "AIR.DE", "MBG.DE",
        "BMW.DE", "BAS.DE", "BAYN.DE", "VOW3.DE",
    ],
    "TSE": [
        "7203.T", "6758.T", "9984.T", "8306.T", "6861.T", "9433.T",
        "8035.T", "4063.T", "6098.T", "7974.T",
    ],
    "ASX": [
        "BHP.AX", "CBA.AX", "CSL.AX", "NAB.AX", "WBC.AX", "ANZ.AX",
        "WES.AX", "MQG.AX", "RIO.AX", "WOW.AX",
    ],
    "TSX": [
        "RY.TO", "TD.TO", "ENB.TO", "CNR.TO", "CP.TO", "BMO.TO",
        "BNS.TO", "SU.TO", "TRP.TO", "SHOP.TO",
    ],
    "SGX": [
        "D05.SI", "O39.SI", "U11.SI", "Z74.SI", "C6L.SI", "C38U.SI",
        "A17U.SI", "BN4.SI", "S68.SI", "G13.SI",
    ],
}


def seed_universe(exchange: str, *, limit: int | None = None) -> list[str]:
    """Return the seed ticker list for an exchange (empty if unknown)."""
    tickers = _SEED.get(exchange.upper(), [])
    return tickers[:limit] if limit else list(tickers)
