'use client'
import { useEffect, useState } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Save, Eye, EyeOff, CheckCircle } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Switch } from '@/components/ui/switch'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import { useSettings, useUpdateSettings } from '@/hooks/useSettings'
import { useWebPush } from '@/hooks/useWebPush'
import { SUPPORTED_EXCHANGES, LLM_PROVIDERS, LLMProviderName } from '@/types/api'

const LOOKBACK_OPTIONS = [
  { days: 1, label: '1 Day' },
  { days: 5, label: '5 Days' },
  { days: 30, label: '1 Month' },
  { days: 90, label: '3 Months' },
  { days: 180, label: '6 Months' },
  { days: 365, label: '1 Year' },
]

const schema = z.object({
  schedule_time: z.string(),
  schedule_timezone: z.string(),
  schedule_enabled: z.boolean(),
  markets: z.array(z.string()).min(1, 'Select at least one market'),
  risk_tolerance: z.enum(['Conservative', 'Moderate', 'Aggressive']),
  confidence_threshold: z.number().min(0).max(100),
  data_lookback_days: z.number().min(1).max(365),
  notify_email: z.boolean(),
  notify_mobile_push: z.boolean(),
  notify_web_push: z.boolean(),
  notify_sms: z.boolean(),
  phone_number: z.string().regex(/^\+[1-9]\d{6,14}$/, 'Must be E.164 format, e.g. +14155552671').or(z.literal('')).optional(),
  llm_provider: z.enum(['anthropic', 'openai', 'gemini', 'groq']),
  llm_model: z.string().min(1),
  llm_api_key: z.string().optional(),
})

type FormData = z.infer<typeof schema>

export default function SettingsPage() {
  const { data: settings, isLoading } = useSettings()
  const { mutate: updateSettings, isPending, isSuccess } = useUpdateSettings()
  const [showApiKey, setShowApiKey] = useState(false)
  const { isSupported: pushSupported, isSubscribed: pushSubscribed, isLoading: pushLoading, subscribe: subscribePush } = useWebPush()

  const {
    register,
    handleSubmit,
    watch,
    setValue,
    reset,
    formState: { errors },
  } = useForm<FormData>({
    resolver: zodResolver(schema),
    defaultValues: {
      schedule_time: '08:00:00',
      schedule_timezone: 'UTC',
      schedule_enabled: true,
      markets: ['NSE'],
      risk_tolerance: 'Moderate',
      confidence_threshold: 60,
      data_lookback_days: 1,
      notify_email: true,
      notify_mobile_push: true,
      notify_web_push: false,
      notify_sms: false,
      phone_number: '',
      llm_provider: 'anthropic',
      llm_model: 'claude-opus-4-8',
      llm_api_key: '',
    },
  })

  const markets = watch('markets')
  const scheduleEnabled = watch('schedule_enabled')
  const notifyEmail = watch('notify_email')
  const notifyMobilePush = watch('notify_mobile_push')
  const notifyWebPush = watch('notify_web_push')
  const notifySms = watch('notify_sms')
  const riskTolerance = watch('risk_tolerance')
  const lookbackDays = watch('data_lookback_days')
  const selectedProvider = watch('llm_provider')
  const selectedModel = watch('llm_model')

  useEffect(() => {
    if (settings) {
      reset({
        ...settings,
        phone_number: settings.phone_number ?? '',
        llm_api_key: '',
      } as FormData)
    }
  }, [settings, reset])

  // When provider changes, auto-select the first valid model for that provider.
  useEffect(() => {
    const providerInfo = LLM_PROVIDERS[selectedProvider]
    if (providerInfo) {
      const validIds = providerInfo.models.map((m) => m.id)
      if (!validIds.includes(selectedModel)) {
        setValue('llm_model', providerInfo.models[0].id)
      }
    }
  }, [selectedProvider, selectedModel, setValue])

  const toggleMarket = (exchange: string) => {
    const current = watch('markets')
    if (current.includes(exchange)) {
      setValue('markets', current.filter((m) => m !== exchange))
    } else {
      setValue('markets', [...current, exchange])
    }
  }

  if (isLoading) {
    return (
      <div className="max-w-2xl mx-auto space-y-4">
        {Array.from({ length: 5 }).map((_, i) => (
          <Skeleton key={i} className="h-40 w-full" />
        ))}
      </div>
    )
  }

  return (
    <form onSubmit={handleSubmit((d) => updateSettings(d as any))} className="max-w-2xl mx-auto space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-text-primary">Settings</h1>
          <p className="text-sm text-text-muted mt-1">Configure your analysis preferences</p>
        </div>
        <Button type="submit" disabled={isPending}>
          <Save className="w-4 h-4 mr-2" />
          {isPending ? 'Saving…' : 'Save Changes'}
        </Button>
      </div>

      {isSuccess && (
        <div className="p-3 rounded-md bg-success/10 border border-success/20 text-sm text-success flex items-center gap-2">
          <CheckCircle className="w-4 h-4" />
          Settings saved successfully.
        </div>
      )}

      {/* LLM Provider */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">AI Model Provider</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-xs text-text-muted">
            Choose which AI model powers your market analysis. You can use the platform key or bring your own.
          </p>

          {/* Provider selector */}
          <div className="space-y-1.5">
            <Label>Provider</Label>
            <div className="grid grid-cols-2 gap-2">
              {(Object.entries(LLM_PROVIDERS) as [LLMProviderName, typeof LLM_PROVIDERS[LLMProviderName]][]).map(
                ([key, info]) => (
                  <button
                    key={key}
                    type="button"
                    onClick={() => setValue('llm_provider', key)}
                    className={`px-3 py-2.5 rounded text-left text-xs font-medium border transition-colors ${
                      selectedProvider === key
                        ? 'bg-primary/10 border-primary text-primary'
                        : 'border-border text-text-muted hover:text-text-primary'
                    }`}
                  >
                    {info.name}
                  </button>
                )
              )}
            </div>
          </div>

          {/* Model selector */}
          <div className="space-y-1.5">
            <Label>Model</Label>
            <div className="flex flex-col gap-1.5">
              {LLM_PROVIDERS[selectedProvider]?.models.map((m) => (
                <button
                  key={m.id}
                  type="button"
                  onClick={() => setValue('llm_model', m.id)}
                  className={`px-3 py-2 rounded text-left text-xs border transition-colors ${
                    selectedModel === m.id
                      ? 'bg-primary/10 border-primary text-primary font-medium'
                      : 'border-border text-text-muted hover:text-text-primary'
                  }`}
                >
                  {m.name}
                </button>
              ))}
            </div>
          </div>

          {/* API key */}
          <div className="space-y-1.5">
            <Label>
              Your API Key{' '}
              <span className="text-text-muted font-normal">(optional — leave blank to use platform key)</span>
            </Label>
            {settings?.llm_api_key_set && (
              <p className="text-xs text-success flex items-center gap-1">
                <CheckCircle className="w-3 h-3" /> Custom API key saved
              </p>
            )}
            <div className="relative">
              <Input
                type={showApiKey ? 'text' : 'password'}
                placeholder={settings?.llm_api_key_set ? '••••••••••••  (key saved — enter new to replace)' : 'sk-…'}
                {...register('llm_api_key')}
                className="pr-10"
              />
              <button
                type="button"
                onClick={() => setShowApiKey((s) => !s)}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-text-muted hover:text-text-primary"
              >
                {showApiKey ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            </div>
            <p className="text-xs text-text-muted">
              Stored AES-256 encrypted. Pass an empty string to clear a saved key.
            </p>
          </div>
        </CardContent>
      </Card>

      {/* Schedule */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Analysis Schedule</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-text-primary">Enable Automatic Analysis</p>
              <p className="text-xs text-text-muted">Run analysis on schedule every day</p>
            </div>
            <Switch
              checked={scheduleEnabled}
              onCheckedChange={(v) => setValue('schedule_enabled', v)}
            />
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div className="space-y-1.5">
              <Label>Analysis Time</Label>
              <Input type="time" {...register('schedule_time')} />
            </div>
            <div className="space-y-1.5">
              <Label>Timezone</Label>
              <Input placeholder="Asia/Kolkata" {...register('schedule_timezone')} />
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Markets */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Markets to Analyze</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex flex-wrap gap-2">
            {SUPPORTED_EXCHANGES.map((ex) => (
              <button
                key={ex}
                type="button"
                onClick={() => toggleMarket(ex)}
                className={`px-3 py-1.5 rounded text-xs font-medium border transition-colors ${
                  markets.includes(ex)
                    ? 'bg-primary/10 border-primary text-primary'
                    : 'border-border text-text-muted hover:text-text-primary'
                }`}
              >
                {ex}
              </button>
            ))}
          </div>
          {errors.markets && (
            <p className="text-xs text-danger mt-2">{errors.markets.message}</p>
          )}
        </CardContent>
      </Card>

      {/* Risk Profile */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Risk Profile</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-1.5">
            <Label>Risk Tolerance</Label>
            <div className="flex gap-2">
              {(['Conservative', 'Moderate', 'Aggressive'] as const).map((level) => (
                <button
                  key={level}
                  type="button"
                  onClick={() => setValue('risk_tolerance', level)}
                  className={`flex-1 py-2 rounded text-xs font-medium border transition-colors ${
                    riskTolerance === level
                      ? level === 'Conservative'
                        ? 'bg-success/10 border-success text-success'
                        : level === 'Aggressive'
                        ? 'bg-danger/10 border-danger text-danger'
                        : 'bg-warning/10 border-warning text-warning'
                      : 'border-border text-text-muted hover:text-text-primary'
                  }`}
                >
                  {level}
                </button>
              ))}
            </div>
          </div>
          <div className="space-y-1.5">
            <Label>Minimum Confidence Threshold (%)</Label>
            <Input
              type="number"
              min={0}
              max={100}
              {...register('confidence_threshold', { valueAsNumber: true })}
            />
          </div>
          <div className="space-y-1.5">
            <Label>Data Lookback Period</Label>
            <p className="text-xs text-text-muted">How much historical data Claude uses per ticker. Shorter = faster analysis.</p>
            <div className="flex flex-wrap gap-2">
              {LOOKBACK_OPTIONS.map((opt) => (
                <button
                  key={opt.days}
                  type="button"
                  onClick={() => setValue('data_lookback_days', opt.days)}
                  className={`px-3 py-1.5 rounded text-xs font-medium border transition-colors ${
                    lookbackDays === opt.days
                      ? 'bg-primary/10 border-primary text-primary'
                      : 'border-border text-text-muted hover:text-text-primary'
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Notifications */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Notifications</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-text-primary">Email Notifications</p>
              <p className="text-xs text-text-muted">Receive analysis results via email</p>
            </div>
            <Switch checked={notifyEmail} onCheckedChange={(v) => setValue('notify_email', v)} />
          </div>
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-text-primary">Mobile Push</p>
              <p className="text-xs text-text-muted">FCM push to mobile app</p>
            </div>
            <Switch checked={notifyMobilePush} onCheckedChange={(v) => setValue('notify_mobile_push', v)} />
          </div>
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-text-primary">SMS Notifications</p>
              <p className="text-xs text-text-muted">Receive a text when analysis completes</p>
            </div>
            <Switch checked={notifySms} onCheckedChange={(v) => setValue('notify_sms', v)} />
          </div>
          {notifySms && (
            <div className="space-y-1.5 pl-0">
              <Label>Phone Number</Label>
              <Input
                type="tel"
                placeholder="+14155552671"
                {...register('phone_number')}
              />
              {errors.phone_number && (
                <p className="text-xs text-danger">{errors.phone_number.message}</p>
              )}
              <p className="text-xs text-text-muted">E.164 format — include country code, e.g. +91 for India.</p>
            </div>
          )}
          {/* Web push subscribe button */}
          <div className="flex items-center justify-between pt-2 border-t border-border">
            <div>
              <p className="text-sm font-medium text-text-primary">Browser Push</p>
              <p className="text-xs text-text-muted">Get notified in your browser</p>
            </div>
            {pushSupported ? (
              pushSubscribed ? (
                <Badge variant="success">Active</Badge>
              ) : (
                <Button size="sm" variant="outline" onClick={subscribePush} disabled={pushLoading} type="button">
                  {pushLoading ? 'Enabling…' : 'Enable'}
                </Button>
              )
            ) : (
              <span className="text-xs text-text-muted">Not supported</span>
            )}
          </div>
        </CardContent>
      </Card>
    </form>
  )
}
