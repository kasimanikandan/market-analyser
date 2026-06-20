"""FastMCP server exposing the market-data tools.

Run standalone (e.g. for Claude Desktop) over stdio:

    python -m app.mcp.server

The analysis pipeline also launches/connects to this server per run (see
``app/agents/analysis_client.py``). The server is stateless across requests —
all state lives in TimescaleDB/Redis — so it scales horizontally: run as many
replicas as demand requires behind the streamable-HTTP transport.
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from app.market import tools_runtime
from app.mcp import tools

mcp = FastMCP("market-data")


@mcp.tool()
async def get_market_status(exchange: str) -> dict:
    """Check whether an exchange is open and return its trading session window.

    Args:
        exchange: Exchange code, e.g. "NSE", "NASDAQ", "LSE".
    """
    return await tools.get_market_status(exchange)


@mcp.tool()
async def fetch_ohlcv(
    ticker: str, exchange: str, period: str = "1y", interval: str = "1d"
) -> dict:
    """Fetch OHLCV price bars from the data provider and persist them.

    Args:
        ticker: Provider symbol, e.g. "RELIANCE.NS" or "AAPL".
        exchange: Exchange code the ticker belongs to.
        period: History window, e.g. "1mo", "6mo", "1y", "5y".
        interval: Bar size, e.g. "1d", "1h", "5m".
    """
    provider, store = tools_runtime.get_provider(), tools_runtime.get_store()
    return await tools.fetch_ohlcv(
        provider, store, ticker, exchange, period=period, interval=interval
    )


@mcp.tool()
async def query_ohlcv(ticker: str, interval: str = "1d", limit: int = 250) -> dict:
    """Read previously stored price bars without calling the data provider.

    Args:
        ticker: Provider symbol.
        interval: Bar size to read.
        limit: Maximum number of most-recent bars to return.
    """
    return await tools.query_ohlcv(tools_runtime.get_store(), ticker, interval=interval, limit=limit)


@mcp.tool()
async def compute_indicators(ticker: str, interval: str = "1d") -> dict:
    """Compute RSI, SMA/EMA, MACD, Bollinger Bands, ATR and trend from stored bars.

    Args:
        ticker: Provider symbol (must have stored bars; call fetch_ohlcv first).
        interval: Bar size to analyze.
    """
    return await tools.compute_indicators(tools_runtime.get_store(), ticker, interval=interval)


@mcp.tool()
async def fetch_fundamentals(ticker: str, exchange: str) -> dict:
    """Fetch valuation/growth/quality fundamentals and persist them.

    Args:
        ticker: Provider symbol.
        exchange: Exchange code the ticker belongs to.
    """
    provider, store = tools_runtime.get_provider(), tools_runtime.get_store()
    return await tools.fetch_fundamentals(provider, store, ticker, exchange)


@mcp.tool()
async def fetch_news(ticker: str, lookback_hours: int = 48) -> dict:
    """Fetch recent news headlines for a ticker.

    Args:
        ticker: Provider symbol.
        lookback_hours: How many hours back to include.
    """
    return await tools.fetch_news(tools_runtime.get_provider(), ticker, lookback_hours=lookback_hours)


@mcp.tool()
async def screen_candidates(tickers: list[str], interval: str = "1d", top_n: int = 20) -> dict:
    """Rank a list of tickers by a quick momentum/RSI/trend composite score.

    Args:
        tickers: Candidate symbols to screen (must have stored bars).
        interval: Bar size to score on.
        top_n: Number of top-ranked candidates to return.
    """
    return await tools.screen_candidates(
        tools_runtime.get_store(), tickers, interval=interval, top_n=top_n
    )


def main() -> None:
    mcp.run()  # stdio transport by default


if __name__ == "__main__":
    main()
