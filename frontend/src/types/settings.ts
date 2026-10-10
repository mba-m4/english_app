export type AiModel = 'claude-haiku-4-5' | 'claude-sonnet-5-5'

export interface AiModelOption {
  id: AiModel
  label: string
}

export interface AppSettings {
  ai_model: AiModel
  daily_goal: number
  available_models: AiModelOption[]
}

export type SettingsUpdate = Partial<Pick<AppSettings, 'ai_model' | 'daily_goal'>>
