export type UserRole = 'admin' | 'user'

export interface User {
  user_id: string
  email: string
  full_name: string | null
  role: UserRole
  email_verified: boolean
  mfa_enabled: boolean
  created_at: string | null
  last_login_at: string | null
}

export interface TokenResponse {
  access_token: string
  refresh_token: string | null
  token_type: string
  expires_in: number
  user: User
}

export type LLMProviderName = 'anthropic' | 'openai' | 'gemini' | 'groq'

export interface LLMModelInfo {
  id: string
  name: string
}

export interface LLMProviderInfo {
  name: string
  models: LLMModelInfo[]
}

export const LLM_PROVIDERS: Record<LLMProviderName, LLMProviderInfo> = {
  anthropic: {
    name: 'Anthropic Claude',
    models: [
      { id: 'claude-opus-4-8', name: 'Opus 4.8 (Best)' },
      { id: 'claude-sonnet-4-6', name: 'Sonnet 4.6 (Balanced)' },
      { id: 'claude-haiku-4-5', name: 'Haiku 4.5 (Fast)' },
    ],
  },
  openai: {
    name: 'OpenAI',
    models: [
      { id: 'gpt-4o', name: 'GPT-4o (Best)' },
      { id: 'gpt-4o-mini', name: 'GPT-4o Mini (Fast)' },
      { id: 'gpt-4-turbo', name: 'GPT-4 Turbo' },
    ],
  },
  gemini: {
    name: 'Google Gemini',
    models: [
      { id: 'gemini-2.0-flash', name: 'Gemini 2.0 Flash' },
      { id: 'gemini-1.5-pro', name: 'Gemini 1.5 Pro' },
    ],
  },
  groq: {
    name: 'Groq (Ultra-fast)',
    models: [
      { id: 'llama-3.3-70b-versatile', name: 'Llama 3.3 70B' },
      { id: 'mixtral-8x7b-32768', name: 'Mixtral 8x7B' },
    ],
  },
}

export interface UserSettings {
  schedule_time: string
  schedule_timezone: string
  schedule_enabled: boolean
  markets: string[]
  risk_tolerance: 'Conservative' | 'Moderate' | 'Aggressive'
  confidence_threshold: number
  expertise_level: string
  notify_email: boolean
  notify_mobile_push: boolean
  notify_web_push: boolean
  notify_sms: boolean
  phone_number: string | null
  llm_provider: LLMProviderName
  llm_model: string
  llm_api_key_set: boolean
}

export interface StockPrediction {
  ticker: string
  company_name: string | null
  exchange: string
  sector: string | null
  current_price: number | null
  currency: string
  action: 'Buy' | 'Hold' | 'Watch' | 'Avoid'
  confidence: number
  risk_level: 'Low' | 'Medium' | 'High'
  price_target_1w: number | null
  price_target_1m: number | null
  price_target_3m: number | null
  stop_loss: number | null
  rationale: string
}

export interface AnalysisResult {
  run_id: string
  exchange: string
  analysis_date: string
  market_regime: string
  macro_summary: string
  top_10: StockPrediction[]
  total_tokens_used: number
  duration_seconds: number
  model: string
}

export interface AnalysisRun {
  run_id: string
  user_id: string
  exchange: string
  status: 'pending' | 'running' | 'completed' | 'failed'
  created_at: string
  completed_at: string | null
  result: AnalysisResult | null
  error: string | null
}

export interface UserAdminItem {
  user_id: string
  email: string
  full_name: string | null
  role: UserRole
  is_active: boolean
  email_verified: boolean
  created_at: string | null
  last_login_at: string | null
}

export const SUPPORTED_EXCHANGES = [
  'NSE', 'BSE', 'NASDAQ', 'NYSE', 'LSE',
  'XETRA', 'TSE', 'ASX', 'TSX', 'SGX', 'AMEX', 'AIM',
] as const
export type Exchange = typeof SUPPORTED_EXCHANGES[number]
