# Claude Code — Project Instructions: Market Analyser

## Project Context

AI Agent-Based Autonomous Share Market Analyzer. Full-stack: Python FastAPI backend, Next.js 14 web frontend, React Native/Expo mobile frontend, Claude claude-opus-4-8 multi-agent pipeline.

All design documents live at the repo root. The canonical tech decisions are in TECH_STACK.md and ARCHITECTURE.md.

## Custom Skills Available

| Slash Command | Description |
|---|---|
| `/frontend-design` | Frontend design system and component guidelines for this project |
| `/agent-design` | AI agent implementation patterns for the market analysis pipeline |
| `/backend-patterns` | FastAPI + Celery patterns used in this project |

## Code Standards

### General
- TypeScript strict mode everywhere in frontend code
- Python 3.12 type hints throughout backend code — `from __future__ import annotations`
- No `any` types in TypeScript; no untyped function signatures in Python
- Pydantic v2 for all Python data models
- Zod for all TypeScript data validation (API responses, form inputs)

### Frontend (Web — Next.js)
- App Router only — never Pages Router
- Server Components by default; use `"use client"` only when required (event handlers, browser APIs, hooks)
- Co-locate component files: `ComponentName/index.tsx`, `ComponentName/ComponentName.test.tsx`
- Use Tailwind CSS utility classes; never write raw CSS unless for animations
- shadcn/ui components as the base; customize via `className` prop, not style overrides
- TanStack Query for all data fetching; never `useEffect` + `fetch`
- Zustand for global client state; React state for component-local state
- Recharts (via Tremor) for financial charts

### Frontend (Mobile — Expo)
- Expo Router file-based routing (`app/` directory)
- Share types and API client code with web via a `packages/shared` workspace
- NativeWind for styling (Tailwind on React Native)
- React Native Paper or Tamagui for UI components
- Expo Notifications for FCM push handling

### Backend (FastAPI)
- All routes in `app/api/v1/` routers
- Dependency injection for DB sessions, auth context, rate limiters
- Async all the way — no sync DB calls in async routes
- Background tasks via Celery, never `BackgroundTasks` for long-running work
- Structured JSON logging with `structlog`; include `correlation_id` on every log line
- Never return raw exceptions to clients; use custom `AppException` hierarchy

### AI Agents
- Use `anthropic` Python SDK (never raw HTTP in Python)
- `thinking: {"type": "adaptive"}` on all complex reasoning calls
- Streaming for any call with `max_tokens > 2000`
- Validate agent tool inputs with Pydantic before calling
- Validate agent outputs with Pydantic before passing downstream
- Track token usage per agent call in the pipeline run record

### Security
- Never log PII (email, names, tokens)
- Never commit secrets — use `.env.example` as template
- Validate and sanitize all user input at API boundary using Pydantic validators
- Use `bleach` to sanitize any user-provided HTML content
- Parameterized queries only — never f-string SQL

## File Naming Conventions

```
backend/app/api/v1/          → snake_case routes (auth.py, recommendations.py)
backend/app/agents/          → snake_case agent modules (technical_analysis_agent.py)
frontend-web/src/components/ → PascalCase components (RecommendationCard/)
frontend-web/src/lib/        → camelCase utilities (apiClient.ts)
frontend-web/src/hooks/      → camelCase hooks prefixed use (useRecommendations.ts)
frontend-mobile/app/         → kebab-case routes ((tabs)/dashboard.tsx)
```

## Environment Variables

Always check `.env.example` for the full list of required variables. Key ones:

```
ANTHROPIC_API_KEY=           # Claude API key
DATABASE_URL=                # PostgreSQL connection string
REDIS_URL=                   # Redis connection string
MONGODB_URL=                 # MongoDB connection string
SENDGRID_API_KEY=            # Email notifications
FIREBASE_CREDENTIALS=        # FCM push notifications (JSON path or inline JSON)
ALPHA_VANTAGE_API_KEY=       # Market data
POLYGON_API_KEY=             # Market data (secondary)
NEWS_API_KEY=                # News sentiment
SECRET_KEY=                  # JWT signing (RS256 private key)
```
