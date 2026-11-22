import type { Cefr, VocabKind } from './vocab'

export type CandidateStatus = 'pending' | 'registered' | 'dismissed'

/** A word the AI proposed in a chat; it joins the word book only when registered. */
export interface WordCandidate {
  id: number
  kind: VocabKind
  headword: string
  part_of_speech: string | null
  meaning_ja: string
  cefr: Cefr | null
  example_sentence: string
  example_translation: string
  status: CandidateStatus
  vocab_id: number | null
}

export interface ChatMessage {
  id: number
  role: 'user' | 'assistant'
  content: string
  created_at: string
  candidates: WordCandidate[]
}

export interface ConversationSummary {
  id: number
  title: string
  updated_at: string
}

export interface Conversation extends ConversationSummary {
  messages: ChatMessage[]
}
