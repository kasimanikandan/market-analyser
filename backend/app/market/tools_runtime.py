"""Process-wide provider + store wiring for the MCP server.

Kept tiny and swappable: tests and the analysis pipeline can inject a fake
provider or an alternate store via ``configure``. Lazily initialized so importing
the MCP server module never touches the network or DB.
"""

from __future__ import annotations

from app.market.providers.base import MarketDataProvider
from app.market.storage import MarketStore

_provider: MarketDataProvider | None = None
_store: MarketStore | None = None


def configure(*, provider: MarketDataProvider | None = None, store: MarketStore | None = None) -> None:
    global _provider, _store
    if provider is not None:
        _provider = provider
    if store is not None:
        _store = store


def get_provider() -> MarketDataProvider:
    global _provider
    if _provider is None:
        from app.market.providers.yfinance_provider import YFinanceProvider

        _provider = YFinanceProvider()
    return _provider


def get_store() -> MarketStore:
    global _store
    if _store is None:
        _store = MarketStore()
    return _store
