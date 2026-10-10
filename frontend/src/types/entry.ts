export type EntryType = 'word' | 'phrase'
export type Formality = 'casual' | 'neutral' | 'formal' | 'slang'
export type ExpressionSource = 'ai' | 'manual'

export interface ExampleSentence {
  id: number
  english_sentence: string
  japanese_translation: string
}

export interface Expression {
  id: number
  english_text: string
  formality: Formality
  nuance: string | null
  source: ExpressionSource
  example_sentences: ExampleSentence[]
}

export interface ExpressionUpdate {
  english_text?: string
  formality?: Formality
  nuance?: string | null
}

export interface SimilarEntry {
  entry_id: number
  japanese_text: string
  similarity: number
}

export interface EntryDetail {
  id: number
  type: EntryType
  japanese_text: string
  note: string | null
  expressions: Expression[]
  similar_entries: SimilarEntry[]
  created_at: string
  updated_at: string
}

export interface EntrySummary {
  id: number
  type: EntryType
  japanese_text: string
  expression_count: number
}

export interface EntryList {
  items: EntrySummary[]
  total: number
  page: number
  page_size: number
}

export interface ExpressionCreate {
  english_text: string
  formality: Formality
  nuance?: string | null
  source: ExpressionSource
  example_sentences?: Omit<ExampleSentence, 'id'>[]
}

export interface EntryUpdate {
  type?: EntryType
  japanese_text?: string
  note?: string | null
}

export interface EntryCreate {
  type: EntryType
  japanese_text: string
  note?: string | null
  expressions?: ExpressionCreate[]
}
