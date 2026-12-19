import type { RecallState } from './study'
import type { Tag } from './entry'

export type VocabKind = 'word' | 'idiom'
export type Cefr = 'A1' | 'A2' | 'B1' | 'B2' | 'C1' | 'C2'
export const CEFR_LEVELS: Cefr[] = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2']

/** A word or idiom the AI found in a suggested expression. */
export interface SuggestedVocab {
  surface: string
  headword: string
  kind: VocabKind
  part_of_speech: string
  meaning_ja: string
  cefr: Cefr
}

export interface VocabSummary {
  id: number
  kind: VocabKind
  headword: string
  cefr: Cefr | null
  meanings: string[]
  occurrence_count: number
  tags: Tag[]
}

export interface VocabList {
  items: VocabSummary[]
  total: number
  page: number
  page_size: number
}

export interface VocabOccurrence {
  expression_id: number
  english_text: string
  entry_id: number
  japanese_text: string
  meaning_ja: string | null
  /** The phrase's example sentences, so a single-word lookup still has context. */
  examples: { english_sentence: string; japanese_translation: string }[]
}

export interface VocabDetail {
  id: number
  kind: VocabKind
  headword: string
  cefr: Cefr | null
  /** Pronunciation in IPA, without slashes. */
  ipa?: string | null
  meanings: { id: number; meaning_ja: string; part_of_speech: string | null }[]
  tags: Tag[]
  occurrences: VocabOccurrence[]
  /** Sentences the word was met in while chatting (in the app, or with Claude via MCP). */
  contexts: VocabContext[]
  /** The board column the word sits in. */
  recall_state: RecallState
  /** The saved AI explanation (from a quiz or Claude Desktop), if one was made. */
  explanation?: WordExplanation | null
}

export interface VocabContext {
  id: number
  english_sentence: string
  japanese_translation: string
  source: 'chat' | 'mcp' | 'diary' | 'essay'
  /** The in-app conversation it came from, while that still exists. */
  conversation_id: number | null
  /** The diary it was written in, while that still exists. */
  diary_id?: number | null
  /** The IELTS essay it was written in, while that still exists. */
  essay_id?: number | null
}

export interface VocabOverview {
  total: number
  kinds: Record<VocabKind, number>
  cefr: Record<Cefr | 'none', number>
  tags: (Tag & { count: number })[]
}

/** The AI's explanation of a word, made once and kept with the word. */
export interface WordExplanation {
  /** Core image, how to remember it. */
  point: string
  /** Part of speech, usage, collocations, its role in the quiz sentence. */
  usage: string
  /** How to tell the word from its look-alike wrong choices. */
  look_alikes: { word: string; note: string }[]
  related: { expression: string; note: string }[]
}

export interface WordExplanationAi extends WordExplanation {
  /** The saved explanation was used; the AI was not asked. */
  cached: boolean
}
