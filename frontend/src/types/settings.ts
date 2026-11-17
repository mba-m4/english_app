export type AiModel = 'claude-haiku-5-5' | 'claude-sonnet-5-5' | 'claude-haiku-4-5'
export type TimeLimit = 3 | 5 | 7 | 10

export interface AiModelOption {
  id: AiModel
  label: string
}

export interface AppSettings {
  ai_model: AiModel
  daily_goal: number
  /** Seconds per quiz question; null means unlimited. */
  time_limit_seconds: TimeLimit | null
  available_models: AiModelOption[]
}

export type SettingsUpdate = Partial<
  Pick<AppSettings, 'ai_model' | 'daily_goal' | 'time_limit_seconds'>
>
