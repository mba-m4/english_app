/** A model id from `available_models`; the backend decides which ones exist. */
export type AiModel = string
export type TimeLimit = 3 | 5 | 7 | 10
export type SessionSize = 10 | 20 | 30 | 50

export type Provider = 'anthropic' | 'gemini'

export interface AiModelOption {
  id: AiModel
  label: string
  /** Whose API key the model needs. */
  provider: Provider
}

/** Whether a provider's key is set and where; the key itself never comes back. */
export interface ApiKeyStatus {
  provider: Provider
  label: string
  /** 'app': entered on the settings screen, 'env': from backend/.env, null: not set. */
  source: 'app' | 'env' | null
  last4: string | null
  /** The key with its middle hidden, e.g. "sk-ant-••••••••9wAA". */
  masked: string | null
}

export interface KeyCheck {
  ok: boolean
  message: string
}

export interface AppSettings {
  ai_model: AiModel
  daily_goal: number
  /** Seconds per quiz question; null means unlimited. */
  time_limit_seconds: TimeLimit | null
  session_size: SessionSize
  available_models: AiModelOption[]
  api_keys: ApiKeyStatus[]
}

export type SettingsUpdate = Partial<
  Pick<AppSettings, 'ai_model' | 'daily_goal' | 'time_limit_seconds' | 'session_size'> & {
    /** A key to keep; null removes the one entered in the app. */
    anthropic_api_key: string | null
    gemini_api_key: string | null
  }
>
