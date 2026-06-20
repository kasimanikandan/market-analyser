# AI Agent Design — Multi-Agent Market Analysis System

**Version**: 1.0  
**Date**: 2026-06-18  
**AI Model**: Claude claude-opus-4-8 (Anthropic)

---

## 1. Agent Architecture Overview

The system uses a **sequential-parallel pipeline** of specialized agents. Each agent is a standalone Python class that receives a shared `PipelineState` context, performs focused work via Claude + tool calls, and returns structured output.

```
PipelineOrchestrator (Celery task)
│
├── Phase 1 [Sequential]
│   └── MarketDataAgent
│       ├── Fetches full exchange universe
│       ├── Pre-screens top candidates (top ~50)
│       └── Returns: normalized OHLCV + metadata
│
├── Phase 2 [Parallel — all read Phase 1 output]
│   ├── TechnicalAnalysisAgent
│   │   ├── Computes indicators (pandas-ta / TA-Lib)
│   │   └── AI interprets patterns + ranks by technical score
│   │
│   ├── FundamentalAnalysisAgent
│   │   ├── Fetches financial statements
│   │   └── AI scores quality, value, growth
│   │
│   ├── SentimentAnalysisAgent
│   │   ├── Fetches news (NewsAPI) + social (Reddit)
│   │   └── AI synthesizes sentiment score per ticker
│   │
│   └── MacroContextAgent
│       ├── Fetches macro indicators (FRED, etc.)
│       └── AI outputs macro risk level + sector rotation signal
│
├── Phase 3 [Sequential — reads all Phase 2 outputs]
│   └── RecommendationEngineAgent
│       ├── Combines scores (weighted by user risk tolerance)
│       ├── Applies portfolio context (optional)
│       └── Returns: ranked Top 10 with price targets + rationale
│
└── Phase 4 [Parallel]
    ├── ReportGenerationAgent
    │   └── Formats structured recs into human-readable report
    └── NotificationDispatchAgent
        ├── Email (SendGrid)
        ├── Mobile Push (FCM)
        └── Web Push (VAPID)
```

---

## 2. PipelineState

The orchestrator passes a `PipelineState` object between phases. Agents read from it and write their results back via the orchestrator (not directly — keeps state management centralized).

```python
# backend/app/agents/state.py
from pydantic import BaseModel
from datetime import date, datetime
from typing import Any

class AgentOutput(BaseModel):
    agent_name: str
    success: bool
    data: dict[str, Any]
    tokens_used: int
    duration_ms: int
    error: str | None = None

class PipelineState(BaseModel):
    run_id: str
    user_id: str
    exchange: str
    analysis_date: date
    risk_tolerance: str           # Conservative | Moderate | Aggressive
    expertise_level: str          # Beginner | Intermediate | Advanced
    confidence_threshold: int

    # Phase 1 output
    market_data: dict[str, Any] = {}
    pre_screened_tickers: list[str] = []

    # Phase 2 outputs
    technical_scores: dict[str, Any] = {}
    fundamental_scores: dict[str, Any] = {}
    sentiment_scores: dict[str, Any] = {}
    macro_context: dict[str, Any] = {}

    # Phase 3 output
    recommendations: list[dict] = []

    # Phase 4 outputs
    report_html: str = ""
    report_text: str = ""
    notifications_sent: list[str] = []

    # Tracking
    agent_outputs: list[AgentOutput] = []
    total_tokens_used: int = 0
    token_budget: int = 500_000       # per pipeline run
    started_at: datetime | None = None
    completed_at: datetime | None = None

    def remaining_token_budget(self) -> int:
        return self.token_budget - self.total_tokens_used

    def to_context(self) -> dict[str, Any]:
        """Returns a serializable dict for agent consumption."""
        return self.model_dump(exclude={"agent_outputs"})
```

---

## 3. Individual Agent Implementations

### 3.1 MarketDataAgent

```python
# backend/app/agents/market_data_agent.py
from __future__ import annotations
from app.agents.base_agent import BaseMarketAgent, AgentResult
from app.services.market_data_service import MarketDataService
import json

class MarketDataAgent(BaseMarketAgent):
    agent_name = "market_data"
    system_prompt = """
You are a market data coordinator agent. Your job is to:
1. Screen the full exchange universe to identify the most promising candidates
2. Collect comprehensive OHLCV and metadata for top candidates
3. Return clean, structured data for downstream analysis agents

You have access to market data tools. Use them systematically.
Return ONLY structured data — no narrative commentary.

Important:
- Pre-screen the full universe using the screen_universe tool first
- Only fetch detailed data for the top 50 candidates (by composite score)
- Flag any data quality issues (missing data, outliers)
"""

    TOOLS = [
        {
            "name": "screen_universe",
            "description": "Pre-screen all listed securities and return top candidates by composite momentum+volume score",
            "input_schema": {
                "type": "object",
                "properties": {
                    "exchange": {"type": "string", "description": "Exchange code (e.g., NSE, NYSE)"},
                    "top_n": {"type": "integer", "default": 50, "description": "Number of top candidates to return"}
                },
                "required": ["exchange"],
                "additionalProperties": False
            }
        },
        {
            "name": "fetch_ohlcv_batch",
            "description": "Fetch OHLCV data for a batch of symbols",
            "input_schema": {
                "type": "object",
                "properties": {
                    "symbols": {"type": "array", "items": {"type": "string"}, "maxItems": 50},
                    "exchange": {"type": "string"},
                    "period": {"type": "string", "enum": ["6mo", "1y", "2y"], "default": "1y"}
                },
                "required": ["symbols", "exchange"],
                "additionalProperties": False
            }
        },
        {
            "name": "get_market_status",
            "description": "Check if the exchange is open today and get trading hours",
            "input_schema": {
                "type": "object",
                "properties": {"exchange": {"type": "string"}},
                "required": ["exchange"],
                "additionalProperties": False
            }
        }
    ]

    async def run(self, context: dict) -> AgentResult:
        from app.agents.tool_executor import run_tool_loop
        from anthropic import AsyncAnthropic

        client = AsyncAnthropic()
        messages = [
            {
                "role": "user",
                "content": f"""
Collect market data for exchange: {context['exchange']}
Analysis date: {context['analysis_date']}

Steps:
1. Check market status (is the market open today?)
2. Screen the full universe to get top 50 candidates
3. Fetch 1-year OHLCV data for all 50 candidates
4. Return a JSON object with:
   - market_status: open/closed/holiday
   - pre_screened_tickers: list of tickers
   - ohlcv_data: dict mapping ticker -> price data
   - metadata: dict mapping ticker -> (company_name, sector, market_cap)
"""
            }
        ]

        response, tokens = await self.call_claude(
            messages=messages,
            tools=self.TOOLS,
            max_tokens=16000,
        )

        # Parse structured output from last text block
        output_text = next(
            (b.text for b in response.content if b.type == "text"), "{}"
        )
        try:
            output_data = json.loads(output_text)
        except json.JSONDecodeError:
            output_data = {"raw": output_text}

        return AgentResult(
            agent_name=self.agent_name,
            success=True,
            data=output_data,
            tokens_used=tokens,
        )
```

---

### 3.2 TechnicalAnalysisAgent

```python
# backend/app/agents/technical_analysis_agent.py

SYSTEM_PROMPT = """
You are an expert technical analyst with 20+ years of experience.
You receive OHLCV data and pre-computed technical indicators.
Your job is to:
1. Identify the strongest bullish technical setups from the candidate list
2. Detect significant chart patterns (with high confidence only)
3. Score each stock 0-100 on technical signal strength
4. Identify key support/resistance levels

Scoring rubric:
- 80-100: Multiple converging bullish signals (rare — be selective)
- 60-79: Clear bullish setup with 1-2 supporting signals
- 40-59: Neutral or mixed signals
- 20-39: Bearish signals present
- 0-19: Strong bearish setup

Be conservative. A score of 85+ should be given to <10% of candidates.
Return structured JSON only — no narrative.
"""

INDICATOR_TOOLS = [
    {
        "name": "compute_indicators",
        "description": "Compute technical indicators for a batch of symbols using pandas-ta",
        "input_schema": {
            "type": "object",
            "properties": {
                "symbols": {"type": "array", "items": {"type": "string"}},
                "indicators": {
                    "type": "array",
                    "items": {"type": "string", "enum": [
                        "rsi", "macd", "ema_20", "ema_50", "ema_200",
                        "bollinger", "atr", "volume_sma", "stochastic", "adx"
                    ]}
                }
            },
            "required": ["symbols", "indicators"],
            "additionalProperties": False
        }
    },
    {
        "name": "detect_patterns",
        "description": "Detect chart patterns for a symbol using TA-Lib",
        "input_schema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string"},
                "patterns": {
                    "type": "array",
                    "items": {"type": "string", "enum": [
                        "head_and_shoulders", "double_top", "double_bottom",
                        "ascending_triangle", "descending_triangle",
                        "cup_and_handle", "bull_flag", "bear_flag"
                    ]}
                }
            },
            "required": ["symbol"],
            "additionalProperties": False
        }
    }
]
```

---

### 3.3 RecommendationEngineAgent

The most critical agent — synthesizes all previous analysis.

```python
SYSTEM_PROMPT = """
You are the chief investment strategist of an AI research firm.
You have received analysis from four specialist agents:
- Technical Analysis (scores, patterns, levels)
- Fundamental Analysis (quality, value, growth scores)
- Sentiment Analysis (news + social sentiment scores)
- Macro Context (macro risk level, sector rotation signals)

Your job is to:
1. Compute a composite score for each candidate using the provided weights
2. Apply any exclusions (stocks hitting stop-losses, flagged for data issues)
3. Select the Top 10 ranked recommendations
4. For each recommendation, provide:
   a. Price targets (1 week, 1 month, 3 months) — conservative estimates
   b. Stop-loss level (risk management)
   c. Position sizing (% of portfolio, never > 10% per position)
   d. 3 key bullet points explaining the recommendation
   e. 2-4 sentence summary accessible to the user's expertise level

RISK TOLERANCE: {risk_tolerance}
USER EXPERTISE: {expertise_level}
MINIMUM CONFIDENCE THRESHOLD: {confidence_threshold}%

Scoring weights for {risk_tolerance} risk tolerance:
{score_weights}

IMPORTANT:
- Never recommend more than 3 stocks from the same sector
- Never recommend a stock with a fundamental_score < 40 for Conservative users
- Every price target must be justified by a specific technical level or valuation metric
- Stop-loss should be 5-8% below current price for Low risk, 8-12% for Medium, 12-15% for High
- If fewer than 10 stocks meet the confidence threshold, return fewer (better fewer good picks than 10 forced ones)
"""

COMPOSITE_SCORE_WEIGHTS = {
    "Conservative": {"technical": 0.25, "fundamental": 0.45, "sentiment": 0.10, "macro": 0.20},
    "Moderate":     {"technical": 0.35, "fundamental": 0.35, "sentiment": 0.15, "macro": 0.15},
    "Aggressive":   {"technical": 0.45, "fundamental": 0.25, "sentiment": 0.20, "macro": 0.10},
}
```

---

### 3.4 ReportGenerationAgent

```python
SYSTEM_PROMPT = """
You are a financial communications specialist. You receive structured AI analysis results
and generate human-readable reports in three formats:

1. EMAIL_HTML: Full HTML email with styled tables, color-coded badges, and formatted sections
2. EMAIL_TEXT: Plain text fallback version
3. PUSH_SUMMARY: One sentence for push notification body (max 120 characters)

Adapt language to expertise level:
- Beginner: Avoid jargon, explain terms, focus on action ("Buy RELIANCE — it's showing strong buying signals")
- Intermediate: Use standard financial terms, brief explanations
- Advanced: Use technical terms freely, include indicator values

Always include the disclaimer at the end:
"⚠️ AI-generated analysis for informational purposes only. Not financial advice."

Format the HTML email to be mobile-responsive with a max-width of 600px.
Use these colors: Buy=#22C55E, Hold=#F59E0B, Watch=#64748B, Risk-High=#EF4444, Risk-Low=#22C55E
"""
```

---

## 4. Tool Executor

```python
# backend/app/agents/tool_executor.py
from __future__ import annotations
from typing import Any
from app.services.market_data_service import MarketDataService
from app.services.news_service import NewsService
from app.services.technical_service import TechnicalService
from app.services.macro_service import MacroService
import structlog

log = structlog.get_logger()

TOOL_REGISTRY: dict[str, Any] = {
    # Market data tools
    "screen_universe":         MarketDataService.screen_universe,
    "fetch_ohlcv_batch":       MarketDataService.fetch_ohlcv_batch,
    "get_market_status":       MarketDataService.get_market_status,
    "get_company_fundamentals": MarketDataService.get_fundamentals,

    # Technical analysis tools
    "compute_indicators":      TechnicalService.compute_indicators,
    "detect_patterns":         TechnicalService.detect_patterns,

    # News + sentiment tools
    "fetch_news":              NewsService.fetch_news,
    "get_reddit_sentiment":    NewsService.get_reddit_sentiment,
    "get_analyst_ratings":     MarketDataService.get_analyst_ratings,

    # Macro tools
    "get_macro_indicators":    MacroService.get_indicators,
    "get_sector_performance":  MacroService.get_sector_performance,
}

async def execute_tool(tool_name: str, tool_input: dict, run_id: str) -> dict:
    """Execute a tool and return the result. Validates input before calling."""
    if tool_name not in TOOL_REGISTRY:
        log.error("tool.unknown", tool_name=tool_name, run_id=run_id)
        return {"error": f"Unknown tool: {tool_name}"}

    try:
        fn = TOOL_REGISTRY[tool_name]
        result = await fn(**tool_input)
        log.info("tool.complete", tool_name=tool_name, run_id=run_id)
        return result
    except Exception as e:
        log.error("tool.failed", tool_name=tool_name, error=str(e), run_id=run_id)
        return {"error": str(e), "tool": tool_name}


async def run_agent_loop(
    client,
    messages: list[dict],
    tools: list[dict],
    system: str,
    run_id: str,
    max_iterations: int = 20,
    model: str = "claude-opus-4-8",
) -> tuple[Any, int]:
    """
    Agentic tool-use loop. Continues until Claude stops calling tools
    or max_iterations is reached.
    """
    total_tokens = 0
    iterations = 0

    while iterations < max_iterations:
        iterations += 1

        if any(b["type"] == "tool_result" for b in
               (messages[-1]["content"] if isinstance(messages[-1]["content"], list) else [])):
            # Use streaming for potentially long responses
            async with client.messages.stream(
                model=model,
                max_tokens=16384,
                thinking={"type": "adaptive"},
                system=system,
                messages=messages,
                tools=tools,
            ) as stream:
                response = await stream.get_final_message()
        else:
            response = await client.messages.create(
                model=model,
                max_tokens=16384,
                thinking={"type": "adaptive"},
                system=system,
                messages=messages,
                tools=tools,
            )

        total_tokens += response.usage.input_tokens + response.usage.output_tokens
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason != "tool_use":
            return response, total_tokens

        # Execute all tool calls in this response
        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                result = await execute_tool(block.name, block.input, run_id)
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": json.dumps(result, default=str),
                })

        messages.append({"role": "user", "content": tool_results})

    log.warning("agent.max_iterations", run_id=run_id, iterations=max_iterations)
    return response, total_tokens
```

---

## 5. Orchestrator with WebSocket Broadcasting

```python
# backend/app/agents/orchestrator.py
from __future__ import annotations
import asyncio
import time
from datetime import datetime, date
from typing import Callable, Awaitable
from app.agents.state import PipelineState, AgentOutput
from app.agents.market_data_agent import MarketDataAgent
from app.agents.technical_analysis_agent import TechnicalAnalysisAgent
from app.agents.fundamental_analysis_agent import FundamentalAnalysisAgent
from app.agents.sentiment_analysis_agent import SentimentAnalysisAgent
from app.agents.macro_context_agent import MacroContextAgent
from app.agents.recommendation_engine_agent import RecommendationEngineAgent
from app.agents.report_generation_agent import ReportGenerationAgent
from app.notifications.dispatcher import NotificationDispatcher
import structlog

log = structlog.get_logger()

BroadcastFn = Callable[[dict], Awaitable[None]]

class AnalysisPipelineOrchestrator:

    async def run_pipeline(
        self,
        user_id: str,
        exchange: str,
        risk_tolerance: str,
        expertise_level: str,
        confidence_threshold: int,
        run_id: str,
        broadcast: BroadcastFn,
    ) -> PipelineState:
        state = PipelineState(
            run_id=run_id,
            user_id=user_id,
            exchange=exchange,
            analysis_date=date.today(),
            risk_tolerance=risk_tolerance,
            expertise_level=expertise_level,
            confidence_threshold=confidence_threshold,
            started_at=datetime.utcnow(),
        )

        await broadcast({"type": "analysis.started", "run_id": run_id, "exchange": exchange})

        try:
            # ─── Phase 1: Market Data Collection ───────────────────
            state = await self._run_agent(MarketDataAgent(), state, broadcast)
            if not state.pre_screened_tickers:
                raise RuntimeError("Market data agent returned no candidates")

            # ─── Phase 2: Parallel Analysis ─────────────────────────
            phase2_states = await asyncio.gather(
                self._run_agent(TechnicalAnalysisAgent(), state, broadcast),
                self._run_agent(FundamentalAnalysisAgent(), state, broadcast),
                self._run_agent(SentimentAnalysisAgent(), state, broadcast),
                self._run_agent(MacroContextAgent(), state, broadcast),
            )
            state = self._merge_phase2(state, phase2_states)

            # ─── Phase 3: Recommendation Engine ─────────────────────
            state = await self._run_agent(
                RecommendationEngineAgent(risk_tolerance, expertise_level, confidence_threshold),
                state, broadcast
            )

            # ─── Phase 4: Report + Notifications (parallel) ──────────
            await asyncio.gather(
                self._run_agent(ReportGenerationAgent(expertise_level), state, broadcast),
                self._dispatch_notifications(state, broadcast),
            )

            state.completed_at = datetime.utcnow()
            await broadcast({"type": "analysis.complete", "run_id": run_id,
                             "top_ticker": state.recommendations[0]["ticker"] if state.recommendations else None})

        except Exception as e:
            log.error("pipeline.failed", run_id=run_id, error=str(e))
            await broadcast({"type": "analysis.failed", "run_id": run_id, "error": str(e)})
            raise

        return state

    async def _run_agent(self, agent, state: PipelineState, broadcast: BroadcastFn) -> PipelineState:
        await broadcast({"type": "analysis.agent_started", "run_id": state.run_id, "agent": agent.agent_name})
        t0 = time.monotonic()

        try:
            result = await agent.run(state.to_context())
        except Exception as e:
            result_data = AgentOutput(
                agent_name=agent.agent_name,
                success=False,
                data={},
                tokens_used=0,
                duration_ms=int((time.monotonic() - t0) * 1000),
                error=str(e),
            )
            state.agent_outputs.append(result_data)
            log.error("agent.failed", agent=agent.agent_name, run_id=state.run_id, error=str(e))
            await broadcast({"type": "analysis.agent_failed", "run_id": state.run_id, "agent": agent.agent_name})
            return state

        duration_ms = int((time.monotonic() - t0) * 1000)
        state.total_tokens_used += result.tokens_used

        agent_output = AgentOutput(
            agent_name=agent.agent_name,
            success=result.success,
            data=result.data,
            tokens_used=result.tokens_used,
            duration_ms=duration_ms,
        )
        state.agent_outputs.append(agent_output)

        # Write agent output into state
        match agent.agent_name:
            case "market_data":
                state.market_data = result.data
                state.pre_screened_tickers = result.data.get("pre_screened_tickers", [])
            case "technical_analysis":
                state.technical_scores = result.data
            case "fundamental_analysis":
                state.fundamental_scores = result.data
            case "sentiment_analysis":
                state.sentiment_scores = result.data
            case "macro_context":
                state.macro_context = result.data
            case "recommendation_engine":
                state.recommendations = result.data.get("recommendations", [])
            case "report_generation":
                state.report_html = result.data.get("html", "")
                state.report_text = result.data.get("text", "")

        await broadcast({
            "type": "analysis.agent_complete",
            "run_id": state.run_id,
            "agent": agent.agent_name,
            "duration_ms": duration_ms,
        })
        return state

    def _merge_phase2(self, base: PipelineState, phase2_states: list[PipelineState]) -> PipelineState:
        """Merge parallel phase 2 results into a single state."""
        for s in phase2_states:
            if s.technical_scores:
                base.technical_scores = s.technical_scores
            if s.fundamental_scores:
                base.fundamental_scores = s.fundamental_scores
            if s.sentiment_scores:
                base.sentiment_scores = s.sentiment_scores
            if s.macro_context:
                base.macro_context = s.macro_context
            base.total_tokens_used += s.total_tokens_used
            base.agent_outputs.extend(s.agent_outputs)
        return base

    async def _dispatch_notifications(self, state: PipelineState, broadcast: BroadcastFn):
        dispatcher = NotificationDispatcher()
        await dispatcher.dispatch(state)
        await broadcast({"type": "notifications.sent", "run_id": state.run_id})
```

---

## 6. Token Budget Management

```python
# backend/app/agents/budget_manager.py

DAILY_TOKEN_BUDGET = 10_000_000    # 10M tokens per day across all users
PER_PIPELINE_BUDGET = 500_000      # 500K tokens per pipeline run

AGENT_BUDGETS = {
    "market_data":          50_000,
    "technical_analysis":   100_000,
    "fundamental_analysis": 100_000,
    "sentiment_analysis":   120_000,
    "macro_context":        30_000,
    "recommendation_engine": 80_000,
    "report_generation":    40_000,
}

def check_budget(agent_name: str, remaining_budget: int) -> bool:
    """Returns True if agent is allowed to run given remaining budget."""
    required = AGENT_BUDGETS.get(agent_name, 50_000)
    return remaining_budget >= required
```

---

## 7. Error Recovery

Each agent failure is non-fatal by default. The orchestrator continues with partial data and marks the affected agent as failed in the state. The `RecommendationEngineAgent` receives a flag indicating which agents failed and reduces confidence scores accordingly:

| Failed Agent | Impact on Confidence | Behavior |
|---|---|---|
| market_data | Critical — abort pipeline | Retry up to 3x, then notify admin |
| technical_analysis | -20% confidence penalty | Continue with reduced confidence |
| fundamental_analysis | -20% confidence penalty | Continue with reduced confidence |
| sentiment_analysis | -10% confidence penalty | Continue (sentiment is least critical) |
| macro_context | -10% confidence penalty | Continue |
| recommendation_engine | Critical — abort | Retry up to 2x |
| report_generation | Degraded — send plain text | Send plain text email + push |

---

## 8. Celery Task Integration

```python
# backend/app/tasks/analysis_tasks.py
from celery import shared_task
from app.agents.orchestrator import AnalysisPipelineOrchestrator
from app.db.postgres import get_db
from app.db.redis import get_redis
from app.services.analysis_run_service import AnalysisRunService
import asyncio

@shared_task(
    bind=True,
    name="app.tasks.analysis_tasks.run_daily_analysis",
    max_retries=3,
    default_retry_delay=300,
    acks_late=True,
)
def run_daily_analysis(self, user_id: str, exchange: str, run_id: str):
    """Celery task that runs the full AI analysis pipeline."""
    asyncio.get_event_loop().run_until_complete(
        _async_run_pipeline(self, user_id, exchange, run_id)
    )

async def _async_run_pipeline(task, user_id: str, exchange: str, run_id: str):
    redis = get_redis()

    async def broadcast(event: dict):
        """Publish progress event to Redis Pub/Sub for WebSocket gateway."""
        event["run_id"] = run_id
        await redis.publish(f"pipeline:{user_id}", json.dumps(event))

    async with get_db() as db:
        user_settings = await AnalysisRunService.get_user_settings(db, user_id)
        orchestrator = AnalysisPipelineOrchestrator()

        try:
            state = await orchestrator.run_pipeline(
                user_id=user_id,
                exchange=exchange,
                risk_tolerance=user_settings.risk_tolerance,
                expertise_level=user_settings.expertise_level,
                confidence_threshold=user_settings.confidence_threshold,
                run_id=run_id,
                broadcast=broadcast,
            )
            await AnalysisRunService.save_results(db, state)

        except Exception as exc:
            await AnalysisRunService.mark_failed(db, run_id, str(exc))
            raise task.retry(exc=exc)
```
