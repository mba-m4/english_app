/** A model id from `available_models`; the backend decides which ones exist. */
export type AiModel = string
/** Seconds per question, 1–60. */
export type TimeLimit = number
/** Questions per session, 1–100. */
export type SessionSize = number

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

/** When the quiz shows the AI explanation by itself: always, after a miss, or never (button only). */
export type AutoExplanation = 'always' | 'missed' | 'never'

/** Minutes a day today's menu is sized for. */
export type DailyMinutes = 15 | 30 | 60

export interface AppSettings {
  ai_model: AiModel
  daily_goal: number
  /** Seconds per quiz question; null means unlimited. */
  time_limit_seconds: TimeLimit | null
  session_size: SessionSize
  auto_explanation: AutoExplanation
  daily_minutes: DailyMinutes
  available_models: AiModelOption[]
  api_keys: ApiKeyStatus[]
}

export type SettingsUpdate = Partial<
  Pick<
    AppSettings,
    | 'ai_model'
    | 'daily_goal'
    | 'time_limit_seconds'
    | 'session_size'
    | 'auto_explanation'
    | 'daily_minutes'
  > & {
    /** A key to keep; null removes the one entered in the app. */
    anthropic_api_key: string | null
    gemini_api_key: string | null
  }
>
