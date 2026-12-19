import type { VocabDetail } from '../types/vocab'

/** Where an example came from; shown only as a small label. */
export type ExampleSource = 'chat' | 'mcp' | 'diary' | 'essay' | 'phrase' | 'example'

export interface Example {
  english: string
  japanese: string
  source: ExampleSource
  /** The conversation or translation it came from, while that still exists. */
  link?: string
}

export const SOURCE_LABELS: Record<ExampleSource, string> = {
  chat: '会話',
  mcp: 'Claude',
  diary: '日記',
  essay: 'IELTS',
  phrase: '翻訳',
  example: '例文',
}

const sameSentence = (s: string) =>
  s.replace(/[’‘]/g, "'").replace(/\s+/g, ' ').trim().toLowerCase()

/**
 * Every sentence the word has, in one list, wherever it was registered from: the learner's
 * own sentences first (chats, then translated phrases), the AI's examples last; a sentence
 * seen twice is listed once.
 */
export function examplesOf(vocab: VocabDetail): Example[] {
  const own: Example[] = [
    ...vocab.contexts.map((c) => ({
      english: c.english_sentence,
      japanese: c.japanese_translation,
      source: c.source,
      link:
        c.conversation_id !== null
          ? `/chat/${c.conversation_id}`
          : c.diary_id
            ? `/diary/${c.diary_id}`
            : c.essay_id
              ? `/ielts/essays/${c.essay_id}`
              : undefined,
    })),
    ...vocab.occurrences.map((o) => ({
      english: o.english_text,
      japanese: o.japanese_text,
      source: 'phrase' as const,
      link: `/entries/${o.entry_id}`,
    })),
  ]
  const generated: Example[] = vocab.occurrences.flatMap((o) =>
    o.examples.map((e) => ({
      english: e.english_sentence,
      japanese: e.japanese_translation,
      source: 'example' as const,
      link: `/entries/${o.entry_id}`,
    })),
  )
  // A word can come from a translation's example only, so its phrase may not contain it:
  // translated sentences without the word are left out, unless none can be spotted
  // (irregular forms such as went for go). Chat, diary and essay sentences always stay.
  const fromChat = own.filter((e) => e.source !== 'phrase' && e.source !== 'example')
  const translated = [...own, ...generated].filter((e) => !fromChat.includes(e))
  const withWord = translated.filter((e) => splitHighlight(e.english, vocab.headword).length > 1)
  const seen = new Set<string>()
  return [...fromChat, ...(withWord.length > 0 ? withWord : translated)].filter((e) => {
    const key = sameSentence(e.english)
    if (seen.has(key)) return false
    seen.add(key)
    return true
  })
}

const escape = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

/** A word's stem for matching its forms: make → mak (makes, making), dread → dread. */
const stem = (word: string) => (word.length > 3 && word.endsWith('e') ? word.slice(0, -1) : word)

/**
 * The sentence split around the headword (any inflection, idioms as written), so it can be
 * marked: [before, match, after], or [sentence] when the word isn't in it.
 */
export function splitHighlight(sentence: string, headword: string): string[] {
  const words = headword.trim().split(/\s+/).filter(Boolean)
  if (words.length === 0) return [sentence]
  const pattern = new RegExp(
    `(?<![A-Za-z])${words.map((w) => `${escape(stem(w))}[A-Za-z']*`).join('\\s+')}`,
    'i',
  )
  const match = pattern.exec(sentence)
  if (!match) return [sentence]
  const start = match.index
  const end = start + match[0].length
  return [sentence.slice(0, start), match[0], sentence.slice(end)]
}
