import type { SuggestedVocab } from './vocab'
export type EntryType = 'word' | 'phrase'
export type Formality = 'casual' | 'neutral' | 'formal' | 'slang'
export type ExpressionSource = 'ai' | 'manual'

export interface ExampleSentence {
  id: number
  english_sentence: string
  japanese_translation: string
}

export type ExampleSentenceInput = Omit<ExampleSentence, 'id'>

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

export interface Tag {
  id: number
  name: string
  color: string
  /** The learner's own scene, or an IELTS topic (kept apart from the scenes). */
  kind?: 'scene' | 'ielts'
}

export interface TagWithCount extends Tag {
  entry_count: number
  vocab_count: number
}

export type TagUpdate = Partial<Pick<Tag, 'name' | 'color'>>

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
  tags: Tag[]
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
  /** The earliest remaining English expression, shown as the meaning in the list. */
  first_expression: string | null
  tags: Tag[]
  created_at: string
}

export type EntrySort = 'newest' | 'oldest'
export type AddedWithin = 'today' | 'week'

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
  example_sentences?: ExampleSentenceInput[]
  /** From the AI suggestion; the backend registers these words in the word book. */
  vocabulary?: SuggestedVocab[]
}

export interface EntryUpdate {
  type?: EntryType
  japanese_text?: string
  note?: string | null
  tag_ids?: number[]
}

export interface EntryCreate {
  type: EntryType
  japanese_text: string
  note?: string | null
  tag_ids?: number[]
  expressions?: ExpressionCreate[]
}
