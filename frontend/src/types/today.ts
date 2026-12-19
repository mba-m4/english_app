export type TodayKey =
  'words' | 'grammar_review' | 'lesson' | 'ielts_vocab' | 'diary' | 'essay' | 'review'

export interface TodayItem {
  key: TodayKey
  title: string
  detail: string
  /** About how long it takes. */
  minutes: number
  /** Where to do it in the app; null when it is done with Claude Desktop. */
  to: string | null
  done: boolean
  /** What to ask Claude Desktop, when that is the next step. */
  hint: string | null
}

export interface TodayMenu {
  /** Minutes a day, as set in the settings. */
  minutes: number
  total_minutes: number
  items: TodayItem[]
}
