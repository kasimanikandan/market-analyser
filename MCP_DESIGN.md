# MCP-Centric Market Data & Prediction Design

**Version**: 2.0 (design revision)
**Date**: 2026-06-18
**Supersedes**: the data-collection portions of [AGENT_DESIGN.md](AGENT_DESIGN.md)

---

## 1. Why MCP

The first design had each AI agent calling market-data provider SDKs directly.
This revision extracts all market-data access behind a **Model Context Protocol
(MCP) server**. The benefits:

- **Standardized, reusable tools** — the same `market-data` MCP server is consumed
  by the autonomous analysis pipeline *and* by any other MCP client (Claude
  Desktop, an internal ops console, a notebook) without re-implementing access.
- **Clean separation of concerns** — data acquisition, normalization, storage,
  and indicator math live in the MCP server; the LLM only reasons over tool
  results.
- **Write-through persistence** — every fetch lands in an efficient time-series
  store (TimescaleDB) and a hot cache (Redis), so repeated analyses are cheap and
  we accumulate history for back-testing recommendation performance.
- **Auditability** — tool calls are logged with inputs/outputs, giving a full
  trace of what data drove each prediction.

```
┌──────────────────────────────────────────────────────────────┐
│  Analysis Pipeline (Celery task)  ── acts as MCP client        │
│                                                                │
│   anthropic tool_runner  ◄──►  Claude claude-opus-4-8          │
│        │  async_mcp_tool(...)                                  │
└────────┼───────────────────────────────────────────────────────┘
         │  MCP (stdio / streamable HTTP)
┌────────▼───────────────────────────────────────────────────────┐
│  market-data MCP Server (FastMCP)                              │
│   Tools:                                                        │
│    • get_market_status(exchange)                               │
│    • list_universe(exchange, limit)                            │
│    • fetch_ohlcv(ticker, period, interval)   ─┐ write-through  │
│    • fetch_fundamentals(ticker)              ─┤                │
│    • fetch_news(ticker, lookback_hours)      ─┘                │
│    • query_ohlcv(ticker, start, end)   (read from store)       │
│    • compute_indicators(ticker, indicators)                    │
│    • screen_candidates(exchange, filters)                      │
└──────┬───────────────────────────────┬─────────────────────────┘
       │                               │
┌──────▼─────────┐            ┌────────▼──────────┐
│  Providers     │            │  Data Store        │
│  yfinance      │            │  TimescaleDB       │
│  Alpha Vantage │            │  (OHLCV hypertable) │
│  Polygon.io    │            │  Redis (hot cache)  │
│  NewsAPI       │            │  MongoDB (news/raw) │
└────────────────┘            └────────────────────┘
```

---

## 2. The Efficient Data Store

### 2.1 TimescaleDB hypertable — `ohlcv_bars`

OHLCV is append-heavy, time-ordered, queried by `(ticker, time-range)`. A
TimescaleDB hypertable on the `ts` column gives automatic time-partitioning
(chunks), columnar compression for old chunks, and fast range scans.

| Column      | Type            | Notes                                  |
|-------------|-----------------|----------------------------------------|
| `ticker`    | text            | e.g. `RELIANCE.NS`                     |
| `exchange`  | text            | `NSE`, `NASDAQ`, …                     |
| `ts`        | timestamptz     | bar timestamp (partition key)          |
| `interval`  | text            | `1d`, `5m`, …                         |
| `open/high/low/close` | numeric(18,4) |                              |
| `volume`    | bigint          |                                        |
| `source`    | text            | provider that supplied the bar         |

Primary key `(ticker, interval, ts)` → idempotent upserts (`ON CONFLICT DO
UPDATE`). After creating the table, `create_hypertable('ohlcv_bars', 'ts')` and a
compression policy compress chunks older than 30 days.

### 2.2 Redis hot cache

- `ohlcv:{ticker}:{interval}:latest` → most recent bars (TTL 15 min during
  market hours, 12 h after close).
- `fundamentals:{ticker}` → TTL 24 h.
- `market_status:{exchange}` → TTL 60 s.
- Cache-aside in tools: read cache → on miss, hit provider → write store + cache.

### 2.3 MongoDB

Unstructured/raw news articles and full per-run AI analysis documents (already in
the base design) — referenced by ticker and date.

---

## 3. The MCP Tools

Each tool is a typed function on the FastMCP server. Inputs/outputs are JSON;
Pydantic models validate both ends.

| Tool | Purpose | Side effect |
|---|---|---|
| `get_market_status` | Is the exchange open? next open/close | cache |
| `list_universe` | Tickers actively listed on an exchange | — |
| `fetch_ohlcv` | Pull OHLCV from provider, normalize | **write-through** to store + cache |
| `fetch_fundamentals` | Valuation/growth/quality metrics | write-through |
| `fetch_news` | Recent headlines for a ticker | store raw in Mongo |
| `query_ohlcv` | Read bars from the store (no provider call) | — |
| `compute_indicators` | RSI, SMA, EMA, MACD, Bollinger, ATR from stored bars | — |
| `screen_candidates` | Rank/filter a universe by a quick composite score | — |

**Design rules**
- Tools that fetch always persist (write-through), so later `query_ohlcv` /
  `compute_indicators` calls are pure store reads — fast and free.
- Tools return compact, model-friendly summaries (not megabytes of raw bars):
  e.g. `compute_indicators` returns the latest indicator values + short series,
  not the full 5-year history.
- All tool errors are returned as structured `is_error` tool results so Claude
  can react (fall back to another provider, widen the window, etc.).

---

## 4. The LLM Analysis & Prediction Flow

The pipeline connects to the MCP server and hands the tools to Claude via the
SDK tool runner. Claude autonomously decides which tools to call to build its
picture, then we force a final **structured prediction** using
`client.messages.parse()` against a Pydantic schema.

```
1. Pipeline opens an MCP client session to the market-data server.
2. list_tools() → wrap each as async_mcp_tool for the tool_runner.
3. Stage A — Screen:  Claude calls screen_candidates + list_universe to pick
   ~20 candidates for the exchange.
4. Stage B — Deep dive: for each candidate Claude calls fetch_ohlcv /
   compute_indicators / fetch_fundamentals / fetch_news as needed.
5. Stage C — Predict: a final messages.parse() call returns a
   StockPrediction[] structured object (Top 10), each with:
      ticker, action, confidence, risk, price targets (1w/1m/3m),
      stop_loss, position_size_pct, key_factors[], rationale.
6. Predictions are persisted (PostgreSQL immutable recs + Mongo full doc) and
   handed to the notification dispatch agent.
```

**Model settings** (per the claude-api skill):
- `model="claude-opus-4-8"`, `thinking={"type": "adaptive"}` for the reasoning.
- **Streaming** for the deep-dive/predict calls (large outputs).
- Token usage tracked per run against `PER_PIPELINE_TOKEN_BUDGET`.

> Prediction is explicitly probabilistic and **not financial advice**
> (REQ-COMP-001). Confidence scores reflect signal confluence, not certainty.

### 4.1 Connection options

| Option | When | How |
|---|---|---|
| **Local MCP over stdio** (default) | Pipeline co-located with the MCP server | `stdio_client` + `ClientSession` + `async_mcp_tool` + `tool_runner` |
| **Streamable HTTP MCP** | MCP server runs as its own service/replica set | same client, HTTP transport |
| **Remote MCP connector** | Let Claude connect directly, less client code | `mcp_servers` param on `messages.create` |

We use **local stdio** by default (simplest to operate, server and pipeline ship
together), and the server is *also* runnable standalone for Claude Desktop.

---

## 5. Code Map

```
backend/app/
├── db/models/market.py        # OHLCV hypertable + fundamentals ORM
├── market/
│   ├── providers/
│   │   ├── base.py            # MarketDataProvider protocol
│   │   └── yfinance_provider.py
│   ├── indicators.py         # RSI/SMA/EMA/MACD/Bollinger/ATR (numpy)
│   └── storage.py            # write-through store + cache-aside reads
├── mcp/
│   ├── server.py             # FastMCP server + tool registrations
│   └── tools.py              # tool implementations (provider+storage glue)
└── agents/
    ├── schemas.py            # StockPrediction, AnalysisResult (Pydantic)
    └── analysis_client.py    # MCP client + tool_runner + messages.parse()
```

---

## 6. Running the MCP server

```bash
# Standalone (e.g. for Claude Desktop) — stdio
python -m app.mcp.server

# The analysis pipeline spawns/connects to it automatically per run.
```

Claude Desktop `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "market-data": {
      "command": "python",
      "args": ["-m", "app.mcp.server"],
      "env": { "DATABASE_URL": "…", "ALPHA_VANTAGE_API_KEY": "…" }
    }
  }
}
```
