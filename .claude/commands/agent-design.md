# Agent Design Skill — Market Analyser

This skill provides AI agent implementation patterns specific to the Market Analyser multi-agent pipeline.

## Agent Architecture Pattern

All agents follow the same base pattern:

```python
# backend/app/agents/base_agent.py
from anthropic import AsyncAnthropic
from pydantic import BaseModel
from typing import Any
import structlog

log = structlog.get_logger()
client = AsyncAnthropic()

class AgentResult(BaseModel):
    agent_name: str
    success: bool
    data: dict[str, Any]
    tokens_used: int
    error: str | None = None

class BaseMarketAgent:
    agent_name: str = "base"
    system_prompt: str = ""

    async def run(self, context: dict[str, Any]) -> AgentResult:
        raise NotImplementedError

    async def call_claude(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
        max_tokens: int = 8192,
    ) -> tuple[Any, int]:
        kwargs = dict(
            model="claude-opus-4-8",
            max_tokens=max_tokens,
            thinking={"type": "adaptive"},
            system=self.system_prompt,
            messages=messages,
        )
        if tools:
            kwargs["tools"] = tools

        if max_tokens > 2000:
            async with client.messages.stream(**kwargs) as stream:
                response = await stream.get_final_message()
        else:
            response = await client.messages.create(**kwargs)

        tokens = response.usage.input_tokens + response.usage.output_tokens
        return response, tokens
```

## Individual Agent Implementations

### 1. Market Data Collection Agent

```python
# backend/app/agents/market_data_agent.py
TOOLS = [
    {
        "name": "fetch_ohlcv",
        "description": "Fetch OHLCV data for a stock symbol",
        "input_schema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string"},
                "exchange": {"type": "string"},
                "period": {"type": "string", "enum": ["1d", "5d", "1mo", "3mo", "6mo", "1y"]}
            },
            "required": ["symbol", "exchange", "period"]
        }
    },
    {
        "name": "get_company_fundamentals",
        "description": "Fetch P/E, EPS, revenue, debt ratios",
        "input_schema": {
            "type": "object",
            "properties": {"symbol": {"type": "string"}},
            "required": ["symbol"]
        }
    },
    {
        "name": "screen_universe",
        "description": "Pre-screen full exchange universe and return top candidates",
        "input_schema": {
            "type": "object",
            "properties": {
                "exchange": {"type": "string"},
                "top_n": {"type": "integer", "default": 50}
            },
            "required": ["exchange"]
        }
    }
]
```

### 2. Technical Analysis Agent

```python
# Uses pandas-ta for indicator computation; AI interprets confluence
SYSTEM_PROMPT = """
You are an expert technical analyst. You receive OHLCV data and computed indicators
for a set of stocks. Your job is to:
1. Identify the strongest technical setups (bullish patterns, indicator confluences)
2. Score each stock 0-100 on technical signal strength
3. Flag key price levels (support, resistance, breakout points)
4. Return structured analysis — no narrative, only structured data

IMPORTANT: Base your analysis ONLY on the data provided. Do not hallucinate data points.
"""
```

### 3. Recommendation Engine Agent

```python
# Weights for the composite score (configurable per user risk tolerance)
SCORE_WEIGHTS = {
    "Conservative": {
        "technical": 0.25,
        "fundamental": 0.45,
        "sentiment": 0.10,
        "macro": 0.20,
    },
    "Moderate": {
        "technical": 0.35,
        "fundamental": 0.35,
        "sentiment": 0.15,
        "macro": 0.15,
    },
    "Aggressive": {
        "technical": 0.45,
        "fundamental": 0.25,
        "sentiment": 0.20,
        "macro": 0.10,
    },
}
```

## Orchestrator Pattern

```python
# backend/app/agents/orchestrator.py
from app.agents.market_data_agent import MarketDataAgent
from app.agents.technical_analysis_agent import TechnicalAnalysisAgent
from app.agents.fundamental_analysis_agent import FundamentalAnalysisAgent
from app.agents.sentiment_analysis_agent import SentimentAnalysisAgent
from app.agents.macro_context_agent import MacroContextAgent
from app.agents.recommendation_engine_agent import RecommendationEngineAgent
from app.agents.report_generation_agent import ReportGenerationAgent

class AnalysisPipelineOrchestrator:
    async def run_pipeline(
        self,
        user_id: str,
        exchange: str,
        risk_tolerance: str,
        run_id: str,
        ws_broadcaster: Callable,  # async fn to push WebSocket events
    ) -> PipelineResult:
        state: PipelineState = PipelineState(run_id=run_id, user_id=user_id)

        # Phase 1: Data collection (parallel where possible)
        state = await self._run_agent(MarketDataAgent(), state, ws_broadcaster)

        # Phase 2: Analysis (parallel — all use Phase 1 data)
        results = await asyncio.gather(
            self._run_agent(TechnicalAnalysisAgent(), state, ws_broadcaster),
            self._run_agent(FundamentalAnalysisAgent(), state, ws_broadcaster),
            self._run_agent(SentimentAnalysisAgent(), state, ws_broadcaster),
            self._run_agent(MacroContextAgent(), state, ws_broadcaster),
        )
        state = self._merge_states(results)

        # Phase 3: Recommendation (sequential — depends on all Phase 2)
        state = await self._run_agent(
            RecommendationEngineAgent(risk_tolerance), state, ws_broadcaster
        )

        # Phase 4: Report generation and notification (parallel)
        await asyncio.gather(
            self._run_agent(ReportGenerationAgent(), state, ws_broadcaster),
            self._dispatch_notifications(state),
        )

        return PipelineResult.from_state(state)

    async def _run_agent(self, agent, state, ws_broadcaster):
        await ws_broadcaster({"type": "analysis.agent_started", "agent": agent.agent_name})
        result = await agent.run(state.to_context())
        state.update(agent.agent_name, result)
        await ws_broadcaster({"type": "analysis.agent_complete", "agent": agent.agent_name})
        return state
```

## Tool Execution Pattern

```python
# backend/app/agents/tool_executor.py
# Maps tool names to async Python functions
TOOL_REGISTRY: dict[str, Callable] = {
    "fetch_ohlcv": market_data_service.fetch_ohlcv,
    "get_company_fundamentals": market_data_service.get_fundamentals,
    "screen_universe": market_data_service.screen_universe,
    "fetch_news": news_service.fetch_news,
    "get_macro_indicators": macro_service.get_indicators,
}

async def execute_tool(tool_name: str, tool_input: dict) -> dict:
    if tool_name not in TOOL_REGISTRY:
        raise ValueError(f"Unknown tool: {tool_name}")
    fn = TOOL_REGISTRY[tool_name]
    return await fn(**tool_input)

async def run_tool_loop(client, messages, tools, system, model="claude-opus-4-8"):
    """Standard agentic tool-use loop."""
    while True:
        response = await client.messages.create(
            model=model,
            max_tokens=8192,
            thinking={"type": "adaptive"},
            system=system,
            messages=messages,
            tools=tools,
        )
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason != "tool_use":
            return response  # done

        # Execute all tool calls
        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                result = await execute_tool(block.name, block.input)
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": json.dumps(result),
                })

        messages.append({"role": "user", "content": tool_results})
```

## Celery Task Scheduling

```python
# backend/app/tasks/analysis_tasks.py
from celery import shared_task
from celery.utils.log import get_task_logger

logger = get_task_logger(__name__)

@shared_task(
    bind=True,
    max_retries=3,
    default_retry_delay=300,  # 5 minutes between retries
    acks_late=True,           # only ack after successful completion
)
async def run_daily_analysis(self, user_id: str, exchange: str) -> dict:
    try:
        orchestrator = AnalysisPipelineOrchestrator()
        result = await orchestrator.run_pipeline(user_id, exchange, ...)
        return result.model_dump()
    except Exception as exc:
        logger.error("Analysis pipeline failed", user_id=user_id, exc=str(exc))
        raise self.retry(exc=exc)

# Dynamic schedule registration (called when user saves settings)
def schedule_user_analysis(user_id: str, cron_time: str, timezone: str):
    app.conf.beat_schedule[f"analysis-{user_id}"] = {
        "task": "app.tasks.analysis_tasks.run_daily_analysis",
        "schedule": crontab(*cron_time.split()),
        "args": [user_id],
        "options": {"timezone": timezone},
    }
    app.conf.beat_schedule_changed = True  # trigger reload
```

## Structured Output Schema

```python
# backend/app/schemas/recommendations.py — the Pydantic model every agent must conform to

class RecommendationItem(BaseModel):
    ticker: str
    company_name: str
    sector: str
    exchange: str
    current_price: Decimal
    confidence_score: int  # 0-100
    risk_level: Literal["Low", "Medium", "High"]
    action: Literal["Buy", "Hold", "Watch"]
    rationale_points: list[str]  # max 3 items
    rationale_summary: str  # 2-4 sentences
    price_target_1w: Decimal
    price_target_1m: Decimal
    price_target_3m: Decimal
    stop_loss: Decimal
    position_size_pct: float  # suggested % of portfolio
    technical_score: int
    fundamental_score: int
    sentiment_score: int  # -100 to 100
    composite_score: float

class AnalysisResult(BaseModel):
    run_id: str
    user_id: str
    exchange: str
    analysis_date: date
    recommendations: list[RecommendationItem]  # always 10 items
    market_context: str
    macro_risk_level: Literal["Low", "Moderate", "High", "Extreme"]
    total_tokens_used: int
    pipeline_duration_seconds: float
    data_sources: list[str]
    disclaimer: str = "AI-generated analysis. Not financial advice."
```
