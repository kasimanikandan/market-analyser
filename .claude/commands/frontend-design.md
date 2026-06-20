# Frontend Design Skill — Market Analyser

This skill provides authoritative frontend design and implementation guidance for the Market Analyser project.

## Design System

### Color Palette

```
Primary:      #0EA5E9  (Sky Blue — trust, finance)
Success:      #22C55E  (Green — gains, Buy signal)
Danger:       #EF4444  (Red — losses, sell/high risk)
Warning:      #F59E0B  (Amber — Watch signal, medium risk)
Neutral:      #64748B  (Slate — informational)
Background:   #0F172A  (Dark navy — financial dashboard)
Surface:      #1E293B  (Slightly lighter — cards, panels)
Border:       #334155  (Subtle borders)
Text-primary: #F1F5F9
Text-muted:   #94A3B8
```

Dark mode is the default for the dashboard (financial apps convention). Light mode available as user preference.

### Typography

```
Font family:  Inter (web) / SF Pro (iOS) / Roboto (Android)
Display:      text-4xl font-bold  (page titles)
Heading:      text-2xl font-semibold
Sub-heading:  text-lg font-medium
Body:         text-sm font-normal
Caption:      text-xs text-muted-foreground
Monospace:    font-mono text-sm  (ticker symbols, prices)
```

### Spacing Scale

Follow Tailwind default spacing. Key breakpoints:
- Mobile: 375px (iPhone SE baseline)
- Tablet: 768px
- Desktop: 1280px
- Wide: 1536px

### Shadows & Elevation

```
card:         shadow-md bg-surface border border-border
card-hover:   shadow-lg ring-1 ring-primary/20 transition-all
modal:        shadow-2xl backdrop-blur-sm
```

## Component Library

### shadcn/ui Components Used

Install these components as needed:
```bash
npx shadcn-ui@latest add button card badge dialog sheet
npx shadcn-ui@latest add select switch tabs tooltip
npx shadcn-ui@latest add form input label progress skeleton
npx shadcn-ui@latest add avatar dropdown-menu command
```

### Key Custom Components

#### RecommendationCard

```tsx
// components/RecommendationCard/index.tsx
interface RecommendationCardProps {
  rank: number
  ticker: string
  companyName: string
  sector: string
  currentPrice: number
  confidenceScore: number  // 0-100
  riskLevel: "Low" | "Medium" | "High"
  action: "Buy" | "Hold" | "Watch"
  rationale: string
  priceTarget1W: number
  priceTarget1M: number
  onExpand: () => void
}
```

- Risk badge: Low=green, Medium=amber, High=red
- Action badge: Buy=green, Hold=amber, Watch=slate
- Confidence shown as circular progress ring (Recharts RadialBarChart)
- Price targets shown as sparkline mini-chart

#### MarketIndexBar

```tsx
// Sticky top bar showing live index values
interface MarketIndex {
  symbol: string   // "NIFTY 50", "SENSEX", "S&P 500"
  value: number
  change: number
  changePercent: number
}
```

- Auto-scrolling ticker on mobile
- Row of index chips on desktop
- Color-coded by positive/negative day change

#### AnalysisPipelineProgress

```tsx
// Live WebSocket progress during analysis run
interface PipelineStep {
  agentName: string
  status: "pending" | "running" | "complete" | "failed"
  completedAt?: Date
}
```

- Animated spinner on "running" step
- Checkmarks on complete steps
- Estimated time remaining countdown

#### ConfidenceRing

```tsx
// Radial progress ring around confidence score
// 0-59: red, 60-79: amber, 80-100: green
```

## Page Layouts

### Dashboard Page (`/dashboard`)

```
┌─────────────────────────────────────────────────────┐
│  MarketIndexBar (sticky, full width)                 │
├──────────┬──────────────────────────────────────────┤
│ Sidebar  │  Main content area                        │
│ (240px)  │  ┌─────────────────────────────────────┐ │
│          │  │  Today's Analysis Header             │ │
│ - Dash   │  │  Date • Market • Status Badge        │ │
│ - History│  └─────────────────────────────────────┘ │
│ - Settings│  ┌─────────────────────────────────────┐ │
│ - Profile│  │  Top 10 Recommendation Cards Grid    │ │
│          │  │  (2 cols desktop, 1 col mobile)      │ │
│          │  └─────────────────────────────────────┘ │
└──────────┴──────────────────────────────────────────┘
```

### Recommendation Detail (`/recommendations/[id]`)

```
┌─────────────────────────────────────────────────────┐
│  Back button  •  TICKER — Company Name               │
├────────────────────────┬────────────────────────────┤
│  Price Chart (6M/1Y)   │  Key Metrics Panel          │
│  (Recharts Line Chart) │  P/E, RSI, MACD, Volume     │
├────────────────────────┴────────────────────────────┤
│  AI Analysis Sections (tabs):                        │
│  Technical | Fundamental | Sentiment | Macro         │
├──────────────────────────────────────────────────────┤
│  Price Targets • Stop Loss • Position Sizing         │
└──────────────────────────────────────────────────────┘
```

### Settings Page (`/settings`)

- Three-column form on desktop, single stack on mobile
- Sections: Schedule, Markets, Notifications, Risk Profile, Account

## Mobile App Layout (Expo Router)

```
app/
├── (auth)/
│   ├── login.tsx
│   └── register.tsx
├── (tabs)/
│   ├── _layout.tsx         ← Tab navigator
│   ├── index.tsx           ← Dashboard
│   ├── history.tsx         ← Historical recommendations
│   └── settings.tsx        ← User settings
├── recommendation/
│   └── [id].tsx            ← Detail screen
└── _layout.tsx             ← Root layout (auth guard)
```

Tab bar icons: Home (dashboard), Clock (history), Gear (settings)

### Mobile Design Patterns

- Pull-to-refresh on dashboard and history screens
- Swipe-to-expand recommendation cards (react-native-swipe-gestures)
- Bottom sheet for recommendation details (expo-bottom-sheet)
- Haptic feedback on key interactions (expo-haptics)
- Safe area insets via `react-native-safe-area-context`
- Skeleton loading screens (react-native-skeleton-placeholder)

## Animation Guidelines

Use Framer Motion (web) and react-native-reanimated (mobile):
- Card enter: `fadeInUp` 200ms ease-out
- Page transitions: `slideInFromRight` 300ms
- Number changes (price updates): digit-flip animation
- Progress bars: ease-in-out fill animation
- No animation on data tables (performance)

## Data Fetching Patterns

### Web (TanStack Query)

```tsx
// hooks/useRecommendations.ts
export function useRecommendations(date?: string) {
  return useQuery({
    queryKey: ['recommendations', date ?? 'today'],
    queryFn: () => apiClient.recommendations.get(date),
    staleTime: 5 * 60 * 1000,  // 5 minutes
    refetchOnWindowFocus: false,
  })
}

// Mutation example
export function useUpdateSettings() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: apiClient.settings.update,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['settings'] })
    },
  })
}
```

### WebSocket (Real-time pipeline progress)

```tsx
// hooks/useAnalysisPipeline.ts
export function useAnalysisPipeline() {
  const [steps, setSteps] = useState<PipelineStep[]>([])
  useEffect(() => {
    const ws = new WebSocket(`${WS_URL}/ws/pipeline`)
    ws.onmessage = (e) => {
      const event = JSON.parse(e.data)
      if (event.type === 'analysis.agent_complete') {
        setSteps(prev => prev.map(s =>
          s.agentName === event.agent ? { ...s, status: 'complete' } : s
        ))
      }
    }
    return () => ws.close()
  }, [])
  return steps
}
```

## Chart Components (Recharts)

### Price Chart

```tsx
<ResponsiveContainer width="100%" height={300}>
  <ComposedChart data={priceData}>
    <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
    <XAxis dataKey="date" stroke="#64748B" />
    <YAxis stroke="#64748B" />
    <Tooltip
      contentStyle={{ background: '#1E293B', border: '1px solid #334155' }}
    />
    <Area
      type="monotone"
      dataKey="close"
      stroke="#0EA5E9"
      fill="#0EA5E9"
      fillOpacity={0.1}
    />
    <Bar dataKey="volume" fill="#334155" opacity={0.4} />
  </ComposedChart>
</ResponsiveContainer>
```

### Confidence Ring

```tsx
<RadialBarChart
  width={80} height={80}
  innerRadius="70%" outerRadius="100%"
  data={[{ value: confidence, fill: confidenceColor }]}
  startAngle={90} endAngle={-270}
>
  <RadialBar dataKey="value" background={{ fill: '#334155' }} />
</RadialBarChart>
```

## Accessibility

- All interactive elements shall have `aria-label`
- Color is never the sole indicator (icons + text accompany color-coded badges)
- Keyboard navigation: Tab order follows visual reading order
- Minimum touch target: 44x44px on mobile
- Screen reader: `aria-live="polite"` on price update regions
- Contrast ratio: minimum 4.5:1 for normal text (WCAG AA)

## Performance Guidelines

- Next.js: Use `next/image` for all images, `next/font` for fonts
- Lazy load heavy chart components with `dynamic(() => import(...), { ssr: false })`
- Memoize recommendation card list items with `React.memo`
- Virtual scrolling for history lists > 50 items (TanStack Virtual)
- Bundle size budget: < 200 KB gzip for initial JS bundle
- Lighthouse score targets: Performance ≥ 90, Accessibility ≥ 95, Best Practices ≥ 95

## Testing

```bash
# Web — Vitest + React Testing Library
pnpm test                    # unit tests
pnpm test:e2e                # Playwright end-to-end

# Mobile — Jest + React Native Testing Library  
npx jest                     # unit tests
npx detox test               # E2E on simulator
```

Write tests for:
1. Every custom hook (mock API calls)
2. Recommendation card renders correctly for all action/risk combinations
3. Settings form validates and submits correctly
4. WebSocket connection and reconnection logic
